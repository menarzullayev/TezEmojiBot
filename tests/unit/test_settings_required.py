"""POSTGRES_DSN has no default: a missing value must fail loudly, never fall back to a built-in password."""

import pytest
from pydantic import ValidationError

from tezemoji.config.settings import _Settings


def test_missing_postgres_dsn_is_an_error(monkeypatch):
    monkeypatch.delenv("POSTGRES_DSN", raising=False)
    monkeypatch.setenv("BOT_TOKEN", "test-token")
    with pytest.raises(ValidationError) as error:
        _Settings(_env_file=None)
    assert [e["loc"] for e in error.value.errors()] == [("POSTGRES_DSN",)]


def test_postgres_dsn_is_read_from_the_environment(monkeypatch):
    monkeypatch.setenv("BOT_TOKEN", "test-token")
    monkeypatch.setenv("POSTGRES_DSN", "postgresql://u@db:5432/x")
    assert _Settings(_env_file=None).POSTGRES_DSN == "postgresql://u@db:5432/x"
