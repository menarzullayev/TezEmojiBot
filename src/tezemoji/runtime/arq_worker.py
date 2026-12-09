"""arq worker: job functions and WorkerSettings (Celery → arq, step a).

The job bodies reuse the existing coroutines in ``runtime.tasks``; only the
arq entry points (context, Redis handle, timeouts, metrics) are new. Enqueueing
still goes through Celery until step b switches it.

Run: ``arq tezemoji.runtime.arq_worker.WorkerSettings``
"""

from __future__ import annotations

import asyncio
import time
from collections.abc import Awaitable
from typing import Any, ClassVar

import structlog
from arq import cron
from arq.connections import RedisSettings

from tezemoji.config import settings as config
from tezemoji.infrastructure.db.core import close_db, init_db
from tezemoji.infrastructure.observability.metrics import task_duration_seconds, tasks_total
from tezemoji.runtime import tasks
from tezemoji.runtime.worker_runtime import get_worker_redis

logger = structlog.get_logger(__name__)

# Same limits the Celery app used: soft 120 s (graceful), hard 150 s (killed).
SOFT_TIME_LIMIT_S = 120
HARD_TIME_LIMIT_S = 150

# ctx key for our own Redis client. arq stores its pool under "redis", so we must not reuse it:
# our client uses decode_responses=True, which the task code relies on.
_CTX_REDIS = "tz_redis"


async def _startup(ctx: dict[str, Any]) -> None:
    await init_db()
    ctx[_CTX_REDIS] = await get_worker_redis()


async def _shutdown(ctx: dict[str, Any]) -> None:
    try:
        await ctx[_CTX_REDIS].aclose()
    finally:
        await close_db()


async def _run_job(metric: str | None, body: Awaitable[None]) -> None:
    """Run a job body under the soft time limit and record the same metrics Celery did."""
    t0 = time.monotonic()
    try:
        async with asyncio.timeout(SOFT_TIME_LIMIT_S):
            await body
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
        "sticker",
        tasks._async_process_sticker(
            ctx[_CTX_REDIS],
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
        "video",
        tasks._async_process_video(ctx[_CTX_REDIS], chat_id, message_id, file_id, lang),
    )


async def dispatch_scheduled_broadcasts_job(ctx: dict[str, Any]) -> None:
    """Cron job: runs every minute (arq default second=0), replacing Celery beat."""
    await _run_job(None, tasks._async_dispatch_broadcasts(ctx[_CTX_REDIS]))


async def execute_segmented_broadcast_job(
    ctx: dict[str, Any],
    payloads_by_lang: dict[str, dict[str, Any]],
    grouped_users: dict[str, list[int]],
    admin_id: int,
) -> None:
    # arq's job id replaces Celery's self.request.id for the progress key.
    job_id = str(ctx.get("job_id", ""))
    await _run_job(
        None,
        tasks._async_segmented_broadcast(
            ctx[_CTX_REDIS], payloads_by_lang, grouped_users, admin_id, job_id
        ),
    )


class WorkerSettings:
    """arq CLI entry point: ``arq tezemoji.runtime.arq_worker.WorkerSettings``."""

    functions: ClassVar[list[Any]] = [
        process_sticker_job,
        process_video_job,
        execute_segmented_broadcast_job,
    ]
    cron_jobs: ClassVar[list[Any]] = [cron(dispatch_scheduled_broadcasts_job)]
    on_startup = _startup
    on_shutdown = _shutdown
    redis_settings = RedisSettings(
        host=config.REDIS_HOST,
        port=config.REDIS_PORT,
        database=config.REDIS_DB,
        password=config.REDIS_PASSWORD,
    )
    queue_name = "arq:tezemoji"
    max_jobs = config.CONCURRENT_RENDERS
    job_timeout = HARD_TIME_LIMIT_S
    # Celery acked late and re-queued on crash; arq does not re-run a job whose worker died
    # unless retry_jobs is set. Trade-off recorded in the PR body (step a).
    retry_jobs = False
