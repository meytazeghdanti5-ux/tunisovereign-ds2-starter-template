(
    "État partagé du graphe LangGraph et règle d'émission (contrôlée par le code, pas par le LLM).\n"
    '\n'
    'Contributrices : Mey Tazeghdanti, Fatma Wahabi Zahra, Donia Njeh, Emna Sassi et Sarra Rmadi.'
)
import operator
from typing import Annotated, TypedDict

PASS_THRESHOLD = 0.85
REQUIRED_SKILL = "sql"


class AgentState(TypedDict, total=False):
    submission_id: str
    assessment_id: str
    job_id: str
    holder_did: str
    tests_passed: int
    tests_total: int
    ast_findings: list
    high_severity_count: int
    skills_with_evidence: list
    skills_to_demonstrate: list
    required_skills: list
    gap_report: dict
    oral_question: str
    explanation_darja: str
    review: dict | None
    decision: str          # issue | waiting_review | request_more_evidence
    decision_reason: str
    credential_id: str | None
    credential: dict | None
    reviewed_at: str
    trace: Annotated[list, operator.add]   # chaque nœud ajoute ses lignes


def pass_rate(state: AgentState) -> float:
    total = state.get("tests_total", 0)
    return state.get("tests_passed", 0) / total if total else 0.0


def decide(state: AgentState) -> tuple[str, str]:
    """Retourne (décision, raison). Seule cette fonction autorise l'émission."""
    if pass_rate(state) < PASS_THRESHOLD:
        return "request_more_evidence", (
            f"Taux de réussite {pass_rate(state):.0%} sous le seuil de {PASS_THRESHOLD:.0%}."
        )
    if state.get("high_severity_count", 0) > 0:
        return "request_more_evidence", "Constats de sécurité de sévérité élevée à corriger."
    review = state.get("review")
    if not review:
        return "waiting_review", "En attente de la validation du mentor."
    if review.get("skill") != REQUIRED_SKILL or review.get("decision") != "approved":
        return "request_more_evidence", "La revue du mentor ne valide pas la compétence SQL."
    return "issue", "Évaluation satisfaisante et SQL validé par le mentor."