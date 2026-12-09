"""arq worker: job functions and WorkerSettings (Celery → arq, step a).

The job bodies reuse the existing coroutines in ``runtime.tasks``; only the
arq entry points (context, Redis handle, timeouts, metrics, idempotency) are new.
Enqueueing still goes through Celery until step b switches it.

Delivery semantics (arq is at-least-once, like Celery ``acks_late``):
- ``retry_jobs=True``: a job cancelled in progress (worker stop) stays queued and runs again.
- ``max_tries=MAX_TRIES``: bounded number of starts per job; a poison job fails instead of looping.
- A completed job writes ``arq:done:<job_id>``; a redelivered copy of a completed job is skipped.

Run: ``arq tezemoji.runtime.arq_worker.WorkerSettings``
"""

from __future__ import annotations

import asyncio
import time
from collections.abc import Awaitable, Callable
from datetime import UTC
from typing import Any, ClassVar

import structlog
from arq import cron, func
from redis.asyncio import Redis
from structlog.contextvars import bound_contextvars

from tezemoji.config import settings as config
from tezemoji.infrastructure.db.core import close_db, init_db
from tezemoji.infrastructure.observability.heartbeat import (
    SLUG_WORKER,
    start_heartbeat,
    stop_heartbeat,
)
from tezemoji.infrastructure.observability.metrics import task_duration_seconds, tasks_total
from tezemoji.infrastructure.observability.readiness import readiness
from tezemoji.infrastructure.queue.arq_config import (
    QUEUE_NAME,
    build_redis_settings,
)
from tezemoji.infrastructure.queue.arq_config import job_deserializer as _job_deserializer
from tezemoji.infrastructure.queue.arq_config import job_serializer as _job_serializer
from tezemoji.runtime import tasks
from tezemoji.runtime.worker_runtime import bind_worker_redis, get_worker_redis

logger = structlog.get_logger(__name__)

# Same limits the Celery app used: soft 120 s (graceful), hard 150 s (killed).
SOFT_TIME_LIMIT_S = 120
HARD_TIME_LIMIT_S = 150

# Celery acks_late redelivered without a cap; arq needs one. 3 starts in total per job.
MAX_TRIES = 3
# How long a completed job id is remembered: a redelivered copy within this window is skipped.
DONE_TTL_S = 86_400

# ctx key for our own Redis client. arq stores its pool under "redis", so we must not reuse it:
# our client uses decode_responses=True, which the task code relies on.
_CTX_REDIS = "tz_redis"
# ctx key for the Healthchecks heartbeat task (None when no ping key is configured).
_CTX_HEARTBEAT = "tz_heartbeat"


def start_worker_metrics_server() -> None:
    """Expose worker Prometheus metrics on the configured host and port."""
    try:
        from prometheus_client import start_http_server

        from tezemoji.infrastructure.observability.metrics import registry

        start_http_server(
            port=config.WORKER_METRICS_PORT,
            addr=config.WORKER_METRICS_HOST,
            registry=registry,
        )
        logger.info(
            "worker_metrics_server_started",
            host=config.WORKER_METRICS_HOST,
            port=config.WORKER_METRICS_PORT,
        )
    except Exception as exc:
        logger.warning("worker_metrics_server_failed", error=str(exc))


async def _startup(ctx: dict[str, Any]) -> None:
    start_worker_metrics_server()
    await init_db()
    redis = await get_worker_redis()
    # Job tasks are created from this task's context, so they inherit the bound client.
    bind_worker_redis(redis)
    ctx[_CTX_REDIS] = redis

    # The worker has no Telegram traffic of its own: ready means database and Redis answer.
    async def worker_ready() -> bool:
        # The worker's own client (bound above), not the bot's shared settings client.
        return (await readiness(telegram=False, redis=redis)).ready

    ctx[_CTX_HEARTBEAT] = start_heartbeat(config.HC_PING_KEY, SLUG_WORKER, is_ready=worker_ready)


async def _shutdown(ctx: dict[str, Any]) -> None:
    await stop_heartbeat(ctx.get(_CTX_HEARTBEAT))
    try:
        await ctx[_CTX_REDIS].aclose()
    finally:
        await close_db()


