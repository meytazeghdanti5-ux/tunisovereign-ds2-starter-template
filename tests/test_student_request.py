"""Contributrices : Mey Tazeghdanti, Fatma Wahabi Zahra, Donia Njeh, Emna Sassi et Sarra Rmadi."""

import pytest

from agent.llm import LLMClient
from agent.speech import SpeechClient
from agent.student_request import handle_student_request

STATE = {"gap_report": {"covered": ["python", "sql"], "missing": ["power_bi"]}}


class FakeResponse:
    def __init__(self, data):
        self._data = data

    def raise_for_status(self):
        pass

    def json(self):
        return self._data


def llm_ok():
    def post(url, json=None, headers=None, timeout=None):
        return FakeResponse({"message": {"content": "Aandek sql w python, mazelt power_bi."}})

    return LLMClient(provider="ollama", post=post)


def stt_ok(monkeypatch, text="chnowa lazmni nraja3 ?"):
    monkeypatch.setenv("GROQ_API_KEY", "cle-de-test")

    def post(url, **kwargs):
        assert "audio/transcriptions" in url
        assert kwargs["data"]["language"] == "ar"
        return FakeResponse({"text": text})

    return SpeechClient(provider="groq", post=post)


def test_text_request():
    r = handle_student_request(llm_ok(), SpeechClient(provider="none"), STATE, text="chnowa mazelt ?")
    assert r["input_mode"] == "text" and r["source"] == "llm"


def test_audio_request_is_transcribed(monkeypatch):
    r = handle_student_request(llm_ok(), stt_ok(monkeypatch), STATE, audio=b"RIFFfake", filename="q.wav")
    assert r["input_mode"] == "audio"
    assert r["transcript"] == "chnowa lazmni nraja3 ?"


def test_audio_prompt_contains_transcript_and_evidence(monkeypatch):
    seen = {}

    def post(url, json=None, headers=None, timeout=None):
        seen["prompt"] = json["messages"][-1]["content"]
        return FakeResponse({"message": {"content": "ok"}})

    handle_student_request(
        LLMClient(provider="ollama", post=post), stt_ok(monkeypatch), STATE, audio=b"x", filename="q.m4a"
    )
    assert "chnowa lazmni nraja3" in seen["prompt"] and "power_bi" in seen["prompt"]


def test_stt_unavailable_asks_for_text():
    r = handle_student_request(llm_ok(), SpeechClient(provider="none"), STATE, audio=b"x", filename="q.wav")
    assert r["transcript"] is None and r["source"].startswith("stt_unavailable")


def test_llm_down_falls_back_to_template():
    def post(*args, **kwargs):
        raise ConnectionError("hors ligne")

    r = handle_student_request(
        LLMClient(provider="ollama", post=post), SpeechClient(provider="none"), STATE, text="aaslema"
    )
    assert r["source"] == "template" and "power_bi" in r["answer"]


def test_both_inputs_rejected():
    with pytest.raises(ValueError):
        handle_student_request(llm_ok(), SpeechClient(provider="none"), STATE, text="a", audio=b"x", filename="q.wav")


def test_no_input_rejected():
    with pytest.raises(ValueError):
        handle_student_request(llm_ok(), SpeechClient(provider="none"), STATE)


def test_unsupported_audio_format_rejected():
    with pytest.raises(ValueError):
        handle_student_request(llm_ok(), SpeechClient(provider="none"), STATE, audio=b"x", filename="q.exe")


def test_empty_text_rejected():
    with pytest.raises(ValueError):
        handle_student_request(llm_ok(), SpeechClient(provider="none"), STATE, text="   ")