from __future__ import annotations
from typing import Optional, Union

import json

from ..core import db_session

_AD_PAYLOAD_KEY = "ad_payload"
_AD_INTERVAL_KEY = "ad_interval"
_DEFAULT_INTERVAL = 5


async def get_ad_payload() -> Optional[dict]:
    async with db_session() as conn:
        row = await conn.fetchrow(
            "SELECT value FROM bot_settings WHERE key = $1", _AD_PAYLOAD_KEY
        )
    if not row:
        return None
    try:
        return json.loads(row["value"])
    except Exception:
        return None


async def set_ad_payload(payload: Optional[dict]) -> None:
    async with db_session() as conn:
        if payload is None:
            await conn.execute(
                "DELETE FROM bot_settings WHERE key = $1", _AD_PAYLOAD_KEY
            )
        else:
            await conn.execute(
                """
                INSERT INTO bot_settings (key, value)
                VALUES ($1, $2)
                ON CONFLICT (key) DO UPDATE SET value = EXCLUDED.value
                """,
                _AD_PAYLOAD_KEY,
                json.dumps(payload, ensure_ascii=False),
            )


async def get_ad_interval() -> int:
    async with db_session() as conn:
        row = await conn.fetchrow(
            "SELECT value FROM bot_settings WHERE key = $1", _AD_INTERVAL_KEY
        )
    if not row:
        return _DEFAULT_INTERVAL
    try:
        return int(row["value"])
    except Exception:
        return _DEFAULT_INTERVAL


async def set_ad_interval(interval: int) -> None:
    async with db_session() as conn:
        await conn.execute(
            """
            INSERT INTO bot_settings (key, value)
            VALUES ($1, $2)
            ON CONFLICT (key) DO UPDATE SET value = EXCLUDED.value
            """,
            _AD_INTERVAL_KEY,
            str(interval),
        )
