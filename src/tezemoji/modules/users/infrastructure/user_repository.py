from __future__ import annotations

from datetime import datetime
from typing import Any

from tezemoji.config import settings as config
from tezemoji.infrastructure.db.core import db_session


async def upsert_user(
    user_id: int, username: str | None = None, first_name: str | None = None
) -> None:
    now = datetime.now()
    async with db_session() as conn:
        await conn.execute(
            """
            INSERT INTO users (user_id, joined_at, username, first_name, last_active)
            VALUES ($1, $2, $3, $4, $5)
            ON CONFLICT (user_id) DO UPDATE SET
                username = EXCLUDED.username,
                first_name = EXCLUDED.first_name,
                last_active = EXCLUDED.last_active
            """,
            user_id,
            now,
            username,
            first_name,
            now,
        )


async def user_exists(user_id: int) -> bool:
    async with db_session() as conn:
        row = await conn.fetchrow("SELECT 1 FROM users WHERE user_id = $1", user_id)
        return row is not None


async def get_user_lang(user_id: int) -> str:
    cache_key = f"user:lang:{user_id}"
    try:
        cached_lang = await config.redis_client.get(cache_key)
        if cached_lang:
            return cached_lang.decode() if isinstance(cached_lang, bytes) else cached_lang
    except Exception:
        pass  # Fallback to DB if Redis fails

    async with db_session() as conn:
        row = await conn.fetchrow("SELECT language FROM users WHERE user_id = $1", user_id)
        lang = row["language"] if row else config.DEFAULT_LANG

    try:
        await config.redis_client.set(cache_key, lang)
    except Exception:
        pass
    return lang


async def set_user_lang(user_id: int, lang: str) -> None:
    async with db_session() as conn:
        await conn.execute("UPDATE users SET language = $1 WHERE user_id = $2", lang, user_id)
    try:
        await config.redis_client.set(f"user:lang:{user_id}", lang)
    except Exception:
        pass


async def get_lang_confirmed(user_id: int) -> bool:
    async with db_session() as conn:
        row = await conn.fetchrow("SELECT lang_confirmed FROM users WHERE user_id = $1", user_id)
        return bool(row["lang_confirmed"]) if row else False


async def set_lang_confirmed(user_id: int) -> None:
    async with db_session() as conn:
        await conn.execute("UPDATE users SET lang_confirmed = TRUE WHERE user_id = $1", user_id)


async def get_preferred_format(user_id: int) -> str | None:
    async with db_session() as conn:
        row = await conn.fetchrow("SELECT preferred_format FROM users WHERE user_id = $1", user_id)
        return row["preferred_format"] if row else None


async def set_preferred_format(user_id: int, fmt: str | None) -> None:
    async with db_session() as conn:
        await conn.execute(
            "UPDATE users SET preferred_format = $1 WHERE user_id = $2",
            fmt,
            user_id,
        )


async def save_file_info(unique_id: str, file_id: str, set_name: str | None = None) -> None:
    async with db_session() as conn:
        await conn.execute(
            """
            INSERT INTO file_cache (unique_id, file_id, set_name)
            VALUES ($1, $2, $3)
            ON CONFLICT (unique_id) DO UPDATE SET
                file_id = EXCLUDED.file_id,
                set_name = EXCLUDED.set_name
            """,
            unique_id,
            file_id,
            set_name,
        )


async def get_file_info(unique_id: str) -> tuple[str | None, str | None]:
    async with db_session() as conn:
        row = await conn.fetchrow(
            "SELECT file_id, set_name FROM file_cache WHERE unique_id = $1",
            unique_id,
        )
        return (row["file_id"], row["set_name"]) if row else (None, None)


async def log_download(user_id: int, emoji_id: str, format_name: str, file_size: int) -> None:
    async with db_session() as conn:
        await conn.execute(
            """
            INSERT INTO downloads (user_id, emoji_id, format, file_size, created_at)
            VALUES ($1, $2, $3, $4, $5)
            """,
            user_id,
            emoji_id,
            format_name,
            file_size,
            datetime.now(),
        )
        await conn.execute(
            "UPDATE users SET total_downloads = total_downloads + 1 WHERE user_id = $1",
            user_id,
        )


async def get_user_history(user_id: int, limit: int = 10) -> list[dict[str, Any]]:
    async with db_session() as conn:
        rows = await conn.fetch(
            """
            SELECT emoji_id, format, file_size, created_at
            FROM downloads
            WHERE user_id = $1
            ORDER BY created_at DESC
            LIMIT $2
            """,
            user_id,
            limit,
        )
        return [dict(row) for row in rows]


