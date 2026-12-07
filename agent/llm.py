(
    'Couche LLM (Ollama ou Groq). Le modèle reformule seulement : la décision reste dans agent/state.py.\n'
    '\n'
    'Contributrices : Mey Tazeghdanti, Fatma Wahabi Zahra, Donia Njeh, Emna Sassi et Sarra Rmadi.'
)
import os
from typing import Callable

import httpx
from dotenv import load_dotenv

load_dotenv()  # lit .env s'il existe ; ne remplace pas les variables déjà définies

SYSTEM = (
    "Tu es l'assistant oral d'un jury universitaire tunisien. Tu reformules à partir des preuves "
    "fournies. Tu ne décides jamais de l'émission d'une attestation et tu n'inventes aucune preuve."
)
DEFAULT_SQL_EVIDENCE = "une requête SQL avec un LEFT JOIN"


class LLMError(Exception):
    """Le modèle est indisponible, mal configuré ou a répondu de façon inutilisable."""


class LLMClient:
    def __init__(self, provider: str | None = None, post: Callable = httpx.post, timeout: float = 30.0):
        self.provider = (provider or os.getenv("LLM_PROVIDER", "none")).lower()
        self._post = post
        self.timeout = timeout

    def complete(self, user: str, system: str = SYSTEM) -> str:
        messages = [{"role": "system", "content": system}, {"role": "user", "content": user}]
        try:
            if self.provider == "ollama":
                url = os.getenv("OLLAMA_URL", "http://localhost:11434") + "/api/chat"
                body = {"model": os.getenv("OLLAMA_MODEL", "llama3.2"), "messages": messages, "stream": False}
                resp = self._post(url, json=body, timeout=self.timeout)
                resp.raise_for_status()
                text = resp.json()["message"]["content"]
            elif self.provider == "groq":
                key = os.getenv("GROQ_API_KEY")
                if not key:
                    raise LLMError("GROQ_API_KEY absente")
                body = {
                    "model": os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile"),
                    "messages": messages,
                    "temperature": 0.2,
                }
                resp = self._post(
                    "https://api.groq.com/openai/v1/chat/completions",
                    json=body,
                    headers={"Authorization": f"Bearer {key}"},
                    timeout=self.timeout,
                )
                resp.raise_for_status()
                text = resp.json()["choices"][0]["message"]["content"]
            else:
                raise LLMError("Aucun fournisseur LLM configuré")
        except LLMError:
            raise
        except Exception as exc:
            raise LLMError(f"Appel LLM échoué : {exc}") from exc
        if not text or not text.strip():
            raise LLMError("Réponse vide")
        return text.strip()


def generate_oral_question(client: LLMClient, state: dict) -> tuple[str, str]:
    """Retourne (question, source) avec source = 'llm' ou 'template'."""
    evidence = state.get("sql_evidence") or DEFAULT_SQL_EVIDENCE
    prompt = (
        f"Preuve enregistrée : {evidence}.\n"
        "Pose UNE seule question d'oral en français, courte, qui demande à l'étudiante de justifier "
        "son choix technique."
    )
    try:
        return client.complete(prompt), "llm"
    except LLMError:
        return "Pourquoi as-tu utilisé LEFT JOIN dans cette requête ?", "template"


def explain_gap_darja(client: LLMClient, state: dict) -> tuple[str, str]:
    gap = state.get("gap_report", {"covered": [], "missing": []})
    covered, missing = gap["covered"], gap["missing"]
    prompt = (
        f"Compétences avec preuves : {covered}. Compétences à démontrer : {missing}.\n"
        "Explique-le à l'étudiante en darja tunisienne (alphabet latin), en deux phrases maximum."
    )
    try:
        return client.complete(prompt), "llm"
    except LLMError:
        if missing:
            text = f"Aandek preuves fi: {', '.join(covered)}. Mazelt lazmek twarri: {', '.join(missing)}."
        else:
            text = "Aandek preuves fi kol les compétences matlouba."
        return text, "template"