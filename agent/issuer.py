(
    "Choix de l'émetteur d'attestation.\n"
    'VC_ISSUER = fixture   (défaut) émetteur simulé\n'
    '          = m4        VC signée + ancrage sur la chaîne, via issue_and_anchor de M4\n'
    '          = m4_signed VC signée seulement, sans blockchain\n'
    'Pour m4 : variables LEDGER_ADDRESS (obligatoire) et WEB3_RPC_URL (voir contracts/web3_zk_client.py).\n'
    '\n'
    'Contributrices : Mey Tazeghdanti, Fatma Wahabi Zahra, Donia Njeh, Emna Sassi et Sarra Rmadi.'
)
import os
from typing import Callable

from agent.skills.track6_skills import fixture_issuer

# M1 parle de "APPROVED", M3 de "approved", M4 de "validated".
DECISION_TO_M4 = {"approved": "validated"}


def to_jsonable(value):
    """Rend le résultat de l'émetteur stockable dans PostgreSQL (bytes/HexBytes -> texte hexadécimal)."""
    if isinstance(value, (bytes, bytearray)):
        return "0x" + bytes(value).hex()
    if isinstance(value, dict):
        return {k: to_jsonable(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [to_jsonable(v) for v in value]
    return value


def _load_issue_and_anchor() -> Callable:
    # Pas de repli silencieux : si web3 ou le module de M4 manque, on le voit tout de suite.
    from contracts.web3_zk_client import issue_and_anchor
    return issue_and_anchor


def _load_signed_only() -> Callable:
    from contracts.vc_credentials import credential_hash, issue_credential

    def signed_only(request: dict, review: dict, issued_at: str | None = None) -> dict:
        vc = issue_credential(request, review, issued_at=issued_at)
        return {
            "status": "issued_not_anchored", "credential_id": vc["id"], "vc": vc,
            "credential_hash": credential_hash(vc),
            "tx_hash": None, "block_number": None, "chain_id": None,
        }

    return signed_only


def make_m4_issuer(issue_fn: Callable | None = None) -> Callable[[dict], dict]:
    """issue_fn permet d'injecter un faux appel dans les tests."""
    issue_fn = issue_fn or _load_issue_and_anchor()

    def issue(payload: dict) -> dict:
        request = {
            "submission_id": payload["submission_id"],
            "review_id": payload["review_id"],
            "skill": payload["skill"],
            "holder_did": payload["holder_did"],
            "credential_id": f"VC-{payload['submission_id']}",
        }
        review = {
            "review_id": payload["review_id"],
            "submission_id": payload["submission_id"],
            "skill": payload["skill"],
            "decision": DECISION_TO_M4.get(payload.get("decision"), payload.get("decision")),
        }
        if payload.get("issued_at"):
            return issue_fn(request, review, issued_at=payload["issued_at"])
        return issue_fn(request, review)

    return issue


def get_issuer(name: str | None = None) -> Callable[[dict], dict]:
    choice = (name or os.getenv("VC_ISSUER", "fixture")).lower()
    if choice == "fixture":
        return fixture_issuer
    if choice == "m4":
        return make_m4_issuer()
    if choice == "m4_signed":
        return make_m4_issuer(issue_fn=_load_signed_only())
    raise ValueError(f"VC_ISSUER inconnu : {choice} (fixture, m4 ou m4_signed)")
