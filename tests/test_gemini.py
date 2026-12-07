"""Contributrices : Mey Tazeghdanti, Fatma Wahabi Zahra,
Donia Njeh, Emna Sassi et Sarra Rmadi."""

import json
import base64

import httpx
import pytest

from agent.llm import LLMClient, LLMError


class FakeResponse:
    def __init__(self, payload):
        self.payload = payload

    def raise_for_status(self):
        pass

    def json(self):
        return self.payload


@pytest.fixture(autouse=True)
def fake_api_key(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "fake-test-key")


def audio_response(transcript="Chnowa mazelt?", answer="Mazelt Power BI"):
    return FakeResponse({
        "candidates": [{
            "finishReason": "STOP",
            "content": {
                "parts": [{
                    "text": json.dumps({
                        "transcript": transcript,
                        "answer": answer
                    })
                }]
            }
        }]
    })


def test_gemini_text():
    def post(url, **kwargs):
        return FakeResponse({
            "candidates": [{
                "content": {
                    "parts": [{"text": "Mazelt Power BI"}]
                }
            }]
        })

    client = LLMClient(provider="gemini", post=post)
    assert client.complete("Chnowa mazelt?") == "Mazelt Power BI"


def test_gemini_audio_success():
    client = LLMClient(
        provider="gemini",
        post=lambda *a, **kw: audio_response()
    )

    result = client.complete_audio(b"audio", "q.wav", "Explique le gap")

    assert result["transcript"] == "Chnowa mazelt?"
    assert result["answer"] == "Mazelt Power BI"
    assert result["model"] == "gemini-3.5-flash-lite"


def test_gemini_audio_encoding():
    def post(url, **kwargs):
        body = kwargs["json"]
        audio = body["contents"][0]["parts"][1]["inline_data"]

        assert audio["mime_type"] == "audio/wav"
        assert base64.b64decode(audio["data"]) == b"audio"
        assert kwargs["headers"]["x-goog-api-key"] == "fake-test-key"

        return audio_response()

    client = LLMClient(provider="gemini", post=post)
    client.complete_audio(b"audio", "q.wav", "Question")


def test_gemini_missing_key(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)

    client = LLMClient(provider="gemini")

    with pytest.raises(LLMError, match="GEMINI_API_KEY"):
        client.complete_audio(b"audio", "q.wav", "Question")


def test_gemini_invalid_format():
    client = LLMClient(provider="gemini")

    with pytest.raises(LLMError, match="Format audio"):
        client.complete_audio(b"audio", "q.exe", "Question")


def test_gemini_second_model_fallback():
    calls = []

    def post(url, **kwargs):
        calls.append(url)

        if len(calls) == 1:
            raise httpx.ConnectError("Premier modèle indisponible")

        return audio_response()

    client = LLMClient(provider="gemini", post=post)
    result = client.complete_audio(b"audio", "q.wav", "Question")

    assert len(calls) == 2
    assert "gemini-3.5-flash-lite:" in calls[0]
    assert "gemini-3.5-flash:" in calls[1]
    assert result["model"] == "gemini-3.5-flash"


def test_gemini_all_models_unavailable():
    def post(*args, **kwargs):
        raise httpx.ConnectError("Service indisponible")

    client = LLMClient(provider="gemini", post=post)

    with pytest.raises(LLMError, match="indisponibles"):
        client.complete_audio(b"audio", "q.wav", "Question")


def test_gemini_empty_answer():
    client = LLMClient(
        provider="gemini",
        post=lambda *a, **kw: audio_response(answer=" ")
    )

    with pytest.raises(LLMError):
        client.complete_audio(b"audio", "q.wav", "Question")


def test_gemini_invalid_json():
    def post(*args, **kwargs):
        return FakeResponse({
            "candidates": [{
                "finishReason": "STOP",
                "content": {
                    "parts": [{"text": "invalid json"}]
                }
            }]
        })

    client = LLMClient(provider="gemini", post=post)

    with pytest.raises(LLMError):
        client.complete_audio(b"audio", "q.wav", "Question")


def test_gemini_incomplete_response():
    def post(*args, **kwargs):
        return FakeResponse({
            "candidates": [{
                "finishReason": "MAX_TOKENS"
            }]
        })

    client = LLMClient(provider="gemini", post=post)

    with pytest.raises(LLMError):
        client.complete_audio(b"audio", "q.wav", "Question")