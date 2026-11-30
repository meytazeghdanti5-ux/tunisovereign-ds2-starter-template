from rest_framework import serializers

from .models import InternshipOffer, ProjectSubmission, Skill, SkillReview


class SkillSerializer(serializers.ModelSerializer):
    class Meta:
        model = Skill
        fields = ("code", "name")


class InternshipOfferSerializer(serializers.ModelSerializer):
    required_skills = SkillSerializer(many=True, read_only=True)

    class Meta:
        model = InternshipOffer
        fields = ("reference", "title", "required_skills")


class SkillReviewSerializer(serializers.ModelSerializer):
    skill = serializers.SlugRelatedField(
        slug_field="code",
        queryset=Skill.objects.all(),
    )

    class Meta:
        model = SkillReview
        fields = ("id", "skill", "decision", "comment", "created_at")
        read_only_fields = ("id", "created_at")


class ProjectSubmissionSerializer(serializers.ModelSerializer):
    offer = serializers.SlugRelatedField(
        slug_field="reference",
        queryset=InternshipOffer.objects.all(),
    )
    skill_reviews = SkillReviewSerializer(many=True, read_only=True)

    class Meta:
        model = ProjectSubmission
        fields = ("reference", "offer", "repository_url", "created_at", "skill_reviews")
        read_only_fields = ("reference", "created_at")