from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest


@pytest.mark.asyncio
async def test_get_cached_file_redis_hit():
    """Redis cache hit should return value without touching DB."""
    with patch("tezemoji.config.settings.redis_client") as mock_redis:
        mock_redis.get = AsyncMock(return_value="file_id_from_redis")
        mock_redis.setex = AsyncMock()

        with patch("tezemoji.infrastructure.db.database.log_cache_stat", AsyncMock()):
            import tezemoji.infrastructure.db.database as db

            result = await db.get_cached_file("emoji_123", "gif")

        assert result == "file_id_from_redis"


@pytest.mark.asyncio
async def test_get_cached_file_miss():
    """Cache miss should return None and log the miss."""
    mock_pool = MagicMock()
    mock_conn = AsyncMock()
    mock_conn.fetchrow = AsyncMock(return_value=None)
    mock_pool.acquire.return_value.__aenter__ = AsyncMock(return_value=mock_conn)
    mock_pool.acquire.return_value.__aexit__ = AsyncMock(return_value=False)

    with (
        patch("tezemoji.config.settings.redis_client") as mock_redis,
        patch("tezemoji.infrastructure.db.core.get_pool", return_value=mock_pool),
        patch("tezemoji.infrastructure.db.database.log_cache_stat", AsyncMock()) as mock_stat,
    ):
        mock_redis.get = AsyncMock(return_value=None)

        import tezemoji.infrastructure.db.database as db

        result = await db.get_cached_file("unknown_emoji", "gif")

    assert result is None
    mock_stat.assert_called_with("misses")


@pytest.mark.asyncio
async def test_save_to_cache_writes_both_layers():
    """save_to_cache should write to both DB and Redis."""
    mock_pool = MagicMock()
    mock_conn = AsyncMock()
    mock_conn.execute = AsyncMock()
    mock_pool.acquire.return_value.__aenter__ = AsyncMock(return_value=mock_conn)
    mock_pool.acquire.return_value.__aexit__ = AsyncMock(return_value=False)

    with (
        patch("tezemoji.config.settings.redis_client") as mock_redis,
        patch("tezemoji.infrastructure.db.core.get_pool", return_value=mock_pool),
    ):
        mock_redis.setex = AsyncMock()

        import tezemoji.infrastructure.db.database as db

        await db.save_to_cache("emoji_abc", "mp4", "tg_file_id_xyz")

    mock_conn.execute.assert_called_once()
    mock_redis.setex.assert_called_once()


@pytest.mark.asyncio
async def test_log_cache_stat_inserts_correct_key():
    """log_cache_stat should use 'cache_hits' / 'cache_misses' as key."""
    mock_pool = MagicMock()
    mock_conn = AsyncMock()
    mock_conn.execute = AsyncMock()
    mock_pool.acquire.return_value.__aenter__ = AsyncMock(return_value=mock_conn)
    mock_pool.acquire.return_value.__aexit__ = AsyncMock(return_value=False)

    with patch("tezemoji.infrastructure.db.core.get_pool", return_value=mock_pool):
        import tezemoji.infrastructure.db.database as db

        await db.log_cache_stat("hits")

    call_args = mock_conn.execute.call_args
    assert "cache_hits" in str(call_args)


@pytest.mark.asyncio
async def test_user_exists_returns_bool():
    """user_exists should return True/False based on DB row."""
    mock_pool = MagicMock()
    mock_conn = AsyncMock()
    mock_pool.acquire.return_value.__aenter__ = AsyncMock(return_value=mock_conn)
    mock_pool.acquire.return_value.__aexit__ = AsyncMock(return_value=False)

    with patch("tezemoji.infrastructure.db.core.get_pool", return_value=mock_pool):
        mock_conn.fetchrow = AsyncMock(return_value={"1": 1})
        import tezemoji.infrastructure.db.database as db

        assert await db.user_exists(999) is True

        mock_conn.fetchrow = AsyncMock(return_value=None)
        assert await db.user_exists(000) is False
