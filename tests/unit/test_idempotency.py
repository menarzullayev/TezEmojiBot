"""Idempotency store unit tests."""

from __future__ import annotations

from unittest.mock import AsyncMock

import pytest

from tezemoji.infrastructure.idempotency.store import (
    check_and_reserve,
    get_state,
    make_key,
    mark_done,
)


class TestMakeKey:
    def test_deterministic(self):
        assert make_key(1, "abc", "gif") == make_key(1, "abc", "gif")

    def test_different_user(self):
        assert make_key(1, "abc", "gif") != make_key(2, "abc", "gif")

    def test_different_sticker(self):
        assert make_key(1, "abc", "gif") != make_key(1, "xyz", "gif")

    def test_different_format(self):
        assert make_key(1, "abc", "gif") != make_key(1, "abc", "webp")

    def test_prefix(self):
        assert make_key(1, "abc", "gif").startswith("idem:")

    def test_length_stable(self):
        k = make_key(999999, "aaabbbccc", "zip")
        assert len(k) == len("idem:") + 16


class TestCheckAndReserve:
    @pytest.mark.asyncio
    async def test_first_call_returns_true(self):
        redis = AsyncMock()
        redis.set = AsyncMock(return_value=True)  # SET NX succeeds
        result = await check_and_reserve(redis, "idem:abc123")
        assert result is True
        redis.set.assert_awaited_once_with("idem:abc123", "processing", ex=86400, nx=True)

    @pytest.mark.asyncio
    async def test_duplicate_call_returns_false(self):
        redis = AsyncMock()
        redis.set = AsyncMock(return_value=None)  # SET NX fails → key exists
        redis.get = AsyncMock(return_value="processing")
        result = await check_and_reserve(redis, "idem:abc123")
        assert result is False

    @pytest.mark.asyncio
    async def test_done_state_also_returns_false(self):
        redis = AsyncMock()
        redis.set = AsyncMock(return_value=None)
        redis.get = AsyncMock(return_value="done")
        result = await check_and_reserve(redis, "idem:abc123")
        assert result is False


class TestMarkDone:
    @pytest.mark.asyncio
    async def test_sets_done_state(self):
        redis = AsyncMock()
        await mark_done(redis, "idem:abc123")
        redis.set.assert_awaited_once_with("idem:abc123", "done", ex=86400)

    @pytest.mark.asyncio
    async def test_silently_handles_redis_error(self):
        redis = AsyncMock()
        redis.set = AsyncMock(side_effect=Exception("redis down"))
        await mark_done(redis, "idem:abc123")  # must not raise


class TestGetState:
    @pytest.mark.asyncio
    async def test_returns_state_string(self):
        redis = AsyncMock()
        redis.get = AsyncMock(return_value="processing")
        assert await get_state(redis, "idem:x") == "processing"

    @pytest.mark.asyncio
    async def test_returns_none_when_absent(self):
        redis = AsyncMock()
        redis.get = AsyncMock(return_value=None)
        assert await get_state(redis, "idem:x") is None

    @pytest.mark.asyncio
    async def test_decodes_bytes(self):
        redis = AsyncMock()
        redis.get = AsyncMock(return_value=b"done")
        assert await get_state(redis, "idem:x") == "done"


class TestIdempotencyFlow:
    @pytest.mark.asyncio
    async def test_full_lifecycle(self):
        """reserve → processing → mark_done → duplicate blocked."""
        redis = AsyncMock()
        call_count = 0

        async def mock_set(key, val, **kwargs):
            nonlocal call_count
            call_count += 1
            if call_count == 1:
                return True   # first reserve succeeds
            return True       # mark_done also succeeds

        async def mock_set_nx_fail(key, val, **kwargs):
            return None  # NX fails (key exists after reserve)

        redis.set = mock_set
        key = make_key(42, "sticker123", "gif")

        # First request: reserve
        result1 = await check_and_reserve(redis, key)
        assert result1 is True

        # Simulate duplicate (key now exists)
        redis.set = mock_set_nx_fail
        redis.get = AsyncMock(return_value="processing")
        result2 = await check_and_reserve(redis, key)
        assert result2 is False

        # Task completes
        redis.set = mock_set
        await mark_done(redis, key)

        # Another duplicate after completion
        redis.set = mock_set_nx_fail
        redis.get = AsyncMock(return_value="done")
        result3 = await check_and_reserve(redis, key)
        assert result3 is False
