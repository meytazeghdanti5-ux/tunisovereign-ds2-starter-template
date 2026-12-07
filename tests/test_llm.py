"""Contributrices : Mey Tazeghdanti, Fatma Wahabi Zahra, Donia Njeh, Emna Sassi et Sarra Rmadi."""

from langgraph.types import Command

from agent.fixtures import ASSESSMENT_SUCCESS, REVIEW_APPROVED
from agent.langgraph_agent import build_graph, initial_state
from agent.llm import LLMClient, explain_gap_darja, generate_oral_question

GAP_STATE = {"gap_report": {"covered": ["python", "sql"], "missing": ["power_bi"]}}


class FakeResponse:
    def __init__(self, data):
        self._data = data

    def raise_for_status(self):
        pass

    def json(self):
        return self._data


def test_provider_none_uses_template():
    q, src = generate_oral_question(LLMClient(provider="none"), {})
    assert src == "template" and "LEFT JOIN" in q


def test_ollama_success():
    def post(url, json=None, headers=None, timeout=None):
        assert url.endswith("/api/chat")
        return FakeResponse({"message": {"content": "Pourquoi un LEFT JOIN ici ?"}})

    q, src = generate_oral_question(LLMClient(provider="ollama", post=post), {})
    assert (q, src) == ("Pourquoi un LEFT JOIN ici ?", "llm")


def test_groq_success_sends_key(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "cle-de-test")
    seen = {}

    def post(url, json=None, headers=None, timeout=None):
        seen["auth"] = headers["Authorization"]
        return FakeResponse({"choices": [{"message": {"content": "Chnowa kassartek ?"}}]})

    text, src = explain_gap_darja(LLMClient(provider="groq", post=post), GAP_STATE)
    assert src == "llm" and seen["auth"] == "Bearer cle-de-test"


def test_groq_without_key_falls_back(monkeypatch):
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    text, src = explain_gap_darja(LLMClient(provider="groq"), GAP_STATE)
    assert src == "template" and "power_bi" in text


def test_network_error_falls_back():
    def post(*args, **kwargs):
        raise ConnectionError("Ollama arrêté")

    _, src = generate_oral_question(LLMClient(provider="ollama", post=post), {})
    assert src == "template"


def test_empty_llm_answer_falls_back():
    def post(url, json=None, headers=None, timeout=None):
        return FakeResponse({"message": {"content": "   "}})

    _, src = generate_oral_question(LLMClient(provider="ollama", post=post), {})
    assert src == "template"


def test_prompt_contains_recorded_evidence():
    seen = {}

    def post(url, json=None, headers=None, timeout=None):
        seen["prompt"] = json["messages"][-1]["content"]
        return FakeResponse({"message": {"content": "ok"}})

    explain_gap_darja(LLMClient(provider="ollama", post=post), GAP_STATE)
    assert "sql" in seen["prompt"] and "power_bi" in seen["prompt"]


def test_graph_records_question_and_darja_in_trace():
    g, c = build_graph(), {"configurable": {"thread_id": "llm1"}}
    g.invoke(initial_state(ASSESSMENT_SUCCESS), c)
    trace = g.get_state(c).values["trace"]
    assert any(line.startswith("question d'oral") for line in trace)
    assert any(line.startswith("explication darja") for line in trace)
    out = g.invoke(Command(resume=REVIEW_APPROVED), c)
    assert out["decision"] == "issue"   # la décision ne dépend pas du LLM