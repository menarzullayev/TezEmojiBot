from __future__ import annotations

from typing import Dict, List, Optional

"""HashiCorp Vault client wrapper."""


import hvac  # type: ignore[import-untyped]
import structlog

logger = structlog.get_logger(__name__)


class VaultClient:
    """Thin sync wrapper around hvac. Used at startup and in background refresh."""

    def __init__(
        self,
        url: str,
        token: Optional[str] = None,
        role_id: Optional[str] = None,
        secret_id: Optional[str] = None,
        mount_point: str = "secret",
    ) -> None:
        self._client = hvac.Client(url=url)
        self._mount = mount_point

        if role_id and secret_id:
            try:
                result = self._client.auth.approle.login(role_id=role_id, secret_id=secret_id)
                self._client.token = result["auth"]["client_token"]
                logger.info("vault_approle_authenticated")
            except Exception as exc:
                logger.warning("vault_approle_auth_failed", error=str(exc))
        elif token:
            self._client.token = token

    def is_authenticated(self) -> bool:
        try:
            return self._client.is_authenticated()
        except Exception:
            return False

    def read_secret(self, path: str) -> Dict[str, str]:
        """Read all key-value pairs at KV v2 path. Returns {} on error."""
        try:
            resp = self._client.secrets.kv.v2.read_secret_version(
                path=path,
                mount_point=self._mount,
            )
            data: Dict[str, str] = resp["data"]["data"]
            return data
        except Exception as exc:
            logger.warning("vault_read_failed", path=path, error=str(exc))
            return {}

    def write_secret(self, path: str, **kwargs: str) -> None:
        try:
            self._client.secrets.kv.v2.create_or_update_secret(
                path=path,
                secret=kwargs,
                mount_point=self._mount,
            )
        except Exception as exc:
            logger.error("vault_write_failed", path=path, error=str(exc))
            raise

    def list_secrets(self, path: str) -> List[str]:
        try:
            resp = self._client.secrets.kv.v2.list_secrets(
                path=path,
                mount_point=self._mount,
            )
            return resp["data"]["keys"]
        except Exception as exc:
            logger.warning("vault_list_failed", path=path, error=str(exc))
            return []
