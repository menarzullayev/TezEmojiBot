from __future__ import annotations
from typing import Optional, Union

from tezemoji.domain.interfaces import IAdRepository
from tezemoji.infrastructure.db.core import db_session, read_session

class PostgresAdRepository(IAdRepository):
    async def get_ad_payload(self) -> Optional[str]:
        async with read_session() as conn:
            row = await conn.fetchrow("SELECT value FROM settings WHERE key = 'ad_payload'")
            return row["value"] if row else None

    async def set_ad_payload(self, payload: Optional[str]) -> None:
        async with db_session() as conn:
            await conn.execute(
                "INSERT INTO settings (key, value) VALUES ('ad_payload', $1) ON CONFLICT (key) DO UPDATE SET value = EXCLUDED.value",
                payload,
            )

    async def get_ad_interval(self) -> int:
        async with read_session() as conn:
            row = await conn.fetchrow("SELECT value FROM settings WHERE key = 'ad_interval'")
            return int(row["value"]) if row else 10

    async def set_ad_interval(self, interval: int) -> None:
        async with db_session() as conn:
            await conn.execute(
                "INSERT INTO settings (key, value) VALUES ('ad_interval', $1) ON CONFLICT (key) DO UPDATE SET value = EXCLUDED.value",
                str(interval),
            )
