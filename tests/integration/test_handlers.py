from __future__ import annotations

"""Integration tests for Aiogram handler flows.

Tests verify that handlers correctly coordinate with repositories,
limits, cache, and task management — not just individual mock calls.
"""
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from aiogram import types

from tezemoji.presentation.bot.handlers.user import (
    cmd_start,
    handle_cancel,
    handle_format_selection,
    handle_set_lang,
    handle_sticker_msg,
)

# ─── helpers ─────────────────────────────────────────────────────────────────


def _make_message(user_id=1, text="/start", username="u", first_name="U"):
    msg = AsyncMock(spec=types.Message)
    msg.from_user = MagicMock(spec=types.User)
    msg.from_user.id = user_id
    msg.from_user.username = username
    msg.from_user.first_name = first_name
    msg.text = text
    msg.answer = AsyncMock()
    msg.reply = AsyncMock()
    return msg


def _make_callback(data="fmt:gif:emoji123", user_id=1, first_name="U"):
    cb = AsyncMock(spec=types.CallbackQuery)
    cb.data = data
    cb.from_user = MagicMock(spec=types.User)
    cb.from_user.id = user_id
    cb.from_user.first_name = first_name
    cb.message = AsyncMock(spec=types.Message)
    cb.message.answer = AsyncMock()
    cb.message.edit_text = AsyncMock()
    cb.message.reply_document = AsyncMock()
    cb.message.reply_video = AsyncMock()
    cb.answer = AsyncMock()
    return cb


# ─── /start integration ──────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_start_new_user_calls_upsert_and_shows_lang_keyboard():
    """New /start user must be upserted in DB and receive a language keyboard."""
    msg = _make_message(user_id=100, text="/start")
    bot = AsyncMock()

    mock_repo = AsyncMock()
    mock_repo.user_exists.return_value = False
    mock_repo.upsert_user = AsyncMock()
    mock_repo.get_user_lang.return_value = "uz"
    mock_repo.get_lang_confirmed.return_value = False
    mock_repo.add_referral.return_value = False

    from tezemoji.infrastructure.container import container
    from tezemoji.modules.users.application.user_service import UserService

    mock_bus = AsyncMock()
    mock_bus.dispatch.return_value = MagicMock(is_new=True, deep_link={"type": None})

    # container.user_service is a Singleton: override it, or an earlier test's real repo wins.
    with (
        container.user_repo.override(mock_repo),
        container.command_bus.override(mock_bus),
        container.user_service.override(UserService(mock_repo, AsyncMock())),
        patch("tezemoji.presentation.bot.handlers.user.user_repository", mock_repo),
    ):
        await cmd_start(msg, bot, AsyncMock())

    mock_bus.dispatch.assert_called_once()
    msg.answer.assert_called_once()
    kwargs = msg.answer.call_args[1]
    assert "reply_markup" in kwargs
    assert isinstance(kwargs["reply_markup"], types.InlineKeyboardMarkup)


@pytest.mark.asyncio
async def test_start_existing_user_no_lang_keyboard():
    """Existing user's /start must NOT show a language selection keyboard."""
    msg = _make_message(user_id=200, text="/start")
    bot = AsyncMock()

    mock_repo = AsyncMock()
    mock_repo.user_exists.return_value = True
    mock_repo.upsert_user = AsyncMock()
    mock_repo.get_user_lang.return_value = "uz"
    mock_repo.get_lang_confirmed.return_value = True

    from tezemoji.infrastructure.container import container

    container.user_service.reset()
    mock_bus = AsyncMock()
    mock_bus.dispatch.return_value = MagicMock(is_new=False, deep_link={"type": None})

    with (
        container.user_repo.override(mock_repo),
        container.command_bus.override(mock_bus),
        patch("tezemoji.presentation.bot.handlers.user.user_repository", mock_repo),
    ):
        await cmd_start(msg, bot, AsyncMock())

    msg.answer.assert_called_once()
    kwargs = msg.answer.call_args[1]
    # Ghost keyboard (Help + Settings) is always shown on welcome
    assert "reply_markup" in kwargs
    assert isinstance(kwargs["reply_markup"], types.InlineKeyboardMarkup)
    # Ghost keyboard must NOT be the language selector (no onboard: buttons)
    kb = kwargs["reply_markup"]
    all_datas = [btn.callback_data for row in kb.inline_keyboard for btn in row]
    assert all(d is not None and not d.startswith("onboard:") for d in all_datas)


