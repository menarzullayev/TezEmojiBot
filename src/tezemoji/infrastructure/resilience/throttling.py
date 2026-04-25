from __future__ import annotations

import time
from loguru import logger
from typing import Any
from redis.asyncio import Redis

from tezemoji.config import settings as config


async def init_user_throttle(user_id: int, capacity: int = 10, redis: Any = None) -> None:
    """
    Initialize a token bucket for the user in Redis.
    This prepares the defense layer early during onboarding.
    
    Capacity: 10 tokens (maximum burst of messages).
    TTL: 24 hours of inactivity.
    """
    redis_client = redis or config.redis_client
    key = f"throttle:{user_id}"
    
    try:
        now = time.time()
        # Format: "current_tokens:last_refill_timestamp"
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
    Check if the user is allowed to send a message (consume 1 token).
    
    Rate: 0.5 tokens per second (1 message every 2 seconds after burst).
    Capacity: 10 tokens (max burst).
    
    Returns True if allowed, False if throttled.
    """
    redis_client = redis or config.redis_client
    key = f"throttle:{user_id}"
    
    try:
        data = await redis_client.get(key)
        now = time.time()
        
        if not data:
            # Fallback if not initialized early
            await init_user_throttle(user_id, capacity, redis_client)
            return True
            
        tokens_str, last_refill_str = data.split(":")
        tokens = float(tokens_str)
        last_refill = float(last_refill_str)
        
        # Calculate refill
        passed = now - last_refill
        new_tokens = min(capacity, tokens + (passed * rate))
        
        if new_tokens >= 1:
            # Consume 1 token
            await redis_client.setex(key, 86400, f"{new_tokens - 1}:{now}")
            return True
        
        return False
    except Exception as e:
        logger.error("Throttling check error for user {}: {}", user_id, e)
        return True  # Fail open to prevent blocking users on Redis errors
