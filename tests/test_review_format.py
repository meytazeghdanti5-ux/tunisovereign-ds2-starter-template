"""Contributrices : Mey Tazeghdanti, Fatma Wahabi Zahra, Donia Njeh, Emna Sassi et Sarra Rmadi."""

import pytest

from agent.service import normalize_review


def test_m1_format_is_normalized():
    r = normalize_review({"review_id": 12, "skill": "SQL", "decision": "APPROVED", "comment": "ok"})
    assert r["decision"] == "approved" and r["review_id"] == "12" and r["skill"] == "sql"


def test_rejected_and_validated_aliases():
    assert normalize_review({"review_id": "1", "skill": "sql", "decision": "REJECTED"})["decision"] == "rejected"
    assert normalize_review({"review_id": "1", "skill": "sql", "decision": "validated"})["decision"] == "approved"


def test_unknown_decision_is_refused():
    with pytest.raises(ValueError):
        normalize_review({"review_id": "1", "skill": "sql", "decision": "PENDING"})