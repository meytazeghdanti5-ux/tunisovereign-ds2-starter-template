(
    "Transcription audio : locale (faster-whisper, sans clé) ou via l'API Whisper de Groq.\n"
    "Meilleur effort : la darja n'est pas une langue officielle du modèle (on demande l'arabe).\n"
    '\n'
    'Contributrices : Mey Tazeghdanti, Fatma Wahabi Zahra, Donia Njeh, Emna Sassi et Sarra Rmadi.'
)
import io
import os
from typing import Callable
from functools import lru_cache

import httpx

ALLOWED_EXTENSIONS = {"wav", "mp3", "m4a", "ogg", "webm", "flac", "mp4", "mpeg", "mpga"}
MAX_AUDIO_BYTES = 10 * 1024 * 1024  # 10 Mo : suffisant pour un court message


class SpeechError(Exception):
    """Transcription indisponible ou inutilisable."""


@lru_cache(maxsize=1)
def _load_local_model():
    from faster_whisper import WhisperModel  # import tardif : modèle lourd

    return WhisperModel(os.getenv("WHISPER_MODEL", "small"), device="cpu", compute_type="int8")


class SpeechClient:
    def __init__(
        self,
        provider: str | None = None,
        post: Callable = httpx.post,
        timeout: float = 60.0,
        model_loader: Callable = _load_local_model,
    ):
        self.provider = (provider or os.getenv("STT_PROVIDER", os.getenv("LLM_PROVIDER", "none"))).lower()
        self._post = post
        self.timeout = timeout
        self._model_loader = model_loader
        self._model = None

    def transcribe(self, audio: bytes, filename: str) -> str:
        if self.provider == "local":
            return self._transcribe_local(audio)
        if self.provider == "groq":
            return self._transcribe_groq(audio, filename)
        raise SpeechError("Transcription non configurée (STT_PROVIDER=local ou groq)")

    def _transcribe_local(self, audio: bytes) -> str:
        try:
            if self._model is None:
                self._model = self._model_loader()
            segments, _info = self._model.transcribe(io.BytesIO(audio), language="ar", beam_size=1, vad_filter=True)
            text = " ".join(segment.text.strip() for segment in segments)
        except Exception as exc:
            raise SpeechError(f"Transcription locale échouée : {exc}") from exc
        if not text.strip():
            raise SpeechError("Transcription vide")
        return text.strip()

    def _transcribe_groq(self, audio: bytes, filename: str) -> str:
        key = os.getenv("GROQ_API_KEY")
        if not key:
            raise SpeechError("GROQ_API_KEY absente")
        try:
            resp = self._post(
                "https://api.groq.com/openai/v1/audio/transcriptions",
                headers={"Authorization": f"Bearer {key}"},
                files={"file": (filename, audio)},
                data={
                    "model": os.getenv("GROQ_STT_MODEL", "whisper-large-v3"),
                    "language": "ar",
                    "response_format": "json",
                },
                timeout=self.timeout,
            )
            resp.raise_for_status()
            text = resp.json()["text"]
        except Exception as exc:
            raise SpeechError(f"Transcription échouée : {exc}") from exc
        if not text or not text.strip():
            raise SpeechError("Transcription vide")
        return text.strip()
