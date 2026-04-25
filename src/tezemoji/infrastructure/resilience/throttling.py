from __future__ import annotations

import time
from typing import Any

from loguru import logger
from tezemoji.config import settings as config

# Lua script for atomic token bucket rate limiting
THROTTLE_LUA = """
local key = KEYS[1]
local rate = tonumber(ARGV[1])
local capacity = tonumber(ARGV[2])
local now = tonumber(ARGV[3])
local requested = tonumber(ARGV[4] or 1)

local data = redis.call('GET', key)
local tokens, last_refill

if not data then
    tokens = capacity
    last_refill = now
else
    local i = string.find(data, ":")
    if i then
        tokens = tonumber(string.sub(data, 1, i-1))
        last_refill = tonumber(string.sub(data, i+1))
    else
        tokens = capacity
        last_refill = now
    end
end

local passed = now - last_refill
local new_tokens = math.min(capacity, tokens + (passed * rate))

if new_tokens >= requested then
    redis.call('SETEX', key, 86400, (new_tokens - requested) .. ":" .. now)
    return 1
else
    return 0
end
"""

async def init_user_throttle(user_id: int, capacity: int = 10, redis: Any = None) -> None:
    """Initialize a token bucket for the user in Redis."""
    redis_client = redis or config.redis_client
    key = f"throttle:{user_id}"
    try:
        now = time.time()
        await redis_client.setex(key, 86400, f"{capacity}:{now}")
        logger.debug("🛡 Throttling initialized for user_id={}", user_id)
    except Exception as e:
        logger.error("Failed to init throttle for user {}: {}", user_id, e)

async def check_throttle(
    user_id: int, 
    rate: float = 0.5, 
    capacity: int = 10, 
    redis: Any = None
) -> bool:
    """
    Atomic check if the user is allowed to send a message using a Lua script.
    
    Returns True if allowed, False if throttled.
    """
    redis_client = redis or config.redis_client
    key = f"throttle:{user_id}"
    try:
        now = time.time()
        # eval(script, num_keys, *keys, *args)
        result = await redis_client.eval(THROTTLE_LUA, 1, key, rate, capacity, now, 1)
        return bool(result)
    except Exception as e:
        logger.error("Throttling check error for user {}: {}", user_id, e)
        return True  # Fail open