async def get_user_stats(user_id: int) -> dict[str, Any]:
    async with db_session() as conn:
        user = await conn.fetchrow(
            """
            SELECT total_downloads, joined_at, preferred_format, referral_count
            FROM users
            WHERE user_id = $1
            """,
            user_id,
        )
        fmt_rows = await conn.fetch(
            """
            SELECT format, COUNT(*) AS cnt
            FROM downloads
            WHERE user_id = $1
            GROUP BY format
            ORDER BY cnt DESC
            """,
            user_id,
        )
    return {
        "total_downloads": user["total_downloads"] if user else 0,
        "joined_at": user["joined_at"] if user else None,
        "preferred_format": user["preferred_format"] if user else None,
        "referral_count": user["referral_count"] if user else 0,
        "formats": [(row["format"], row["cnt"]) for row in fmt_rows],
    }


async def add_referral(referrer_id: int, referee_id: int) -> bool:
    async with db_session() as conn:
        result = await conn.execute(
            """
            INSERT INTO referrals (referrer_id, referee_id, created_at)
            VALUES ($1, $2, $3)
            ON CONFLICT (referee_id) DO NOTHING
            """,
            referrer_id,
            referee_id,
            datetime.now(),
        )
        if result != "INSERT 0 1":
            return False
        await conn.execute(
            "UPDATE users SET referral_count = referral_count + 1 WHERE user_id = $1",
            referrer_id,
        )
        return True


async def get_referral_count(user_id: int) -> int:
    async with db_session() as conn:
        value = await conn.fetchval(
            "SELECT COUNT(*) FROM referrals WHERE referrer_id = $1",
            user_id,
        )
        return value or 0


async def get_all_user_ids() -> list[int]:
    async with db_session() as conn:
        rows = await conn.fetch("SELECT user_id FROM users")
        return [row["user_id"] for row in rows]


async def ban_user(user_id: int, reason: str, banned_by: int) -> bool:
    async with db_session() as conn:
        result = await conn.execute(
            """
            UPDATE users SET
                is_banned = TRUE,
                ban_reason = $2,
                banned_at = NOW(),
                banned_by = $3
            WHERE user_id = $1 AND is_banned = FALSE
            """,
            user_id,
            reason,
            banned_by,
        )
        return str(result) == "UPDATE 1"


async def unban_user(user_id: int) -> bool:
    async with db_session() as conn:
        result = await conn.execute(
            """
            UPDATE users SET
                is_banned = FALSE,
                ban_reason = NULL,
                banned_at = NULL,
                banned_by = NULL
            WHERE user_id = $1 AND is_banned = TRUE
            """,
            user_id,
        )
        return str(result) == "UPDATE 1"


async def is_banned(user_id: int) -> bool:
    async with db_session() as conn:
        row = await conn.fetchrow("SELECT is_banned FROM users WHERE user_id = $1", user_id)
        return bool(row["is_banned"]) if row else False


async def get_full_user_profile(user_id: int) -> dict[str, Any] | None:
    async with db_session() as conn:
        row = await conn.fetchrow(
            """
            SELECT user_id, first_name, username, joined_at, total_downloads,
                   referral_count, is_premium, premium_until,
                   is_banned, ban_reason, banned_at, banned_by
            FROM users WHERE user_id = $1
            """,
            user_id,
        )
        return dict(row) if row else None


async def get_all_active_user_ids() -> list[int]:
    async with db_session() as conn:
        rows = await conn.fetch("SELECT user_id FROM users WHERE is_banned = FALSE")
        return [row["user_id"] for row in rows]


async def get_active_users_grouped_by_lang() -> dict[str, list[int]]:
    async with db_session() as conn:
        rows = await conn.fetch("SELECT user_id, language FROM users WHERE is_banned = FALSE")

        grouped: dict[str, list[int]] = {}
        for row in rows:
            lang = row["language"] or config.DEFAULT_LANG
            if lang not in grouped:
                grouped[lang] = []
            grouped[lang].append(row["user_id"])
        return grouped


# ── Transactional helpers (accept an existing connection from UnitOfWork) ──────


async def _ban_user_tx(conn: Any, user_id: int, reason: str, banned_by: int) -> bool:
    result = await conn.execute(
        """
        UPDATE users SET
            is_banned = TRUE,
            ban_reason = $2,
            banned_at  = NOW(),
            banned_by  = $3
        WHERE user_id = $1 AND is_banned = FALSE
        """,
        user_id,
        reason,
        banned_by,
    )
    return str(result) == "UPDATE 1"


async def _unban_user_tx(conn: Any, user_id: int) -> bool:
    result = await conn.execute(
        """
        UPDATE users SET
            is_banned  = FALSE,
            ban_reason = NULL,
            banned_at  = NULL,
            banned_by  = NULL
        WHERE user_id = $1 AND is_banned = TRUE
        """,
        user_id,
    )
    return str(result) == "UPDATE 1"
