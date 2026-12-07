"""Contributrices : Mey Tazeghdanti, Fatma Wahabi Zahra, Donia Njeh, Emna Sassi et Sarra Rmadi."""

import pytest

from agent.persistence import database_url


def test_database_url_has_priority(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql://a:b@h:1/d")
    assert database_url() == "postgresql://a:b@h:1/d"


def test_database_url_built_from_postgres_variables(monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setenv("POSTGRES_DB", "base")
    monkeypatch.setenv("POSTGRES_USER", "u")
    monkeypatch.setenv("POSTGRES_PASSWORD", "p@ss")
    monkeypatch.setenv("POSTGRES_HOST", "db")
    monkeypatch.setenv("POSTGRES_PORT", "5433")
    assert database_url() == "postgresql://u:p%40ss@db:5433/base"


def test_database_url_missing_raises(monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("POSTGRES_DB", raising=False)
    with pytest.raises(RuntimeError):
        database_url()