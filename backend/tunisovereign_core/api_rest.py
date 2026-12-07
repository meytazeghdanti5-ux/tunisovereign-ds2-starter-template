"""Contributrices : Mey Tazeghdanti, Fatma Wahabi Zahra, Donia Njeh, Emna Sassi et Sarra Rmadi."""

from uuid import uuid4

from datetime import timezone

from django.db import transaction
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.exceptions import ValidationError
from rest_framework.generics import (
    CreateAPIView,
    ListAPIView,
    ListCreateAPIView,
    UpdateAPIView,
)
from rest_framework.permissions import AllowAny, BasePermission, IsAuthenticated
from agent.service import resume_case

from .assessment_service import evaluate_and_start_case
from .credential_service import save_credential


from .models import (
    InternshipOffer,
    MarketObservation,
    ProjectAssessment,
    ProjectSubmission,
    SkillReview,
    StakeholderUser,
)
from .serializers import (
    InternshipOfferSerializer,
    ProjectSubmissionSerializer,
    SkillReviewSerializer,
    StudentRegistrationSerializer,
    SubmissionAccessSerializer,
    MarketObservationSerializer,
)


class InternshipOfferListView(ListAPIView):
    permission_classes = [IsAuthenticated]
    queryset = InternshipOffer.objects.prefetch_related("required_skills").order_by(
        "reference"
    )
    serializer_class = InternshipOfferSerializer
class IsStudent(BasePermission):
    def has_permission(self, request, view):
        return (
            request.user.is_authenticated
            and request.user.role == StakeholderUser.Role.STUDENT
        )


class ProjectSubmissionCreateView(ListCreateAPIView):
    permission_classes = [IsStudent]
    serializer_class = ProjectSubmissionSerializer

    def get_queryset(self):
        return (
            ProjectSubmission.objects
            .filter(student=self.request.user)
            .select_related("offer", "assessment")
            .prefetch_related("skill_reviews__skill")
            .order_by("-created_at")
        )

    @transaction.atomic
    def perform_create(self, serializer):
        submission = serializer.save(
            student=self.request.user,
            reference=f"SUB-{uuid4().hex[:24]}",
        )
        transaction.on_commit(
            lambda: evaluate_and_start_case(submission),
            robust=True,
        )
class IsMentor(BasePermission):
    def has_permission(self, request, view):
        return (
            request.user.is_authenticated
            and request.user.role == StakeholderUser.Role.MENTOR
        )


class SkillReviewCreateView(CreateAPIView):
    permission_classes = [IsMentor]
    serializer_class = SkillReviewSerializer

    @transaction.atomic
    def perform_create(self, serializer):
        submission = get_object_or_404(
            ProjectSubmission.objects.select_for_update(),
            reference=self.kwargs["reference"],
            mentor=self.request.user,
        )
        skill = serializer.validated_data["skill"]

        if not submission.offer.required_skills.filter(pk=skill.pk).exists():
            raise ValidationError({
                "skill": "Cette compétence n’est pas demandée par l’offre."
            })

        if SkillReview.objects.filter(submission=submission, skill=skill).exists():
            raise ValidationError({
                "skill": "Une décision existe déjà pour cette compétence."
            })

        review = serializer.save(
            submission=submission,
            reviewer=self.request.user,
        )

        if skill.code == "sql":
            review_payload = {
                "review_id": str(review.pk),
                "skill": skill.code,
                "decision": review.decision,
                "reviewed_at": review.created_at.astimezone(timezone.utc)
                .isoformat(timespec="seconds")
                .replace("+00:00", "Z"),
            }
            def resume_and_save_credential():
                result = resume_case(submission.reference, review_payload)
                credential = result.get("credential")
                if result.get("status") == "issue" and credential is not None:
                    save_credential(submission, credential)
            transaction.on_commit(
                resume_and_save_credential,
                robust=True,
            )
class StudentRegistrationView(CreateAPIView):
    permission_classes = [AllowAny]
    serializer_class = StudentRegistrationSerializer
