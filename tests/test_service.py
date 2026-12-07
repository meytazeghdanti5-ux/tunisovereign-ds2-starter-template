"""Contributrices : Mey Tazeghdanti, Fatma Wahabi Zahra, Donia Njeh, Emna Sassi et Sarra Rmadi."""

import os
import uuid

import pytest
from dotenv import load_dotenv

from agent import langgraph_agent
from agent.fixtures import (
    ASSESSMENT_BELOW_THRESHOLD, ASSESSMENT_SUCCESS, REVIEW_APPROVED, REVIEW_REJECTED,
)
from agent.service import (
    CaseNotFoundError, CaseStateError, get_case, resume_case, retry_case, start_case,
)
from agent.skills.track6_skills import SkillUnavailableError

load_dotenv()
needs_db = pytest.mark.skipif(not os.getenv("DATABASE_URL"), reason="DATABASE_URL non définie")


def assessment(base=ASSESSMENT_SUCCESS):
    return {**base, "submission_id": f"SUB-{uuid.uuid4().hex[:8]}"}


def test_start_rejects_missing_fields():
    with pytest.raises(ValueError):
        start_case({"submission_id": "SUB-X"})


def test_resume_rejects_invalid_review():
    with pytest.raises(ValueError):
        resume_case("SUB-X", {"decision": "peut-être"})


@needs_db
def test_start_get_resume_flow():
    a = assessment()
    started = start_case(a)
    assert started["status"] == "waiting_review" and started["credential_id"] is None
    assert get_case(a["submission_id"])["status"] == "waiting_review"
    done = resume_case(a["submission_id"], REVIEW_APPROVED)
    assert done["status"] == "issue" and done["credential_id"] == "VC-001"


@needs_db
def test_below_threshold_ends_without_pause():
    r = start_case(assessment(ASSESSMENT_BELOW_THRESHOLD))
    assert r["status"] == "request_more_evidence" and r["credential_id"] is None


@needs_db
def test_rejected_review_issues_nothing():
    a = assessment()
    start_case(a)
    r = resume_case(a["submission_id"], REVIEW_REJECTED)
    assert r["status"] == "request_more_evidence" and r["credential_id"] is None


@needs_db
def test_start_twice_is_refused():
    a = assessment()
    start_case(a)
    with pytest.raises(CaseStateError):
        start_case(a)


@needs_db
def test_resume_unknown_case():
    with pytest.raises(CaseNotFoundError):
        resume_case(f"SUB-INCONNU-{uuid.uuid4().hex[:6]}", REVIEW_APPROVED)


@needs_db
def test_resume_finished_case_is_refused():
    a = assessment(ASSESSMENT_BELOW_THRESHOLD)
    start_case(a)
    with pytest.raises(CaseStateError):
        resume_case(a["submission_id"], REVIEW_APPROVED)


def test_start_rejects_invalid_holder_did():
    with pytest.raises(ValueError):
        start_case({**ASSESSMENT_SUCCESS, "submission_id": "SUB-X", "holder_did": "stu-001"})


@needs_db
def test_exact_payload_shape_sent_by_m1_django():
    payload = {
        "submission_id": f"SUB-{uuid.uuid4().hex[:24]}", "assessment_id": "ASSESS-1",
        "job_id": "JOB-BI-001", "tests_passed": 9, "tests_total": 10,
        "ast_findings": [
            {"kind": "function", "name": "load_data", "line": 3, "complexity": 2},
            {"kind": "sql_query", "name": "LEFT JOIN students/grades", "line": 12, "complexity": 1},
        ],
        "high_severity_count": 0, "skills_with_evidence": ["python", "sql"],
    }
    assert start_case(payload)["status"] == "waiting_review"
    done = resume_case(payload["submission_id"], {"review_id": "42", "skill": "sql", "decision": "APPROVED"})
    assert done["status"] == "issue" and done["credential"]["credential_id"]


@needs_db
def test_resume_returns_full_credential():
    a = assessment()
    start_case(a)
    done = resume_case(a["submission_id"], REVIEW_APPROVED)
    assert done["credential"]["credential_id"] == "VC-001"
    assert get_case(a["submission_id"])["credential"]["credential_id"] == "VC-001"


@needs_db
def test_review_date_is_stored_and_reused_for_issuing():
    a = assessment()
    start_case(a)
    seen = {}

    class Recorder:
        def run(self, **kwargs):
            seen.update(kwargs)
            return {"credential_id": "VC-X", "status": "issued"}

    import pytest as _pytest
    mp = _pytest.MonkeyPatch()
    mp.setattr(langgraph_agent, "minter", Recorder())
    try:
        resume_case(a["submission_id"], {**REVIEW_APPROVED, "reviewed_at": "2026-12-05T10:00:00Z"})
    finally:
        mp.undo()
    assert seen["issued_at"] == "2026-12-05T10:00:00Z"


@needs_db
def test_retry_after_issuer_outage(monkeypatch):
    class Flaky:
        def __init__(self):
            self.calls = 0

        def run(self, **kwargs):
            self.calls += 1
            if self.calls == 1:
                raise SkillUnavailableError("M4 injoignable")
            return {"credential_id": "VC-RETRY", "status": "issued"}

    flaky = Flaky()
    monkeypatch.setattr(langgraph_agent, "minter", flaky)
    a = assessment()
    start_case(a)
    with pytest.raises(SkillUnavailableError):
        resume_case(a["submission_id"], REVIEW_APPROVED)
    assert get_case(a["submission_id"])["status"] == "issue_pending"
    done = retry_case(a["submission_id"])
    assert done["credential_id"] == "VC-RETRY" and flaky.calls == 2
    assert done["status"] == "issue"


@needs_db
def test_retry_refused_when_nothing_is_pending():
    a = assessment()
    start_case(a)
    with pytest.raises(CaseStateError):
        retry_case(a["submission_id"])


@needs_db
def test_retry_unknown_case():
    with pytest.raises(CaseNotFoundError):
        retry_case(f"SUB-INCONNU-{uuid.uuid4().hex[:6]}")
