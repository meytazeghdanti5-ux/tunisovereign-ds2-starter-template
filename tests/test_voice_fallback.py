"""Contributrices : Mey Tazeghdanti, Fatma Wahabi Zahra,
Donia Njeh, Emna Sassi et Sarra Rmadi."""

from unittest.mock import Mock

import pytest

from agent.llm import LLMClient, LLMError
from agent.speech import SpeechClient, SpeechError
from agent.student_request import handle_student_request


STATE = {
    "gap_report": {
        "covered": ["python", "sql"],
        "missing": ["power_bi"]
    }
}


@pytest.fixture(autouse=True)
def voice_config(monkeypatch):
    monkeypatch.setenv("VOICE_PROVIDER", "gemini")


def test_gemini_voice_success():
    llm = Mock(spec=LLMClient)
    llm.provider = "gemini"

    llm.complete_audio.return_value = {
        "transcript": "Chnowa mazelt?",
        "answer": "Mazelt lazmek Power BI.",
        "model": "gemini-3.5-flash-lite"
    }

    speech = Mock(spec=SpeechClient)

    result = handle_student_request(
        llm, speech, STATE,
        audio=b"audio",
        filename="question.wav"
    )

    assert result["source"] == "llm"
    assert result["input_mode"] == "audio"
    assert result["transcript"] == "Chnowa mazelt?"
    assert result["model"] == "gemini-3.5-flash-lite"

    speech.transcribe.assert_not_called()


def test_gemini_failure_uses_whisper():
    llm = Mock(spec=LLMClient)
    llm.provider = "gemini"
    llm.complete_audio.side_effect = LLMError(
        "Gemini indisponible"
    )

    speech = Mock(spec=SpeechClient)
    speech.transcribe.return_value = "Chnowa mazelt?"

    result = handle_student_request(
        llm, speech, STATE,
        audio=b"audio",
        filename="question.wav"
    )

    assert result["source"] == "template"
    assert result["model"] == "Whisper local"
    assert result["transcript"] == "Chnowa mazelt?"
    assert "power_bi" in result["answer"]
    assert "python" in result["answer"]
    assert "sql" in result["answer"]

    speech.transcribe.assert_called_once_with(
        b"audio", "question.wav"
    )

    llm.complete.assert_not_called()


def test_gemini_and_whisper_failure():
    llm = Mock(spec=LLMClient)
    llm.provider = "gemini"
    llm.complete_audio.side_effect = LLMError(
        "Gemini indisponible"
    )

    speech = Mock(spec=SpeechClient)
    speech.transcribe.side_effect = SpeechError(
        "Whisper indisponible"
    )

    result = handle_student_request(
        llm, speech, STATE,
        audio=b"audio",
        filename="question.wav"
    )

    assert result["source"] == "stt_unavailable"
    assert result["transcript"] is None
    assert "ektebli" in result["answer"]


def test_gemini_prompt_respects_mentor_decision():
    llm = Mock(spec=LLMClient)
    llm.provider = "gemini"

    llm.complete_audio.return_value = {
        "transcript": "Question",
        "answer": "Réponse",
        "model": "gemini-3.5-flash-lite"
    }

    speech = Mock(spec=SpeechClient)

    handle_student_request(
        llm, speech, STATE,
        audio=b"audio",
        filename="question.wav"
    )

    prompt = llm.complete_audio.call_args.kwargs["prompt"]

    assert "power_bi" in prompt
    assert "python" in prompt
    assert "sql" in prompt
    assert "Ne promets jamais une attestation" in prompt
    assert "Seul le mentor décide" in prompt


def test_local_voice_mode(monkeypatch):
    monkeypatch.setenv("VOICE_PROVIDER", "local")

    llm = Mock(spec=LLMClient)
    llm.provider = "gemini"
    llm.complete.return_value = "Mazelt Power BI."

    speech = Mock(spec=SpeechClient)
    speech.transcribe.return_value = "Chnowa mazelt?"

    result = handle_student_request(
        llm, speech, STATE,
        audio=b"audio",
        filename="question.wav"
    )

    assert result["source"] == "llm"
    assert result["transcript"] == "Chnowa mazelt?"

    llm.complete_audio.assert_not_called()
    speech.transcribe.assert_called_once()