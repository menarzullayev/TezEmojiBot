from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from aiogram import types

from tezemoji.presentation.bot.handlers.user import handle_format_selection


@pytest.mark.asyncio
async def test_file_id_recovery_from_telegram(mock_bot, mock_db_conn):
    """
    TEST: Agar DB da file_id yo'qolgan bo'lsa (corruption yoki deletion),
    tizim Telegram API orqali uni qayta tiklay olishi kerak.
    """
    callback = AsyncMock()
    callback.data = "fmt:png:sticker123"
    callback.from_user.id = 1
    callback.message = AsyncMock(spec=types.Message)
    callback.message.answer = AsyncMock()
    callback.answer = AsyncMock()

    # Repository va local metodlarni patch qilamiz
    with (
        patch("tezemoji.presentation.bot.handlers.user.get_lang", AsyncMock(return_value="uz")),
        patch(
            "tezemoji.presentation.bot.handlers.user.check_limit",
            AsyncMock(return_value=(True, 0, 10)),
        ),
        patch("tezemoji.presentation.bot.handlers.user.increment_daily_usage", AsyncMock()),
        patch(
            "tezemoji.presentation.bot.handlers.user.user_repository.get_file_info",
            AsyncMock(return_value=(None, None)),
        ),
        patch(
            "tezemoji.presentation.bot.handlers.user.user_repository.save_file_info", AsyncMock()
        ) as mock_save,
        patch(
            "tezemoji.presentation.bot.handlers.user.process_selected_format", AsyncMock()
        ) as mock_proc,
    ):
        # Telegramdan sticker topilishini simulyatsiya qilamiz
        mock_sticker = MagicMock()
        mock_sticker.file_id = "recovered_file_id_456"
        mock_bot.get_custom_emoji_stickers.return_value = [mock_sticker]

        await handle_format_selection(callback, mock_bot)

        # Recovery chaqirilganini tekshiramiz
        assert mock_bot.get_custom_emoji_stickers.called
        # Ma'lumot saqlanganini tekshiramiz
        assert mock_save.called
        # Qayta tiklangan ID bilan processing boshlanganini tekshiramiz
        mock_proc.assert_called_once()
        args = mock_proc.call_args[0]
        # New signature: process_selected_format(callback, fmt, file_id, sticker_id, lang, set_name)
        assert args[2] == "recovered_file_id_456"
