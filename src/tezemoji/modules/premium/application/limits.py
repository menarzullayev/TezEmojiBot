from __future__ import annotations

import datetime

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from tezemoji.config import settings as config
from tezemoji.domain.entities.user import DAILY_FREE_LIMIT, REFERRAL_MILESTONE
from tezemoji.infrastructure.db.repositories import premium_repository

# Re-export domain constants so existing imports keep working
__all__ = ["DAILY_FREE_LIMIT", "MONTHS_MAP", "REFERRAL_MILESTONE", "VALID_MONTHS"]

MONTHS_MAP = {1: 30, 2: 60, 3: 90, 4: 120, 6: 180, 12: 365, 24: 730}
VALID_MONTHS = [1, 2, 3, 4, 6, 12, 24]


async def get_daily_usage(user_id: int) -> int:
    today = datetime.date.today().isoformat()
    key = f"daily:{user_id}:{today}"
    try:
        val = await config.redis_client.get(key)
        return int(val) if val else 0
    except Exception:
        return 0


async def increment_daily_usage(user_id: int) -> int:
    today = datetime.date.today().isoformat()
    key = f"daily:{user_id}:{today}"
    try:
        count = await config.redis_client.incr(key)
        if count == 1:
            await config.redis_client.expire(key, 172800)  # 48h TTL
        return int(count)
    except Exception:
        return 0


async def check_limit(user_id: int) -> tuple[bool, int, int]:
    """Returns (allowed, used_today, limit). limit=-1 means unlimited (premium)."""
    if await premium_repository.is_premium(user_id):
        used = await get_daily_usage(user_id)
        return True, used, -1
    used = await get_daily_usage(user_id)
    return used < DAILY_FREE_LIMIT, used, DAILY_FREE_LIMIT


def build_premium_keyboard(lang: str) -> InlineKeyboardMarkup:
    _star = config.EMOJI_TO_ID.get("⭐")
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="99 Stars · 1 oy", callback_data="buy:monthly", icon_custom_emoji_id=_star
                )
            ],
            [
                InlineKeyboardButton(
                    text="499 Stars · 6 oy",
                    callback_data="buy:halfyear",
                    icon_custom_emoji_id=_star,
                )
            ],
            [
                InlineKeyboardButton(
                    text="899 Stars · 1 yil", callback_data="buy:yearly", icon_custom_emoji_id=_star
                )
            ],
        ]
    )
