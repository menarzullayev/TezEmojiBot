from __future__ import annotations
from typing import Optional, Union

from ..core import db_session


async def log_emoji_usage(emoji_id: str) -> None:
    async with db_session() as conn:
        await conn.execute(
            """
            INSERT INTO stats (emoji_id, use_count)
            VALUES ($1, 1)
            ON CONFLICT (emoji_id) DO UPDATE SET use_count = stats.use_count + 1
            """,
            emoji_id,
        )


async def get_global_stats() -> dict:
    async with db_session() as conn:
        user_count = await conn.fetchval("SELECT COUNT(*) FROM users")
        total_uses = await conn.fetchval(
            "SELECT SUM(use_count) FROM stats WHERE emoji_id NOT LIKE 'cache_%'"
        )
        top_rows = await conn.fetch(
            """
            SELECT emoji_id, use_count
            FROM stats
            WHERE emoji_id NOT LIKE 'cache_%'
            ORDER BY use_count DESC
            LIMIT 5
            """
        )
        total_downloads = await conn.fetchval("SELECT COUNT(*) FROM downloads")
        cache_hits = await conn.fetchval(
            "SELECT use_count FROM stats WHERE emoji_id = 'cache_hits'"
        )
        cache_misses = await conn.fetchval(
            "SELECT use_count FROM stats WHERE emoji_id = 'cache_misses'"
        )
        cached_count = await conn.fetchval("SELECT COUNT(*) FROM cached_files")

    return {
        "user_count": user_count or 0,
        "total_uses": total_uses or 0,
        "top_emojis": [(row["emoji_id"], row["use_count"]) for row in top_rows],
        "total_downloads": total_downloads or 0,
        "cache_hits": cache_hits or 0,
        "cache_misses": cache_misses or 0,
        "cached_count": cached_count or 0,
    }

