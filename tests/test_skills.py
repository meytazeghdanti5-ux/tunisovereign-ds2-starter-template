"""Contributrices : Mey Tazeghdanti, Fatma Wahabi Zahra, Donia Njeh, Emna Sassi et Sarra Rmadi."""

import pytest

from agent.fixtures import (
    ASSESSMENT_BELOW_THRESHOLD, ASSESSMENT_SUCCESS, HOLDER_DID, REVIEW_APPROVED, REVIEW_REJECTED,
)
from agent.skills.track6_skills import (
    JobMarketSkillGapAnalyzerSkill, PythonASTArchitectureAuditorSkill,
    SkillInputError, SkillNotAuthorizedError, SkillUnavailableError,
    W3CVerifiableCredentialMinterSkill,
)


# --- PythonASTArchitectureAuditorSkill ---
def test_auditor_normal_input():
    r = PythonASTArchitectureAuditorSkill().run(ASSESSMENT_SUCCESS)
    assert r["pass_rate"] == 0.9
    assert r["blocking"] is False


def test_auditor_flags_high_severity():
    r = PythonASTArchitectureAuditorSkill().run({**ASSESSMENT_SUCCESS, "high_severity_count": 2})
    assert r["blocking"] is True


def test_auditor_invalid_input():
    with pytest.raises(SkillInputError):
        PythonASTArchitectureAuditorSkill().run({"assessment_id": "ASSESS-001"})


# --- JobMarketSkillGapAnalyzerSkill ---
def fake_matcher(job_id, skills):
    return (
        {"required_skills": ["python", "sql", "power_bi"]},
        {"covered": ["python", "sql"], "missing": ["power_bi"]},
    )


def test_gap_analyzer_normal_input():
    r = JobMarketSkillGapAnalyzerSkill(matcher=fake_matcher).run("JOB-BI-001", ["python", "sql"])
    assert r["missing"] == ["power_bi"]


def test_gap_analyzer_invalid_input():
    with pytest.raises(SkillInputError):
        JobMarketSkillGapAnalyzerSkill(matcher=fake_matcher).run("", ["python"])


def test_gap_analyzer_dependency_unavailable():
    def broken(job_id, skills):
        raise ConnectionError("serveur MCP arrêté")

    with pytest.raises(SkillUnavailableError):
        JobMarketSkillGapAnalyzerSkill(matcher=broken).run("JOB-BI-001", ["python"])


# --- W3CVerifiableCredentialMinterSkill ---
def test_minter_normal_input():
    sent = {}

    def issuer(payload):
        sent.update(payload)
        return {"credential_id": "VC-001"}

    r = W3CVerifiableCredentialMinterSkill(issuer=issuer).run("SUB-001", REVIEW_APPROVED, HOLDER_DID)
    assert r["credential_id"] == "VC-001"
    assert sent["review_id"] == "REV-001" and sent["skill"] == "sql"


def test_minter_refuses_rejected_review():
    with pytest.raises(SkillNotAuthorizedError):
        W3CVerifiableCredentialMinterSkill().run("SUB-001", REVIEW_REJECTED, HOLDER_DID)


def test_minter_refuses_missing_review():
    with pytest.raises(SkillNotAuthorizedError):
        W3CVerifiableCredentialMinterSkill().run("SUB-001", None, HOLDER_DID)


def test_minter_invalid_did():
    with pytest.raises(SkillInputError):
        W3CVerifiableCredentialMinterSkill().run("SUB-001", REVIEW_APPROVED, "stu-001")


def test_minter_dependency_unavailable():
    def broken(payload):
        raise TimeoutError("service M4 injoignable")

    with pytest.raises(SkillUnavailableError):
        W3CVerifiableCredentialMinterSkill(issuer=broken).run("SUB-001", REVIEW_APPROVED, HOLDER_DID)