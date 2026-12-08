"""POSTGRES_DSN has no default: a missing value must fail loudly, never fall back to a built-in password."""

from typing import Any

import pytest
from pydantic import ValidationError

from tezemoji.config.settings import _Settings

_NO_ENV_FILE: dict[str, Any] = {"_env_file": None}


def test_missing_postgres_dsn_is_an_error(monkeypatch):
    monkeypatch.delenv("POSTGRES_DSN", raising=False)
    monkeypatch.setenv("BOT_TOKEN", "test-token")
    with pytest.raises(ValidationError) as error:
        _Settings(**_NO_ENV_FILE)
    assert [e["loc"] for e in error.value.errors()] == [("POSTGRES_DSN",)]


def test_postgres_dsn_is_read_from_the_environment(monkeypatch):
    monkeypatch.setenv("BOT_TOKEN", "test-token")
    monkeypatch.setenv("POSTGRES_DSN", "postgresql://u@db:5432/x")
    settings = _Settings(**_NO_ENV_FILE)
    assert settings.POSTGRES_DSN == "postgresql://u@db:5432/x"
