"""Healthchecks heartbeat (0008.11c): health window, success-only tracking, pings, no key."""

from __future__ import annotations

import asyncio
import time
from typing import Any, cast

import aiohttp
import pytest
from structlog.testing import capture_logs

from tezemoji.infrastructure.observability import heartbeat as hb
from tezemoji.presentation.bot.last_success import TrackLastSuccess


class FakeResponse:
    def raise_for_status(self) -> None:
        return None

    async def __aenter__(self) -> FakeResponse:
        return self

    async def __aexit__(self, *exc: object) -> bool:
        return False


class FakeSession:
    def __init__(self, urls: list[str], fail: bool = False) -> None:
        self.urls = urls
        self.fail = fail

    def get(self, url: str) -> Any:
        self.urls.append(url)
        if self.fail:
            raise aiohttp.ClientError("boom")
        return FakeResponse()

    async def __aenter__(self) -> FakeSession:
        return self

    async def __aexit__(self, *exc: object) -> bool:
        return False


def test_last_success_is_healthy_only_inside_the_window(monkeypatch: pytest.MonkeyPatch) -> None:
    last = hb.LastSuccess()
    assert last.healthy() is False
    clock = [1000.0]
    monkeypatch.setattr(time, "monotonic", lambda: clock[0])
    last.mark()
    assert last.healthy() is True
    clock[0] += hb.STALE_AFTER - 1
    assert last.healthy() is True
    clock[0] += 2
    assert last.healthy() is False


async def test_only_successful_telegram_calls_count() -> None:
    last = hb.LastSuccess()
    tracker = TrackLastSuccess(last)

    async def ok(bot: object, method: object) -> str:
        return "result"

    async def broken(bot: object, method: object) -> str:
        raise RuntimeError("telegram down")

    result: object = await tracker(cast(Any, ok), cast(Any, None), cast(Any, None))
    assert result == "result"
    assert last.healthy() is True

    fresh = hb.LastSuccess()
    with pytest.raises(RuntimeError):
        await TrackLastSuccess(fresh)(cast(Any, broken), cast(Any, None), cast(Any, None))
    assert fresh.healthy() is False


async def test_ping_url_and_failure_never_log_the_key(monkeypatch: pytest.MonkeyPatch) -> None:
    urls: list[str] = []
    session = FakeSession(urls, fail=True)
    with capture_logs() as logs:
        await hb.ping(cast(aiohttp.ClientSession, session), "SECRETKEY", "/fail")
    assert urls == ["https://hc-ping.com/SECRETKEY/tezemojibot-bot/fail?create=1"]
    assert logs
    assert logs[0]["event"] == "heartbeat_ping_failed"
    assert "SECRETKEY" not in repr(logs)


async def test_without_a_key_nothing_is_sent_and_no_session_is_opened(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def forbidden(*args: object, **kwargs: object) -> None:
        raise AssertionError("no HTTP session without a ping key")

    monkeypatch.setattr(aiohttp, "ClientSession", forbidden)
    async with hb.heartbeat("", hb.LastSuccess()):
        await asyncio.sleep(0)


async def test_with_a_key_it_pings_start_then_fail_while_unhealthy(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    urls: list[str] = []
    monkeypatch.setattr(aiohttp, "ClientSession", lambda **kwargs: FakeSession(urls))
    monkeypatch.setattr(hb, "INTERVAL", 0.01)

    async with hb.heartbeat("KEY", hb.LastSuccess()):
        await asyncio.sleep(0.05)

    assert urls[0] == "https://hc-ping.com/KEY/tezemojibot-bot/start?create=1"
    assert "https://hc-ping.com/KEY/tezemojibot-bot/fail?create=1" in urls