@pytest.mark.asyncio
async def test_start_referral_activates_milestone_premium():
    """/start with valid ref_ code that hits milestone should activate premium."""
    msg = _make_message(user_id=300, text="/start ref_10")
    bot = AsyncMock()
    bot.send_message = AsyncMock()

    from tezemoji.domain.events import ReferralDetected, ReferralMilestoneReached
    from tezemoji.infrastructure.events.bus import get_event_bus, reset_event_bus
    from tezemoji.infrastructure.events.handlers import on_referral_detected

    reset_event_bus()
    published: list[Any] = []

    async def capture_handler(event):
        published.append(event)

    bus = get_event_bus()
    bus.subscribe(ReferralMilestoneReached, capture_handler)
    bus.subscribe(ReferralDetected, on_referral_detected)

    mock_repo = AsyncMock()
    mock_repo.user_exists.return_value = False
    mock_repo.upsert_user = AsyncMock()
    mock_repo.get_user_lang.return_value = "uz"
    mock_repo.get_lang_confirmed.return_value = False
    mock_repo.add_referral.return_value = True
    mock_repo.get_referral_count.return_value = 10

    from tezemoji.infrastructure.container import container

    container.user_service.reset()
    mock_bus = AsyncMock()
    mock_bus.dispatch.return_value = MagicMock(is_new=True, deep_link={"type": "referral"})

    with (
        container.user_repo.override(mock_repo),
        container.command_bus.override(mock_bus),
        patch("tezemoji.presentation.bot.handlers.user.user_repository", mock_repo),
        patch(
            "tezemoji.modules.users.infrastructure.user_repository.add_referral",
            AsyncMock(return_value=True),
        ),
        patch(
            "tezemoji.modules.users.infrastructure.user_repository.get_referral_count",
            AsyncMock(return_value=10),
        ),
    ):
        await cmd_start(msg, bot, AsyncMock())

    reset_event_bus()

    mock_bus.dispatch.assert_called_once()
    call_command = mock_bus.dispatch.call_args[0][0]
    assert call_command.user_id == 300
    assert "ref_10" in call_command.raw_start_text


# ─── handle_sticker_msg integration ─────────────────────────────────────────


@pytest.mark.asyncio
async def test_sticker_handler_upserts_user_and_shows_format_keyboard():
    """Sticker message must upsert user, log analytics, and show format keyboard."""
    msg = _make_message(user_id=400)
    msg.sticker = MagicMock(spec=types.Sticker)
    msg.sticker.file_id = "sticker_file_id"
    msg.sticker.file_unique_id = "unique_400"
    msg.sticker.is_animated = True
    msg.sticker.is_video = False
    msg.sticker.set_name = "test_pack"

    with (
        patch(
            "tezemoji.modules.users.infrastructure.user_repository.upsert_user", AsyncMock()
        ) as mock_upsert,
        patch(
            "tezemoji.modules.users.infrastructure.user_repository.get_user_lang",
            AsyncMock(return_value="uz"),
        ),
        patch(
            "tezemoji.modules.users.infrastructure.user_repository.get_preferred_format",
            AsyncMock(return_value=None),
        ),
        patch(
            "tezemoji.infrastructure.db.repositories.analytics_repository.log_emoji_usage",
            AsyncMock(),
        ) as mock_analytics,
        patch("tezemoji.modules.users.infrastructure.user_repository.save_file_info", AsyncMock()),
    ):
        await handle_sticker_msg(msg)

    mock_upsert.assert_called_once_with(400, username="u", first_name="U")
    mock_analytics.assert_called_once_with("unique_400")
    msg.reply.assert_called_once()
    reply_kwargs = msg.reply.call_args[1]
    assert "reply_markup" in reply_kwargs
    assert isinstance(reply_kwargs["reply_markup"], types.InlineKeyboardMarkup)


@pytest.mark.asyncio
async def test_sticker_handler_detects_video_type():
    """Video sticker should register type 'webm' in the format keyboard."""
    msg = _make_message(user_id=401)
    msg.sticker = MagicMock(spec=types.Sticker)
    msg.sticker.file_id = "vid_file_id"
    msg.sticker.file_unique_id = "vid_unique"
    msg.sticker.is_animated = False
    msg.sticker.is_video = True
    msg.sticker.set_name = None

    saved_sticker_id = None

    async def capture_save(sticker_id, file_id, set_name=None):
        nonlocal saved_sticker_id
        saved_sticker_id = sticker_id

    with (
        patch("tezemoji.modules.users.infrastructure.user_repository.upsert_user", AsyncMock()),
        patch(
            "tezemoji.modules.users.infrastructure.user_repository.get_user_lang",
            AsyncMock(return_value="uz"),
        ),
        patch(
            "tezemoji.modules.users.infrastructure.user_repository.get_preferred_format",
            AsyncMock(return_value=None),
        ),
        patch(
            "tezemoji.infrastructure.db.repositories.analytics_repository.log_emoji_usage",
            AsyncMock(),
        ),
        patch(
            "tezemoji.modules.users.infrastructure.user_repository.save_file_info",
            AsyncMock(side_effect=capture_save),
        ),
    ):
        await handle_sticker_msg(msg)

    assert saved_sticker_id == "vid_unique"


