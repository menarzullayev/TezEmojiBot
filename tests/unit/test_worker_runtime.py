from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from redis.asyncio import Redis

from tezemoji.config.settings import RedisProxy
from tezemoji.runtime.worker_runtime import get_current_worker_redis, run_async_task


def test_run_async_task_lifecycle():
    """
    Verify that run_async_task follows the correct lifecycle:
    init_db -> create Redis -> run coro -> close Redis -> close DB.
    """
    mock_redis = AsyncMock(spec=Redis)

    with (
        patch("tezemoji.infrastructure.db.core.init_db", new_callable=AsyncMock) as mock_init_db,
        patch("tezemoji.infrastructure.db.core.close_db", new_callable=AsyncMock) as mock_close_db,
        patch(
            "tezemoji.runtime.worker_runtime.get_worker_redis", return_value=mock_redis
        ) as mock_get_redis,
    ):

        async def sample_task(redis):
            assert redis == mock_redis
            assert get_current_worker_redis() == mock_redis
            return "success"

        result = run_async_task(sample_task)

        assert result == "success"
        mock_init_db.assert_awaited_once()
        mock_get_redis.assert_awaited_once()
        mock_redis.aclose.assert_awaited_once()
        mock_close_db.assert_awaited_once()

        # Verify ContextVar is reset
        assert get_current_worker_redis() is None


def test_run_async_task_exception_cleanup():
    """
    Verify that resources are still cleaned up if the task fails.
    """
    mock_redis = AsyncMock(spec=Redis)

    with (
        patch("tezemoji.infrastructure.db.core.init_db", new_callable=AsyncMock),
        patch("tezemoji.infrastructure.db.core.close_db", new_callable=AsyncMock) as mock_close_db,
        patch("tezemoji.runtime.worker_runtime.get_worker_redis", return_value=mock_redis),
    ):

        async def failing_task(redis):
            raise ValueError("Task failed")

        with pytest.raises(ValueError, match="Task failed"):
            run_async_task(failing_task)

        mock_redis.aclose.assert_awaited_once()
        mock_close_db.assert_awaited_once()
        assert get_current_worker_redis() is None


def test_run_async_task_closes_db_when_redis_init_fails():
    with (
        patch("tezemoji.infrastructure.db.core.init_db", new_callable=AsyncMock) as mock_init_db,
        patch("tezemoji.infrastructure.db.core.close_db", new_callable=AsyncMock) as mock_close_db,
        patch(
            "tezemoji.runtime.worker_runtime.get_worker_redis",
            new_callable=AsyncMock,
            side_effect=RuntimeError("redis init failed"),
        ),
    ):

        async def sample_task(_redis):
            return "unreachable"

        with pytest.raises(RuntimeError, match="redis init failed"):
            run_async_task(sample_task)

    mock_init_db.assert_awaited_once()
    mock_close_db.assert_awaited_once()
    assert get_current_worker_redis() is None


def test_run_async_task_uses_fresh_redis_per_call():
    redis_one = AsyncMock(spec=Redis)
    redis_two = AsyncMock(spec=Redis)

    with (
        patch("tezemoji.infrastructure.db.core.init_db", new_callable=AsyncMock),
        patch("tezemoji.infrastructure.db.core.close_db", new_callable=AsyncMock),
        patch(
            "tezemoji.runtime.worker_runtime.get_worker_redis",
            new_callable=AsyncMock,
            side_effect=[redis_one, redis_two],
        ),
    ):

        async def sample_task(redis):
            return id(redis)

        first = run_async_task(sample_task)
        second = run_async_task(sample_task)

    assert first != second
    redis_one.aclose.assert_awaited_once()
    redis_two.aclose.assert_awaited_once()


def test_redis_proxy_routing():
    """
    Verify RedisProxy routes to task-local Redis if present, else to global.
    """
    global_redis = MagicMock(spec=Redis)
    worker_redis = MagicMock(spec=Redis)
    proxy = RedisProxy(global_redis)

    # 1. No worker context
    with patch("tezemoji.runtime.worker_runtime.get_current_worker_redis", return_value=None):
        proxy.get("key")
        global_redis.get.assert_called_with("key")

    # 2. Worker context present
    with patch(
        "tezemoji.runtime.worker_runtime.get_current_worker_redis", return_value=worker_redis
    ):
        proxy.set("key", "val")
        worker_redis.set.assert_called_with("key", "val")
        global_redis.set.assert_not_called()


def test_redis_proxy_import_safety():
    """
    Verify RedisProxy doesn't crash if worker_runtime cannot be imported.
    """
    global_redis = MagicMock(spec=Redis)
    proxy = RedisProxy(global_redis)

    with patch("builtins.__import__", side_effect=ImportError):
        # Even if import fails, it should fallback to global
        proxy.exists("key")
        global_redis.exists.assert_called_with("key")
