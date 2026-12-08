from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Any, ClassVar

import structlog
from aiogram import BaseMiddleware
from aiogram.types import Message, TelegramObject

from tezemoji.config import settings as config

logger = structlog.get_logger(__name__)


async def _get_role(user_id: int) -> str:
    """Return role string for the given user: 'admin', 'premium', or 'free'."""
    if user_id in config.ADMIN_IDS:
        return "admin"
    cache_key = f"rl_role:{user_id}"
    try:
        cached = await config.redis_client.get(cache_key)
        if cached is not None:
            return cached.decode() if isinstance(cached, bytes) else cached
    except Exception:
        pass
    try:
        from tezemoji.infrastructure.container import container

        is_premium = await container.premium_repo().is_premium(user_id)
        role = "premium" if is_premium else "free"
        try:
            await config.redis_client.set(cache_key, role, ex=300)
        except Exception:
            pass
        return role
    except Exception:
        return "free"


async def _get_rate_limit(user_id: int) -> float:
    """Return rate limit (msg/sec) for the user, 0.0 means exempt."""
    try:
        role = await _get_role(user_id)
        from tezemoji.infrastructure.db.repositories.settings_repository import (
            get_rate_limit,
        )

        return await get_rate_limit(role)
    except Exception as exc:
        logger.warning("rate_limit_lookup_failed", user_id=user_id, error=str(exc))
        return 1.0


class ThrottlingMiddleware(BaseMiddleware):
    """Rate-limits each user via a Redis token bucket.

    Pass `rate_limit=None` (default) for dynamic per-role limits read from DB.
    Pass an explicit float to use a fixed limit (used in tests / legacy callers).
    Commands (/start, /lang, /help) are always exempt.
    A rate of 0.0 means the user is exempt from throttling entirely.

    The token bucket is pre-initialized during onboarding (init_user_throttle)
    so the defense layer is ready before the user sends their first sticker.
    """

    EXEMPT_COMMANDS: ClassVar[set[str]] = {"/start", "/lang", "/help", "/settings"}

    def __init__(self, rate_limit: float | None = None) -> None:
        self._static_rate: float | None = rate_limit

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        if not isinstance(event, Message):
            return await handler(event, data)

        user = event.from_user
        if not user:
            return await handler(event, data)

        if event.text and event.text.split()[0].split("@")[0] in self.EXEMPT_COMMANDS:
            return await handler(event, data)

        if self._static_rate is not None:
            rate = self._static_rate
        else:
            rate = await _get_rate_limit(user.id)

        # 0.0 → exempt (admins)
        if rate == 0.0:
            return await handler(event, data)

        # Token bucket enforcement — pre-initialized during onboarding
        try:
            from tezemoji.infrastructure.resilience.throttling import check_throttle

            allowed = await check_throttle(user.id, rate=rate, capacity=10)
            if not allowed:
                return  # drop silently — token bucket exhausted
        except Exception:
            pass  # Redis down → allow through

        return await handler(event, data)
