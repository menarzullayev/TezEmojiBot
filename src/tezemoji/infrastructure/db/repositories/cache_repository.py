from __future__ import annotations

from datetime import datetime
from typing import Any

import structlog
from redis.asyncio import Redis

from tezemoji.config import settings as config

from ..core import db_session

logger = structlog.get_logger(__name__)


async def get_cached_file(
    emoji_id: str, format_name: str, redis: Redis | None = None
) -> tuple[Any, str]:
    redis_client = redis or config.redis_client
    redis_key = f"cache:{emoji_id}:{format_name}"

    try:
        cached_id = await redis_client.get(redis_key)
        if cached_id:
            return cached_id, "redis"
    except Exception as exc:
        logger.error("redis_error", error=str(exc))

    async with db_session() as conn:
        row = await conn.fetchrow(
            "SELECT file_id FROM cached_files WHERE emoji_id = $1 AND format = $2",
            emoji_id,
            format_name,
        )
        if not row:
            return None, "miss"
        file_id = row["file_id"]
        try:
            await redis_client.setex(redis_key, config.CACHE_TTL, file_id)
        except Exception:
            pass
        return file_id, "db"


async def save_cached_file(
    emoji_id: str, format_name: str, file_id: str, redis: Redis | None = None
) -> None:
    redis_client = redis or config.redis_client
    redis_key = f"cache:{emoji_id}:{format_name}"
    async with db_session() as conn:
        await conn.execute(
            """
            INSERT INTO cached_files (emoji_id, format, file_id, created_at)
            VALUES ($1, $2, $3, $4)
            ON CONFLICT (emoji_id, format) DO UPDATE SET
                file_id = EXCLUDED.file_id,
                created_at = EXCLUDED.created_at
            """,
            emoji_id,
            format_name,
            file_id,
            datetime.now(),
        )
    try:
        await redis_client.setex(redis_key, config.CACHE_TTL, file_id)
    except Exception as exc:
        logger.error("redis_save_error", error=str(exc))


async def clear_cache(redis: Redis | None = None) -> None:
    redis_client = redis or config.redis_client
    async with db_session() as conn:
        await conn.execute("DELETE FROM cached_files")
    try:
        keys = await redis_client.keys("cache:*")
        if keys:
            await redis_client.delete(*keys)
    except Exception:
        pass


async def delete_cached_file(emoji_id: str, format_name: str, redis: Redis | None = None) -> None:
    redis_client = redis or config.redis_client
    async with db_session() as conn:
        await conn.execute(
            "DELETE FROM cached_files WHERE emoji_id = $1 AND format = $2",
            emoji_id,
            format_name,
        )
    try:
        await redis_client.delete(f"cache:{emoji_id}:{format_name}")
    except Exception:
        pass


async def log_cache_stat(stat_type: str) -> None:
    async with db_session() as conn:
        await conn.execute(
            """
            INSERT INTO stats (emoji_id, use_count)
            VALUES ($1, 1)
            ON CONFLICT (emoji_id) DO UPDATE SET use_count = stats.use_count + 1
            """,
            f"cache_{stat_type}",
        )
