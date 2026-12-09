from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

import pytest

from tezemoji.infrastructure.queue.arq_config import QUEUE_NAME, job_deserializer, job_serializer
from tezemoji.modules.processing.infrastructure.arq_task_queue import ArqTaskQueueAdapter


def _pool(job: object) -> MagicMock:
    pool = MagicMock(name="arq_pool")
    pool.enqueue_job = AsyncMock(return_value=job)
    return pool


@pytest.mark.asyncio
async def test_enqueue_sticker_sends_positional_args_to_worker_job() -> None:
    pool = _pool(MagicMock(name="job"))
    adapter = ArqTaskQueueAdapter(pool=pool)
    await adapter.enqueue_sticker(
        1, 2, "file", "tgs", ["webm"], "sid", "uz", None, False, "high", "idem"
    )
    pool.enqueue_job.assert_awaited_once_with(
        "process_sticker_job",
        1,
        2,
        "file",
        "tgs",
        ["webm"],
        "sid",
        "uz",
        None,
        False,
        "high",
        "idem",
        _queue_name=QUEUE_NAME,
    )


@pytest.mark.asyncio
async def test_enqueue_video_sends_positional_args_to_worker_job() -> None:
    pool = _pool(MagicMock(name="job"))
    await ArqTaskQueueAdapter(pool=pool).enqueue_video(7, 8, "vid", "uz")
    pool.enqueue_job.assert_awaited_once_with(
        "process_video_job", 7, 8, "vid", "uz", _queue_name=QUEUE_NAME
    )


@pytest.mark.asyncio
async def test_rejected_enqueue_raises_so_user_is_told() -> None:
    """Negative: arq returning no job must not be treated as success."""
    adapter = ArqTaskQueueAdapter(pool=_pool(None))
    with pytest.raises(RuntimeError, match="did not enqueue process_video_job"):
        await adapter.enqueue_video(1, 2, "f", "uz")


@pytest.mark.asyncio
async def test_redis_error_propagates_to_handler() -> None:
    """Negative: a broken pool raises instead of silently dropping the job."""
    pool = MagicMock(name="arq_pool")
    pool.enqueue_job = AsyncMock(side_effect=ConnectionError("redis down"))
    with pytest.raises(ConnectionError, match="redis down"):
        await ArqTaskQueueAdapter(pool=pool).enqueue_video(1, 2, "f", "uz")


def test_job_payload_json_round_trip_keeps_args() -> None:
    payload = {"f": "process_sticker_job", "a": [1, "x", ["webm"], None], "k": {}}
    assert job_deserializer(job_serializer(payload)) == payload


@pytest.mark.asyncio
async def test_segmented_broadcast_returns_arq_job_id_as_progress_key() -> None:
    """The returned id is the progress key suffix; the worker sees the same id as ctx job_id."""
    job = MagicMock(name="job")
    job.job_id = "bc-123"
    pool = _pool(job)
    job_id = await ArqTaskQueueAdapter(pool=pool).enqueue_segmented_broadcast(
        {"uz": {"type": "text"}}, {"uz": [1, 2]}, 999
    )
    assert job_id == "bc-123"
    pool.enqueue_job.assert_awaited_once_with(
        "execute_segmented_broadcast_job",
        {"uz": {"type": "text"}},
        {"uz": [1, 2]},
        999,
        _queue_name=QUEUE_NAME,
    )


@pytest.mark.asyncio
async def test_rejected_segmented_broadcast_raises() -> None:
    """Negative: a rejected enqueue must not return an id (the progress poll would hang)."""
    adapter = ArqTaskQueueAdapter(pool=_pool(None))
    with pytest.raises(RuntimeError, match="did not enqueue execute_segmented_broadcast_job"):
        await adapter.enqueue_segmented_broadcast({"uz": {}}, {"uz": [1]}, 1)
