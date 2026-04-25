from __future__ import annotations
import asyncio
import json
from unittest.mock import AsyncMock, MagicMock, patch
import pytest
from aiogram.types import Message, CallbackQuery
from tezemoji.presentation.bot.handlers.user import (
    cmd_start, cmd_lang, handle_onboard_lang, handle_pending_lang_lock,
    handle_sticker_msg, cmd_quality, handle_set_quality, cmd_tosticker, cmd_tosticker_cancel,
    handle_batch_format, handle_video_msg
)

@pytest.mark.asyncio
async def test_cmd_start_basic():
    message = AsyncMock(spec=Message)
    # Ensure answer is an AsyncMock
    message.answer = AsyncMock()
    user = MagicMock()
    user.id = 123
    user.username = "testuser"
    user.first_name = "Test"
    message.from_user = user
    message.text = "/start"
    state = AsyncMock()
    bot = MagicMock()
    
    with patch("tezemoji.modules.users.application.user_service.register_user_and_handle_referral", AsyncMock(return_value={"is_new": True, "deep_link": {"type": None}})):
        with patch("tezemoji.modules.users.application.user_service.build_welcome_view", AsyncMock(return_value={"lang": "uz", "text": "Welcome", "reply_markup": MagicMock()})):
            with patch("tezemoji.infrastructure.db.repositories.user_repository.get_lang_confirmed", AsyncMock(return_value=False)):
                await cmd_start(message, bot, state)
                message.answer.assert_awaited()
                state.set_state.assert_called()

@pytest.mark.asyncio
async def test_cmd_lang():
    message = AsyncMock(spec=Message)
    message.answer = AsyncMock()
    user = MagicMock()
    user.id = 123
    message.from_user = user
    
    with patch("tezemoji.modules.users.application.user_service.build_language_selector_view", AsyncMock(return_value={"text": "Select Lang", "reply_markup": MagicMock()})):
        await cmd_lang(message)
        message.answer.assert_awaited()

@pytest.mark.asyncio
async def test_handle_onboard_lang():
    callback = AsyncMock(spec=CallbackQuery)
    callback.answer = AsyncMock()
    callback.data = "onboard:uz"
    user = MagicMock()
    user.id = 123
    user.first_name = "Test"
    callback.from_user = user
    # message inside callback must have answer/edit_text as AsyncMocks
    callback.message = AsyncMock(spec=Message)
    callback.message.edit_text = AsyncMock()
    callback.message.chat = MagicMock() # FIX: add chat mock
    callback.message.chat.id = 123
    
@pytest.mark.asyncio
async def test_handle_sticker_msg():
    message = AsyncMock(spec=Message)
    message.answer = AsyncMock()
    user = MagicMock()
    user.id = 123
    message.from_user = user
    message.sticker = MagicMock()
    message.sticker.file_unique_id = "unique123"
    message.sticker.is_animated = False
    message.sticker.is_video = False
    message.sticker.set_name = "testset"
    
    with patch("tezemoji.presentation.bot.handlers.user.get_lang", AsyncMock(return_value="uz")):
        with patch("tezemoji.infrastructure.db.repositories.user_repository.get_preferred_format", AsyncMock(return_value="png")):
            with patch("tezemoji.infrastructure.db.repositories.user_repository.upsert_user", AsyncMock()):
                with patch("tezemoji.infrastructure.db.repositories.analytics_repository.log_emoji_usage", AsyncMock()):
                    with patch("tezemoji.presentation.bot.handlers.user.show_format_selection", AsyncMock()) as mock_show:
                        await handle_sticker_msg(message)
                        mock_show.assert_awaited()

@pytest.mark.asyncio
async def test_cmd_quality():
    message = AsyncMock(spec=Message)
    message.answer = AsyncMock()
    user = MagicMock()
    user.id = 123
    message.from_user = user
    
    with patch("tezemoji.presentation.bot.handlers.user.get_lang", AsyncMock(return_value="en")):
        with patch("tezemoji.presentation.bot.handlers.user._get_quality", AsyncMock(return_value="high")):
            with patch("tezemoji.modules.shared.texts.get_text", return_value="Select Quality"):
                await cmd_quality(message)
                message.answer.assert_awaited()

