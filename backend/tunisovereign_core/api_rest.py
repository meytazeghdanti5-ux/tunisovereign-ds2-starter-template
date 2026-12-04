from uuid import uuid4
from agent.service import resume_case

from .assessment_service import evaluate_and_start_case
from django.db import transaction
from django.shortcuts import get_object_or_404
from rest_framework.exceptions import ValidationError
from rest_framework.generics import (
    CreateAPIView,
    ListAPIView,
    ListCreateAPIView,
    UpdateAPIView,
)
from rest_framework.permissions import BasePermission, IsAuthenticated

from rest_framework.permissions import AllowAny, BasePermission, IsAuthenticated
from .models import InternshipOffer, ProjectSubmission, SkillReview, StakeholderUser
from .serializers import (
    InternshipOfferSerializer,
    ProjectSubmissionSerializer,
    SkillReviewSerializer,
    StudentRegistrationSerializer,
    SubmissionAccessSerializer,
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
            }
            transaction.on_commit(
                lambda: resume_case(submission.reference, review_payload),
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
        return super().patch(request, *args, **kwargs)

    def get_queryset(self):
        return ProjectSubmission.objects.select_for_update()