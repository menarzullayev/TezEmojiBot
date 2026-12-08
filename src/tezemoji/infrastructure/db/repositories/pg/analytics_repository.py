from __future__ import annotations

from typing import Any

from tezemoji.domain.interfaces import IAnalyticsRepository
from tezemoji.infrastructure.db.core import db_session, read_session


class PostgresAnalyticsRepository(IAnalyticsRepository):
    async def log_emoji_usage(self, emoji_id: str) -> None:
        async with db_session() as conn:
            await conn.execute(
                "INSERT INTO stats (emoji_id, use_count) VALUES ($1, 1) ON CONFLICT (emoji_id) DO UPDATE SET use_count = stats.use_count + 1",
                emoji_id,
            )

    async def get_global_stats(self) -> dict[str, Any]:
        async with read_session() as conn:
            user_count = await conn.fetchval("SELECT COUNT(*) FROM users")
            download_count = await conn.fetchval("SELECT SUM(total_downloads) FROM users")
            premium_count = await conn.fetchval(
                "SELECT COUNT(*) FROM users WHERE is_premium = TRUE"
            )
            return {
                "total_users": user_count or 0,
                "total_downloads": download_count or 0,
                "premium_users": premium_count or 0,
            }
