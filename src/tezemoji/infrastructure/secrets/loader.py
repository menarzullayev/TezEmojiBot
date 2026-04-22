"""Dynamic secret loader — polls Vault and hot-patches config module."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING

from loguru import logger

from .vault import VaultClient

if TYPE_CHECKING:
    pass

_VAULT_PATH = "tezemojibot"
_REFRESH_INTERVAL = 60  # seconds


class SecretLoader:
    """
    Loads secrets from Vault at startup and refreshes them in the background.
    On each refresh cycle any changed secret is written back to the live
    `tezemoji.config.settings` module so the running process picks it up
    without a restart.
    """

    def __init__(self, client: VaultClient) -> None:
        self._client = client
        self._task: asyncio.Task | None = None

    # ── Public API ────────────────────────────────────────────────────────────

    def load_once(self) -> dict[str, str]:
        """Blocking load at startup. Returns the raw secret dict."""
        secrets = self._client.read_secret(_VAULT_PATH)
        if secrets:
            self._apply(secrets)
            logger.info("Vault: loaded {} secrets from '{}'", len(secrets), _VAULT_PATH)
        else:
            logger.warning("Vault: no secrets returned — falling back to .env values")
        return secrets

    def start_background_refresh(self) -> None:
        """Schedule async refresh loop. Call after event loop is running."""
        if self._task and not self._task.done():
            return
        self._task = asyncio.create_task(self._refresh_loop(), name="vault-secret-refresh")
        logger.info("Vault: background refresh started (interval={}s)", _REFRESH_INTERVAL)

    def stop(self) -> None:
        if self._task:
            self._task.cancel()

    # ── Internals ─────────────────────────────────────────────────────────────

    async def _refresh_loop(self) -> None:
        while True:
            await asyncio.sleep(_REFRESH_INTERVAL)
            try:
                secrets = await asyncio.get_event_loop().run_in_executor(
                    None, lambda: self._client.read_secret(_VAULT_PATH)
                )
                if secrets:
                    self._apply(secrets)
                    logger.debug("Vault: secrets refreshed ({} keys)", len(secrets))
            except asyncio.CancelledError:
                break
            except Exception as exc:
                logger.warning("Vault: refresh error — {}", exc)

    @staticmethod
    def _apply(secrets: dict[str, str]) -> None:
        """Hot-patch the live config module with updated values."""
        try:
            import tezemoji.config.settings as cfg

            _APPLY_MAP = {
                "BOT_TOKEN": "BOT_TOKEN",
                "POSTGRES_DSN": "POSTGRES_DSN",
                "REDIS_PASSWORD": "REDIS_PASSWORD",
            }
            for vault_key, cfg_attr in _APPLY_MAP.items():
                if vault_key in secrets:
                    new_val = secrets[vault_key]
                    old_val = getattr(cfg, cfg_attr, None)
                    if old_val != new_val:
                        setattr(cfg, cfg_attr, new_val)
                        logger.info("Vault: rotated {} (config updated)", cfg_attr)
        except Exception as exc:
            logger.error("Vault: failed to apply secrets — {}", exc)


# ── Singleton ──────────────────────────────────────────────────────────────────

_loader: SecretLoader | None = None


def get_secret_loader() -> SecretLoader:
    global _loader
    if _loader is None:
        raise RuntimeError("SecretLoader not initialised — call start_secret_refresh() first")
    return _loader


def start_secret_refresh(vault_url: str, vault_token: str) -> SecretLoader:
    """
    Create the loader, do a blocking initial load, then return.
    Call `loader.start_background_refresh()` once the event loop is running.
    """
    global _loader
    client = VaultClient(url=vault_url, token=vault_token)

    if not client.is_authenticated():
        logger.warning("Vault: authentication failed — will use .env values only")

    _loader = SecretLoader(client)
    _loader.load_once()
    return _loader
