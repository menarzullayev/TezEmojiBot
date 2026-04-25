from __future__ import annotations

import asyncio
import contextvars
import time
from collections.abc import Callable, Coroutine
from typing import Optional, Any

from loguru import logger
from redis.asyncio import Redis

# Context variable to hold the Redis client for the current task/loop
_worker_redis_cv: contextvars.ContextVar[Redis] = contextvars.ContextVar("_worker_redis_cv")


def get_current_worker_redis() -> Optional[Redis]:
    """Return the Redis client for the current worker task, if any."""
    try:
        return _worker_redis_cv.get()
    except LookupError:
        return None


async def get_worker_redis() -> Redis:
    """
    Create a new Redis client for the current event loop.
    """
    from tezemoji.config import settings as config
    return Redis(
        host=config.REDIS_HOST,
        port=config.REDIS_PORT,
        db=config.REDIS_DB,
        password=config.REDIS_PASSWORD,
        decode_responses=True,
        socket_timeout=5.0,
        socket_connect_timeout=5.0,
    )


def run_async_task(coro_func: Callable[..., Coroutine[Any, Any, Any]], *args, **kwargs) -> Any:
    """
    Central runner for Celery tasks.
    Manages resource lifecycle and sets task-local Redis client in ContextVar.
    """
    from tezemoji.infrastructure.db.core import close_db, init_db

    async def _wrapper():
        t0 = time.monotonic()
        
        # 1. Initialize Database
        try:
            await init_db()
        except Exception as e:
            logger.error("WORKER_INIT_FAILURE: Database initialization failed: {}", e)
            raise

        # 2. Create loop-bound Redis client
        try:
            redis = await get_worker_redis()
        except Exception as e:
            logger.error("WORKER_INIT_FAILURE: Redis client creation failed: {}", e)
            await close_db()
            raise
        
        # 3. Set the client in the context variable
        token = _worker_redis_cv.set(redis)
        try:
            # 4. Execute the actual task coroutine
            return await coro_func(redis, *args, **kwargs)
        except Exception as e:
            if "Event loop is closed" in str(e):
                logger.error("CRITICAL_LOOP_ERROR: Event loop closed unexpectedly during task: {}", e)
            raise
        finally:
            # 5. Resource Cleanup in strict reverse order
            
            # Remove from ContextVar first to prevent any post-task code from using the closing client
            _worker_redis_cv.reset(token)
            
            # Close Redis
            try:
                await redis.aclose()
            except Exception as re:
                logger.error("WORKER_CLEANUP_FAILURE: Failed to close worker Redis client: {}", re)
            
            # Close Database
            try:
                await close_db()
            except Exception as de:
                logger.error("WORKER_CLEANUP_FAILURE: Failed to close database: {}", de)
                
            logger.debug("Task resources cleaned up in {:.3f}s", time.monotonic() - t0)

    try:
        return asyncio.run(_wrapper())
    except Exception as e:
        logger.error("WORKER_RUNTIME_EXCEPTION: Task runner failed: {}", e)
        raise
