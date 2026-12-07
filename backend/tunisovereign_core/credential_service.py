"""Contributrices : Mey Tazeghdanti, Fatma Wahabi Zahra, Donia Njeh, Emna Sassi et Sarra Rmadi."""

from django.db import transaction

from .models import ProjectSubmission, VerifiableCredential


@transaction.atomic
def save_credential(submission, credential):
    """Enregistre l'attestation et conserve la VC lors d'un rejeu."""
    if credential["status"] not in {"anchored", "already_anchored"}:
        raise ValueError("L’attestation doit être ancrée avant son enregistrement.")

    submission = ProjectSubmission.objects.select_for_update().get(
        pk=submission.pk,
    )
    existing = VerifiableCredential.objects.filter(submission=submission).first()

    if existing and existing.credential_id != credential["credential_id"]:
        raise ValueError("Ce dossier est déjà lié à une autre attestation.")

    document = credential["vc"]
    if document is None:
        if existing is None:
            raise ValueError(
                "La VC d’origine est nécessaire pour le premier enregistrement."
            )
        document = existing.vc

    contract_address = credential.get("contract_address")
    if not contract_address and existing is not None:
        contract_address = existing.contract_address

    saved, _ = VerifiableCredential.objects.update_or_create(
        submission=submission,
        defaults={
            "credential_id": credential["credential_id"],
            "vc": document,
            "credential_hash": credential["credential_hash"],
            "tx_hash": credential["tx_hash"],
            "contract_address": contract_address,
            "chain_id": credential["chain_id"],
            "block_number": credential["block_number"],
        },
    )
    return saved