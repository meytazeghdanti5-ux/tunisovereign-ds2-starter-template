"""Choix de l'émetteur d'attestation : simulé (par défaut) ou service réel de M4.
Variable d'environnement : VC_ISSUER = fixture | m4"""
import os
from typing import Callable

from agent.skills.track6_skills import fixture_issuer

# M1 parle de "APPROVED", M3 de "approved", M4 de "validated".
DECISION_TO_M4 = {"approved": "validated"}


def make_m4_issuer() -> Callable[[dict], dict]:
    # Import tardif : le module de M4 n'existe que si sa branche est fusionnée.
    from contracts.vc_credentials import credential_hash, issue_credential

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
        vc = issue_credential(request, review)
        return {
            "credential_id": vc["id"],
            "status": "issued",
            "skill": payload["skill"],
            "credential_hash": credential_hash(vc),
            "vc": vc,
        }

    return issue


def get_issuer(name: str | None = None) -> Callable[[dict], dict]:
    choice = (name or os.getenv("VC_ISSUER", "fixture")).lower()
    if choice == "fixture":
        return fixture_issuer
    if choice == "m4":
        return make_m4_issuer()
    raise ValueError(f"VC_ISSUER inconnu : {choice} (fixture ou m4)")