"""Contributrices : Mey Tazeghdanti, Fatma Wahabi Zahra, Donia Njeh, Emna Sassi et Sarra Rmadi."""

import os
import uuid

import pytest
from dotenv import load_dotenv
from langgraph.types import Command

from agent.fixtures import ASSESSMENT_SUCCESS, REVIEW_APPROVED
from agent.langgraph_agent import build_graph, initial_state
from agent.persistence import postgres_checkpointer

load_dotenv()
pytestmark = pytest.mark.skipif(not os.getenv("DATABASE_URL"), reason="DATABASE_URL non définie")


def new_config():
    return {"configurable": {"thread_id": f"test-{uuid.uuid4()}"}}


def test_resume_after_restart_with_same_thread_id():
    config = new_config()
    with postgres_checkpointer() as saver:
        graph = build_graph(saver)
        graph.invoke(initial_state(ASSESSMENT_SUCCESS), config)
        assert graph.get_state(config).next == ("await_review",)

    # « Redémarrage » : nouvelle connexion, nouveau graphe, même thread_id.
    with postgres_checkpointer() as saver:
        graph = build_graph(saver)
        snap = graph.get_state(config)
        assert snap.next == ("await_review",)
        assert snap.values.get("credential_id") is None   # rien d'émis avant la reprise
        out = graph.invoke(Command(resume=REVIEW_APPROVED), config)
        assert out["decision"] == "issue"
        assert out["credential_id"] == "VC-001"


def test_unknown_thread_has_no_state():
    with postgres_checkpointer() as saver:
        snap = build_graph(saver).get_state(new_config())
        assert snap.next == () and not snap.values