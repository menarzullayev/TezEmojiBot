from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Any, ClassVar

from aiogram import BaseMiddleware
from aiogram.types import Message, TelegramObject

from tezemoji.config import settings as config


class ThrottlingMiddleware(BaseMiddleware):
    """Rate-limits each user to `rate_limit` messages per second.

    Silently drops excess messages. Commands (/start, /lang, /help) are
    exempt so users are never locked out of basic navigation.
    """

    EXEMPT_COMMANDS: ClassVar[set[str]] = {"/start", "/lang", "/help", "/settings"}

    def __init__(self, rate_limit: float = 1.0):
        self.rate_limit = rate_limit
        self.ttl = max(1, int(rate_limit))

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

        # Exempt plain commands from throttling
        if event.text and event.text.split()[0].split("@")[0] in self.EXEMPT_COMMANDS:
            return await handler(event, data)

        key = f"throttle:{user.id}"
        try:
            already_set = await config.redis_client.set(key, 1, ex=self.ttl, nx=True)
            if not already_set:
                return  # drop silently
        except Exception:
            pass  # Redis down → allow through

        return await handler(event, data)
