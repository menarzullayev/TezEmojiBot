from __future__ import annotations

import contextvars

import structlog
from redis.asyncio import Redis

logger = structlog.get_logger(__name__)

# Redis client bound to the arq worker's event loop (see arq_worker._startup)
_worker_redis_cv: contextvars.ContextVar[Redis] = contextvars.ContextVar("_worker_redis_cv")


def get_current_worker_redis() -> Redis | None:
    """Return the Redis client bound to the current worker, if any."""
    try:
        return _worker_redis_cv.get()
    except LookupError:
        return None


def bind_worker_redis(redis: Redis) -> None:
    """Bind the worker's Redis client. Job tasks created after this inherit the context."""
    _worker_redis_cv.set(redis)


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
