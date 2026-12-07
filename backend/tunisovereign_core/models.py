"""Contributrices : Mey Tazeghdanti, Fatma Wahabi Zahra, Donia Njeh, Emna Sassi et Sarra Rmadi."""

from django.db import models
from django.contrib.auth.models import AbstractUser


class StakeholderUser(AbstractUser):
    class Role(models.TextChoices):
        STUDENT = "STUDENT", "Étudiante ou étudiant"
        MENTOR = "MENTOR", "Mentor"
        RECRUITER = "RECRUITER", "Recruteur"
        UNIVERSITY_ADMIN = "UNIVERSITY_ADMIN", "Administrateur universitaire"

    role = models.CharField(
        max_length=24,
        choices=Role.choices,
        default=Role.STUDENT,
    )
    governorate = models.CharField(max_length=64, db_index=True, default="Kasserine")
    wallet_address = models.CharField(max_length=42, blank=True, null=True)
    holder_did = models.CharField(max_length=128, blank=True, null=True, unique=True)
    preferred_dialect = models.CharField(max_length=16, default="ar-TN")

class Skill(models.Model):
    code = models.SlugField(max_length=50, unique=True)
    name = models.CharField(max_length=100)

    def __str__(self):
        return self.name


class InternshipOffer(models.Model):
    reference = models.CharField(max_length=30, unique=True)
    title = models.CharField(max_length=200)
    governorate = models.CharField(max_length=60, blank=True, default="")
    required_skills = models.ManyToManyField(
        Skill,
        related_name="internship_offers",
    )

    def __str__(self):
        return f"{self.reference} — {self.title}"


class ProjectSubmission(models.Model):
    reference = models.CharField(max_length=30, unique=True)
    student = models.ForeignKey(
        StakeholderUser,
        on_delete=models.PROTECT,
        related_name="project_submissions",
    )
    mentor = models.ForeignKey(
        StakeholderUser,
        on_delete=models.PROTECT,
        related_name="assigned_submissions",
        null=True,
        blank=True,
        limit_choices_to={"role": StakeholderUser.Role.MENTOR},
    )
    authorized_recruiters = models.ManyToManyField(
        StakeholderUser,
        blank=True,
        related_name="shared_submissions",
        limit_choices_to={"role": StakeholderUser.Role.RECRUITER},
    )
    offer = models.ForeignKey(
        InternshipOffer,
        on_delete=models.PROTECT,
        related_name="project_submissions",
    )
    repository_url = models.URLField(max_length=500)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.reference
class SkillReview(models.Model):
    class Decision(models.TextChoices):
        APPROVED = "APPROVED", "Validée"
        REJECTED = "REJECTED", "Non validée"

    submission = models.ForeignKey(
        ProjectSubmission,
        on_delete=models.PROTECT,
        related_name="skill_reviews",
    )
    skill = models.ForeignKey(Skill, on_delete=models.PROTECT)
    reviewer = models.ForeignKey(
        StakeholderUser,
        on_delete=models.PROTECT,
        related_name="skill_reviews_written",
    )
    decision = models.CharField(max_length=8, choices=Decision.choices)
    comment = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["submission", "skill"],
                name="unique_review_per_submission_skill",
            ),
        ]


class ProjectAssessment(models.Model):
    submission = models.OneToOneField(
        ProjectSubmission,
        on_delete=models.PROTECT,
        related_name="assessment",
    )
    assessment_id = models.CharField(max_length=64, unique=True)
    status = models.CharField(max_length=32)
    tests_passed = models.PositiveIntegerField()
    tests_total = models.PositiveIntegerField()
    details = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=(
                    models.Q(tests_total__gt=0)
                    & models.Q(tests_passed__lte=models.F("tests_total"))
                ),
                name="assessment_valid_test_counts",
            ),
        ]


class MarketObservation(models.Model):
    source = models.CharField(max_length=100)
    indicator = models.CharField(max_length=150)
    country = models.CharField(max_length=100)
    year = models.PositiveSmallIntegerField()
    value = models.DecimalField(max_digits=24, decimal_places=8)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["source", "indicator", "country", "year"],
                name="unique_market_observation",
            ),
        ]
class VerifiableCredential(models.Model):
    submission = models.OneToOneField(
        ProjectSubmission,
        on_delete=models.PROTECT,
        related_name="credential",
    )
    credential_id = models.CharField(max_length=255, unique=True)
    vc = models.JSONField()
    credential_hash = models.CharField(max_length=66)
    tx_hash = models.CharField(max_length=66)
    contract_address = models.CharField(max_length=42, blank=True, null=True)
    chain_id = models.PositiveBigIntegerField()
    block_number = models.PositiveBigIntegerField()
    created_at = models.DateTimeField(auto_now_add=True)