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
    execute_segmented_broadcast_job,
    process_sticker_job,
    process_video_job,
)


def test_worker_settings_registers_jobs_and_cron() -> None:
    names = {f.name for f in WorkerSettings.functions}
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
    # acks_late parity: a job cancelled at worker stop is redelivered
    assert WorkerSettings.retry_jobs is True
    # bounded redeliveries for every job, including the cron
    assert {f.max_tries for f in WorkerSettings.functions} == {arq_worker.MAX_TRIES}
    assert WorkerSettings.cron_jobs[0].max_tries == arq_worker.MAX_TRIES


def _redis_with_done(done: bool) -> MagicMock:
    redis = MagicMock(name="worker_redis")
    redis.exists = AsyncMock(return_value=1 if done else 0)
    redis.set = AsyncMock()
    return redis


@pytest.mark.asyncio
async def test_redelivered_completed_job_is_skipped() -> None:
    """Idempotency: a job whose done-mark exists must not run its body again."""
    redis = _redis_with_done(done=True)
    body = AsyncMock()
    with patch("tezemoji.runtime.tasks._async_dispatch_broadcasts", body):
        await dispatch_scheduled_broadcasts_job({"tz_redis": redis, "job_id": "cron:1"})
    body.assert_not_awaited()
    redis.set.assert_not_awaited()


@pytest.mark.asyncio
async def test_completed_job_writes_done_mark() -> None:
    redis = _redis_with_done(done=False)
    body = AsyncMock()
    with patch("tezemoji.runtime.tasks._async_dispatch_broadcasts", body):
        await dispatch_scheduled_broadcasts_job({"tz_redis": redis, "job_id": "cron:2"})
    body.assert_awaited_once_with(redis)
    redis.set.assert_awaited_once_with("arq:done:cron:2", "1", ex=arq_worker.DONE_TTL_S)


@pytest.mark.asyncio
async def test_failed_job_is_not_marked_done() -> None:
    """Negative: a failed run must stay re-runnable, so no done-mark is written."""
    redis = _redis_with_done(done=False)
    body = AsyncMock(side_effect=ValueError("boom"))
    with (
        patch("tezemoji.runtime.tasks._async_dispatch_broadcasts", body),
        pytest.raises(ValueError, match="boom"),
    ):
        await dispatch_scheduled_broadcasts_job({"tz_redis": redis, "job_id": "cron:3"})
    redis.set.assert_not_awaited()


@pytest.mark.asyncio
async def test_done_mark_write_failure_does_not_rerun_completed_job() -> None:
    """Negative: if the mark cannot be written after success, the job still returns normally."""
    redis = _redis_with_done(done=False)
    redis.set = AsyncMock(side_effect=ConnectionError("redis down"))
    body = AsyncMock()
    with patch("tezemoji.runtime.tasks._async_dispatch_broadcasts", body):
        await dispatch_scheduled_broadcasts_job({"tz_redis": redis, "job_id": "cron:4"})
    body.assert_awaited_once()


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
        patch.object(arq_worker, "start_worker_metrics_server") as metrics,
        patch.object(arq_worker, "bind_worker_redis") as bind,
    ):
        await _startup(ctx)
        assert ctx["tz_redis"] is redis
        init_db.assert_awaited_once()
        metrics.assert_called_once()
        bind.assert_called_once_with(redis)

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


# ─── Ported from the Celery wrapper tests (step c) ──────────────────────────


def _metrics() -> tuple[MagicMock, MagicMock]:
    total = MagicMock(name="tasks_total")
    duration = MagicMock(name="task_duration_seconds")
    return total, duration


@pytest.mark.asyncio
async def test_sticker_job_invokes_body_and_records_success() -> None:
    body = AsyncMock()
    total, duration = _metrics()
    with (
        patch("tezemoji.runtime.tasks._async_process_sticker", body),
        patch.object(arq_worker, "tasks_total", total),
        patch.object(arq_worker, "task_duration_seconds", duration),
    ):
        await process_sticker_job({"tz_redis": MagicMock()}, 1, 2, "f", "tgs", ["gif"], "s", "uz")
    body.assert_awaited_once()
    total.labels.assert_called_with(task_type="sticker", status="success")
    duration.labels.assert_called_with(task_type="sticker")


