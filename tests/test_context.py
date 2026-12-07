"""Contributrices : Mey Tazeghdanti, Fatma Wahabi Zahra, Donia Njeh, Emna Sassi et Sarra Rmadi."""

from langgraph.types import Command

from agent.context import STEP_SKILLS, instructions_for
from agent.fixtures import ASSESSMENT_SUCCESS, REVIEW_APPROVED
from agent.langgraph_agent import build_graph, initial_state


def test_each_step_has_instructions():
    for step in STEP_SKILLS:
        text = instructions_for(step)
        assert text and "Contrat" in text


def test_unknown_step_returns_none():
    assert instructions_for("inconnu") is None


def test_graph_loads_instructions_progressively():
    g, c = build_graph(), {"configurable": {"thread_id": "ctx1"}}
    g.invoke(initial_state(ASSESSMENT_SUCCESS), c)
    trace = g.get_state(c).values["trace"]
    assert any(line.startswith("contexte: étape audit") for line in trace)
    assert any(line.startswith("contexte: étape compare") for line in trace)
    assert not any(line.startswith("contexte: étape issue") for line in trace)  # pas encore chargé
    g.invoke(Command(resume=REVIEW_APPROVED), c)
    trace = g.get_state(c).values["trace"]
    assert any(line.startswith("contexte: étape issue") for line in trace)