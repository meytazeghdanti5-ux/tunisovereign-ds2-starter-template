"""Contributrices : Mey Tazeghdanti, Fatma Wahabi Zahra, Donia Njeh, Emna Sassi et Sarra Rmadi."""

import os
import uuid

import pytest

from agent import langgraph_agent
from agent.fixtures import REVIEW_APPROVED
from agent.issuer import get_issuer, make_m4_issuer
from agent.skills.track6_skills import (
    SkillNotAuthorizedError, SkillUnavailableError,
    W3CVerifiableCredentialMinterSkill, fixture_issuer,
)

try:
    from contracts.vc_credentials import demo_holder_did
    from contracts.web3_zk_client import deploy_ledger, get_web3, issue_and_anchor
    import eth_tester  # noqa: F401
    HAS_M4 = True
except Exception:
    HAS_M4 = False

HOLDER = "did:key:zExemple"
FAKE_RESULT = {
    "status": "anchored", "credential_id": "VC-SUB-001", "vc": {"id": "VC-SUB-001"},
    "credential_hash": "0xabc", "tx_hash": "0xdef", "block_number": 7, "chain_id": 31337,
}


def minter_with(fake):
    return W3CVerifiableCredentialMinterSkill(issuer=make_m4_issuer(issue_fn=fake))


def test_default_issuer_is_fixture():
    assert get_issuer("fixture") is fixture_issuer


def test_unknown_issuer_name_raises():
    with pytest.raises(ValueError):
        get_issuer("inconnu")


def test_request_and_review_sent_to_m4_have_matching_ids():
    seen = {}

    def fake(request, review):
        seen["request"], seen["review"] = request, review
        return FAKE_RESULT

    minter_with(fake).run("SUB-001", REVIEW_APPROVED, HOLDER)
    assert seen["request"] == {
        "submission_id": "SUB-001", "review_id": "REV-001", "skill": "sql",
        "holder_did": HOLDER, "credential_id": "VC-SUB-001",
    }
    assert seen["review"] == {
        "review_id": "REV-001", "submission_id": "SUB-001", "skill": "sql", "decision": "validated",
    }


def test_issued_at_is_forwarded_to_m4():
    seen = {}

    def fake(request, review, issued_at=None):
        seen["issued_at"] = issued_at
        return FAKE_RESULT

    minter_with(fake).run("SUB-001", REVIEW_APPROVED, HOLDER, issued_at="2026-12-05T10:00:00Z")
    assert seen["issued_at"] == "2026-12-05T10:00:00Z"


def test_full_result_is_returned():
    result = minter_with(lambda request, review: FAKE_RESULT).run("SUB-001", REVIEW_APPROVED, HOLDER)
    assert result["tx_hash"] == "0xdef" and result["chain_id"] == 31337


def test_m4_refusal_is_a_refusal_not_an_outage():
    def fake(request, review):
        raise PermissionError("Emission refusee : revue du mentor non validee")

    with pytest.raises(SkillNotAuthorizedError):
        minter_with(fake).run("SUB-001", REVIEW_APPROVED, HOLDER)


def test_m4_outage_is_unavailable():
    def fake(request, review):
        raise ConnectionError("Anvil injoignable")

    with pytest.raises(SkillUnavailableError):
        minter_with(fake).run("SUB-001", REVIEW_APPROVED, HOLDER)


def test_invalid_m4_answer_is_unavailable():
    with pytest.raises(SkillUnavailableError):
        minter_with(lambda request, review: {"status": "error"}).run("SUB-001", REVIEW_APPROVED, HOLDER)


def test_issue_keeps_stored_vc_when_replay_returns_none(monkeypatch):
    class FakeMinter:
        def run(self, **kwargs):
            return {"status": "already_anchored", "credential_id": "VC-1", "vc": None, "tx_hash": "0x1"}

    monkeypatch.setattr(langgraph_agent, "minter", FakeMinter())
    state = {
        "submission_id": "SUB-1", "review": {"review_id": "1"}, "holder_did": "did:x:1",
        "credential": {"vc": {"id": "VC-1"}},
    }
    out = langgraph_agent.issue(state)
    assert out["credential"]["vc"] == {"id": "VC-1"}


@pytest.mark.skipif(not HAS_M4, reason="contracts.web3_zk_client (M4) ou web3[tester] absent")
def test_in_memory_chain_anchor_then_replay():
    """Chaîne en mémoire (sans Anvil ni Docker) : ancrage puis rejeu sans nouvelle transaction."""
    w3 = get_web3(in_memory=True)
    try:
        address = deploy_ledger(w3)
    except Exception as exc:
        pytest.skip(f"compilation du contrat impossible ici : {exc}")

    def issue_fn(request, review, **kwargs):
        return issue_and_anchor(request, review, w3=w3, address=address, **kwargs)

    skill = W3CVerifiableCredentialMinterSkill(issuer=make_m4_issuer(issue_fn=issue_fn))
    holder = demo_holder_did("STU-001")
    first = skill.run("SUB-CH1", REVIEW_APPROVED, holder, issued_at="2026-12-05T10:00:00Z")
    assert first["status"] == "anchored" and first["tx_hash"]
    again = skill.run("SUB-CH1", REVIEW_APPROVED, holder, issued_at="2026-12-05T10:00:00Z")
    assert again["status"] == "already_anchored"
    assert again["tx_hash"] == first["tx_hash"] and again["vc"] is None


@pytest.mark.skipif(
    not (HAS_M4 and os.getenv("RUN_ANVIL_TESTS") == "1" and os.getenv("LEDGER_ADDRESS")),
    reason="nécessite Anvil et LEDGER_ADDRESS : RUN_ANVIL_TESTS=1",
)
def test_real_issue_and_anchor_on_anvil():
    skill = W3CVerifiableCredentialMinterSkill(issuer=get_issuer("m4"))
    sid, holder = f"SUB-{uuid.uuid4().hex[:6]}", demo_holder_did("STU-001")
    first = skill.run(sid, REVIEW_APPROVED, holder, issued_at="2026-12-05T10:00:00Z")
    assert first["status"] == "anchored" and first["tx_hash"]
    again = skill.run(sid, REVIEW_APPROVED, holder, issued_at="2026-12-05T10:00:00Z")
    assert again["status"] == "already_anchored" and again["tx_hash"] == first["tx_hash"]
