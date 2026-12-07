(
    'Reprise après redémarrage : commandes distinctes, même thread_id, même base PostgreSQL.\n'
    '\n'
    'Contributrices : Mey Tazeghdanti, Fatma Wahabi Zahra, Donia Njeh, Emna Sassi et Sarra Rmadi.'
)
import sys

from langgraph.types import Command

from agent.fixtures import ASSESSMENT_SUCCESS, REVIEW_APPROVED
from agent.langgraph_agent import build_graph, initial_state
from agent.persistence import postgres_checkpointer


def main(argv: list[str]) -> int:
    if len(argv) != 3 or argv[1] not in ("start", "resume", "status"):
        print("Usage : python -m agent.resume_demo start|resume|status THREAD_ID")
        return 2
    action, thread_id = argv[1], argv[2]
    config = {"configurable": {"thread_id": thread_id}}

    with postgres_checkpointer() as saver:
        graph = build_graph(saver)
        if action == "start":
            graph.invoke(initial_state(ASSESSMENT_SUCCESS), config)
        elif action == "resume":
            if graph.get_state(config).next != ("await_review",):
                print(f"Rien à reprendre pour le thread {thread_id}.")
                return 1
            graph.invoke(Command(resume=REVIEW_APPROVED), config)

        snap = graph.get_state(config)
        values = snap.values
        print(f"Thread          : {thread_id}")
        print(f"Prochaine étape : {snap.next or 'terminé'}")
        print(f"Décision        : {values.get('decision', 'en attente')}")
        print(f"Attestation     : {values.get('credential_id')}")
        print(f"Lignes de trace : {len(values.get('trace', []))}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))