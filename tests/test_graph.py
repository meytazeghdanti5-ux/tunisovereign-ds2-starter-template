"""Contributrices : Mey Tazeghdanti, Fatma Wahabi Zahra, Donia Njeh, Emna Sassi et Sarra Rmadi."""

from langgraph.types import Command

from agent.fixtures import (
    ASSESSMENT_BELOW_THRESHOLD, ASSESSMENT_SUCCESS, REVIEW_APPROVED, REVIEW_REJECTED,
)
from agent.langgraph_agent import build_graph, initial_state


def cfg(thread_id):
    return {"configurable": {"thread_id": thread_id}}


def test_pause_then_resume_issues():
    g, c = build_graph(), cfg("t1")
    g.invoke(initial_state(ASSESSMENT_SUCCESS), c)
    snap = g.get_state(c)
    assert snap.next == ("await_review",)          # le graphe attend le mentor
    assert snap.values.get("credential_id") is None  # rien n'est émis sans revue
    out = g.invoke(Command(resume=REVIEW_APPROVED), c)
    assert out["decision"] == "issue"
    assert out["credential_id"] == "VC-001"


def test_below_threshold_never_pauses_and_never_issues():
    g, c = build_graph(), cfg("t2")
    out = g.invoke(initial_state(ASSESSMENT_BELOW_THRESHOLD), c)
    assert out["decision"] == "request_more_evidence"
    assert out["credential_id"] is None
    assert g.get_state(c).next == ()


def test_rejected_review_issues_nothing():
    g, c = build_graph(), cfg("t3")
    g.invoke(initial_state(ASSESSMENT_SUCCESS), c)
    out = g.invoke(Command(resume=REVIEW_REJECTED), c)
    assert out["decision"] == "request_more_evidence"
    assert out["credential_id"] is None


def test_empty_review_loops_back_to_pause():
    g, c = build_graph(), cfg("t4")
    g.invoke(initial_state(ASSESSMENT_SUCCESS), c)
    g.invoke(Command(resume={}), c)                 # revue vide
    assert g.get_state(c).next == ("await_review",)  # on repasse par la pause
    assert g.get_state(c).values.get("credential_id") is None
def test_missing_power_bi_is_reported_but_sql_can_still_be_issued():
    g, c = build_graph(), cfg("pbi1")
    g.invoke(initial_state(ASSESSMENT_SUCCESS), c)
    gap = g.get_state(c).values["gap_report"]
    assert gap["missing"] == ["power_bi"]          # l'écart est signalé
    assert "sql" in gap["covered"]
    out = g.invoke(Command(resume=REVIEW_APPROVED), c)
    assert out["credential_id"] == "VC-001"        # l'attestation SQL ne dépend pas de Power BI


def test_no_missing_skill_when_all_evidence_present():
    full = {**ASSESSMENT_SUCCESS, "skills_with_evidence": ["python", "sql", "power_bi"]}
    g, c = build_graph(), cfg("pbi2")
    g.invoke(initial_state(full), c)
    assert g.get_state(c).values["gap_report"]["missing"] == []