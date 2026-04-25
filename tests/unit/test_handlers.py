from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from aiogram import types

from tezemoji.config import settings as config
from tezemoji.modules.shared import texts
from tezemoji.presentation.bot.handlers.user import (
    cmd_start,
    handle_format_selection,
    handle_sticker_msg,
)


@pytest.mark.asyncio
async def test_cmd_start_new_user():
    """New user should get welcome message with language keyboard."""
    message = AsyncMock(spec=types.Message)
    message.from_user = MagicMock(spec=types.User)
    message.from_user.id = 12345
    message.from_user.username = "testuser"
    message.from_user.first_name = "Test"
    message.chat = MagicMock(spec=types.Chat)
    message.chat.id = 12345
    message.text = "/start"
    message.answer = AsyncMock()

    with patch(
        "tezemoji.modules.users.application.user_service.register_user_and_handle_referral",
        AsyncMock(return_value={"is_new": True, "deep_link": {"type": None}}),
    ), patch(
        "tezemoji.modules.users.application.user_service.build_welcome_view",
        AsyncMock(return_value={"lang": "uz", "text": "welcome", "reply_markup": MagicMock()}),
    ), patch(
        "tezemoji.infrastructure.db.repositories.user_repository.get_lang_confirmed",
        AsyncMock(return_value=False),
    ):
        await cmd_start(message, AsyncMock(), AsyncMock())

    assert message.answer.called
    call_kwargs = message.answer.call_args[1]
    assert "reply_markup" in call_kwargs


@pytest.mark.asyncio
async def test_cmd_start_existing_user():
    """Existing user should get welcome message without language keyboard."""
    message = AsyncMock(spec=types.Message)
    message.from_user = MagicMock(spec=types.User)
    message.from_user.id = 99999
    message.from_user.username = "olduser"
    message.from_user.first_name = "Old"
    message.chat = MagicMock(spec=types.Chat)
    message.text = "/start"
    message.answer = AsyncMock()

    with patch(
        "tezemoji.modules.users.application.user_service.register_user_and_handle_referral",
        AsyncMock(return_value={"is_new": False, "deep_link": {"type": None}}),
    ), patch(
        "tezemoji.modules.users.application.user_service.build_welcome_view",
        AsyncMock(return_value={"lang": "uz", "text": "welcome", "reply_markup": None}),
    ), patch(
        "tezemoji.infrastructure.db.repositories.user_repository.get_lang_confirmed",
        AsyncMock(return_value=True),
    ):
        await cmd_start(message, AsyncMock(), AsyncMock())

    assert message.answer.called
    call_kwargs = message.answer.call_args[1]
    assert call_kwargs.get("reply_markup") is None


@pytest.mark.asyncio
async def test_start_welcome_text_contains_bot_name():
    """Welcome message should contain the bot username."""
    message = AsyncMock(spec=types.Message)
    message.from_user = MagicMock(spec=types.User)
    message.from_user.id = 11111
    message.from_user.username = "u"
    message.from_user.first_name = "U"
    message.text = "/start"
    message.answer = AsyncMock()

    with patch(
        "tezemoji.modules.users.application.user_service.register_user_and_handle_referral",
        AsyncMock(return_value={"is_new": False, "deep_link": {"type": None}}),
    ), patch(
        "tezemoji.modules.users.application.user_service.build_welcome_view",
        AsyncMock(return_value={"lang": "uz", "text": f"hello {config.BOT_USERNAME}", "reply_markup": None}),
    ), patch(
        "tezemoji.infrastructure.db.repositories.user_repository.get_lang_confirmed",
        AsyncMock(return_value=True),
    ):
        await cmd_start(message, AsyncMock(), AsyncMock())

    sent_text = message.answer.call_args[0][0]
    assert config.BOT_USERNAME in sent_text


