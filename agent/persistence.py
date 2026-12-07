(
    'Checkpoints LangGraph dans PostgreSQL : le dossier survit à un redémarrage.\n'
    '\n'
    'Contributrices : Mey Tazeghdanti, Fatma Wahabi Zahra, Donia Njeh, Emna Sassi et Sarra Rmadi.'
)
import os
from contextlib import contextmanager
from urllib.parse import quote_plus

from dotenv import load_dotenv
from langgraph.checkpoint.postgres import PostgresSaver

load_dotenv()


def database_url() -> str:
    url = os.getenv("DATABASE_URL")
    if url:
        return url
    name = os.getenv("POSTGRES_DB")
    if not name:
        raise RuntimeError("DATABASE_URL ou POSTGRES_DB absente (voir .env)")
    user = quote_plus(os.getenv("POSTGRES_USER", "postgres"))
    password = quote_plus(os.getenv("POSTGRES_PASSWORD", ""))
    host = os.getenv("POSTGRES_HOST", "localhost")
    port = os.getenv("POSTGRES_PORT", "5432")
    return f"postgresql://{user}:{password}@{host}:{port}/{name}"


@contextmanager
def postgres_checkpointer(url: str | None = None):
    """Ouvre la connexion, crée les tables si besoin, et la referme à la sortie."""
    with PostgresSaver.from_conn_string(url or database_url()) as saver:
        saver.setup()
        yield saver