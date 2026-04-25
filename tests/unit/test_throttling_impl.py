from __future__ import annotations

import time
from unittest.mock import AsyncMock, MagicMock, patch
import pytest
from tezemoji.infrastructure.resilience.throttling import init_user_throttle, check_throttle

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
async def test_check_throttle_not_initialized_init_it():
    redis = AsyncMock()
    redis.get.return_value = None
    user_id = 789
    
    # Should call init_user_throttle internally
    allowed = await check_throttle(user_id, redis=redis)
    
    assert allowed is True
    redis.setex.assert_called_once() # called by init_user_throttle

@pytest.mark.asyncio
async def test_check_throttle_consume_token():
    redis = AsyncMock()
    user_id = 111
    # 10 tokens, last refill was just now
    now = time.time()
    redis.get.return_value = f"10.0:{now}"
    
    allowed = await check_throttle(user_id, redis=redis)
    
    assert allowed is True
    redis.setex.assert_called_once()
    val = redis.setex.call_args[0][2]
    tokens = float(val.split(":")[0])
    assert tokens == 9.0

@pytest.mark.asyncio
async def test_check_throttle_refill_and_consume():
    redis = AsyncMock()
    user_id = 222
    # 0 tokens, last refill was 10 seconds ago
    # rate is 0.5 tokens/sec -> 5 new tokens
    last_refill = time.time() - 10
    redis.get.return_value = f"0.0:{last_refill}"
    
    allowed = await check_throttle(user_id, rate=0.5, redis=redis)
    
    assert allowed is True
    redis.setex.assert_called_once()
    val = redis.setex.call_args[0][2]
    tokens = float(val.split(":")[0])
    # 0 + 10*0.5 = 5. Consume 1 -> 4
    assert 3.9 <= tokens <= 4.1

@pytest.mark.asyncio
async def test_check_throttle_no_tokens_fails():
    redis = AsyncMock()
    user_id = 333
    # 0 tokens, last refill was just now
    now = time.time()
    redis.get.return_value = f"0.0:{now}"
    
    allowed = await check_throttle(user_id, rate=0.5, redis=redis)
    
    assert allowed is False
    redis.setex.assert_not_called()

@pytest.mark.asyncio
async def test_check_throttle_redis_error_fails_open():
    redis = AsyncMock()
    redis.get.side_effect = Exception("Redis connection lost")
    
    allowed = await check_throttle(444, redis=redis)
    
    assert allowed is True # Fails open
