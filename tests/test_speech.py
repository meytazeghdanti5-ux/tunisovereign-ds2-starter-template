"""Contributrices : Mey Tazeghdanti, Fatma Wahabi Zahra, Donia Njeh, Emna Sassi et Sarra Rmadi."""

import pytest

from agent.speech import SpeechClient, SpeechError


class Segment:
    def __init__(self, text):
        self.text = text


class FakeModel:
    def __init__(self, texts):
        self._texts = texts

    def transcribe(self, audio, language=None, beam_size=None, vad_filter=False):
        assert language == "ar"
        assert beam_size == 1
        assert vad_filter is True
        return [Segment(t) for t in self._texts], None


def test_local_transcription_joins_segments():
    client = SpeechClient(provider="local", model_loader=lambda: FakeModel(["chnowa", "mazelt ?"]))
    assert client.transcribe(b"x", "q.wav") == "chnowa mazelt ?"


def test_local_empty_transcription_raises():
    client = SpeechClient(provider="local", model_loader=lambda: FakeModel(["  "]))
    with pytest.raises(SpeechError):
        client.transcribe(b"x", "q.wav")


def test_local_model_error_raises():
    def broken():
        raise RuntimeError("modèle introuvable")

    with pytest.raises(SpeechError):
        SpeechClient(provider="local", model_loader=broken).transcribe(b"x", "q.wav")


def test_unknown_provider_raises():
    with pytest.raises(SpeechError):
        SpeechClient(provider="none").transcribe(b"x", "q.wav")