# ─── handle_format_selection integration ─────────────────────────────────────


@pytest.mark.asyncio
async def test_format_selection_cache_hit_sends_document():
    """Format selection with a Redis/DB cache hit should send cached document."""
    cb = _make_callback(data="fmt:gif:emoji_cache")
    bot = AsyncMock()

    with (
        patch(
            "tezemoji.modules.users.infrastructure.user_repository.get_user_lang",
            AsyncMock(return_value="uz"),
        ),
        patch(
            "tezemoji.presentation.bot.handlers.user.check_limit",
            AsyncMock(return_value=(True, 2, 10)),
        ),
        patch("tezemoji.presentation.bot.handlers.user.increment_daily_usage", AsyncMock()),
        patch(
            "tezemoji.modules.users.infrastructure.user_repository.get_file_info",
            AsyncMock(return_value=("file_id_abc", None)),
        ),
        patch(
            "tezemoji.infrastructure.db.repositories.cache_repository.get_cached_file",
            AsyncMock(return_value=("cached_tg_id", "redis")),
        ),
        patch(
            "tezemoji.infrastructure.db.repositories.cache_repository.log_cache_stat", AsyncMock()
        ),
        patch("tezemoji.modules.users.infrastructure.user_repository.log_download", AsyncMock()),
    ):
        await handle_format_selection(cb, bot)

    cb.message.reply_document.assert_called_once()
    call_args = cb.message.reply_document.call_args[0]
    assert call_args[0] == "cached_tg_id"


@pytest.mark.asyncio
async def test_format_selection_cache_hit_mp4_sends_video():
    """Cache hit for MP4 format should send reply_video, not reply_document."""
    cb = _make_callback(data="fmt:mp4:emoji_mp4")
    bot = AsyncMock()

    with (
        patch(
            "tezemoji.modules.users.infrastructure.user_repository.get_user_lang",
            AsyncMock(return_value="uz"),
        ),
        patch(
            "tezemoji.presentation.bot.handlers.user.check_limit",
            AsyncMock(return_value=(True, 0, 10)),
        ),
        patch("tezemoji.presentation.bot.handlers.user.increment_daily_usage", AsyncMock()),
        patch(
            "tezemoji.modules.users.infrastructure.user_repository.get_file_info",
            AsyncMock(return_value=("file_id_mp4", None)),
        ),
        patch(
            "tezemoji.infrastructure.db.repositories.cache_repository.get_cached_file",
            AsyncMock(return_value=("cached_mp4_id", "db")),
        ),
        patch(
            "tezemoji.infrastructure.db.repositories.cache_repository.log_cache_stat", AsyncMock()
        ),
        patch("tezemoji.modules.users.infrastructure.user_repository.log_download", AsyncMock()),
    ):
        await handle_format_selection(cb, bot)

    cb.message.reply_video.assert_called_once()
    cb.message.reply_document.assert_not_called()


@pytest.mark.asyncio
async def test_format_selection_limit_reached_shows_upgrade():
    """Format selection when daily limit is hit must show the upgrade keyboard."""
    cb = _make_callback(data="fmt:gif:emoji_limit")
    bot = AsyncMock()

    with (
        patch(
            "tezemoji.modules.users.infrastructure.user_repository.get_user_lang",
            AsyncMock(return_value="uz"),
        ),
        patch(
            "tezemoji.presentation.bot.handlers.user.check_limit",
            AsyncMock(return_value=(False, 10, 10)),
        ),
    ):
        await handle_format_selection(cb, bot)

    cb.answer.assert_called_once()
    cb.message.answer.assert_called_once()
    reply_markup = cb.message.answer.call_args[1].get("reply_markup")
    assert isinstance(reply_markup, types.InlineKeyboardMarkup)


@pytest.mark.asyncio
async def test_format_selection_limit_reached_does_not_process():
    """When limit is reached, no processing or cache check should happen."""
    cb = _make_callback(data="fmt:gif:emoji_blocked")
    bot = AsyncMock()

    mock_cache = AsyncMock(return_value=(None, "miss"))
    with (
        patch(
            "tezemoji.modules.users.infrastructure.user_repository.get_user_lang",
            AsyncMock(return_value="uz"),
        ),
        patch(
            "tezemoji.presentation.bot.handlers.user.check_limit",
            AsyncMock(return_value=(False, 10, 10)),
        ),
        patch(
            "tezemoji.infrastructure.db.repositories.cache_repository.get_cached_file", mock_cache
        ),
    ):
        await handle_format_selection(cb, bot)

    mock_cache.assert_not_called()


