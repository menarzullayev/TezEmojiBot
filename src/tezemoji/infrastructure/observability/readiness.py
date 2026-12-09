"""One readiness check for /health, /ready, /metrics and the heartbeat (decision 0008.11c).

Ready means: the database answers `SELECT 1` and Redis answers `PING`, both within a short timeout,
and, for a process that talks to Telegram, the last successful Telegram call is under
STALE_AFTER_S seconds old. The heartbeat's minute tick makes that call (`getMe`), so a webhook bot
with no users for hours stays ready.
"""

from __future__ import annotations

import asyncio
import time
from dataclasses import dataclass

import structlog
from redis.asyncio import Redis

from tezemoji.config import settings as config
from tezemoji.infrastructure.db.core import get_pool

logger = structlog.get_logger(__name__)

STALE_AFTER_S = 300.0
CHECK_TIMEOUT_S = 2.0


class TelegramHealth:
    """Monotonic time of the last successful Telegram call."""

    def __init__(self) -> None:
        self._at: float | None = None

    def mark(self) -> None:
        self._at = time.monotonic()

    def healthy(self) -> bool:
        return self._at is not None and time.monotonic() - self._at < STALE_AFTER_S


TELEGRAM = TelegramHealth()


async def check_db() -> bool:
    pool = get_pool()
    if pool is None:
        return False
    try:
        async with asyncio.timeout(CHECK_TIMEOUT_S), pool.acquire() as conn:
            await conn.fetchval("SELECT 1")
    except Exception as error:  # a probe reports the failure, it does not raise
        logger.warning("readiness_db_failed", error_type=type(error).__name__)
        return False
    return True


async def check_redis(client: Redis | None = None) -> bool:
    # The bot checks the shared client; the worker passes the client it binds itself.
    target = client if client is not None else config.redis_client
    try:
        async with asyncio.timeout(CHECK_TIMEOUT_S):
            await target.ping()
    except Exception as error:
        logger.warning("readiness_redis_failed", error_type=type(error).__name__)
        return False
    return True


@dataclass(frozen=True)
class Readiness:
    db: bool
    redis: bool
    telegram: bool | None  # None: this process does not talk to Telegram

    @property
    def ready(self) -> bool:
        return self.db and self.redis and self.telegram is not False


async def readiness(*, telegram: bool, redis: Redis | None = None) -> Readiness:
    db = await check_db()
    redis_ok = await check_redis(redis)
    return Readiness(db=db, redis=redis_ok, telegram=TELEGRAM.healthy() if telegram else None)
