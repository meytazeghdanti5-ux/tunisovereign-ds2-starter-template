(
    '\n'
    "Track 6 - TuniSkill-DID : emission et verification d'une attestation (Verifiable Credential).\n"
    '\n'
    '- DID : did:key avec une cle Ed25519 (aucun serveur a heberger)\n'
    '- VC  : JSON au modele W3C VC 1.1, signee en Ed25519 sur le JSON canonique\n'
    "- Empreinte : SHA-256 du JSON canonique de la VC complete (c'est elle qui sera ancree sur Anvil)\n"
    '\n'
    'Simplification assumee : la signature porte sur un JSON canonique (cles triees, sans espaces),\n'
    'pas sur la canonicalisation JSON-LD complete (URDNA2015) du standard.\n'
    '\n'
    '\n'
    'Contributrices : Mey Tazeghdanti, Fatma Wahabi Zahra, Donia Njeh, Emna Sassi et Sarra Rmadi.'
)
import base64
import hashlib
import json
import os
from datetime import datetime, timezone

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey,
    Ed25519PublicKey,
)

# ---------------------------------------------------------------- base58btc
_B58 = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"


def _b58encode(data: bytes) -> str:
    n = int.from_bytes(data, "big")
    out = ""
    while n > 0:
        n, r = divmod(n, 58)
        out = _B58[r] + out
    pad = len(data) - len(data.lstrip(b"\x00"))
    return "1" * pad + out


def _b58decode(text: str) -> bytes:
    n = 0
    for ch in text:
        n = n * 58 + _B58.index(ch)
    body = n.to_bytes((n.bit_length() + 7) // 8, "big") if n else b""
    pad = len(text) - len(text.lstrip("1"))
    return b"\x00" * pad + body


# ---------------------------------------------------------------- DID / cles
_ED25519_MULTICODEC = b"\xed\x01"


def did_key_from_public(pub: Ed25519PublicKey) -> str:
    raw = pub.public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    return "did:key:z" + _b58encode(_ED25519_MULTICODEC + raw)


def public_from_did_key(did: str) -> Ed25519PublicKey:
    if not did.startswith("did:key:z"):
        raise ValueError("DID non supporte (did:key attendu)")
    data = _b58decode(did[len("did:key:z"):])
    if data[:2] != _ED25519_MULTICODEC or len(data) != 34:
        raise ValueError("did:key invalide (Ed25519 attendu)")
    return Ed25519PublicKey.from_public_bytes(data[2:])


def demo_issuer_key() -> Ed25519PrivateKey:
    """Cle de DEMO deterministe (non secrete, reservee a la demonstration).
    Pour une autre cle : variable d'environnement ISSUER_SEED (texte quelconque)."""
    seed = os.getenv("ISSUER_SEED", "tuniskill-did-demo-issuer-key-NOT-A-SECRET")
    return Ed25519PrivateKey.from_private_bytes(hashlib.sha256(seed.encode()).digest())


def demo_holder_did(student_id: str = "STU-001") -> str:
    seed = hashlib.sha256(f"demo-holder-{student_id}".encode()).digest()
    return did_key_from_public(Ed25519PrivateKey.from_private_bytes(seed).public_key())


# ---------------------------------------------------------------- canonique / hash
def canonical_bytes(obj: dict) -> bytes:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def credential_hash(vc: dict) -> str:
    """Empreinte SHA-256 (0x...) de la VC complete, preuve incluse."""
    return "0x" + hashlib.sha256(canonical_bytes(vc)).hexdigest()


def _b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode().rstrip("=")


def _b64url_decode(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


# ---------------------------------------------------------------- emission
def build_credential(credential_id: str, holder_did: str, skill: str,
                     issuer_did: str, issued_at: str | None = None) -> dict:
    return {
        "@context": ["https://www.w3.org/2018/credentials/v1"],
        "id": credential_id,
        "type": ["VerifiableCredential", "SkillCredential"],
        "issuer": issuer_did,
        "issuanceDate": issued_at or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "credentialSubject": {"id": holder_did, "skill": skill},
    }


def sign_credential(vc: dict, private_key: Ed25519PrivateKey) -> dict:
    body = {k: v for k, v in vc.items() if k != "proof"}
    signature = private_key.sign(canonical_bytes(body))
    signed = dict(body)
    signed["proof"] = {
        "type": "Ed25519Signature",
        "created": body["issuanceDate"],
        "verificationMethod": body["issuer"],
        "proofPurpose": "assertionMethod",
        "proofValue": _b64url(signature),
    }
    return signed


def issue_credential(request: dict, review: dict, private_key: Ed25519PrivateKey | None = None,
                     issued_at: str | None = None) -> dict:
    """Emet une VC seulement si la revue du mentor valide la competence demandee.

    request : {submission_id, review_id, skill, holder_did, credential_id}
    review  : {review_id, submission_id, skill, decision}   (decision == "validated")
    """
    if review.get("decision") != "validated":
        raise PermissionError("Emission refusee : revue du mentor non validee")
    if review.get("review_id") != request.get("review_id"):
        raise PermissionError("Emission refusee : review_id different")
    if review.get("submission_id") != request.get("submission_id"):
        raise PermissionError("Emission refusee : submission_id different")
    if review.get("skill") != request.get("skill"):
        raise PermissionError("Emission refusee : competence non validee par le mentor")

    key = private_key or demo_issuer_key()
    issuer_did = did_key_from_public(key.public_key())
    vc = build_credential(request["credential_id"], request["holder_did"],
                          request["skill"], issuer_did, issued_at)
    return sign_credential(vc, key)


# ---------------------------------------------------------------- verification
def verify_signature(vc: dict, trusted_issuers: set[str] | None = None) -> tuple[bool, str]:
    """Retourne (valide, raison). trusted_issuers : DID d'emetteurs reconnus."""
    try:
        proof = vc["proof"]
        issuer = vc["issuer"]
        if trusted_issuers is not None and issuer not in trusted_issuers:
            return False, "emetteur non reconnu"
        if proof.get("verificationMethod") != issuer:
            return False, "methode de verification incoherente"
        body = {k: v for k, v in vc.items() if k != "proof"}
        public_from_did_key(issuer).verify(_b64url_decode(proof["proofValue"]), canonical_bytes(body))
        return True, "signature valide"
    except InvalidSignature:
        return False, "signature invalide (attestation modifiee)"
    except (KeyError, ValueError, TypeError) as exc:
        return False, f"attestation mal formee : {exc}"


if __name__ == "__main__":
    key = demo_issuer_key()
    issuer_did = did_key_from_public(key.public_key())
    request = {"submission_id": "SUB-001", "review_id": "REV-001", "skill": "sql",
               "holder_did": demo_holder_did("STU-001"), "credential_id": "VC-001"}
    review = {"review_id": "REV-001", "submission_id": "SUB-001", "skill": "sql", "decision": "validated"}

    vc = issue_credential(request, review, key, issued_at="2026-12-01T10:00:00Z")
    print(json.dumps(vc, indent=2, ensure_ascii=False))
    print("Emetteur :", issuer_did)
    print("Empreinte :", credential_hash(vc))
    print("Verification :", verify_signature(vc, {issuer_did}))

    fake = json.loads(json.dumps(vc))
    fake["credentialSubject"]["skill"] = "power_bi"
    print("VC modifiee  :", verify_signature(fake, {issuer_did}))