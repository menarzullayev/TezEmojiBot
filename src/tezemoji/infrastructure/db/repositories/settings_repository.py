from __future__ import annotations
from typing import Dict, Optional, Union

from ..core import db_session

_DEFAULTS: Dict[str, float] = {
    "free": 1.0,
    "premium": 3.0,
    "admin": 0.0,
}


async def get_rate_limit(role: str) -> float:
    """Read rate limit (msg/sec) for the given role from bot_settings."""
    async with db_session() as conn:
        row = await conn.fetchrow(
            "SELECT value FROM bot_settings WHERE key = $1",
            f"rate_limit_{role}",
        )
    if row:
        try:
            return float(row["value"])
        except (ValueError, TypeError):
            pass
    return _DEFAULTS.get(role, 1.0)


async def set_rate_limit(role: str, value: float) -> None:
    """Persist rate limit for the given role in bot_settings."""
    async with db_session() as conn:
        await conn.execute(
            """
            INSERT INTO bot_settings (key, value)
            VALUES ($1, $2)
            ON CONFLICT (key) DO UPDATE SET value = EXCLUDED.value
            """,
            f"rate_limit_{role}",
            str(value),
        )
