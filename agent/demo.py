(
    'Démo des trois cas du scénario. Écrit les traces dans agent/traces/demo_traces.json (pour M5).\n'
    '\n'
    'Contributrices : Mey Tazeghdanti, Fatma Wahabi Zahra, Donia Njeh, Emna Sassi et Sarra Rmadi.'
)
import json
from pathlib import Path

from langgraph.types import Command

from agent.fixtures import ASSESSMENT_BELOW_THRESHOLD, ASSESSMENT_SUCCESS, REVIEW_APPROVED
from agent.langgraph_agent import build_graph, initial_state

OUT = Path(__file__).resolve().parent / "traces" / "demo_traces.json"


def run_case(title, assessment, review, thread_id):
    g = build_graph()
    c = {"configurable": {"thread_id": thread_id}}
    print(f"\n=== {title} ===")
    g.invoke(initial_state(assessment), c)
    snap = g.get_state(c)
    paused = snap.next == ("await_review",)
    print("Après le 1er passage :", "PAUSE, en attente du mentor" if paused else "terminé")
    print("Attestation émise    :", snap.values.get("credential_id"))
    if paused and review is not None:
        g.invoke(Command(resume=review), c)
        snap = g.get_state(c)
        print("Reprise avec la revue :", review)
    values = snap.values
    paused = snap.next == ("await_review",)
    decision = values.get("decision") or ("waiting_review" if paused else None)
    print("Décision             :", decision, "-", values.get("decision_reason", "en attente"))
    print("Attestation          :", values.get("credential_id"))
    return {
        "thread_id": thread_id,
        "case": title,
        "decision": decision,
        "credential_id": values.get("credential_id"),
        "trace": values.get("trace", []),
    }


def main():
    results = [
        run_case("Cas 1 : le mentor valide SQL (9/10)", ASSESSMENT_SUCCESS, REVIEW_APPROVED, "demo-1"),
        run_case("Cas 2 : validation en attente (9/10)", ASSESSMENT_SUCCESS, None, "demo-2"),
        run_case("Cas 3 : seuil non atteint (8/10)", ASSESSMENT_BELOW_THRESHOLD, REVIEW_APPROVED, "demo-3"),
    ]
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nTraces écrites dans {OUT}")


if __name__ == "__main__":
    main()