from __future__ import annotations

import asyncio
import contextvars
import time
from collections.abc import Callable, Coroutine
from typing import Any, Optional

import structlog
from redis.asyncio import Redis

logger = structlog.get_logger(__name__)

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
            logger.error("worker_db_init_failed", error=str(e))
            raise

        # 2. Create loop-bound Redis client
        try:
            redis = await get_worker_redis()
        except Exception as e:
            logger.error("worker_redis_init_failed", error=str(e))
            await close_db()
            raise
        
        # 3. Set the client in the context variable
        token = _worker_redis_cv.set(redis)
        try:
            # 4. Execute the actual task coroutine
            return await coro_func(redis, *args, **kwargs)
        except Exception as e:
            if "Event loop is closed" in str(e):
                logger.error("worker_event_loop_closed", error=str(e))
            raise
        finally:
            # 5. Resource Cleanup in strict reverse order
            
            # Remove from ContextVar first to prevent any post-task code from using the closing client
            _worker_redis_cv.reset(token)
            
            # Close Redis
            try:
                await redis.aclose()
            except Exception as re:
                logger.error("worker_redis_close_failed", error=re)
            
            # Close Database
            try:
                await close_db()
            except Exception as de:
                logger.error("worker_db_close_failed", error=de)
                
            logger.debug(
                "worker_task_cleanup_done",
                duration_s=format(time.monotonic() - t0, ".3f"),
            )

    try:
        return asyncio.run(_wrapper())
    except Exception as e:
        logger.error("worker_task_runner_failed", error=str(e))
        raise
