from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from aiogram.types import CallbackQuery, Message

from tezemoji.presentation.bot.handlers.user import (
    cmd_lang,
    cmd_quality,
    cmd_start,
    cmd_tosticker,
    cmd_tosticker_cancel,
    handle_batch_format,
    handle_pending_lang_lock,
    handle_set_quality,
    handle_sticker_msg,
    handle_video_msg,
)

# ─── helpers ─────────────────────────────────────────────────────────────────


def _patch_user():
    mock_service = MagicMock()
    return patch(
        "tezemoji.presentation.bot.handlers.user.container.user_service", return_value=mock_service
    )


def _patch_bus():
    mock_bus = MagicMock()
    return patch(
        "tezemoji.presentation.bot.handlers.user.container.command_bus", return_value=mock_bus
    )


@pytest.mark.asyncio
async def test_cmd_start_basic():
    message = AsyncMock(spec=Message)
    message.answer = AsyncMock()
    user = MagicMock()
    user.id = 123
    user.username = "testuser"
    user.first_name = "Test"
    message.from_user = user
    message.text = "/start"
    state = AsyncMock()
    bot = MagicMock()

    with _patch_user() as mock_user_method, _patch_bus() as mock_bus_method:
        mock_service = mock_user_method.return_value
        mock_bus = mock_bus_method.return_value

        mock_bus.dispatch = AsyncMock(return_value=MagicMock(is_new=True, deep_link={"type": None}))
        mock_service.build_welcome_view = AsyncMock(
            return_value={"lang": "uz", "text": "Welcome", "reply_markup": MagicMock()}
        )

        with patch(
            "tezemoji.presentation.bot.handlers.user.user_repository.get_lang_confirmed",
            AsyncMock(return_value=False),
        ):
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

    with _patch_user() as mock_method:
        mock_service = mock_method.return_value
        mock_service.build_language_selector_view = AsyncMock(
            return_value={"text": "Select Lang", "reply_markup": MagicMock()}
        )
        await cmd_lang(message)
        message.answer.assert_awaited()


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

    with (
        patch(
            "tezemoji.presentation.bot.handlers.user.user_repository.get_user_lang",
            AsyncMock(return_value="uz"),
        ),
        patch(
            "tezemoji.infrastructure.db.repositories.user_repository.get_preferred_format",
            AsyncMock(return_value="png"),
        ),
        patch("tezemoji.infrastructure.db.repositories.user_repository.upsert_user", AsyncMock()),
        patch(
            "tezemoji.infrastructure.db.repositories.analytics_repository.log_emoji_usage",
            AsyncMock(),
        ),
        patch(
            "tezemoji.presentation.bot.handlers.user.show_format_selection", AsyncMock()
        ) as mock_show,
    ):
        await handle_sticker_msg(message)
        mock_show.assert_awaited()


@pytest.mark.asyncio
async def test_cmd_quality():
    message = AsyncMock(spec=Message)
    message.answer = AsyncMock()
    user = MagicMock()
    user.id = 123
    message.from_user = user

    with patch(
        "tezemoji.presentation.bot.handlers.user.user_repository.get_user_lang",
        AsyncMock(return_value="en"),
    ):
        await cmd_quality(message)
        message.answer.assert_awaited()


@pytest.mark.asyncio
async def test_handle_set_quality():
    callback = AsyncMock(spec=CallbackQuery)
    callback.answer = AsyncMock()
    callback.data = "quality:high"
    user = MagicMock()
    user.id = 123
    callback.from_user = user
    callback.message = AsyncMock(spec=Message)
    callback.message.edit_text = AsyncMock()

    with (
        patch(
            "tezemoji.presentation.bot.handlers.user.user_repository.get_user_lang",
            AsyncMock(return_value="en"),
        ),
        patch("tezemoji.presentation.bot.handlers.user.config.redis_client.set", AsyncMock()),
    ):
        await handle_set_quality(callback)
        callback.answer.assert_awaited()
        callback.message.edit_text.assert_awaited()


@pytest.mark.asyncio
async def test_cmd_tosticker_start():
    message = AsyncMock(spec=Message)
    message.answer = AsyncMock()
    user = MagicMock()
    user.id = 123
    message.from_user = user
    state = AsyncMock()

    with patch(
        "tezemoji.presentation.bot.handlers.user.user_repository.get_user_lang",
        AsyncMock(return_value="uz"),
    ):
        await cmd_tosticker(message, state)
        message.answer.assert_awaited()
        state.set_state.assert_called()


@pytest.mark.asyncio
async def test_cmd_tosticker_cancel():
    message = AsyncMock(spec=Message)
    message.answer = AsyncMock()
    user = MagicMock()
    user.id = 123
    message.from_user = user
    state = AsyncMock()

    with patch(
        "tezemoji.presentation.bot.handlers.user.user_repository.get_user_lang",
        AsyncMock(return_value="uz"),
    ):
        await cmd_tosticker_cancel(message, state)
        message.answer.assert_awaited()
        state.clear.assert_called()


@pytest.mark.asyncio
async def test_handle_video_msg_converts():
    message = AsyncMock(spec=Message)
    status_msg = AsyncMock(spec=Message)
    status_msg.message_id = 789
    status_msg.edit_text = AsyncMock()
    message.answer = AsyncMock(return_value=status_msg)

    user = MagicMock()
    user.id = 123
    message.from_user = user
    message.video = MagicMock()
    message.video.file_id = "vid123"
    message.chat = MagicMock()
    message.chat.id = 456

    with (
        patch(
            "tezemoji.presentation.bot.handlers.user.user_repository.get_user_lang",
            AsyncMock(return_value="en"),
        ),
        patch(
            "tezemoji.presentation.bot.handlers.user.container.task_queue", return_value=MagicMock()
        ) as mock_queue_method,
    ):
        mock_queue = mock_queue_method.return_value
        mock_queue.enqueue_video = MagicMock()

        await handle_video_msg(message)
        message.answer.assert_awaited()
        mock_queue.enqueue_video.assert_called_once()


@pytest.mark.asyncio
async def test_handle_batch_format():
    callback = AsyncMock(spec=CallbackQuery)
    callback.answer = AsyncMock()
    callback.data = "bfmt:webp:uuid123"
    user = MagicMock()
    user.id = 123
    callback.from_user = user
    callback.message = AsyncMock(spec=Message)

    with (
        patch(
            "tezemoji.presentation.bot.handlers.user.check_limit",
            AsyncMock(return_value=(True, 0, 10)),
        ),
        patch("tezemoji.presentation.bot.handlers.user.increment_daily_usage", AsyncMock()),
        patch(
            "tezemoji.presentation.bot.handlers.user.user_repository.get_user_lang",
            AsyncMock(return_value="en"),
        ),
        patch(
            "tezemoji.presentation.bot.handlers.user.config.redis_client.get",
            AsyncMock(return_value=None),
        ),
    ):
        await handle_batch_format(callback)
        callback.answer.assert_awaited()


@pytest.mark.asyncio
async def test_handle_pending_lang_lock():
    message = AsyncMock(spec=Message)
    message.from_user = MagicMock()
    message.from_user.id = 123
    message.delete = AsyncMock()

    await handle_pending_lang_lock(message)
    message.delete.assert_awaited()
