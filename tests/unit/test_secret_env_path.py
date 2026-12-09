from __future__ import annotations

import importlib.util
from pathlib import Path
from typing import Any, cast

import pytest
from pydantic import ValidationError

from tezemoji.config import settings as settings_module
from tezemoji.config.settings import _Settings

_SETTINGS = cast(Any, _Settings)
_DOTENV = "BOT_TOKEN=123456:DOTENV\nPOSTGRES_DSN=postgresql://test:test@127.0.0.1:1/test\n"


@pytest.fixture
def clean_env(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
    for key in ("BOT_TOKEN", "POSTGRES_DSN"):
        monkeypatch.delenv(key, raising=False)
    monkeypatch.chdir(tmp_path)
    return tmp_path


def test_env_var_provides_bot_token(clean_env: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("BOT_TOKEN", "123456:ENV")
    monkeypatch.setenv("POSTGRES_DSN", "postgresql://test:test@127.0.0.1:1/test")

    assert _SETTINGS().BOT_TOKEN == "123456:ENV"


def test_dotenv_file_provides_secrets(clean_env: Path) -> None:
    (clean_env / ".env").write_text(_DOTENV, encoding="utf-8")

    assert _SETTINGS().BOT_TOKEN == "123456:DOTENV"


def test_env_var_overrides_dotenv(clean_env: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    (clean_env / ".env").write_text(_DOTENV, encoding="utf-8")
    monkeypatch.setenv("BOT_TOKEN", "123456:ENV")

    assert _SETTINGS().BOT_TOKEN == "123456:ENV"


def test_missing_bot_token_fails_validation(
    clean_env: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("POSTGRES_DSN", "postgresql://test:test@127.0.0.1:1/test")

    with pytest.raises(ValidationError):
        _SETTINGS()


def test_missing_postgres_dsn_fails_validation(
    clean_env: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("BOT_TOKEN", "123456:ENV")

    with pytest.raises(ValidationError):
        _SETTINGS()


def test_leftover_vault_env_vars_are_ignored(
    clean_env: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("BOT_TOKEN", "123456:ENV")
    monkeypatch.setenv("POSTGRES_DSN", "postgresql://test:test@127.0.0.1:1/test")
    monkeypatch.setenv("VAULT_URL", "https://vault.example")

    assert _SETTINGS().BOT_TOKEN == "123456:ENV"


def test_vault_settings_are_removed() -> None:
    assert not hasattr(settings_module, "VAULT_URL")
    assert not hasattr(settings_module, "VAULT_TOKEN")


def _find_spec(name: str) -> object | None:
    try:
        return importlib.util.find_spec(name)
    except ModuleNotFoundError:
        return None


def test_secrets_package_is_removed() -> None:
    assert _find_spec("tezemoji.infrastructure.secrets") is None


def test_vault_client_module_is_removed() -> None:
    assert _find_spec("tezemoji.infrastructure.secrets.vault") is None


def test_hvac_is_not_a_dependency() -> None:
    assert importlib.util.find_spec("hvac") is None


def test_health_route_has_no_vault_component() -> None:
    from tezemoji.infrastructure.api.v2 import routes

    assert "secrets" not in routes.__dict__
