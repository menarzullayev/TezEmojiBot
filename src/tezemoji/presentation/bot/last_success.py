"""Marks the heartbeat's last successful Telegram API call (copied from bot-migrate)."""

from __future__ import annotations

from aiogram import Bot
from aiogram.client.session.middlewares.base import (
    BaseRequestMiddleware,
    NextRequestMiddlewareType,
)
from aiogram.methods import Response, TelegramMethod
from aiogram.methods.base import TelegramType

from tezemoji.infrastructure.observability.heartbeat import LastSuccess


class TrackLastSuccess(BaseRequestMiddleware):
    def __init__(self, last: LastSuccess) -> None:
        self._last = last

    async def __call__(
        self,
        make_request: NextRequestMiddlewareType[TelegramType],
        bot: Bot,
        method: TelegramMethod[TelegramType],
    ) -> Response[TelegramType]:
        response = await make_request(bot, method)
        self._last.mark()
        return response
