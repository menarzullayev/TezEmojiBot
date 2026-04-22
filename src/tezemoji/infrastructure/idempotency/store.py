"""Idempotency store — prevent duplicate Celery task dispatch via Redis."""

from __future__ import annotations

import hashlib

from loguru import logger
from redis.asyncio import Redis

_TTL = 86_400  # 24h — window within which same request is considered duplicate

_STATE_PROCESSING = "processing"
_STATE_DONE = "done"


def make_key(user_id: int, sticker_id: str, fmt: str) -> str:
    """Deterministic Redis key: idem:{sha8(user_id:sticker_id:fmt)}"""
    raw = f"{user_id}:{sticker_id}:{fmt}"
    digest = hashlib.sha256(raw.encode()).hexdigest()[:16]
    return f"idem:{digest}"


async def check_and_reserve(redis: Redis, key: str) -> bool:
    """
    Atomically reserve the key.
    Returns True  → first request, caller must dispatch task.
    Returns False → duplicate within TTL window, caller must skip.
    """
    acquired = await redis.set(key, _STATE_PROCESSING, ex=_TTL, nx=True)
    if not acquired:
        state = await redis.get(key)
        logger.info("Idempotency hit (key={}), state={}", key, state)
    return bool(acquired)


async def mark_done(redis: Redis, key: str) -> None:
    """Update state to done; keep TTL for further duplicate checks."""
    try:
        await redis.set(key, _STATE_DONE, ex=_TTL)
    except Exception as exc:
        logger.warning("Idempotency mark_done failed (key={}): {}", key, exc)


async def get_state(redis: Redis, key: str) -> str | None:
    """Return current state or None if key absent."""
    val = await redis.get(key)
    return val if isinstance(val, str) else (val.decode() if val else None)
