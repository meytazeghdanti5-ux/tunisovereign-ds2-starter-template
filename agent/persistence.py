"""Checkpoints LangGraph dans PostgreSQL : le dossier survit à un redémarrage."""
import os
from contextlib import contextmanager

from dotenv import load_dotenv
from langgraph.checkpoint.postgres import PostgresSaver

load_dotenv()


def database_url() -> str:
    url = os.getenv("DATABASE_URL")
    if not url:
        raise RuntimeError("DATABASE_URL absente (voir .env)")
    return url


@contextmanager
def postgres_checkpointer(url: str | None = None):
    """Ouvre la connexion, crée les tables si besoin, et la referme à la sortie."""
    with PostgresSaver.from_conn_string(url or database_url()) as saver:
        saver.setup()
        yield saver