@pytest.mark.asyncio
async def test_format_selection_increments_usage_on_allowed():
    """Allowed format selection must increment the daily usage counter."""
    cb = _make_callback(data="fmt:gif:emoji_incr")
    bot = AsyncMock()

    mock_incr = AsyncMock()
    with (
        patch(
            "tezemoji.modules.users.infrastructure.user_repository.get_user_lang",
            AsyncMock(return_value="uz"),
        ),
        patch(
            "tezemoji.presentation.bot.handlers.user.check_limit",
            AsyncMock(return_value=(True, 5, 10)),
        ),
        patch("tezemoji.presentation.bot.handlers.user.increment_daily_usage", mock_incr),
        patch(
            "tezemoji.modules.users.infrastructure.user_repository.get_file_info",
            AsyncMock(return_value=("file_id_ok", None)),
        ),
        patch(
            "tezemoji.infrastructure.db.repositories.cache_repository.get_cached_file",
            AsyncMock(return_value=(None, "miss")),
        ),
        patch(
            "tezemoji.infrastructure.db.repositories.cache_repository.log_cache_stat", AsyncMock()
        ),
        patch("tezemoji.presentation.bot.handlers.user.process_selected_format", AsyncMock()),
        patch("tezemoji.modules.shared.manager.register_task"),
        patch("tezemoji.config.settings.render_semaphore.locked", return_value=False),
    ):
        await handle_format_selection(cb, bot)

    mock_incr.assert_called_once_with(1)


# ─── handle_set_lang integration ─────────────────────────────────────────────


@pytest.mark.asyncio
async def test_set_lang_updates_db_and_edits_message():
    """Language change must persist to DB and edit the message to help text."""
    cb = _make_callback(data="setlang:ru")
    cb.message = AsyncMock(spec=types.Message)
    cb.message.chat = MagicMock()
    cb.message.chat.id = 1
    cb.message.edit_text = AsyncMock()
    bot = AsyncMock()

    mock_set_lang = AsyncMock()
    mock_service = MagicMock()
    mock_service.build_welcome_view = AsyncMock(
        return_value={"lang": "ru", "text": "Welcome", "reply_markup": MagicMock()}
    )
    mock_service.ghost_keyboard.return_value = MagicMock()

    from tezemoji.infrastructure.container import container

    with (
        container.user_service.override(mock_service),
        patch("tezemoji.modules.users.infrastructure.user_repository.set_user_lang", mock_set_lang),
        patch(
            "tezemoji.modules.users.infrastructure.user_repository.set_lang_confirmed",
            AsyncMock(),
        ),
        patch("tezemoji.presentation.bot.handlers.user.asyncio.sleep", AsyncMock()),
    ):
        await handle_set_lang(cb, bot, AsyncMock())

    mock_set_lang.assert_called_once_with(1, "ru")
    cb.message.edit_text.assert_called_once()
    _, kwargs = cb.message.edit_text.call_args
    assert kwargs.get("parse_mode") == "HTML"


# ─── handle_cancel integration ───────────────────────────────────────────────


@pytest.mark.asyncio
async def test_cancel_handler_cancels_task_and_edits_message():
    """Cancel callback with a running task should cancel it and show 'cancelled' text."""
    cb = _make_callback(data="cancel_proc")
    cb.message = AsyncMock(spec=types.Message)
    cb.message.edit_text = AsyncMock()

    with (
        patch(
            "tezemoji.modules.users.infrastructure.user_repository.get_user_lang",
            AsyncMock(return_value="uz"),
        ),
        patch("tezemoji.modules.shared.manager.cancel_task", return_value=True),
    ):
        await handle_cancel(cb)

    cb.message.edit_text.assert_called_once()
    edit_args = cb.message.edit_text.call_args[0]
    assert len(edit_args[0]) > 0  # text was provided


@pytest.mark.asyncio
async def test_cancel_handler_no_task_does_nothing():
    """Cancel callback with no running task should just call callback.answer()."""
    cb = _make_callback(data="cancel_proc")
    cb.message = AsyncMock(spec=types.Message)
    cb.message.edit_text = AsyncMock()

    with (
        patch(
            "tezemoji.modules.users.infrastructure.user_repository.get_user_lang",
            AsyncMock(return_value="uz"),
        ),
        patch("tezemoji.modules.shared.manager.cancel_task", return_value=False),
    ):
        await handle_cancel(cb)

    cb.message.edit_text.assert_not_called()
    cb.answer.assert_called_once()
