import os
import uuid

import pytest
from dotenv import load_dotenv

from agent.fixtures import (
    ASSESSMENT_BELOW_THRESHOLD, ASSESSMENT_SUCCESS, REVIEW_APPROVED, REVIEW_REJECTED,
)
from agent.service import CaseNotFoundError, CaseStateError, get_case, resume_case, start_case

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