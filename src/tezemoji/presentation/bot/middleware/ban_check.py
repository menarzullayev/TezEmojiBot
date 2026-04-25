from __future__ import annotations

from typing import Awaitable, Callable
from typing import Dict, Any

from aiogram import BaseMiddleware
from aiogram.types import TelegramObject

from tezemoji.config import settings as config
from tezemoji.infrastructure.db.repositories import user_repository


class BanCheckMiddleware(BaseMiddleware):
    CACHE_TTL = 60

    async def __call__(
        self,
        handler: Callable[[TelegramObject, Dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: Dict[str, Any],
    ) -> Any:
        user = getattr(event, "from_user", None)
        if user and user.id not in config.ADMIN_IDS:
            if await self._is_banned_cached(user.id):
                return  # silent drop
        return await handler(event, data)

    async def _is_banned_cached(self, user_id: int) -> bool:
        key = f"ban:{user_id}"
        try:
            cached = await config.redis_client.get(key)
            if cached is not None:
                return cached in (b"1", "1")
            banned = await user_repository.is_banned(user_id)
            await config.redis_client.setex(key, self.CACHE_TTL, "1" if banned else "0")
            return banned
        except Exception:
            return False
