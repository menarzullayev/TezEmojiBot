from __future__ import annotations

"""Integration tests for Redis + PostgreSQL dual-layer cache flow."""
from unittest.mock import AsyncMock, MagicMock, patch

import pytest


def _pool_with_conn(fetchrow=None, execute=None):
    pool = MagicMock()
    conn = AsyncMock()
    conn.fetchrow = AsyncMock(return_value=fetchrow)
    conn.execute = AsyncMock(return_value=execute)
    pool.acquire.return_value.__aenter__ = AsyncMock(return_value=conn)
    pool.acquire.return_value.__aexit__ = AsyncMock(return_value=False)
    return pool, conn


# ─── Redis hit ───────────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_cache_redis_hit_skips_db():
    """Redis cache hit should return immediately without touching the DB."""
    pool, conn = _pool_with_conn()
    with (
        patch("tezemoji.infrastructure.db.core.get_pool", return_value=pool),
        patch("tezemoji.config.settings.redis_client") as mock_redis,
    ):
        mock_redis.get = AsyncMock(return_value="redis_file_id")

        from tezemoji.infrastructure.db.repositories.cache_repository import get_cached_file

        file_id, source = await get_cached_file("e1", "gif")

    assert file_id == "redis_file_id"
    assert source == "redis"
    conn.fetchrow.assert_not_called()


# ─── Redis miss → DB hit ─────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_cache_redis_miss_falls_back_to_db():
    """Redis miss should query DB and re-populate Redis."""
    pool, conn = _pool_with_conn(fetchrow={"file_id": "db_file_id"})
    with (
        patch("tezemoji.infrastructure.db.core.get_pool", return_value=pool),
        patch("tezemoji.config.settings.redis_client") as mock_redis,
    ):
        mock_redis.get = AsyncMock(return_value=None)
        mock_redis.setex = AsyncMock()

        from tezemoji.infrastructure.db.repositories.cache_repository import get_cached_file

        file_id, source = await get_cached_file("e1", "gif")

    assert file_id == "db_file_id"
    assert source == "db"
    conn.fetchrow.assert_called_once()
    mock_redis.setex.assert_called_once()


# ─── Complete miss ───────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_cache_complete_miss_returns_none():
    """Both Redis and DB miss should return (None, 'miss')."""
    pool, conn = _pool_with_conn(fetchrow=None)
    with (
        patch("tezemoji.infrastructure.db.core.get_pool", return_value=pool),
        patch("tezemoji.config.settings.redis_client") as mock_redis,
    ):
        mock_redis.get = AsyncMock(return_value=None)

        from tezemoji.infrastructure.db.repositories.cache_repository import get_cached_file

        file_id, source = await get_cached_file("unknown", "gif")

    assert file_id is None
    assert source == "miss"


# ─── Save to both layers ─────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_cache_save_writes_db_then_redis():
    """save_cached_file should INSERT to DB and SETEX to Redis."""
    pool, conn = _pool_with_conn()
    with (
        patch("tezemoji.infrastructure.db.core.get_pool", return_value=pool),
        patch("tezemoji.config.settings.redis_client") as mock_redis,
    ):
        mock_redis.setex = AsyncMock()

        from tezemoji.infrastructure.db.repositories.cache_repository import save_cached_file

        await save_cached_file("emoji_save", "mp4", "file_id_xyz")

    conn.execute.assert_called_once()
    sql = conn.execute.call_args[0][0]
    assert "cached_files" in sql
    assert "ON CONFLICT" in sql
    mock_redis.setex.assert_called_once()
    key, ttl, val = mock_redis.setex.call_args[0]
    assert key == "cache:emoji_save:mp4"
    assert val == "file_id_xyz"


# ─── Redis key format ────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_cache_key_format():
    """Redis key must follow 'cache:{emoji_id}:{format}' pattern exactly."""
    pool, _ = _pool_with_conn(fetchrow=None)
    with (
        patch("tezemoji.infrastructure.db.core.get_pool", return_value=pool),
        patch("tezemoji.config.settings.redis_client") as mock_redis,
    ):
        mock_redis.get = AsyncMock(return_value=None)

        from tezemoji.infrastructure.db.repositories.cache_repository import get_cached_file

        await get_cached_file("emoji_xyz", "webp")

    assert mock_redis.get.call_args[0][0] == "cache:emoji_xyz:webp"


