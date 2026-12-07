"""Contributrices : Mey Tazeghdanti, Fatma Wahabi Zahra, Donia Njeh, Emna Sassi et Sarra Rmadi."""

from rest_framework_simplejwt.serializers import TokenObtainPairSerializer
from rest_framework import serializers
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from contracts.vc_credentials import did_key_from_public

from .models import InternshipOffer, ProjectSubmission, Skill, SkillReview,StakeholderUser,ProjectAssessment

from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError

class SkillSerializer(serializers.ModelSerializer):
    class Meta:
        model = Skill
        fields = ("code", "name")


class InternshipOfferSerializer(serializers.ModelSerializer):
    required_skills = SkillSerializer(many=True, read_only=True)

    class Meta:
        model = InternshipOffer
        fields = ("reference", "title", "required_skills", "governorate")


class SkillReviewSerializer(serializers.ModelSerializer):
    skill = serializers.SlugRelatedField(
        slug_field="code",
        queryset=Skill.objects.all(),
    )

    class Meta:
        model = SkillReview
        fields = ("id", "skill", "decision", "comment", "created_at")
        read_only_fields = ("id", "created_at")

class ProjectAssessmentSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProjectAssessment
        fields = ("assessment_id", "status", "tests_passed", "tests_total")
class ProjectSubmissionSerializer(serializers.ModelSerializer):
    offer = serializers.SlugRelatedField(
        slug_field="reference",
        queryset=InternshipOffer.objects.all(),
    )
    skill_reviews = SkillReviewSerializer(many=True, read_only=True)
    assessment = ProjectAssessmentSerializer(read_only=True, allow_null=True)

    class Meta:
        model = ProjectSubmission
        fields = (
            "reference",
            "offer",
            "repository_url",
            "created_at",
            "skill_reviews",
            "assessment",
        )
        read_only_fields = ("reference", "created_at")
class StudentRegistrationSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, trim_whitespace=False)

    class Meta:
        model = StakeholderUser
        fields = ("username", "password", "role")
        read_only_fields = ("role",)

    def validate(self, attrs):
        student = StakeholderUser(username=attrs["username"])
        try:
            validate_password(attrs["password"], user=student)
        except DjangoValidationError as error:
            raise serializers.ValidationError(
                {"password": error.messages}
            ) from error
        return attrs

    def create(self, validated_data):
        public_key = Ed25519PrivateKey.generate().public_key()
        return StakeholderUser.objects.create_user(
            **validated_data,
            role=StakeholderUser.Role.STUDENT,
            holder_did=did_key_from_public(public_key),
        )
class TuniSkillTokenObtainPairSerializer(TokenObtainPairSerializer):
    @classmethod
    def get_token(cls, user):
        token = super().get_token(user)
        token["role"] = user.role
        return token
class SubmissionAccessSerializer(serializers.ModelSerializer):
    mentor = serializers.SlugRelatedField(
        slug_field="username",
        queryset=StakeholderUser.objects.filter(
            role=StakeholderUser.Role.MENTOR,
            is_active=True,
        ),
        required=False,
        allow_null=True,
    )
    authorized_recruiters = serializers.SlugRelatedField(
        slug_field="username",
        queryset=StakeholderUser.objects.filter(
            role=StakeholderUser.Role.RECRUITER,
            is_active=True,
        ),
        many=True,
        required=False,
    )

    class Meta:
        model = ProjectSubmission
        fields = ("mentor", "authorized_recruiters")
class MarketObservationSerializer(serializers.Serializer):
    source = serializers.CharField(max_length=100)
    indicator = serializers.CharField(max_length=150)
    country = serializers.CharField(max_length=100)
    year = serializers.IntegerField(min_value=1, max_value=9999)
    value = serializers.DecimalField(max_digits=24, decimal_places=8)