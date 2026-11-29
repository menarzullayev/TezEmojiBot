from __future__ import annotations

"""Idempotency store — prevent duplicate Celery task dispatch via Redis."""


import hashlib
from typing import Any, Optional

import structlog

logger = structlog.get_logger(__name__)

_TTL = 86_400  # 24h — window within which same request is considered duplicate

_STATE_PROCESSING = "processing"
_STATE_DONE = "done"


def make_key(user_id: int, sticker_id: str, fmt: str) -> str:
    """Deterministic Redis key: idem:{sha8(user_id:sticker_id:fmt)}"""
    raw = f"{user_id}:{sticker_id}:{fmt}"
    digest = hashlib.sha256(raw.encode()).hexdigest()[:16]
    return f"idem:{digest}"


async def check_and_reserve(redis: Any, key: str) -> bool:
    """
    Atomically reserve the key.
    Returns True  → first request, caller must dispatch task.
    Returns False → duplicate within TTL window, caller must skip.
    """
    acquired = await redis.set(key, _STATE_PROCESSING, ex=_TTL, nx=True)
    if not acquired:
        state = await redis.get(key)
        logger.info("idempotency_hit", key=key, state=state)
    return bool(acquired)


async def mark_done(redis: Any, key: str) -> None:
    """Update state to done; keep TTL for further duplicate checks."""
    try:
        await redis.set(key, _STATE_DONE, ex=_TTL)
    except Exception as exc:
        logger.warning("idempotency_mark_done_failed", key=key, error=str(exc))


async def get_state(redis: Any, key: str) -> Optional[str]:
    """Return current state or None if key absent."""
    val = await redis.get(key)
    return val if isinstance(val, str) else (val.decode() if val else None)
