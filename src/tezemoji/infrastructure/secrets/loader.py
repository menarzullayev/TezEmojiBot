from __future__ import annotations

"""Dynamic secret loader — polls Vault and hot-patches config module."""


import asyncio
import functools
from typing import TYPE_CHECKING, Any

import structlog

from .vault import VaultClient

if TYPE_CHECKING:
    pass

logger = structlog.get_logger(__name__)

_VAULT_PATHS = (
    "tezemojibot/bot",
    "tezemojibot/database",
    "tezemojibot/cache",
    "tezemojibot/gateway",
)
_VAULT_PATH_LEGACY = "tezemojibot"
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
        self._task: asyncio.Task[Any] | None = None

    # ── Public API ────────────────────────────────────────────────────────────

    def load_once(self) -> dict[str, str]:
        """Blocking load at startup — reads from all sub-paths, falls back to legacy path."""
        combined: dict[str, str] = {}
        for path in _VAULT_PATHS:
            chunk = self._client.read_secret(path)
            if chunk:
                combined.update(chunk)
        if not combined:
            combined = self._client.read_secret(_VAULT_PATH_LEGACY)

        if combined:
            self._apply(combined)
            logger.info("vault_secrets_loaded", secrets_count=len(combined))
        else:
            logger.warning("vault_no_secrets_env_fallback")
        return combined

    def start_background_refresh(self) -> None:
        """Schedule async refresh loop. Call after event loop is running."""
        if self._task and not self._task.done():
            return
        self._task = asyncio.create_task(self._refresh_loop(), name="vault-secret-refresh")
        logger.info("vault_refresh_started", interval_s=_REFRESH_INTERVAL)

    def stop(self) -> None:
        if self._task:
            self._task.cancel()

    # ── Internals ─────────────────────────────────────────────────────────────

    async def _refresh_loop(self) -> None:
        while True:
            await asyncio.sleep(_REFRESH_INTERVAL)
            try:
                combined: dict[str, str] = {}
                for path in _VAULT_PATHS:
                    chunk = await asyncio.get_event_loop().run_in_executor(
                        None, functools.partial(self._client.read_secret, path)
                    )
                    if chunk:
                        combined.update(chunk)
                secrets = combined or await asyncio.get_event_loop().run_in_executor(
                    None, functools.partial(self._client.read_secret, _VAULT_PATH_LEGACY)
                )
                if secrets:
                    self._apply(secrets)
                    logger.debug("vault_secrets_refreshed", secrets_count=len(secrets))
            except asyncio.CancelledError:
                break
            except Exception as exc:
                logger.warning("vault_refresh_failed", error=str(exc))

    @staticmethod
    def _apply(secrets: dict[str, str]) -> None:
        """Hot-patch the live config module with updated values."""
        try:
            import tezemoji.config.settings as cfg

            _apply_map = {
                "BOT_TOKEN": "BOT_TOKEN",
                "POSTGRES_DSN": "POSTGRES_DSN",
                "POSTGRES_READ_DSN": "POSTGRES_READ_DSN",
                "REDIS_PASSWORD": "REDIS_PASSWORD",
                "WEBHOOK_SECRET": "WEBHOOK_SECRET",
                "API_KEY": "API_KEY",
                "VAULT_TOKEN": "VAULT_TOKEN",
            }
            for vault_key, cfg_attr in _apply_map.items():
                if vault_key in secrets:
                    new_val = secrets[vault_key]
                    old_val = getattr(cfg, cfg_attr, None)
                    if old_val != new_val:
                        setattr(cfg, cfg_attr, new_val)
                        logger.info("vault_secret_rotated", cfg_attr=cfg_attr)
        except Exception as exc:
            logger.error("vault_apply_secrets_failed", error=str(exc))


# ── Singleton ──────────────────────────────────────────────────────────────────

_loader: SecretLoader | None = None


def get_secret_loader() -> SecretLoader:
    global _loader
    if _loader is None:
        raise RuntimeError("SecretLoader not initialised — call start_secret_refresh() first")
    return _loader


def start_secret_refresh(
    vault_url: str,
    vault_token: str = "",
    role_id: str = "",
    secret_id: str = "",
) -> SecretLoader:
    """Create the loader, do a blocking initial load, then return.
    Supports both token auth and AppRole auth.
    Call `loader.start_background_refresh()` once the event loop is running.
    """
    global _loader
    client = VaultClient(
        url=vault_url,
        token=vault_token or None,
        role_id=role_id or None,
        secret_id=secret_id or None,
    )

    if not client.is_authenticated():
        logger.warning("vault_auth_failed_env_only")

    _loader = SecretLoader(client)
    _loader.load_once()
    return _loader
