"""Contributrices : Mey Tazeghdanti, Fatma Wahabi Zahra, Donia Njeh, Emna Sassi et Sarra Rmadi."""

import os
from django.db import transaction

from agent.service import CaseNotFoundError, get_case, start_case
import grpc
from google.protobuf.json_format import MessageToDict

import tunisovereign_pb2 as pb
import tunisovereign_pb2_grpc as pb_grpc
from .notification_service import send_skill_alert

from .models import ProjectAssessment,ProjectSubmission


def evaluate_submission(submission, *, demo_scenario="success_9_10"):
    existing = ProjectAssessment.objects.filter(submission=submission).first()
    if existing is not None:
        return existing

    target = os.environ.get("ASSESSMENT_GRPC_TARGET", "127.0.0.1:50051")

    with grpc.insecure_channel(target) as channel:
        stub = pb_grpc.AssessmentServiceStub(channel)
        result = stub.EvaluateSubmission(
            pb.EvaluationRequest(
                submission_id=submission.reference,
                job_id=submission.offer.reference,
                repo_ref="demo-repo",
                demo_scenario=demo_scenario,
            ),
            timeout=5,
        )

    if (
        result.submission_id != submission.reference
        or result.job_id != submission.offer.reference
    ):
        raise ValueError("gRPC a renvoyé une évaluation pour un autre dossier.")

    if not result.assessment_id or result.status != "completed":
        raise ValueError("gRPC n’a pas renvoyé d’évaluation terminée.")

    if not 0 <= result.tests_passed <= result.tests_total or result.tests_total == 0:
        raise ValueError("Les compteurs de tests renvoyés par gRPC sont invalides.")

    details = {
        "ast_findings": [
            MessageToDict(finding, preserving_proto_field_name=True)
            for finding in result.ast_findings
        ],
        "security_findings": [
            MessageToDict(finding, preserving_proto_field_name=True)
            for finding in result.security_findings
        ],
        "high_severity_count": sum(
            finding.severity == "HIGH" for finding in result.security_findings
        ),
        "skills_with_evidence": list(result.skills_with_evidence),
        "skills_to_demonstrate": list(result.skills_to_demonstrate),
        "anomaly_score": result.anomaly_score,
        "anomaly_flag": result.anomaly_flag,
    }

    assessment, _ = ProjectAssessment.objects.get_or_create(
        submission=submission,
        defaults={
            "assessment_id": result.assessment_id,
            "status": result.status,
            "tests_passed": result.tests_passed,
            "tests_total": result.tests_total,
            "details": details,
        },
    )
    return assessment


def build_agent_assessment(assessment):
    submission = assessment.submission
    return {
        "submission_id": submission.reference,
        "assessment_id": assessment.assessment_id,
        "job_id": submission.offer.reference,
        "holder_did": submission.student.holder_did,
        "tests_passed": assessment.tests_passed,
        "tests_total": assessment.tests_total,
        "ast_findings": assessment.details["ast_findings"],
        "high_severity_count": assessment.details["high_severity_count"],
        "skills_with_evidence": assessment.details["skills_with_evidence"],
    }
@transaction.atomic
@transaction.atomic
def evaluate_and_start_case(submission):

    submission = (
        ProjectSubmission.objects
        .select_for_update()
        .get(pk=submission.pk)
    )

    try:
        return get_case(submission.reference)

    except CaseNotFoundError:

        assessment = evaluate_submission(submission)

        result = start_case(
            build_agent_assessment(assessment)
        )

        score = (
            assessment.tests_passed
            / assessment.tests_total
        ) * 100

        state = (
            f"{score:.0f}% - "
            f"{result.get('status', 'evaluation terminee')}"
        )

        transaction.on_commit(
            lambda: send_skill_alert(
                submission.reference,
                "Evaluation de projet terminee",
                state,
            ),
            robust=True,
        )

        return result