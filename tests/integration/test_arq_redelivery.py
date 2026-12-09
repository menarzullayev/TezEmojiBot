"""arq at-least-once delivery against a real Redis (Celery acks_late parity).

A job that is cancelled while running (worker stop) must be redelivered to the next worker,
and must not be lost. Runs in CI, where the test container shares the Redis service.
"""

from __future__ import annotations

import asyncio
import uuid
from typing import Any

import pytest
from arq import create_pool
from arq.connections import RedisSettings
from arq.worker import Worker, func

from tezemoji.config import settings as config
from tezemoji.infrastructure.queue.arq_config import job_deserializer, job_serializer
from tezemoji.runtime.arq_worker import MAX_TRIES


def _redis_settings() -> RedisSettings:
    return RedisSettings(
        host=config.REDIS_HOST,
        port=config.REDIS_PORT,
        database=config.REDIS_DB,
        password=config.REDIS_PASSWORD,
    )


def _worker(queue: str, job: Any) -> Worker:
    return Worker(
        functions=[func(job, name="flaky", max_tries=MAX_TRIES)],
        queue_name=queue,
        redis_settings=_redis_settings(),
        job_serializer=job_serializer,
        job_deserializer=job_deserializer,
        retry_jobs=True,
        handle_signals=False,
        poll_delay=0.05,
    )


async def _stop(worker: Worker, task: asyncio.Task[None]) -> None:
    """Stop a worker the way a shutdown does: cancel running jobs, let them record, close the pool.

    Worker.close() is not used: with handle_signals=False it sends SIGUSR1, which Windows lacks.
    """
    for running in list(worker.tasks.values()):
        running.cancel()
    task.cancel()
    await asyncio.gather(task, *worker.tasks.values(), return_exceptions=True)
    await worker.pool.aclose()


@pytest.mark.asyncio
async def test_job_cancelled_in_progress_runs_again() -> None:
    queue = f"arq:test:{uuid.uuid4().hex}"
    runs: list[int] = []
    first_started = asyncio.Event()

    async def flaky(ctx: dict[str, Any]) -> str:
        runs.append(ctx["job_try"])
        if ctx["job_try"] == 1:
            first_started.set()
            await asyncio.sleep(3600)  # still running when the worker stops
        return "done"

    pool = await create_pool(
        _redis_settings(),
        job_serializer=job_serializer,
        job_deserializer=job_deserializer,
        default_queue_name=queue,
    )
    try:
        job = await pool.enqueue_job("flaky", _job_id=f"redeliver-{uuid.uuid4().hex}")
        assert job is not None

        first = _worker(queue, flaky)
        first_task = asyncio.create_task(first.async_run())
        await asyncio.wait_for(first_started.wait(), timeout=15)
        await _stop(first, first_task)

        second = _worker(queue, flaky)
        second_task = asyncio.create_task(second.async_run())
        try:
            result = await job.result(timeout=15, poll_delay=0.05)
        finally:
            await _stop(second, second_task)

        assert result == "done"
        assert runs == [1, 2]  # second start is the redelivery, not a new enqueue
    finally:
        await pool.aclose()
