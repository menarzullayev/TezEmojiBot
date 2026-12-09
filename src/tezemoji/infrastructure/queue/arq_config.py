"""Shared arq settings: queue name, Redis connection, JSON job payloads.

Used by the bot-side enqueue adapter and the arq worker, so both sides agree on the queue
and on the wire format. JSON matches the Celery app's ``task_serializer="json"``.
"""

from __future__ import annotations

import json
from typing import Any

from arq.connections import RedisSettings

from tezemoji.config import settings as config

QUEUE_NAME = "arq:tezemoji"


def build_redis_settings() -> RedisSettings:
    return RedisSettings(
        host=config.REDIS_HOST,
        port=config.REDIS_PORT,
        database=config.REDIS_DB,
        password=config.REDIS_PASSWORD,
    )


def job_serializer(payload: dict[str, Any]) -> bytes:
    return json.dumps(payload).encode()


def job_deserializer(raw: bytes) -> dict[str, Any]:
    result: dict[str, Any] = json.loads(raw)
    return result
