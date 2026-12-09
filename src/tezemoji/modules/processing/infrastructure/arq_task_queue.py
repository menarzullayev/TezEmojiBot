"""Enqueue sticker and video jobs onto the arq queue (replaces the Celery adapter, step b).

The bot process only enqueues; the arq worker (``runtime.arq_worker``) runs the jobs.
"""

from __future__ import annotations

from typing import Any

from arq import create_pool
from arq.connections import ArqRedis

from tezemoji.infrastructure.queue.arq_config import (
    QUEUE_NAME,
    build_redis_settings,
    job_deserializer,
    job_serializer,
)


class ArqTaskQueueAdapter:
    """Wraps arq job enqueueing behind the ITaskQueue port.

    The Redis pool is created on first use, in the bot's event loop, and reused after that.
    A failed enqueue raises, so the handler can report it to the user.
    """

    def __init__(self, pool: ArqRedis | None = None) -> None:
        self._pool = pool

    async def _get_pool(self) -> ArqRedis:
        if self._pool is None:
            self._pool = await create_pool(
                build_redis_settings(),
                job_serializer=job_serializer,
                job_deserializer=job_deserializer,
                default_queue_name=QUEUE_NAME,
            )
        return self._pool

    async def _enqueue(self, function: str, *args: Any) -> None:
        pool = await self._get_pool()
        job = await pool.enqueue_job(function, *args, _queue_name=QUEUE_NAME)
        if job is None:
            raise RuntimeError(f"arq did not enqueue {function}")

    async def enqueue_sticker(
        self,
        chat_id: int,
        msg_id: int,
        file_id: str,
        sticker_type: str,
        formats: list[str],
        sticker_id: str,
        lang: str,
        set_name: str | None,
        show_reselect: bool,
        quality: str,
        idem_key: str,
    ) -> None:
        await self._enqueue(
            "process_sticker_job",
            chat_id,
            msg_id,
            file_id,
            sticker_type,
            formats,
            sticker_id,
            lang,
            set_name,
            show_reselect,
            quality,
            idem_key,
        )

    async def enqueue_video(
        self,
        chat_id: int,
        msg_id: int,
        file_id: str,
        lang: str,
    ) -> None:
        await self._enqueue("process_video_job", chat_id, msg_id, file_id, lang)

    async def enqueue_segmented_broadcast(
        self,
        payloads_by_lang: dict[str, dict[str, Any]],
        grouped_users: dict[str, list[int]],
        admin_id: int,
    ) -> str:
        """Enqueue a segmented broadcast; returns its arq job id (the progress key suffix)."""
        pool = await self._get_pool()
        job = await pool.enqueue_job(
            "execute_segmented_broadcast_job",
            payloads_by_lang,
            grouped_users,
            admin_id,
            _queue_name=QUEUE_NAME,
        )
        if job is None:
            raise RuntimeError("arq did not enqueue execute_segmented_broadcast_job")
        return str(job.job_id)
