from __future__ import annotations

from unittest.mock import MagicMock

from aiogram import types

from tezemoji.presentation.bot.handlers.user import process_selected_format


async def test_process_selected_format_returns_when_callback_has_no_message() -> None:
    callback = MagicMock()
    callback.message = None

    await process_selected_format(callback, "tgs", "file", "sticker-1", "uz")


async def test_process_selected_format_returns_for_inaccessible_message() -> None:
    callback = MagicMock()
    callback.message = MagicMock(spec=types.InaccessibleMessage)

    await process_selected_format(callback, "tgs", "file", "sticker-1", "uz")
