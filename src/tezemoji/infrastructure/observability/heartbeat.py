"""Healthchecks.io heartbeat (decision 0008.11c).

At startup `/start`. Then once a minute: an optional pulse (the bot's `getMe`, which refreshes the
Telegram timestamp), the readiness check, and one ping: plain while ready, `/fail` when not.
Without a ping key nothing is sent and no HTTP session is opened. The URL holds the key, so only
the slug, the signal and the error type are logged.
"""

from __future__ import annotations

import asyncio
import contextlib
from collections.abc import Awaitable, Callable

import aiohttp
import structlog

logger = structlog.get_logger(__name__)

BASE_URL = "https://hc-ping.com"
INTERVAL_S = 60.0
SLUG_BOT = "tezemojibot-bot"
SLUG_WORKER = "tezemojibot-worker"

Check = Callable[[], Awaitable[bool]]
Pulse = Callable[[], Awaitable[None]]


def ping_url(key: str, slug: str, signal: str = "") -> str:
    return f"{BASE_URL}/{key}/{slug}{signal}?create=1"


async def _send(session: aiohttp.ClientSession, key: str, slug: str, signal: str) -> None:
    try:
        async with session.get(ping_url(key, slug, signal)) as response:
            response.raise_for_status()
    except (aiohttp.ClientError, TimeoutError) as error:
        logger.warning(
            "heartbeat_ping_failed",
            slug=slug,
            signal=signal or "ok",
            error_type=type(error).__name__,
        )


async def tick(
    session: aiohttp.ClientSession,
    key: str,
    slug: str,
    *,
    is_ready: Check,
    pulse: Pulse | None = None,
) -> bool:
    """One minute: pulse (if any), readiness, then the ping. Returns the readiness it reported."""
    if pulse is not None:
        try:
            await pulse()
        except Exception as error:  # a failed pulse leaves the Telegram timestamp stale
            logger.warning("heartbeat_pulse_failed", slug=slug, error_type=type(error).__name__)
    ready = await is_ready()
    await _send(session, key, slug, "" if ready else "/fail")
    return ready


async def _run(key: str, slug: str, is_ready: Check, pulse: Pulse | None) -> None:
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=10)) as session:
        await _send(session, key, slug, "/start")
        while True:
            await asyncio.sleep(INTERVAL_S)
            await tick(session, key, slug, is_ready=is_ready, pulse=pulse)


def start_heartbeat(
    key: str, slug: str, *, is_ready: Check, pulse: Pulse | None = None
) -> asyncio.Task[None] | None:
    """Start the heartbeat task, or return None when there is no ping key."""
    if not key:
        return None
    return asyncio.create_task(_run(key, slug, is_ready, pulse))


async def stop_heartbeat(task: asyncio.Task[None] | None) -> None:
    if task is None:
        return
    task.cancel()
    with contextlib.suppress(asyncio.CancelledError):
        await task
