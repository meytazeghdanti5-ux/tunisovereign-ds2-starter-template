"""Contributrices : Mey Tazeghdanti, Fatma Wahabi Zahra, Donia Njeh, Emna Sassi et Sarra Rmadi."""

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from tunisovereign_core.models import InternshipOffer, Skill, StakeholderUser


class Command(BaseCommand):
    help = "Prépare l'offre et les comptes de démonstration de TuniSkill-DID."

    @transaction.atomic
    def handle(self, *args, **options):
        roles = StakeholderUser.Role
        accounts = {
            "demo_student": roles.STUDENT,
            "demo_mentor": roles.MENTOR,
            "demo_recruiter": roles.RECRUITER,
            "demo_university_admin": roles.UNIVERSITY_ADMIN,
        }

        for username, role in accounts.items():
            user, created = StakeholderUser.objects.get_or_create(
                username=username,
                defaults={"role": role},
            )
            if user.role != role or not user.is_active:
                raise CommandError(
                    f"Le compte {username} existe avec un rôle inattendu "
                    "ou est désactivé."
                )
            if created:
                user.set_unusable_password()
                user.save(update_fields=["password"])

        skills = []
        for code, name in (("python", "Python"), ("sql", "SQL"), ("power_bi", "Power BI")):
            skill, _ = Skill.objects.get_or_create(code=code, defaults={"name": name})
            skills.append(skill)

        offer, _ = InternshipOffer.objects.get_or_create(
            reference="JOB-BI-001",
            defaults={"title": "Stage Business Intelligence"},
        )
        if not offer.governorate:
            offer.governorate = "Tunis"
            offer.save(update_fields=["governorate"])
        offer.required_skills.add(*skills)

        self.stdout.write(self.style.SUCCESS("Offre JOB-BI-001 et comptes de démo prêts."))