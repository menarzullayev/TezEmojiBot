from __future__ import annotations

import time
from unittest.mock import AsyncMock, patch

import pytest

from tezemoji.infrastructure.resilience.throttling import check_throttle, init_user_throttle


@pytest.mark.asyncio
async def test_init_user_throttle_success():
    redis = AsyncMock()
    user_id = 123
    capacity = 10
    
    await init_user_throttle(user_id, capacity, redis=redis)
    
    key = f"throttle:{user_id}"
    redis.setex.assert_called_once()
    args = redis.setex.call_args[0]
    assert args[0] == key
    assert args[1] == 86400
    assert args[2].startswith("10:")

@pytest.mark.asyncio
async def test_init_user_throttle_error_logged():
    redis = AsyncMock()
    redis.setex.side_effect = Exception("Redis error")
    
    # Should not raise
    await init_user_throttle(456, redis=redis)

@pytest.mark.asyncio
async def test_check_throttle_calls_eval():
    redis = AsyncMock()
    redis.eval.return_value = 1
    user_id = 789
    
    allowed = await check_throttle(user_id, redis=redis)
    
    assert allowed is True
    redis.eval.assert_awaited_once()
    # Check if first arg is the script
    assert "local key = KEYS[1]" in redis.eval.call_args[0][0]

@pytest.mark.asyncio
async def test_check_throttle_fails_when_eval_returns_0():
    redis = AsyncMock()
    redis.eval.return_value = 0
    user_id = 111
    
    allowed = await check_throttle(user_id, redis=redis)
    
    assert allowed is False
    redis.eval.assert_awaited_once()

@pytest.mark.asyncio
async def test_check_throttle_redis_error_fails_open():
    redis = AsyncMock()
    redis.eval.side_effect = Exception("Redis connection lost")
    
    allowed = await check_throttle(444, redis=redis)
    
    assert allowed is True # Fails open
