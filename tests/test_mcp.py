"""Contributrices : Mey Tazeghdanti, Fatma Wahabi Zahra, Donia Njeh, Emna Sassi et Sarra Rmadi."""

import pytest
from langgraph.types import Command

from agent.fixtures import ASSESSMENT_SUCCESS, REVIEW_APPROVED
from agent.langgraph_agent import build_graph, initial_state
from mcp_server.skillgraph_mcp import match_evidence


def test_tool_matches_evidence():
    gap = match_evidence("JOB-BI-001", ["Python", "sql"])
    assert gap["covered"] == ["python", "sql"]
    assert gap["missing"] == ["power_bi"]


def test_tool_rejects_unknown_job():
    with pytest.raises(ValueError):
        match_evidence("JOB-INCONNU", ["python"])


def test_graph_really_calls_mcp():
    g = build_graph()
    c = {"configurable": {"thread_id": "mcp1"}}
    g.invoke(initial_state(ASSESSMENT_SUCCESS), c)
    trace = g.get_state(c).values["trace"]
    assert any(line.startswith("mcp resource") for line in trace)
    assert any(line.startswith("mcp tool match_evidence") for line in trace)
    out = g.invoke(Command(resume=REVIEW_APPROVED), c)
    assert out["gap_report"]["missing"] == ["power_bi"]