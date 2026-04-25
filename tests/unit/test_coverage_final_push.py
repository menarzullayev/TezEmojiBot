import pytest
import re
from unittest.mock import AsyncMock, MagicMock, patch
from aiogram import types
from aiogram.types import CallbackQuery, Message, MessageEntity
from tezemoji.presentation.bot.handlers.user import (
    handle_ghost_btn, handle_format_selection,
    cmd_stats, cmd_invite, cmd_history, handle_set_lang, handle_custom_emoji_msg,
    handle_video_msg, handle_pack_link_msg, cmd_start
)

@pytest.mark.asyncio
async def test_cmd_start_new_user():
    message = AsyncMock()
    message.from_user.id = 123
    message.from_user.first_name = "Test"
    message.text = "/start"
    bot = AsyncMock()
    state = AsyncMock()
    
    with patch("tezemoji.presentation.bot.handlers.user.user_service.register_user_and_handle_referral", AsyncMock(return_value={"is_new": True, "deep_link": {"type": None}})):
        with patch("tezemoji.presentation.bot.handlers.user.user_service.build_welcome_view", AsyncMock(return_value={"lang": "uz", "text": "Welcome", "reply_markup": MagicMock()})):
            with patch("tezemoji.presentation.bot.handlers.user.user_repository.get_lang_confirmed", AsyncMock(return_value=False)):
                await cmd_start(message, bot, state)
                state.set_state.assert_called()
                message.answer.assert_called()

@pytest.mark.asyncio
async def test_handle_pack_link_msg_various():
    message = AsyncMock()
    message.from_user.id = 123
    bot = AsyncMock()
    
    with patch("tezemoji.presentation.bot.handlers.user.get_lang", AsyncMock(return_value="uz")):
        with patch("tezemoji.presentation.bot.handlers.user.user_repository.get_lang_confirmed", AsyncMock(return_value=True)):
            with patch("tezemoji.presentation.bot.handlers.user.check_limit", AsyncMock(return_value=(True, 0, 100))):
                with patch("tezemoji.presentation.bot.handlers.user.increment_daily_usage", AsyncMock()):
                    with patch("tezemoji.infrastructure.container.container.task_queue", return_value=MagicMock()) as mock_queue:
                        # Valid pack link
                        message.text = "https://t.me/addstickers/EmojiPack"
                        await handle_pack_link_msg(message, bot)
                        message.answer.assert_called()
                        
                        # Invalid text
                        message.text = "Just some text"
                        await handle_pack_link_msg(message, bot)

@pytest.mark.asyncio
async def test_handle_format_selection_extended():
    callback = AsyncMock()
    callback.from_user.id = 123
    callback.message = MagicMock(spec=Message)
    callback.message.__class__ = Message  # Critical for isinstance check
    callback.message.edit_reply_markup = AsyncMock()
    callback.answer = AsyncMock()
    bot = AsyncMock()
    
    with patch("tezemoji.presentation.bot.handlers.user.get_lang", AsyncMock(return_value="uz")):
        with patch("tezemoji.presentation.bot.handlers.user.user_repository.get_lang_confirmed", AsyncMock(return_value=True)):
            with patch("tezemoji.presentation.bot.handlers.user.check_limit", AsyncMock(return_value=(True, 0, 100))):
                with patch("tezemoji.infrastructure.container.container.task_queue", return_value=MagicMock()):
                    # Format: ZIP
                    callback.data = "fmt:zip:sid123"
                    await handle_format_selection(callback, bot)
                    callback.answer.assert_called()
                    
                    # Format: PNG
                    callback.data = "fmt:png:sid123"
                    await handle_format_selection(callback, bot)

@pytest.mark.asyncio
async def test_ghost_handlers_all():
    callback = AsyncMock()
    callback.message = MagicMock(spec=Message)
    callback.message.__class__ = Message  # Critical for isinstance check
    callback.message.answer = AsyncMock()
    callback.from_user.id = 123
    callback.answer = AsyncMock()
    
    with patch("tezemoji.presentation.bot.handlers.user.user_repository.get_user_lang", AsyncMock(return_value="uz")):
        for action in ["help", "settings", "stats", "invite", "history"]:
            callback.data = f"ghost:{action}"
            if action == "settings":
                with patch("tezemoji.modules.users.application.user_service.build_language_selector_view", AsyncMock(return_value={"text": "T", "reply_markup": None})):
                    await handle_ghost_btn(callback)
            elif action == "stats":
                with patch("tezemoji.modules.users.application.user_service.get_stats_view", AsyncMock(return_value={"text": "T", "reply_markup": None})):
                    await handle_ghost_btn(callback)
            elif action == "invite":
                with patch("tezemoji.modules.users.application.user_service.get_invite_view", AsyncMock(return_value={"text": "T", "reply_markup": None})):
                    await handle_ghost_btn(callback)
            elif action == "history":
                with patch("tezemoji.modules.users.application.user_service.get_history_view", AsyncMock(return_value={"text": "T", "reply_markup": None})):
                    await handle_ghost_btn(callback)
            else:
                with patch("tezemoji.modules.shared.texts.get_text", return_value="T"):
                    await handle_ghost_btn(callback)
            callback.answer.assert_called()