# ─── Redis error resilience ──────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_cache_redis_error_falls_back_to_db():
    """Redis exception during GET should NOT crash — falls back to DB."""
    pool, conn = _pool_with_conn(fetchrow={"file_id": "db_fallback"})
    with (
        patch("tezemoji.infrastructure.db.core.get_pool", return_value=pool),
        patch("tezemoji.config.settings.redis_client") as mock_redis,
    ):
        mock_redis.get = AsyncMock(side_effect=Exception("Redis unavailable"))
        mock_redis.setex = AsyncMock()

        from tezemoji.infrastructure.db.repositories.cache_repository import get_cached_file

        file_id, source = await get_cached_file("e3", "gif")

    assert file_id == "db_fallback"
    assert source == "db"


# ─── Delete from both layers ─────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_cache_delete_removes_from_db_and_redis():
    """delete_cached_file should DELETE from DB and Redis by exact key."""
    pool, conn = _pool_with_conn()
    with (
        patch("tezemoji.infrastructure.db.core.get_pool", return_value=pool),
        patch("tezemoji.config.settings.redis_client") as mock_redis,
    ):
        mock_redis.delete = AsyncMock()

        from tezemoji.infrastructure.db.repositories.cache_repository import delete_cached_file

        await delete_cached_file("e4", "gif")

    conn.execute.assert_called_once()
    assert "DELETE FROM cached_files" in conn.execute.call_args[0][0]
    mock_redis.delete.assert_called_once_with("cache:e4:gif")


# ─── log_cache_stat key naming ───────────────────────────────────────────────


@pytest.mark.asyncio
async def test_log_cache_stat_prefixes_key():
    """log_cache_stat should store 'cache_hits' and 'cache_misses' keys."""
    pool, conn = _pool_with_conn()
    with patch("tezemoji.infrastructure.db.core.get_pool", return_value=pool):
        from tezemoji.infrastructure.db.repositories.cache_repository import log_cache_stat

        await log_cache_stat("hits")
        await log_cache_stat("misses")

    assert conn.execute.call_count == 2
    assert "cache_hits" in str(conn.execute.call_args_list[0])
    assert "cache_misses" in str(conn.execute.call_args_list[1])


# ─── clear_cache dual-layer ──────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_clear_cache_wipes_db_and_redis_keys():
    """clear_cache should DELETE all rows and remove all Redis cache:* keys."""
    pool, conn = _pool_with_conn()
    with (
        patch("tezemoji.infrastructure.db.core.get_pool", return_value=pool),
        patch("tezemoji.config.settings.redis_client") as mock_redis,
    ):
        mock_redis.keys = AsyncMock(return_value=["cache:a:gif", "cache:b:mp4"])
        mock_redis.delete = AsyncMock()

        from tezemoji.infrastructure.db.repositories.cache_repository import clear_cache

        await clear_cache()

    conn.execute.assert_called_once()
    assert "DELETE FROM cached_files" in conn.execute.call_args[0][0]
    mock_redis.delete.assert_called_once_with("cache:a:gif", "cache:b:mp4")


@pytest.mark.asyncio
async def test_clear_cache_skips_redis_delete_when_empty():
    """clear_cache should not call delete when there are no Redis cache keys."""
    pool, _ = _pool_with_conn()
    with (
        patch("tezemoji.infrastructure.db.core.get_pool", return_value=pool),
        patch("tezemoji.config.settings.redis_client") as mock_redis,
    ):
        mock_redis.keys = AsyncMock(return_value=[])
        mock_redis.delete = AsyncMock()

        from tezemoji.infrastructure.db.repositories.cache_repository import clear_cache

        await clear_cache()

    mock_redis.delete.assert_not_called()
