(
    'Graphe LangGraph Track 6 : audit -> comparaison -> question -> pause mentor -> décision.\n'
    '\n'
    'Contributrices : Mey Tazeghdanti, Fatma Wahabi Zahra, Donia Njeh, Emna Sassi et Sarra Rmadi.'
)
from datetime import datetime, timezone

from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import interrupt

from agent.context import context_line
from agent.fixtures import HOLDER_DID, JOB
from agent.issuer import get_issuer, to_jsonable
from agent.llm import LLMClient, explain_gap_darja, generate_oral_question
from agent.skills.track6_skills import (
    JobMarketSkillGapAnalyzerSkill, PythonASTArchitectureAuditorSkill,
    W3CVerifiableCredentialMinterSkill,
)
from agent.state import REQUIRED_SKILL, AgentState, decide

auditor = PythonASTArchitectureAuditorSkill()
gap_analyzer = JobMarketSkillGapAnalyzerSkill()
minter = W3CVerifiableCredentialMinterSkill(issuer=get_issuer())
llm = LLMClient()


def initial_state(assessment: dict) -> AgentState:
    """Entrée du graphe : le résultat d'évaluation (M2) + l'offre + le titulaire."""
    return {
        **assessment,
        "required_skills": JOB["required_skills"],
        "holder_did": assessment.get("holder_did") or HOLDER_DID,
        "review": None,
        "credential_id": None,
        "credential": None,
        "trace": [],
    }


def audit(state: AgentState) -> dict:
    s = auditor.run(dict(state))
    line = (
        f"audit: {s['assessment_id']} -> tests {state['tests_passed']}/{state['tests_total']} "
        f"({s['pass_rate']:.0%}), constats graves: {s['high_severity_count']}"
    )
    return {"trace": [line, context_line("audit")]}


def compare(state: AgentState) -> dict:
    r = gap_analyzer.run(state["job_id"], state.get("skills_with_evidence", []))
    gap = {"covered": r["covered"], "missing": r["missing"]}
    return {
        "required_skills": r["required_skills"],
        "gap_report": gap,
        "trace": [
            context_line("compare"),
            f"mcp resource skills://job/{state['job_id']} -> exigences {r['required_skills']}",
            f"mcp tool match_evidence -> couvertes={gap['covered']} manquantes={gap['missing']}",
        ],
    }


def ask_question(state: AgentState) -> dict:
    question, q_src = generate_oral_question(llm, state)
    explanation, e_src = explain_gap_darja(llm, state)
    return {
        "oral_question": question,
        "explanation_darja": explanation,
        "trace": [
            f"question d'oral ({q_src}): {question}",
            f"explication darja ({e_src}): {explanation}",
        ],
    }


def await_review(state: AgentState) -> dict:
    """Pause : le graphe s'arrête ici jusqu'à ce que la revue du mentor arrive."""
    review = interrupt({"submission_id": state["submission_id"], "question": state["oral_question"]})
    # Date fixe de la décision (envoyée par M1, sinon heure de réception) : stable pour les nouvelles tentatives.
    reviewed_at = (review or {}).get("reviewed_at") or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    return {"review": review, "reviewed_at": reviewed_at, "trace": [f"revue reçue: {review}"]}


def decide_node(state: AgentState) -> dict:
    decision, reason = decide(state)
    return {"decision": decision, "decision_reason": reason, "trace": [f"décision: {decision} ({reason})"]}


def issue(state: AgentState) -> dict:
    result = minter.run(
        submission_id=state["submission_id"],
        review=state["review"],
        holder_did=state["holder_did"],
        skill=REQUIRED_SKILL,
        issued_at=state.get("reviewed_at"),
    )
    credential = to_jsonable(result)
    previous = state.get("credential") or {}
    if credential.get("vc") is None and previous.get("vc"):
        credential["vc"] = previous["vc"]      # rejeu : ne jamais écraser la VC déjà stockée par None
    return {
        "credential_id": result["credential_id"],
        "credential": credential,
        "trace": [
            context_line("issue"),
            f"skill W3CVerifiableCredentialMinterSkill -> {result['credential_id']} "
            f"({result.get('status')}) pour {REQUIRED_SKILL}",
        ],
    }


def request_evidence(state: AgentState) -> dict:
    decision, reason = decide(state)
    return {
        "decision": decision,
        "decision_reason": reason,
        "credential_id": None,
        "trace": [f"nouvelle demande de preuves: {reason}"],
    }


def route_after_compare(state: AgentState) -> str:
    # Seuil ou sécurité en échec : inutile de solliciter le mentor.
    return "request_evidence" if decide(state)[0] == "request_more_evidence" else "ask_question"


def route_after_decision(state: AgentState) -> str:
    return {"issue": "issue", "waiting_review": "await_review"}.get(state["decision"], "request_evidence")


def build_graph(checkpointer=None):
    g = StateGraph(AgentState)
    g.add_node("audit", audit)
    g.add_node("compare", compare)
    g.add_node("ask_question", ask_question)
    g.add_node("await_review", await_review)
    g.add_node("decide_node", decide_node)
    g.add_node("issue", issue)
    g.add_node("request_evidence", request_evidence)

    g.add_edge(START, "audit")
    g.add_edge("audit", "compare")
    g.add_conditional_edges("compare", route_after_compare, ["ask_question", "request_evidence"])
    g.add_edge("ask_question", "await_review")
    g.add_edge("await_review", "decide_node")
    g.add_conditional_edges("decide_node", route_after_decision, ["issue", "await_review", "request_evidence"])
    g.add_edge("issue", END)
    g.add_edge("request_evidence", END)
    return g.compile(checkpointer=checkpointer or MemorySaver())
