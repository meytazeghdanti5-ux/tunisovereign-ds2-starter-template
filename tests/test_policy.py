"""Contributrices : Mey Tazeghdanti, Fatma Wahabi Zahra, Donia Njeh, Emna Sassi et Sarra Rmadi."""

from agent.fixtures import (
    ASSESSMENT_BELOW_THRESHOLD, ASSESSMENT_SUCCESS, REVIEW_APPROVED, REVIEW_REJECTED,
)
from agent.state import decide


def test_no_review_waits():
    assert decide({**ASSESSMENT_SUCCESS, "review": None})[0] == "waiting_review"


def test_approved_review_issues():
    assert decide({**ASSESSMENT_SUCCESS, "review": REVIEW_APPROVED})[0] == "issue"


def test_rejected_review_requests_more_evidence():
    assert decide({**ASSESSMENT_SUCCESS, "review": REVIEW_REJECTED})[0] == "request_more_evidence"


def test_below_threshold_blocks_even_if_approved():
    assert decide({**ASSESSMENT_BELOW_THRESHOLD, "review": REVIEW_APPROVED})[0] == "request_more_evidence"


def test_high_severity_blocks():
    state = {**ASSESSMENT_SUCCESS, "high_severity_count": 1, "review": REVIEW_APPROVED}
    assert decide(state)[0] == "request_more_evidence"