async def _run_job(
    ctx: dict[str, Any],
    metric: str | None,
    body: Callable[[Redis], Awaitable[None]],
) -> None:
    """Run a job body once per arq job id, under the soft limit, recording Celery's metrics."""
    redis: Redis = ctx[_CTX_REDIS]
    job_id = ctx.get("job_id")
    done_key = f"arq:done:{job_id}"
    if job_id and await redis.exists(done_key):
        logger.info("arq_job_redelivered_after_done", job_id=job_id)
        return

    t0 = time.monotonic()
    try:
        with bound_contextvars(job_id=job_id, job_try=ctx.get("job_try")):
            async with asyncio.timeout(SOFT_TIME_LIMIT_S):
                await body(redis)
    except TimeoutError:
        if metric:
            tasks_total.labels(task_type=metric, status="timeout").inc()
        raise
    except Exception:
        if metric:
            tasks_total.labels(task_type=metric, status="error").inc()
        raise
    if metric:
        tasks_total.labels(task_type=metric, status="success").inc()
        task_duration_seconds.labels(task_type=metric).observe(time.monotonic() - t0)

    if job_id:
        try:
            await redis.set(done_key, "1", ex=DONE_TTL_S)
        except Exception as exc:
            # The job already ran; failing here would make arq redeliver it and send again.
            logger.warning("arq_done_mark_failed", job_id=job_id, error=str(exc))


async def process_sticker_job(
    ctx: dict[str, Any],
    chat_id: int,
    message_id: int,
    file_id: str,
    sticker_type: str,
    formats_to_do: list[str],
    sticker_id: str,
    lang: str,
    set_name: str | None = None,
    show_reselect: bool = True,
    quality: str = "medium",
    idem_key: str | None = None,
) -> None:
    await _run_job(
        ctx,
        "sticker",
        lambda redis: tasks._async_process_sticker(
            redis,
            chat_id,
            message_id,
            file_id,
            sticker_type,
            formats_to_do,
            sticker_id,
            lang,
            set_name,
            show_reselect,
            quality,
            idem_key,
        ),
    )


async def process_video_job(
    ctx: dict[str, Any], chat_id: int, message_id: int, file_id: str, lang: str
) -> None:
    await _run_job(
        ctx,
        "video",
        lambda redis: tasks._async_process_video(redis, chat_id, message_id, file_id, lang),
    )


async def dispatch_scheduled_broadcasts_job(ctx: dict[str, Any]) -> None:
    """Cron job, every minute: replaces Celery beat. Each tick has its own job id."""
    await _run_job(ctx, None, tasks._async_dispatch_broadcasts)


async def execute_segmented_broadcast_job(
    ctx: dict[str, Any],
    payloads_by_lang: dict[str, dict[str, Any]],
    grouped_users: dict[str, list[int]],
    admin_id: int,
) -> None:
    # arq's job id replaces Celery's self.request.id for the progress key.
    job_id = str(ctx.get("job_id", ""))
    await _run_job(
        ctx,
        None,
        lambda redis: tasks._async_segmented_broadcast(
            redis, payloads_by_lang, grouped_users, admin_id, job_id
        ),
    )


class WorkerSettings:
    """arq CLI entry point: ``arq tezemoji.runtime.arq_worker.WorkerSettings``."""

    functions: ClassVar[list[Any]] = [
        func(process_sticker_job, max_tries=MAX_TRIES),
        func(process_video_job, max_tries=MAX_TRIES),
        func(execute_segmented_broadcast_job, max_tries=MAX_TRIES),
    ]
    cron_jobs: ClassVar[list[Any]] = [
        cron(dispatch_scheduled_broadcasts_job, max_tries=MAX_TRIES),
    ]
    on_startup = _startup
    on_shutdown = _shutdown
    redis_settings = build_redis_settings()
    queue_name = QUEUE_NAME
    job_serializer = _job_serializer
    job_deserializer = _job_deserializer
    timezone = UTC  # Celery timezone="UTC": cron ticks are evaluated in UTC
    max_jobs = config.CONCURRENT_RENDERS
    # Liveness: arq sets <queue>:health-check every interval; the TTL is interval + 1 s. The default
    # 3600 s would leave a stale key for an hour, so a probe uses 30 s.
    health_check_interval = 30
    job_timeout = HARD_TIME_LIMIT_S
    # Celery task_acks_late=True + task_reject_on_worker_lost=True: a cancelled job is redelivered.
    retry_jobs = True
