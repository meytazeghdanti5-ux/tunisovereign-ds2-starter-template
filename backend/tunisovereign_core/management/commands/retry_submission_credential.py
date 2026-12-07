"""Contributrices : Mey Tazeghdanti, Fatma Wahabi Zahra, Donia Njeh, Emna Sassi et Sarra Rmadi."""

from django.core.management.base import BaseCommand, CommandError

from agent.service import CaseNotFoundError, CaseStateError, get_case, retry_case

from ...credential_service import save_credential
from ...models import ProjectSubmission


class Command(BaseCommand):
    help = "Relance une émission en attente et enregistre le reçu d’ancrage."

    def add_arguments(self, parser):
        parser.add_argument("reference", help="Référence de la soumission")

    def handle(self, *args, **options):
        reference = options["reference"]

        try:
            submission = ProjectSubmission.objects.get(reference=reference)
        except ProjectSubmission.DoesNotExist as exc:
            raise CommandError(f"Soumission Django introuvable : {reference}") from exc

        try:
            result = get_case(reference)
            if result["status"] == "issue_pending":
                result = retry_case(reference)
        except (CaseNotFoundError, CaseStateError) as exc:
            raise CommandError(str(exc)) from exc

        credential = result.get("credential")
        if (
            result["status"] != "issue"
            or not credential
            or credential.get("status") not in {"anchored", "already_anchored"}
        ):
            raise CommandError(
                f"Aucune attestation ancrée à enregistrer. État : {result['status']}"
            )

        try:
            saved = save_credential(submission, credential)
        except ValueError as exc:
            raise CommandError(str(exc)) from exc

        self.stdout.write(
            self.style.SUCCESS(f"{reference} : attestation {saved.credential_id} enregistrée.")
        )