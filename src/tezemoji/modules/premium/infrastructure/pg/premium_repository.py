from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from tezemoji.domain.interfaces import IPremiumRepository
from tezemoji.infrastructure.db.core import db_session, read_session


class PostgresPremiumRepository(IPremiumRepository):
    async def is_premium(self, user_id: int) -> bool:
        async with db_session() as conn:
            row = await conn.fetchrow(
                "SELECT is_premium, premium_until FROM users WHERE user_id = $1", user_id
            )
            if not row or not row["is_premium"]:
                return False
            if row["premium_until"] and row["premium_until"] < datetime.now():
                await conn.execute(
                    "UPDATE users SET is_premium = FALSE, premium_until = NULL WHERE user_id = $1",
                    user_id,
                )
                return False
            return True

    async def activate_premium(
        self, user_id: int, days: int, stars: int, charge_id: str | None = None
    ) -> None:
        now = datetime.now()
        async with db_session() as conn:
            row = await conn.fetchrow(
                "SELECT premium_until FROM users WHERE user_id = $1 AND is_premium = TRUE", user_id
            )
            base = (
                row["premium_until"]
                if row and row["premium_until"] and row["premium_until"] > now
                else now
            )
            expires = base + timedelta(days=days)
            await conn.execute(
                "UPDATE users SET is_premium = TRUE, premium_until = $1 WHERE user_id = $2",
                expires,
                user_id,
            )
            await conn.execute(
                "INSERT INTO premium_subscriptions (user_id, stars_amount, duration_days, telegram_charge_id, activated_at, expires_at) VALUES ($1, $2, $3, $4, $5, $6)",
                user_id,
                stars,
                days,
                charge_id,
                now,
                expires,
            )

    async def revoke_premium(self, user_id: int) -> bool:
        async with db_session() as conn:
            result = await conn.execute(
                "UPDATE users SET is_premium = FALSE, premium_until = NULL WHERE user_id = $1",
                user_id,
            )
            return str(result) == "UPDATE 1"

    async def get_premium_info(self, user_id: int) -> dict[str, Any] | None:
        async with read_session() as conn:
            row = await conn.fetchrow(
                "SELECT is_premium, premium_until FROM users WHERE user_id = $1", user_id
            )
            if not row or not row["is_premium"]:
                return None
            if row["premium_until"] and row["premium_until"] < datetime.now():
                return None
            return {"expires_at": row["premium_until"]}

    async def create_promo_code(
        self, code: str, months: int, max_uses: int, valid_days: int | None, created_by: int
    ) -> None:
        expires_at = datetime.now() + timedelta(days=valid_days) if valid_days else None
        async with db_session() as conn:
            await conn.execute(
                "INSERT INTO promo_codes (code, months, max_uses, created_by, created_at, expires_at) VALUES ($1, $2, $3, $4, $5, $6)",
                code,
                months,
                max_uses,
                created_by,
                datetime.now(),
                expires_at,
            )

    async def use_promo_code(self, user_id: int, code: str) -> dict[str, Any]:
        code = code.strip().upper()
        async with db_session() as conn:
            row = await conn.fetchrow("SELECT * FROM promo_codes WHERE code = $1", code)
            if not row:
                return {"ok": False, "reason": "not_found"}
            if not row["is_active"]:
                return {"ok": False, "reason": "inactive"}
            if row["expires_at"] and row["expires_at"] < datetime.now():
                return {"ok": False, "reason": "expired"}
            if row["used_count"] >= row["max_uses"]:
                return {"ok": False, "reason": "exhausted"}
            existing = await conn.fetchval(
                "SELECT id FROM promo_uses WHERE code = $1 AND user_id = $2", code, user_id
            )
            if existing:
                return {"ok": False, "reason": "already_used"}
            await conn.execute(
                "INSERT INTO promo_uses (code, user_id, used_at) VALUES ($1, $2, $3)",
                code,
                user_id,
                datetime.now(),
            )
            await conn.execute(
                "UPDATE promo_codes SET used_count = used_count + 1 WHERE code = $1", code
            )
            return {"ok": True, "months": row["months"]}

    async def get_active_promos(self) -> list[dict[str, Any]]:
        async with read_session() as conn:
            rows = await conn.fetch(
                "SELECT code, months, max_uses, used_count, created_at, expires_at, is_active FROM promo_codes ORDER BY created_at DESC LIMIT 50"
            )
            return [dict(row) for row in rows]

    async def deactivate_promo(self, code: str) -> bool:
        async with db_session() as conn:
            result = await conn.execute(
                "UPDATE promo_codes SET is_active = FALSE WHERE code = $1", code.strip().upper()
            )
            return str(result) == "UPDATE 1"