class IsUniversityAdmin(BasePermission):
    def has_permission(self, request, view):
        return (
            request.user.is_authenticated
            and request.user.role == StakeholderUser.Role.UNIVERSITY_ADMIN
        )


class SubmissionAccessUpdateView(UpdateAPIView):
    permission_classes = [IsUniversityAdmin]
    serializer_class = SubmissionAccessSerializer
    lookup_field = "reference"
    http_method_names = ["patch", "options"]

    @transaction.atomic
    def patch(self, request, *args, **kwargs):
        if "authorized_recruiters" in request.data:
            raise ValidationError({
                "authorized_recruiters":
                    "Le partage nécessite le consentement de l'étudiant."
            })

        return super().patch(request, *args, **kwargs)

    def get_queryset(self):
        return ProjectSubmission.objects.select_for_update()


class DashboardEventsView(APIView):
    permission_classes = [IsUniversityAdmin]

    def get(self, request):
        return Response(self.recent_events())

    @staticmethod
    def recent_events():
        submissions = ProjectSubmission.objects.order_by("-created_at", "-pk")[:50]
        reviews = SkillReview.objects.select_related("submission").order_by(
            "-created_at", "-pk"
        )[:50]

        events = [
            {
                "id": f"submission-{submission.pk}",
                "type": "submission_created",
                "date": submission.created_at,
                "status": "submitted",
                "submission_id": submission.reference,
            }
            for submission in submissions
        ]

        events.extend(
            {
                "id": f"review-{review.pk}",
                "type": "skill_reviewed",
                "date": review.created_at,
                "status": review.decision,
                "submission_id": review.submission.reference,
            }
            for review in reviews
        )
        assessments = ProjectAssessment.objects.select_related("submission").order_by(
            "-created_at", "-pk"
        )[:50]

        events.extend(
            {
                "id": f"assessment-{assessment.pk}",
                "type": "assessment_completed",
                "date": assessment.created_at,
                "status": assessment.status,
                "submission_id": assessment.submission.reference,
                "tests_passed": assessment.tests_passed,
                "tests_total": assessment.tests_total,
            }
            for assessment in assessments
        )
        events.sort(key=lambda event: (event["date"], event["id"]), reverse=True)
        return events[:50]


class DashboardEventsStreamView(DashboardEventsView):
    def get(self, request):
        import json
        from time import monotonic, sleep

        from django.core.serializers.json import DjangoJSONEncoder
        from django.db import close_old_connections
        from django.http import StreamingHttpResponse

        def stream():
            deadline = monotonic() + 20
            previous = None
            while monotonic() < deadline:
                close_old_connections()
                try:
                    snapshot = json.dumps(self.recent_events(), cls=DjangoJSONEncoder)
                finally:
                    close_old_connections()

                if snapshot != previous:
                    yield f"data: {snapshot}\n\n"
                    previous = snapshot
                else:
                    yield ": heartbeat\n\n"
                sleep(1)

        response = StreamingHttpResponse(stream(), content_type="text/event-stream")
        response["Cache-Control"] = "no-cache"
        response["X-Accel-Buffering"] = "no"
        return response


class MarketDataView(APIView):
    permission_classes = [IsUniversityAdmin]

    def post(self, request):
        serializer = MarketObservationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        fields = serializer.validated_data
        observation, created = MarketObservation.objects.update_or_create(
            source=fields["source"],
            indicator=fields["indicator"],
            country=fields["country"],
            year=fields["year"],
            defaults={"value": fields["value"]},
        )

        return Response(
            MarketObservationSerializer(observation).data,
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )
# ---------- Espaces authentifiés ----------

class CurrentUserView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response({
            "username": request.user.username,
            "role": request.user.role,
            "holder_did": request.user.holder_did,
        })


class AdminSubmissionsView(APIView):
    permission_classes = [IsUniversityAdmin]

    def get(self, request):
        submissions = (
            ProjectSubmission.objects
            .select_related("student", "mentor", "offer", "assessment")
            .prefetch_related("skill_reviews__skill", "authorized_recruiters")
            .order_by("-created_at")
        )

        results = []

        for submission in submissions:
            data = dict(ProjectSubmissionSerializer(submission).data)

            data["student"] = submission.student.username
            data["mentor"] = (
                submission.mentor.username
                if submission.mentor else None
            )
            data["authorized_recruiters"] = list(
                submission.authorized_recruiters.values_list(
                    "username", flat=True
                )
            )

            results.append(data)

        return Response(results)


