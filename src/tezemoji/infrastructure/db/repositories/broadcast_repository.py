from __future__ import annotations
from typing import List, Optional, Union

import json
from datetime import datetime

from ..core import db_session


async def create_scheduled_broadcast(
    created_by: int,
    scheduled_at: datetime,
    payload: dict,
) -> int:
    async with db_session() as conn:
        row = await conn.fetchrow(
            """
            INSERT INTO scheduled_broadcasts (created_by, scheduled_at, payload)
            VALUES ($1, $2, $3::jsonb)
            RETURNING id
            """,
            created_by,
            scheduled_at,
            json.dumps(payload),
        )
        return row["id"]  # type: ignore[index]


async def get_pending_broadcasts(up_to: datetime) -> List[dict]:
    async with db_session() as conn:
        rows = await conn.fetch(
            """
            SELECT id, created_by, scheduled_at, payload
            FROM scheduled_broadcasts
            WHERE status = 'pending' AND scheduled_at <= $1
            ORDER BY scheduled_at
            """,
            up_to,
        )
        result = []
        for row in rows:
            d = dict(row)
            if isinstance(d["payload"], str):
                d["payload"] = json.loads(d["payload"])
            result.append(d)
        return result


async def mark_broadcast_running(broadcast_id: int) -> None:
    async with db_session() as conn:
        await conn.execute(
            "UPDATE scheduled_broadcasts SET status = 'running', started_at = NOW() WHERE id = $1",
            broadcast_id,
        )


async def mark_broadcast_done(broadcast_id: int, sent: int, failed: int) -> None:
    async with db_session() as conn:
        await conn.execute(
            """
            UPDATE scheduled_broadcasts
            SET status = 'done', finished_at = NOW(), sent_count = $2, fail_count = $3
            WHERE id = $1
            """,
            broadcast_id,
            sent,
            failed,
        )


async def mark_broadcast_failed(broadcast_id: int) -> None:
    async with db_session() as conn:
        await conn.execute(
            "UPDATE scheduled_broadcasts SET status = 'failed', finished_at = NOW() WHERE id = $1",
            broadcast_id,
        )