@pytest.mark.asyncio
async def test_sticker_job_timeout_labels_timeout_and_reraises(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(arq_worker, "SOFT_TIME_LIMIT_S", 0.01)

    async def slow(*_a: Any, **_k: Any) -> None:
        await asyncio.sleep(1)

    total, _ = _metrics()
    with (
        patch("tezemoji.runtime.tasks._async_process_sticker", slow),
        patch.object(arq_worker, "tasks_total", total),
        pytest.raises(TimeoutError),
    ):
        await process_sticker_job({"tz_redis": MagicMock()}, 1, 2, "f", "tgs", ["gif"], "s", "uz")
    total.labels.assert_called_with(task_type="sticker", status="timeout")


@pytest.mark.asyncio
async def test_sticker_job_exception_labels_error_and_reraises() -> None:
    body = AsyncMock(side_effect=RuntimeError("processing failed"))
    total, _ = _metrics()
    with (
        patch("tezemoji.runtime.tasks._async_process_sticker", body),
        patch.object(arq_worker, "tasks_total", total),
        pytest.raises(RuntimeError, match="processing failed"),
    ):
        await process_sticker_job({"tz_redis": MagicMock()}, 1, 2, "f", "tgs", ["gif"], "s", "uz")
    total.labels.assert_called_with(task_type="sticker", status="error")


@pytest.mark.asyncio
async def test_video_job_invokes_body_and_records_success() -> None:
    body = AsyncMock()
    total, duration = _metrics()
    with (
        patch("tezemoji.runtime.tasks._async_process_video", body),
        patch.object(arq_worker, "tasks_total", total),
        patch.object(arq_worker, "task_duration_seconds", duration),
    ):
        await process_video_job({"tz_redis": MagicMock()}, 1, 2, "f", "uz")
    body.assert_awaited_once()
    total.labels.assert_called_with(task_type="video", status="success")


@pytest.mark.asyncio
async def test_video_job_timeout_labels_timeout_and_reraises(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(arq_worker, "SOFT_TIME_LIMIT_S", 0.01)

    async def slow(*_a: Any, **_k: Any) -> None:
        await asyncio.sleep(1)

    total, _ = _metrics()
    with (
        patch("tezemoji.runtime.tasks._async_process_video", slow),
        patch.object(arq_worker, "tasks_total", total),
        pytest.raises(TimeoutError),
    ):
        await process_video_job({"tz_redis": MagicMock()}, 1, 2, "f", "uz")
    total.labels.assert_called_with(task_type="video", status="timeout")


@pytest.mark.asyncio
async def test_video_job_exception_labels_error_and_reraises() -> None:
    body = AsyncMock(side_effect=ValueError("bad video"))
    total, _ = _metrics()
    with (
        patch("tezemoji.runtime.tasks._async_process_video", body),
        patch.object(arq_worker, "tasks_total", total),
        pytest.raises(ValueError, match="bad video"),
    ):
        await process_video_job({"tz_redis": MagicMock()}, 1, 2, "f", "uz")
    total.labels.assert_called_with(task_type="video", status="error")


@pytest.mark.asyncio
async def test_segmented_job_passes_job_id_as_task_id() -> None:
    """The arq job id replaces Celery's self.request.id as the broadcast progress key."""
    body = AsyncMock()
    redis = MagicMock(name="worker_redis")
    redis.exists = AsyncMock(return_value=0)
    redis.set = AsyncMock()
    with patch("tezemoji.runtime.tasks._async_segmented_broadcast", body):
        await execute_segmented_broadcast_job(
            {"tz_redis": redis, "job_id": "seg-1"}, {"uz": {}}, {"uz": [1]}, 999
        )
    body.assert_awaited_once_with(redis, {"uz": {}}, {"uz": [1]}, 999, "seg-1")


def test_worker_health_check_is_fresh() -> None:
    """Liveness: the health key TTL is interval + 1 s, so 30 s keeps it current for probes."""
    assert WorkerSettings.health_check_interval == 30


@pytest.mark.asyncio
async def test_job_body_runs_with_job_log_context() -> None:
    """Log lines written by a job carry its job_id and job_try."""
    import structlog

    seen: dict[str, object] = {}

    async def body(_redis: Any) -> None:
        seen.update(structlog.contextvars.get_contextvars())

    redis = _redis_with_done(done=False)
    with patch("tezemoji.runtime.tasks._async_dispatch_broadcasts", body):
        await dispatch_scheduled_broadcasts_job(
            {"tz_redis": redis, "job_id": "cron:9", "job_try": 2}
        )
    assert seen == {"job_id": "cron:9", "job_try": 2}
    assert structlog.contextvars.get_contextvars() == {}  # cleared after the job
