"""The bot-side adapter enqueues into the real Redis queue the worker reads from."""

from __future__ import annotations

import pytest

from tezemoji.infrastructure.queue.arq_config import QUEUE_NAME, build_redis_settings
from tezemoji.modules.processing.infrastructure.arq_task_queue import ArqTaskQueueAdapter


@pytest.mark.asyncio
async def test_adapter_enqueues_video_job_into_redis_queue() -> None:
    from arq import create_pool

    adapter = ArqTaskQueueAdapter()
    pool = await create_pool(build_redis_settings(), default_queue_name=QUEUE_NAME)
    try:
        before = set(await pool.zrange(QUEUE_NAME, 0, -1))
        await adapter.enqueue_video(11, 22, "video-file", "uz")
        added = set(await pool.zrange(QUEUE_NAME, 0, -1)) - before
        assert len(added) == 1
        for job_id in added:  # clean up: nothing runs this job in tests
            await pool.zrem(QUEUE_NAME, job_id)
            await pool.delete(f"arq:job:{job_id.decode() if isinstance(job_id, bytes) else job_id}")
    finally:
        await pool.aclose()
