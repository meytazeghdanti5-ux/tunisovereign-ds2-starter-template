(
    "Point d'entrée de l'agent pour Django (M1) et le dashboard (M5).\n"
    'Opérations : start_case, get_case, resume_case, retry_case. Le dossier est identifié par submission_id.\n'
    '\n'
    'Contributrices : Mey Tazeghdanti, Fatma Wahabi Zahra, Donia Njeh, Emna Sassi et Sarra Rmadi.'
)
from langgraph.types import Command

from agent.langgraph_agent import build_graph, initial_state
from agent.persistence import postgres_checkpointer

REQUIRED_ASSESSMENT_FIELDS = (
    "submission_id", "assessment_id", "job_id", "tests_passed", "tests_total",
    "ast_findings", "high_severity_count", "skills_with_evidence",
)
REQUIRED_REVIEW_FIELDS = ("review_id", "skill", "decision")
DECISION_ALIASES = {"approved": "approved", "validated": "approved", "rejected": "rejected"}


class CaseNotFoundError(Exception):
    """Aucun dossier pour ce submission_id."""


class CaseStateError(Exception):
    """Opération impossible dans l'état actuel du dossier."""


def thread_id_for(submission_id: str) -> str:
    return f"case-{submission_id}"


def _config(submission_id: str) -> dict:
    return {"configurable": {"thread_id": thread_id_for(submission_id)}}


def normalize_review(review) -> dict:
    """Accepte le format de M1 (APPROVED/REJECTED) et le ramène au format interne."""
    if not isinstance(review, dict):
        raise ValueError("La revue doit être un dictionnaire.")
    missing = [k for k in REQUIRED_REVIEW_FIELDS if not review.get(k)]
    if missing:
        raise ValueError(f"Champs manquants dans la revue : {missing}")
    decision = DECISION_ALIASES.get(str(review["decision"]).strip().lower())
    if decision is None:
        raise ValueError(f"decision inconnue : {review['decision']!r} (attendu APPROVED ou REJECTED)")
    return {
        **review,
        "review_id": str(review["review_id"]),
        "skill": str(review["skill"]).strip().lower(),
        "decision": decision,
    }


def _summary(graph, config) -> dict:
    snap = graph.get_state(config)
    values = snap.values
    if not values:
        raise CaseNotFoundError("Dossier introuvable.")
    if snap.next == ("await_review",):
        status = "waiting_review"
    elif snap.next == ("issue",):
        status = "issue_pending"   # émission non terminée (service indisponible) : voir retry_case
    else:
        status = values.get("decision")
    return {
        "submission_id": values.get("submission_id"),
        "thread_id": config["configurable"]["thread_id"],
        "status": status,
        "next_step": list(snap.next),
        "decision": values.get("decision"),
        "decision_reason": values.get("decision_reason"),
        "credential_id": values.get("credential_id"),
        "credential": values.get("credential"),
        "holder_did": values.get("holder_did"),
        "oral_question": values.get("oral_question"),
        "explanation_darja": values.get("explanation_darja"),
        "gap_report": values.get("gap_report"),
        "trace": values.get("trace", []),
    }


def start_case(assessment: dict) -> dict:
    """Lance le parcours. S'arrête en attente du mentor, ou termine si l'évaluation bloque."""
    if not isinstance(assessment, dict):
        raise ValueError("L'évaluation doit être un dictionnaire.")
    missing = [k for k in REQUIRED_ASSESSMENT_FIELDS if k not in assessment]
    if missing:
        raise ValueError(f"Champs manquants dans l'évaluation : {missing}")
    holder = assessment.get("holder_did")
    if holder and not str(holder).startswith("did:"):
        raise ValueError("holder_did doit être un DID (did:...).")
    config = _config(assessment["submission_id"])
    with postgres_checkpointer() as saver:
        graph = build_graph(saver)
        if graph.get_state(config).values:
            raise CaseStateError(f"Le dossier {assessment['submission_id']} existe déjà.")
        graph.invoke(initial_state(assessment), config)
        return _summary(graph, config)


def get_case(submission_id: str) -> dict:
    """État courant du dossier (pour le dashboard)."""
    config = _config(submission_id)
    with postgres_checkpointer() as saver:
        return _summary(build_graph(saver), config)


def resume_case(submission_id: str, review: dict) -> dict:
    """Reprend un dossier en pause avec la revue du mentor."""
    review = normalize_review(review)
    config = _config(submission_id)
    with postgres_checkpointer() as saver:
        graph = build_graph(saver)
        snap = graph.get_state(config)
        if not snap.values:
            raise CaseNotFoundError(f"Dossier {submission_id} introuvable.")
        if snap.next != ("await_review",):
            raise CaseStateError(f"Le dossier {submission_id} n'attend pas de revue.")
        graph.invoke(Command(resume=review), config)
        return _summary(graph, config)


def retry_case(submission_id: str) -> dict:
    """Relance l'émission d'un dossier approuvé dont l'émission a échoué (statut issue_pending)."""
    config = _config(submission_id)
    with postgres_checkpointer() as saver:
        graph = build_graph(saver)
        snap = graph.get_state(config)
        if not snap.values:
            raise CaseNotFoundError(f"Dossier {submission_id} introuvable.")
        if snap.next != ("issue",):
            raise CaseStateError(f"Rien à réessayer pour le dossier {submission_id}.")
        graph.invoke(None, config)
        return _summary(graph, config)