@pytest.mark.asyncio
async def test_handle_set_quality():
    callback = AsyncMock(spec=CallbackQuery)
    callback.data = "quality:low"
    user = MagicMock()
    user.id = 123
    callback.from_user = user
    callback.message = AsyncMock(spec=Message)
    callback.message.edit_text = AsyncMock()
    callback.answer = AsyncMock()
    
    with patch("tezemoji.presentation.bot.handlers.user.get_lang", AsyncMock(return_value="uz")):
        with patch("tezemoji.config.settings.redis_client.set", AsyncMock()):
            with patch("tezemoji.modules.shared.texts.get_text", return_value="Quality Set"):
                await handle_set_quality(callback)
                callback.answer.assert_awaited()
                callback.message.edit_text.assert_awaited()

@pytest.mark.asyncio
async def test_cmd_tosticker():
    message = AsyncMock(spec=Message)
    message.answer = AsyncMock()
    user = MagicMock()
    user.id = 123
    message.from_user = user
    state = AsyncMock()
    
    with patch("tezemoji.presentation.bot.handlers.user.get_lang", AsyncMock(return_value="uz")):
        with patch("tezemoji.modules.shared.texts.get_text", return_value="Send Image"):
            await cmd_tosticker(message, state)
            state.set_state.assert_called()
            message.answer.assert_awaited()

@pytest.mark.asyncio
async def test_cmd_tosticker_cancel():
    message = AsyncMock(spec=Message)
    message.answer = AsyncMock()
    user = MagicMock()
    user.id = 123
    message.from_user = user
    state = AsyncMock()
    
    with patch("tezemoji.presentation.bot.handlers.user.get_lang", AsyncMock(return_value="uz")):
        with patch("tezemoji.modules.shared.texts.get_text", return_value="Cancelled"):
            await cmd_tosticker_cancel(message, state)
            state.clear.assert_called()
            message.answer.assert_awaited()

@pytest.mark.asyncio
async def test_handle_batch_format():
    callback = AsyncMock(spec=CallbackQuery)
    callback.data = "bfmt:png:uuid123"
    user = MagicMock()
    user.id = 123
    callback.from_user = user
    callback.message = AsyncMock(spec=Message)
    callback.message.answer = AsyncMock()
    callback.message.edit_reply_markup = AsyncMock()
    callback.answer = AsyncMock()
    
    with patch("tezemoji.presentation.bot.handlers.user.get_lang", AsyncMock(return_value="uz")):
        with patch("tezemoji.presentation.bot.handlers.user.check_limit", AsyncMock(return_value=(True, 0, 100))):
            with patch("tezemoji.presentation.bot.handlers.user.increment_daily_usage", AsyncMock()):
                with patch("tezemoji.config.settings.redis_client.get", AsyncMock(return_value=json.dumps({"emojis": [{"id": "e1", "file_id": "f1", "sticker_type": "tgs"}]}))):
                    with patch("tezemoji.config.settings.redis_client.delete", AsyncMock()):
                        with patch("tezemoji.presentation.bot.handlers.user._get_quality", AsyncMock(return_value="medium")):
                            with patch("tezemoji.presentation.bot.handlers.user.resolve_output_formats", return_value=["png"]):
                                with patch("tezemoji.presentation.bot.handlers.user.check_and_reserve", AsyncMock(return_value=True)):
                                    with patch("tezemoji.infrastructure.container.container.task_queue", return_value=MagicMock()):
                                        await handle_batch_format(callback)
                                        callback.answer.assert_awaited()
                                        callback.message.edit_reply_markup.assert_awaited()

@pytest.mark.asyncio
async def test_handle_video_msg():
    message = AsyncMock()
    status_msg = AsyncMock()
    status_msg.message_id = 456
    message.answer = AsyncMock(return_value=status_msg)
    
    user = MagicMock()
    user.id = 123
    message.from_user = user
    message.video = MagicMock()
    message.video.file_id = "vid123"
    message.animation = None
    message.document = None
    message.chat = MagicMock()
    message.chat.id = 123
    
    with patch("tezemoji.presentation.bot.handlers.user.get_lang", AsyncMock(return_value="uz")):
        with patch("tezemoji.presentation.bot.handlers.user.texts.get_text", return_value="Processing Video"):
            with patch("tezemoji.presentation.bot.handlers.user.container", MagicMock()) as mock_container:
                mock_queue = MagicMock()
                mock_container.task_queue.return_value = mock_queue
                await handle_video_msg(message)
                message.answer.assert_awaited()
                mock_queue.enqueue_video.assert_called_with(123, 456, "vid123", "uz")

@pytest.mark.asyncio
async def test_handle_pending_lang_lock():
    message = AsyncMock(spec=Message)
    message.delete = AsyncMock()
    await handle_pending_lang_lock(message)
    message.delete.assert_called()
