from __future__ import annotations

"""Secret management unit tests (no live Vault required)."""

from typing import Any
from unittest.mock import MagicMock, patch

import pytest

from tezemoji.infrastructure.secrets.loader import SecretLoader
from tezemoji.infrastructure.secrets.vault import VaultClient


def _make_vault_response(data: dict[str, Any]) -> dict[str, Any]:
    return {"data": {"data": data}}


class TestVaultClient:
    def test_read_secret_returns_data(self):
        client = VaultClient("http://localhost:8200", "token")
        with patch.object(
            client._client.secrets.kv.v2,
            "read_secret_version",
            return_value=_make_vault_response({"FOO": "bar"}),
        ):
            result = client.read_secret("mypath")
        assert result == {"FOO": "bar"}

    def test_read_secret_returns_empty_on_error(self):
        client = VaultClient("http://localhost:8200", "token")
        with patch.object(
            client._client.secrets.kv.v2,
            "read_secret_version",
            side_effect=Exception("connection refused"),
        ):
            result = client.read_secret("mypath")
        assert result == {}

    def test_is_authenticated_delegates(self):
        client = VaultClient("http://localhost:8200", "token")
        client._client = MagicMock()
        client._client.is_authenticated.return_value = True
        assert client.is_authenticated() is True

    def test_is_authenticated_false_on_exception(self):
        client = VaultClient("http://localhost:8200", "token")
        client._client = MagicMock()
        client._client.is_authenticated.side_effect = Exception("timeout")
        assert client.is_authenticated() is False


class TestSecretLoader:
    def _loader(self, secrets: dict[str, Any]) -> SecretLoader:
        vault = MagicMock(spec=VaultClient)
        vault.read_secret.return_value = secrets
        vault.is_authenticated.return_value = True
        return SecretLoader(vault)

    def test_load_once_applies_secrets(self):
        loader = self._loader({"BOT_TOKEN": "test-token-123", "POSTGRES_DSN": "postgresql://x"})
        with patch("tezemoji.infrastructure.secrets.loader.SecretLoader._apply") as mock_apply:
            loader.load_once()
            mock_apply.assert_called_once()

    def test_load_once_returns_dict(self):
        data = {"BOT_TOKEN": "tok", "POSTGRES_DSN": "pg://"}
        loader = self._loader(data)
        result = loader.load_once()
        assert result == data

    def test_load_once_empty_vault_no_crash(self):
        loader = self._loader({})
        result = loader.load_once()
        assert result == {}

    def test_apply_patches_config(self):
        import tezemoji.config.settings as cfg

        original_token = cfg.BOT_TOKEN

        SecretLoader._apply({"BOT_TOKEN": "vault-patched-token"})
        assert cfg.BOT_TOKEN == "vault-patched-token"

        # Restore
        cfg.BOT_TOKEN = original_token

    def test_apply_skips_unchanged_values(self, caplog):
        import tezemoji.config.settings as cfg

        original = cfg.BOT_TOKEN

        import logging

        with caplog.at_level(logging.INFO, logger="tezemoji"):
            SecretLoader._apply({"BOT_TOKEN": original})  # same value → no log

        assert "rotated BOT_TOKEN" not in caplog.text

    def test_apply_unknown_keys_ignored(self):
        # No AttributeError expected for unknown keys
        SecretLoader._apply({"UNKNOWN_KEY": "value"})

    @pytest.mark.asyncio
    async def test_start_and_stop_background_refresh(self):
        loader = self._loader({"BOT_TOKEN": "x"})
        loader.load_once()
        loader.start_background_refresh()
        assert loader._task is not None
        assert not loader._task.done()
        loader.stop()
        # Give event loop a tick to process cancellation
        import asyncio

        await asyncio.sleep(0)
        assert loader._task.cancelled() or loader._task.done()
