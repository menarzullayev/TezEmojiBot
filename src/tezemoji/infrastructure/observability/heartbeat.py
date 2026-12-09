"""Healthchecks.io heartbeat (decision 0008.11c).

Pings `/start` at startup, then every minute: a plain ping while healthy, `/fail` when not.
Adapted from bot-migrate's heartbeat. Without a ping key nothing is sent and no HTTP session
is opened. The ping URL holds the key, so only the error type is logged, never the URL.
"""

from __future__ import annotations

import asyncio
import contextlib
import time
from collections.abc import AsyncIterator

import aiohttp
import structlog

logger = structlog.get_logger(__name__)

SLUG = "tezemojibot-bot"
INTERVAL = 60.0
STALE_AFTER = 300.0


class LastSuccess:
    """When the last Telegram API call succeeded (monotonic clock)."""

    def __init__(self) -> None:
        self._at: float | None = None

    def mark(self) -> None:
        self._at = time.monotonic()

    def healthy(self) -> bool:
        return self._at is not None and time.monotonic() - self._at < STALE_AFTER


async def ping(session: aiohttp.ClientSession, key: str, signal: str = "") -> None:
    url = f"https://hc-ping.com/{key}/{SLUG}{signal}?create=1"
    try:
        async with session.get(url) as response:
            response.raise_for_status()
    except (aiohttp.ClientError, TimeoutError) as error:
        logger.warning(
            "heartbeat_ping_failed", signal=signal or "ok", error_type=type(error).__name__
        )


async def beat_forever(session: aiohttp.ClientSession, key: str, last: LastSuccess) -> None:
    while True:
        await asyncio.sleep(INTERVAL)
        await ping(session, key, "" if last.healthy() else "/fail")


@contextlib.asynccontextmanager
async def heartbeat(key: str, last: LastSuccess) -> AsyncIterator[None]:
    if not key:
        yield
        return
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=10)) as session:
        await ping(session, key, "/start")
        task = asyncio.create_task(beat_forever(session, key, last))
        try:
            yield
        finally:
            task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await task
