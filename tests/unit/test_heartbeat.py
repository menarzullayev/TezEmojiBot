"""Healthchecks heartbeat and readiness (0008.11c): quiet nights, DB down, getMe failing."""

from __future__ import annotations

import asyncio
import time
from typing import Any, cast

import aiohttp
import pytest
from structlog.testing import capture_logs

from tezemoji.infrastructure.observability import heartbeat as hb
from tezemoji.infrastructure.observability import readiness as rd
from tezemoji.runtime import arq_worker

BASE = "https://hc-ping.com/KEY/tezemojibot-bot"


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


class Clock:
    def __init__(self, monkeypatch: pytest.MonkeyPatch) -> None:
        self.now = 1000.0
        monkeypatch.setattr(time, "monotonic", lambda: self.now)
        monkeypatch.setattr(rd, "TELEGRAM", rd.TelegramHealth())

    def advance(self, seconds: float) -> None:
        self.now += seconds


@pytest.fixture
def db_and_redis_up(monkeypatch: pytest.MonkeyPatch) -> None:
    async def up() -> bool:
        return True

    monkeypatch.setattr(rd, "check_db", up)
    monkeypatch.setattr(rd, "check_redis", up)


def _signals(urls: list[str]) -> list[str]:
    return [url.removeprefix(BASE).split("?")[0].lstrip("/") or "ok" for url in urls]


def _session(urls: list[str], fail: bool = False) -> aiohttp.ClientSession:
    return cast(aiohttp.ClientSession, FakeSession(urls, fail))


async def test_quiet_night_with_working_get_me_pings_and_never_fails(
    monkeypatch: pytest.MonkeyPatch, db_and_redis_up: None
) -> None:
    clock = Clock(monkeypatch)
    urls: list[str] = []

    async def get_me() -> None:  # the minute's Telegram call succeeds although no user writes
        rd.TELEGRAM.mark()

    async def is_ready() -> bool:
        return (await rd.readiness(telegram=True)).ready

    for _ in range(10):
        clock.advance(60)
        await hb.tick(_session(urls), "KEY", "tezemojibot-bot", is_ready=is_ready, pulse=get_me)

    assert _signals(urls) == ["ok"] * 10


async def test_database_down_sends_fail(monkeypatch: pytest.MonkeyPatch) -> None:
    clock = Clock(monkeypatch)
    rd.TELEGRAM.mark()
    clock.advance(10)

    async def db_down() -> bool:
        return False

    async def redis_up() -> bool:
        return True

    monkeypatch.setattr(rd, "check_db", db_down)
    monkeypatch.setattr(rd, "check_redis", redis_up)
    urls: list[str] = []

    async def is_ready() -> bool:
        return (await rd.readiness(telegram=True)).ready

    await hb.tick(_session(urls), "KEY", "tezemojibot-bot", is_ready=is_ready)

    assert _signals(urls) == ["fail"]


async def test_get_me_failing_for_five_minutes_sends_fail(
    monkeypatch: pytest.MonkeyPatch, db_and_redis_up: None
) -> None:
    clock = Clock(monkeypatch)
    rd.TELEGRAM.mark()  # the last good call, at the start

    async def get_me_broken() -> None:
        raise aiohttp.ClientError("telegram unreachable")

    async def is_ready() -> bool:
        return (await rd.readiness(telegram=True)).ready

    urls: list[str] = []
    for _ in range(5):
        clock.advance(60)
        await hb.tick(
            _session(urls), "KEY", "tezemojibot-bot", is_ready=is_ready, pulse=get_me_broken
        )

    signals = _signals(urls)
    assert signals[:4] == ["ok"] * 4  # still inside the five-minute window
    assert signals[-1] == "fail"  # 300 seconds without a good call


async def test_ping_failure_logs_the_error_type_not_the_key() -> None:
    async def ready() -> bool:
        return True

    urls: list[str] = []
    with capture_logs() as logs:
        await hb.tick(_session(urls, fail=True), "SECRETKEY", "tezemojibot-bot", is_ready=ready)
    assert logs[0]["event"] == "heartbeat_ping_failed"
    assert "SECRETKEY" not in repr(logs)


def test_readiness_needs_db_and_redis_and_a_fresh_telegram_call() -> None:
    assert rd.Readiness(db=True, redis=True, telegram=True).ready is True
    assert rd.Readiness(db=False, redis=True, telegram=True).ready is False
    assert rd.Readiness(db=True, redis=False, telegram=True).ready is False
    assert rd.Readiness(db=True, redis=True, telegram=False).ready is False
    assert rd.Readiness(db=True, redis=True, telegram=None).ready is True  # worker


async def test_check_db_is_false_without_a_pool(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(rd, "get_pool", lambda: None)
    assert await rd.check_db() is False


async def test_without_a_key_nothing_is_started(monkeypatch: pytest.MonkeyPatch) -> None:
    def forbidden(*args: object, **kwargs: object) -> None:
        raise AssertionError("no HTTP session without a ping key")

    monkeypatch.setattr(aiohttp, "ClientSession", forbidden)

    async def ready() -> bool:
        return True

    assert hb.start_heartbeat("", hb.SLUG_BOT, is_ready=ready) is None


def test_ping_url_carries_the_slug_signal_and_create_flag() -> None:
    assert hb.ping_url("KEY", "tezemojibot-bot", "/fail") == f"{BASE}/fail?create=1"
    assert hb.ping_url("KEY", "tezemojibot-worker") == (
        "https://hc-ping.com/KEY/tezemojibot-worker?create=1"
    )


class FakeRedis:
    async def aclose(self) -> None:
        return None


async def test_worker_heartbeat_task_is_cancelled_on_shutdown(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    urls: list[str] = []
    monkeypatch.setattr(aiohttp, "ClientSession", lambda **kwargs: FakeSession(urls))
    monkeypatch.setattr(hb, "INTERVAL_S", 0.01)

    async def worker_ready() -> bool:
        return True

    async def no_db_close() -> None:
        return None

    monkeypatch.setattr(arq_worker, "close_db", no_db_close)
    task = hb.start_heartbeat("KEY", hb.SLUG_WORKER, is_ready=worker_ready)
    assert task is not None
    ctx: dict[str, Any] = {arq_worker._CTX_HEARTBEAT: task, arq_worker._CTX_REDIS: FakeRedis()}
    await asyncio.sleep(0.03)

    await arq_worker._shutdown(ctx)

    assert task.done()
    assert task.cancelled()
    assert urls[0] == "https://hc-ping.com/KEY/tezemojibot-worker/start?create=1"