class AdminStakeholdersView(APIView):
    permission_classes = [IsUniversityAdmin]

    def get(self, request):
        users = StakeholderUser.objects.filter(
            is_active=True,
            role__in=[
                StakeholderUser.Role.MENTOR,
                StakeholderUser.Role.RECRUITER,
            ],
        ).values("username", "role")

        return Response(list(users))


class MentorSubmissionsView(APIView):
    permission_classes = [IsMentor]

    def get(self, request):
        submissions = (
            ProjectSubmission.objects
            .filter(mentor=request.user)
            .select_related("student", "offer", "assessment")
            .prefetch_related("skill_reviews__skill")
            .order_by("-created_at")
        )

        results = []

        for submission in submissions:
            data = dict(ProjectSubmissionSerializer(submission).data)
            data["student"] = submission.student.username

            results.append(data)

        return Response(results)
class StudentCredentialView(APIView):
    permission_classes = [IsStudent]

    def get(self, request, reference):
        from .models import VerifiableCredential

        credential = get_object_or_404(
            VerifiableCredential,
            submission__reference=reference,
            submission__student=request.user,
        )

        return Response({
            "credential_id": credential.credential_id,
            "vc": credential.vc,
            "credential_hash": credential.credential_hash,
            "tx_hash": credential.tx_hash,
            "contract_address": credential.contract_address,
            "chain_id": credential.chain_id,
            "block_number": credential.block_number,
            "created_at": credential.created_at,
        })


class StudentCredentialVerifyView(APIView):
    permission_classes = [IsStudent]

    def get(self, request, reference):
        from .models import VerifiableCredential
        from contracts.web3_zk_client import verify_credential
        from contracts.vc_credentials import (
            demo_issuer_key,
            did_key_from_public,
        )

        credential = get_object_or_404(
            VerifiableCredential,
            submission__reference=reference,
            submission__student=request.user,
        )

        trusted_issuers = {
            did_key_from_public(
                demo_issuer_key().public_key()
            )
        }

        result = verify_credential(
            credential.vc,
            credential.contract_address,
            trusted_issuers,
        )

        return Response(result)
class StudentRecruitersView(APIView):
    permission_classes = [IsStudent]

    def get(self, request):
        recruiters = StakeholderUser.objects.filter(
            role=StakeholderUser.Role.RECRUITER,
            is_active=True,
        ).order_by("username")

        return Response(
            list(recruiters.values("username"))
        )


class StudentConsentView(APIView):
    permission_classes = [IsStudent]

    def get(self, request, reference):
        submission = get_object_or_404(
            ProjectSubmission,
            reference=reference,
            student=request.user,
        )

        return Response({
            "authorized_recruiters": list(
                submission.authorized_recruiters.values_list(
                    "username", flat=True
                )
            )
        })

    @transaction.atomic
    def patch(self, request, reference):
        submission = get_object_or_404(
            ProjectSubmission.objects.select_for_update(),
            reference=reference,
            student=request.user,
        )

        usernames = request.data.get("authorized_recruiters")

        if not isinstance(usernames, list) or not all(
            isinstance(name, str) for name in usernames
        ):
            raise ValidationError({
                "authorized_recruiters": "Une liste est attendue."
            })

        recruiters = list(
            StakeholderUser.objects.filter(
                username__in=usernames,
                role=StakeholderUser.Role.RECRUITER,
                is_active=True,
            )
        )

        if len(recruiters) != len(set(usernames)):
            raise ValidationError({
                "authorized_recruiters": "Recruteur invalide."
            })

        submission.authorized_recruiters.set(recruiters)

        return Response({
            "reference": submission.reference,
            "authorized_recruiters": [
                recruiter.username for recruiter in recruiters
            ],
        })