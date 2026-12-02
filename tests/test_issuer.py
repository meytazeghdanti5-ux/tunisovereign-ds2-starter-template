import pytest

from agent.fixtures import REVIEW_APPROVED
from agent.issuer import get_issuer
from agent.skills.track6_skills import (
    SkillNotAuthorizedError, W3CVerifiableCredentialMinterSkill, fixture_issuer,
)

try:
    import contracts.vc_credentials as m4
    HAS_M4 = True
except Exception:
    HAS_M4 = False

needs_m4 = pytest.mark.skipif(not HAS_M4, reason="contracts/vc_credentials.py (M4) absent de cette branche")


def test_default_issuer_is_fixture():
    assert get_issuer("fixture") is fixture_issuer


def test_unknown_issuer_name_raises():
    with pytest.raises(ValueError):
        get_issuer("inconnu")


@needs_m4
def test_m4_issuer_signs_a_valid_vc():
    skill = W3CVerifiableCredentialMinterSkill(issuer=get_issuer("m4"))
    result = skill.run("SUB-001", REVIEW_APPROVED, m4.demo_holder_did("STU-001"))
    assert result["credential_id"] == "VC-SUB-001"
    issuer_did = m4.did_key_from_public(m4.demo_issuer_key().public_key())
    ok, _ = m4.verify_signature(result["vc"], {issuer_did})
    assert ok and result["credential_hash"].startswith("0x")


@needs_m4
def test_m4_vc_is_invalid_if_skill_modified():
    skill = W3CVerifiableCredentialMinterSkill(issuer=get_issuer("m4"))
    result = skill.run("SUB-001", REVIEW_APPROVED, m4.demo_holder_did("STU-001"))
    vc = result["vc"]
    fake = {**vc, "credentialSubject": {**vc["credentialSubject"], "skill": "power_bi"}}
    issuer_did = m4.did_key_from_public(m4.demo_issuer_key().public_key())
    ok, _ = m4.verify_signature(fake, {issuer_did})
    assert not ok


@needs_m4
def test_m4_path_still_refuses_without_approved_review():
    skill = W3CVerifiableCredentialMinterSkill(issuer=get_issuer("m4"))
    with pytest.raises(SkillNotAuthorizedError):
        skill.run("SUB-001", {**REVIEW_APPROVED, "decision": "rejected"}, m4.demo_holder_did("STU-001"))