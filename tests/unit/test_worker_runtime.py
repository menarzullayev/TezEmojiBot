from __future__ import annotations

import asyncio
import contextvars
from unittest.mock import MagicMock, patch

import pytest
from redis.asyncio import Redis

from tezemoji.config.settings import RedisProxy
from tezemoji.runtime.worker_runtime import (
    bind_worker_redis,
    get_current_worker_redis,
    get_worker_redis,
)


def test_bound_worker_redis_is_visible_in_its_context():
    redis = MagicMock(spec=Redis)
    ctx = contextvars.Context()
    ctx.run(bind_worker_redis, redis)
    assert ctx.run(get_current_worker_redis) is redis


def test_unbound_worker_redis_is_none():
    """Negative: outside a worker there is no bound client, so RedisProxy falls back to global."""
    assert contextvars.Context().run(get_current_worker_redis) is None


@pytest.mark.asyncio
async def test_child_task_inherits_bound_worker_redis():
    """Job tasks are created after startup binds the client, so they must see it."""
    redis = MagicMock(spec=Redis)
    bind_worker_redis(redis)

    async def read_in_child() -> Redis | None:
        return get_current_worker_redis()

    assert await asyncio.create_task(read_in_child()) is redis


@pytest.mark.asyncio
async def test_get_worker_redis_decodes_responses():
    client = await get_worker_redis()
    try:
        assert client.connection_pool.connection_kwargs["decode_responses"] is True
    finally:
        await client.aclose()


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
