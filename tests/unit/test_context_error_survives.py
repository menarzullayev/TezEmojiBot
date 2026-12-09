"""The log context must survive an error: aiogram logs the exception after the middleware returned.

Same rule as docs/standards/logging (decision 0008.76).
"""

import asyncio
from datetime import UTC, datetime
from typing import Any

import structlog
from aiogram import Bot, Dispatcher
from aiogram.types import Chat, ErrorEvent, Message, Update, User

from tezemoji.infrastructure.observability.context_aiogram import (
    HandlerLogContext,
    UpdateLogContext,
)


async def test_aiogram_error_handler_still_sees_the_context() -> None:
    dp = Dispatcher()
    dp.update.outer_middleware(UpdateLogContext())
    dp.message.middleware(HandlerLogContext())
    seen: dict[int, dict[str, Any]] = {}

    async def fails(message: Message) -> None:
        await asyncio.sleep(0.001 * (message.message_id % 3))
        raise ValueError("boom")

    async def on_error(event: ErrorEvent) -> bool:
        seen[event.update.update_id] = dict(structlog.contextvars.get_contextvars())
        return True

    dp.message.register(fails)
    dp.errors.register(on_error)

    def update(n: int) -> Update:
        message = Message(
            message_id=n,
            date=datetime.now(UTC),
            chat=Chat(id=-n, type="private"),
            from_user=User(id=1000 + n, is_bot=False, first_name="A"),
            text="t",
        )
        return Update(update_id=n, message=message)

    # Built at run time so no token-shaped literal sits in the source.
    bot = Bot("123456:" + "A" * 35)
    await asyncio.gather(
        *(asyncio.create_task(dp.feed_update(bot, update(n))) for n in range(1, 31))
    )
    await bot.session.close()
    for n in range(1, 31):
        assert seen[n]["user_id"] == 1000 + n
        assert seen[n]["chat_id"] == -n
        assert seen[n]["update_id"] == n
        assert "fails" in seen[n]["handler"]
    structlog.contextvars.clear_contextvars()
