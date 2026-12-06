"""
Service gRPC d'évaluation - TuniSkill-DID (Track 6)
Implémente AssessmentService défini dans protos/tunisovereign.proto.
Version 4 : analyse AST réelle (ast_audit.py) et constats de sécurité réels
(security_audit.py / Bandit) sur un dépôt de démo approuvé. Les tests réussis
restent simulés par demo_scenario.
Valeurs de severity : LOW, MEDIUM, HIGH (HIGH = grave).
"""
import subprocess
import time
from concurrent import futures
from pathlib import Path

import grpc

import tunisovereign_pb2 as pb
import tunisovereign_pb2_grpc as pb_grpc
from ast_audit import analyze_file
from security_audit import run_bandit

FIXTURES_DIR = Path(__file__).resolve().parent.parent / "fixtures"

# Seules les références approuvées sont acceptées (jamais un chemin libre).
APPROVED_REPOS = {
    "demo-repo": FIXTURES_DIR / "demo_repo",
    "demo-repo-risky": FIXTURES_DIR / "demo_repo_risky",
}
DEFAULT_REPO = "demo-repo"

# Compétences demandées par chaque offre.
JOB_REQUIREMENTS = {"JOB-BI-001": ["python", "sql", "power_bi"]}
DEFAULT_JOB = "JOB-BI-001"

DEFAULT_SCENARIO = "success_9_10"
SCENARIOS = {
    "success_9_10": {"tests_passed": 9, "anomaly_score": 0.12, "anomaly_flag": False},
    "blocked_8_10": {"tests_passed": 8, "anomaly_score": 0.71, "anomaly_flag": True},
}


def audit_repo(repo_dir: Path):
    """Analyse tous les fichiers .py du dépôt et fusionne les résultats."""
    findings = []
    skills = []
    for py_file in sorted(repo_dir.rglob("*.py")):
        result = analyze_file(str(py_file))
        findings.extend(result["ast_findings"])
        for skill in result["skills_with_evidence"]:
            if skill not in skills:
                skills.append(skill)
    return findings, skills


class AssessmentServicer(pb_grpc.AssessmentServiceServicer):

    def EvaluateSubmission(self, request, context):
        if not request.submission_id:
            context.abort(grpc.StatusCode.INVALID_ARGUMENT,
                          "submission_id est obligatoire")

        scenario_name = request.demo_scenario or DEFAULT_SCENARIO
        data = SCENARIOS.get(scenario_name)
        if data is None:
            context.abort(grpc.StatusCode.INVALID_ARGUMENT,
                          f"Scénario inconnu : {scenario_name}")

        repo_ref = request.repo_ref or DEFAULT_REPO
        repo_dir = APPROVED_REPOS.get(repo_ref)
        if repo_dir is None:
            context.abort(grpc.StatusCode.INVALID_ARGUMENT,
                          f"Dépôt non approuvé : {repo_ref}")

        job_id = request.job_id or DEFAULT_JOB
        required = JOB_REQUIREMENTS.get(job_id)
        if required is None:
            context.abort(grpc.StatusCode.INVALID_ARGUMENT,
                          f"Offre inconnue : {job_id}")

        try:
            findings, skills = audit_repo(repo_dir)
            security = run_bandit(repo_dir)
        except (OSError, SyntaxError, RuntimeError, subprocess.TimeoutExpired) as exc:
            context.abort(grpc.StatusCode.INTERNAL,
                          f"Analyse impossible : {exc}")

        to_demonstrate = [s for s in required if s not in skills]
        suffix = request.submission_id.removeprefix("SUB-")

        return pb.EvaluationResponse(
            assessment_id=f"ASSESS-{suffix}",
            submission_id=request.submission_id,
            job_id=job_id,
            tests_passed=data["tests_passed"],
            tests_total=10,
            ast_findings=[pb.AstFinding(**f) for f in findings],
            security_findings=[pb.SecurityFinding(**f) for f in security],
            skills_with_evidence=skills,
            skills_to_demonstrate=to_demonstrate,
            anomaly_score=data["anomaly_score"],
            anomaly_flag=data["anomaly_flag"],
            status="completed",
        )

    def StreamAssessmentEvents(self, request_iterator, context):
        accepted = 0
        anomaly_triggered = False
        thread_id = ""
        for event in request_iterator:
            accepted += 1
            if event.metric_type == "failure_rate" and event.value > 0.5:
                anomaly_triggered = True
                thread_id = f"grpc-auto-{event.submission_id}-{accepted}"
        return pb.IngestAck(
            accepted_count=accepted,
            anomaly_triggered=anomaly_triggered,
            agent_thread_id=thread_id,
        )


def serve(port: int = 50051):
    server = grpc.server(futures.ThreadPoolExecutor(max_workers=8))
    pb_grpc.add_AssessmentServiceServicer_to_server(AssessmentServicer(), server)
    server.add_insecure_port(f"[::]:{port}")
    print(f"[TuniSkill-DID gRPC] Service d'évaluation sur le port {port}...")
    server.start()
    try:
        while True:
            time.sleep(3600)
    except KeyboardInterrupt:
        server.stop(0)


if __name__ == "__main__":
    serve()