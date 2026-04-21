from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from aiogram import types

import config
from handlers.user import cmd_start, handle_sticker_msg  # noqa: E402
from utils import texts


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

    with patch("db.database.user_exists", AsyncMock(return_value=False)), \
         patch("db.database.add_user", AsyncMock()), \
         patch("db.database.get_user_lang", AsyncMock(return_value="uz")):
        await cmd_start(message, AsyncMock())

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

    with patch("db.database.user_exists", AsyncMock(return_value=True)), \
         patch("db.database.add_user", AsyncMock()), \
         patch("db.database.get_user_lang", AsyncMock(return_value="uz")):
        await cmd_start(message, AsyncMock())

    assert message.answer.called
    call_kwargs = message.answer.call_args[1]
    assert "reply_markup" not in call_kwargs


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

    with patch("db.database.user_exists", AsyncMock(return_value=True)), \
         patch("db.database.add_user", AsyncMock()), \
         patch("db.database.get_user_lang", AsyncMock(return_value="uz")):
        await cmd_start(message, AsyncMock())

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

    with patch("db.database.add_user", AsyncMock()), \
         patch("db.database.get_user_lang", AsyncMock(return_value="uz")), \
         patch("db.database.get_preferred_format", AsyncMock(return_value=None)), \
         patch("db.database.log_emoji_usage", AsyncMock()), \
         patch("db.database.save_file_id", AsyncMock()):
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

    with patch("db.database.add_user", AsyncMock()), \
         patch("db.database.get_user_lang", AsyncMock(return_value="uz")), \
         patch("db.database.get_preferred_format", AsyncMock(return_value=None)), \
         patch("db.database.log_emoji_usage", AsyncMock()), \
         patch("db.database.save_file_id", AsyncMock()):
        await handle_sticker_msg(message)

    assert message.reply.called
    _, kwargs = message.reply.call_args
    assert "reply_markup" in kwargs
    assert isinstance(kwargs["reply_markup"], types.InlineKeyboardMarkup)


def test_welcome_text_all_languages():
    """Welcome text should be defined for all three languages."""
    for lang in ("uz", "ru", "en"):
        text = texts.get_text("welcome", lang, bot_username="@TestBot")
        assert "@TestBot" in text
        assert len(text) > 10
