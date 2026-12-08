from __future__ import annotations

import json
from datetime import datetime
from typing import Any

from tezemoji.domain.interfaces import IAuditRepository
from tezemoji.infrastructure.db.core import db_session


class PostgresAuditRepository(IAuditRepository):
    async def log_action(
        self,
        actor_id: int,
        action: str,
        target_type: str,
        target_id: str | None = None,
        old_value: dict[str, Any] | None = None,
        new_value: dict[str, Any] | None = None,
    ) -> None:
        async with db_session() as conn:
            await conn.execute(
                """
                INSERT INTO audit_logs (actor_id, action, target_type, target_id, old_value, new_value, created_at)
                VALUES ($1, $2, $3, $4, $5, $6, $7)
                """,
                actor_id,
                action,
                target_type,
                target_id,
                json.dumps(old_value) if old_value else None,
                json.dumps(new_value) if new_value else None,
                datetime.now(),
            )

    async def get_recent_actions(self, limit: int = 50) -> list[dict[str, Any]]:
        async with db_session() as conn:
            rows = await conn.fetch(
                "SELECT * FROM audit_logs ORDER BY created_at DESC LIMIT $1",
                limit,
            )
            return [dict(row) for row in rows]
