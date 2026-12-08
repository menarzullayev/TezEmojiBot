from __future__ import annotations

import json
from typing import Any

from tezemoji.infrastructure.db.core import db_session


async def log_action(
    actor_id: int,
    action: str,
    target_type: str | None = None,
    target_id: str | None = None,
    old_value: dict[str, Any] | None = None,
    new_value: dict[str, Any] | None = None,
) -> None:
    async with db_session() as conn:
        await conn.execute(
            """
            INSERT INTO audit_logs (actor_id, action, target_type, target_id, old_value, new_value)
            VALUES ($1, $2, $3, $4, $5::jsonb, $6::jsonb)
            """,
            actor_id,
            action,
            target_type,
            target_id,
            json.dumps(old_value) if old_value is not None else None,
            json.dumps(new_value) if new_value is not None else None,
        )


async def get_recent_actions(limit: int = 50) -> list[dict[str, Any]]:
    async with db_session() as conn:
        rows = await conn.fetch(
            """
            SELECT id, actor_id, action, target_type, target_id,
                   old_value, new_value, created_at
            FROM audit_logs
            ORDER BY created_at DESC
            LIMIT $1
            """,
            limit,
        )
    return [dict(r) for r in rows]


# ── Transactional helper ───────────────────────────────────────────────────────


async def _log_action_tx(
    conn: Any,
    actor_id: int,
    action: str,
    target_type: str | None = None,
    target_id: str | None = None,
    old_value: dict[str, Any] | None = None,
    new_value: dict[str, Any] | None = None,
) -> None:
    await conn.execute(
        """
        INSERT INTO audit_logs (actor_id, action, target_type, target_id, old_value, new_value)
        VALUES ($1, $2, $3, $4, $5::jsonb, $6::jsonb)
        """,
        actor_id,
        action,
        target_type,
        target_id,
        json.dumps(old_value) if old_value is not None else None,
        json.dumps(new_value) if new_value is not None else None,
    )


async def get_actor_actions(actor_id: int, limit: int = 20) -> list[dict[str, Any]]:
    async with db_session() as conn:
        rows = await conn.fetch(
            """
            SELECT id, actor_id, action, target_type, target_id,
                   old_value, new_value, created_at
            FROM audit_logs
            WHERE actor_id = $1
            ORDER BY created_at DESC
            LIMIT $2
            """,
            actor_id,
            limit,
        )
    return [dict(r) for r in rows]