@pytest.mark.asyncio
async def test_handle_static_sticker_shows_format_keyboard():
    """Static (non-animated) sticker should trigger static format keyboard."""
    message = AsyncMock(spec=types.Message)
    message.from_user = MagicMock(spec=types.User)
    message.from_user.id = 12345
    message.from_user.username = "u"
    message.from_user.first_name = "U"
    message.sticker = MagicMock(spec=types.Sticker)
    message.sticker.file_id = "static_file_id"
    message.sticker.file_unique_id = "static_123"
    message.sticker.is_animated = False
    message.sticker.is_video = False
    message.sticker.set_name = None
    message.reply = AsyncMock()

    with patch("tezemoji.infrastructure.db.repositories.user_repository.upsert_user", AsyncMock()), \
         patch("tezemoji.infrastructure.db.repositories.user_repository.get_user_lang", AsyncMock(return_value="uz")), \
         patch("tezemoji.infrastructure.db.repositories.user_repository.get_preferred_format", AsyncMock(return_value=None)), \
         patch("tezemoji.infrastructure.db.repositories.analytics_repository.log_emoji_usage", AsyncMock()), \
         patch("tezemoji.infrastructure.db.repositories.user_repository.save_file_info", AsyncMock()):
        await handle_sticker_msg(message)

    assert message.reply.called


@pytest.mark.asyncio
async def test_handle_animated_sticker_shows_format_keyboard():
    """Animated sticker should trigger format selection keyboard."""
    message = AsyncMock(spec=types.Message)
    message.from_user = MagicMock(spec=types.User)
    message.from_user.id = 12345
    message.from_user.username = "u"
    message.from_user.first_name = "U"
    message.sticker = MagicMock(spec=types.Sticker)
    message.sticker.file_id = "sticker_123"
    message.sticker.file_unique_id = "unique_123"
    message.sticker.is_animated = True
    message.sticker.is_video = False
    message.sticker.set_name = None
    message.reply = AsyncMock()

    with patch("tezemoji.infrastructure.db.repositories.user_repository.upsert_user", AsyncMock()), \
         patch("tezemoji.infrastructure.db.repositories.user_repository.get_user_lang", AsyncMock(return_value="uz")), \
         patch("tezemoji.infrastructure.db.repositories.user_repository.get_preferred_format", AsyncMock(return_value=None)), \
         patch("tezemoji.infrastructure.db.repositories.analytics_repository.log_emoji_usage", AsyncMock()), \
         patch("tezemoji.infrastructure.db.repositories.user_repository.save_file_info", AsyncMock()):
        await handle_sticker_msg(message)

    assert message.reply.called
    _, kwargs = message.reply.call_args
    assert "reply_markup" in kwargs
    assert isinstance(kwargs["reply_markup"], types.InlineKeyboardMarkup)


def test_welcome_text_all_languages():
    """Welcome text should be defined for all three languages."""
    for lang in ("uz", "ru", "en"):
        text = texts.get_text("welcome", lang, bot_username="@TestBot", name="TestUser")
        assert "@TestBot" in text
        assert len(text) > 10


@pytest.mark.asyncio
async def test_handle_format_selection_cache_miss_does_not_send_tuple():
    callback = AsyncMock(spec=types.CallbackQuery)
    callback.data = "fmt:png:emoji123"
    callback.from_user = MagicMock(spec=types.User)
    callback.from_user.id = 12345
    callback.message = AsyncMock(spec=types.Message)
    callback.message.reply_document = AsyncMock()
    callback.message.reply_video = AsyncMock()
    callback.answer = AsyncMock()

    bot = AsyncMock()

    with patch("tezemoji.infrastructure.db.repositories.user_repository.get_user_lang", AsyncMock(return_value="uz")), \
         patch("tezemoji.presentation.bot.handlers.user.check_limit", AsyncMock(return_value=(True, 0, 10))), \
         patch("tezemoji.presentation.bot.handlers.user.increment_daily_usage", AsyncMock()), \
         patch("tezemoji.infrastructure.db.repositories.user_repository.get_file_info", AsyncMock(return_value=("file_id", None))), \
         patch("tezemoji.infrastructure.db.repositories.cache_repository.get_cached_file", AsyncMock(return_value=(None, "miss"))), \
         patch("tezemoji.infrastructure.db.repositories.cache_repository.log_cache_stat", AsyncMock()), \
         patch("tezemoji.presentation.bot.handlers.user.process_selected_format", AsyncMock()), \
         patch("tezemoji.modules.shared.manager.register_task"), \
         patch("tezemoji.config.settings.render_semaphore.locked", return_value=False):
        await handle_format_selection(callback, bot)

    callback.message.reply_document.assert_not_called()
    callback.message.reply_video.assert_not_called()
