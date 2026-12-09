from __future__ import annotations

import asyncio
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from tezemoji.config import settings as config
from tezemoji.runtime import arq_worker
from tezemoji.runtime.arq_worker import (
    WorkerSettings,
    _shutdown,
    _startup,
    dispatch_scheduled_broadcasts_job,
    process_sticker_job,
    process_video_job,
)


def test_worker_settings_registers_jobs_and_cron() -> None:
    names = {f.__name__ for f in WorkerSettings.functions}
    assert names == {
        "process_sticker_job",
        "process_video_job",
        "execute_segmented_broadcast_job",
    }
    assert len(WorkerSettings.cron_jobs) == 1
    assert WorkerSettings.cron_jobs[0].name.endswith("dispatch_scheduled_broadcasts_job")
    assert WorkerSettings.queue_name == "arq:tezemoji"
    assert WorkerSettings.max_jobs == config.CONCURRENT_RENDERS
    assert WorkerSettings.job_timeout == arq_worker.HARD_TIME_LIMIT_S
    assert WorkerSettings.retry_jobs is False


@pytest.mark.asyncio
async def test_sticker_job_passes_worker_redis_to_task_body() -> None:
    redis = MagicMock(name="worker_redis")
    body = AsyncMock()
    with patch("tezemoji.runtime.tasks._async_process_sticker", body):
        await process_sticker_job(
            {"tz_redis": redis}, 1, 2, "file", "tgs", ["webm"], "sid", "uz", None, True, "high", "k"
        )
    body.assert_awaited_once()
    assert body.await_args is not None
    assert body.await_args.args[0] is redis
    assert body.await_args.args[1:3] == (1, 2)


@pytest.mark.asyncio
async def test_video_job_passes_worker_redis_to_task_body() -> None:
    redis = MagicMock(name="worker_redis")
    body = AsyncMock()
    with patch("tezemoji.runtime.tasks._async_process_video", body):
        await process_video_job({"tz_redis": redis}, 7, 8, "vid", "uz")
    body.assert_awaited_once_with(redis, 7, 8, "vid", "uz")


@pytest.mark.asyncio
async def test_cron_dispatch_runs_scheduled_broadcasts() -> None:
    redis = MagicMock(name="worker_redis")
    body = AsyncMock()
    with patch("tezemoji.runtime.tasks._async_dispatch_broadcasts", body):
        await dispatch_scheduled_broadcasts_job({"tz_redis": redis})
    body.assert_awaited_once_with(redis)


@pytest.mark.asyncio
async def test_sticker_job_soft_timeout_is_reraised(monkeypatch: pytest.MonkeyPatch) -> None:
    """Negative: an overrunning body must surface as TimeoutError, not be swallowed."""
    monkeypatch.setattr(arq_worker, "SOFT_TIME_LIMIT_S", 0.01)

    async def slow(*_args: Any, **_kwargs: Any) -> None:
        await asyncio.sleep(1)

    with (
        patch("tezemoji.runtime.tasks._async_process_sticker", slow),
        pytest.raises(TimeoutError),
    ):
        await process_sticker_job({"tz_redis": MagicMock()}, 1, 2, "f", "tgs", ["webm"], "s", "uz")


@pytest.mark.asyncio
async def test_video_job_error_is_reraised() -> None:
    """Negative: a failing body propagates to arq so the job is marked failed."""
    body = AsyncMock(side_effect=ValueError("boom"))
    with (
        patch("tezemoji.runtime.tasks._async_process_video", body),
        pytest.raises(ValueError, match="boom"),
    ):
        await process_video_job({"tz_redis": MagicMock()}, 1, 2, "f", "uz")


@pytest.mark.asyncio
async def test_startup_initialises_db_and_redis_and_shutdown_releases_them() -> None:
    redis = MagicMock(name="worker_redis")
    redis.aclose = AsyncMock()
    ctx: dict[str, Any] = {}
    with (
        patch.object(arq_worker, "init_db", AsyncMock()) as init_db,
        patch.object(arq_worker, "close_db", AsyncMock()) as close_db,
        patch.object(arq_worker, "get_worker_redis", AsyncMock(return_value=redis)),
    ):
        await _startup(ctx)
        assert ctx["tz_redis"] is redis
        init_db.assert_awaited_once()

        await _shutdown(ctx)
        redis.aclose.assert_awaited_once()
        close_db.assert_awaited_once()


@pytest.mark.asyncio
async def test_shutdown_closes_db_even_if_redis_close_fails() -> None:
    """Negative: a failing Redis close must not leak the database connection."""
    redis = MagicMock(name="worker_redis")
    redis.aclose = AsyncMock(side_effect=RuntimeError("redis gone"))
    with (
        patch.object(arq_worker, "close_db", AsyncMock()) as close_db,
        pytest.raises(RuntimeError, match="redis gone"),
    ):
        await _shutdown({"tz_redis": redis})
    close_db.assert_awaited_once()
