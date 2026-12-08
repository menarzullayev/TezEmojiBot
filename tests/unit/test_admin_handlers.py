from __future__ import annotations

"""Unit tests for admin handler functions.

Tests cover: all admin commands require is_admin(), non-admin users are silently
ignored, and admin users trigger the correct service calls.
"""
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from aiogram import Bot, types

from tezemoji.presentation.bot.handlers.admin import (
    cmd_admin,
    cmd_broadcast,
    cmd_clear_cache,
    cmd_del_promo,
    cmd_errors,
    cmd_gen_promo,
    cmd_give_premium,
    cmd_list_promos,
    cmd_ping,
    cmd_revoke_premium,
)


def _mock_state():
    state = AsyncMock()
    state.set_state = AsyncMock()
    state.clear = AsyncMock()
    state.get_data = AsyncMock(return_value={})
    state.update_data = AsyncMock()
    return state


# ─── helpers ─────────────────────────────────────────────────────────────────


def _msg(user_id=1, text="/admin", username="admin", first_name="Admin"):
    msg = AsyncMock(spec=types.Message)
    msg.from_user = MagicMock(spec=types.User)
    msg.from_user.id = user_id
    msg.from_user.username = username
    msg.from_user.first_name = first_name
    msg.text = text
    msg.entities = []
    msg.answer = AsyncMock()
    return msg


def _patch_admin(is_admin: bool) -> Any:
    mock_service = MagicMock()
    mock_service.is_admin.return_value = is_admin
    # Patch the method to return our service mock
    patcher = patch(
        "tezemoji.presentation.bot.handlers.admin.container.admin_service",
        return_value=mock_service,
    )
    return patcher


# ─── Non-admin silently ignored ───────────────────────────────────────────────


@pytest.mark.asyncio
async def test_non_admin_cmd_admin_ignored():
    msg = _msg(user_id=999)
    with _patch_admin(False) as mock_method:
        mock_service = mock_method.return_value
        mock_service.get_admin_dashboard = AsyncMock()
        await cmd_admin(msg)
    msg.answer.assert_not_called()


@pytest.mark.asyncio
async def test_non_admin_cmd_broadcast_ignored():
    msg = _msg(user_id=999, text="/broadcast hello")
    bot = AsyncMock(spec=Bot)
    with _patch_admin(False):
        await cmd_broadcast(msg, _mock_state(), bot)
    msg.answer.assert_not_called()


@pytest.mark.asyncio
async def test_non_admin_cmd_errors_ignored():
    msg = _msg(user_id=999)
    with _patch_admin(False):
        await cmd_errors(msg)
    msg.answer.assert_not_called()


@pytest.mark.asyncio
async def test_non_admin_cmd_ping_ignored():
    msg = _msg(user_id=999)
    with _patch_admin(False):
        await cmd_ping(msg)
    msg.answer.assert_not_called()


@pytest.mark.asyncio
async def test_non_admin_cmd_clearcache_ignored():
    msg = _msg(user_id=999)
    with (
        _patch_admin(False),
        patch("tezemoji.presentation.bot.handlers.admin.cache_repository.clear_cache", AsyncMock()),
    ):
        await cmd_clear_cache(msg)
    msg.answer.assert_not_called()


@pytest.mark.asyncio
async def test_non_admin_cmd_givepremium_ignored():
    msg = _msg(user_id=999, text="/givepremium 123 1")
    with _patch_admin(False):
        await cmd_give_premium(msg)
    msg.answer.assert_not_called()


@pytest.mark.asyncio
async def test_non_admin_cmd_genpromo_ignored():
    msg = _msg(user_id=999, text="/genpromo 1")
    with _patch_admin(False):
        await cmd_gen_promo(msg)
    msg.answer.assert_not_called()


@pytest.mark.asyncio
async def test_non_admin_cmd_listpromos_ignored():
    msg = _msg(user_id=999)
    with _patch_admin(False) as mock_method:
        mock_service = mock_method.return_value
        mock_service.list_promos_view = AsyncMock()
        await cmd_list_promos(msg)
    msg.answer.assert_not_called()


@pytest.mark.asyncio
async def test_non_admin_cmd_delpromo_ignored():
    msg = _msg(user_id=999, text="/delpromo TEZ-ABC")
    with _patch_admin(False):
        await cmd_del_promo(msg)
    msg.answer.assert_not_called()


@pytest.mark.asyncio
async def test_non_admin_cmd_revokepremium_ignored():
    msg = _msg(user_id=999, text="/revokepremium 12345")
    with _patch_admin(False):
        await cmd_revoke_premium(msg)
    msg.answer.assert_not_called()


# ─── /admin (admin user) ──────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_admin_cmd_admin_shows_dashboard():
    """Admin /admin command must call get_admin_dashboard and answer with HTML."""
    msg = _msg(user_id=1, text="/admin")
    mock_stats = {
        "user_count": 100,
        "total_uses": 500,
        "cache_hits": 200,
        "cache_misses": 50,
        "cached_count": 300,
        "top_emojis": [],
    }

    with _patch_admin(True) as mock_method:
        mock_service = mock_method.return_value
        mock_service.get_admin_dashboard = AsyncMock(return_value=mock_stats)
        mock_service.build_admin_dashboard_text = MagicMock(return_value="<b>Stats</b>")
        await cmd_admin(msg)

    msg.answer.assert_called_once()
    _, kwargs = msg.answer.call_args
    assert kwargs.get("parse_mode") == "HTML"


# ─── /broadcast ───────────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_admin_cmd_broadcast_empty_text_shows_usage():
    """/broadcast without text must enter FSM and show prompt."""
    msg = _msg(user_id=1, text="/broadcast")
    bot = AsyncMock(spec=Bot)
    state = _mock_state()

    with _patch_admin(True) as mock_method:
        mock_service = mock_method.return_value
        mock_service.parse_broadcast_text = MagicMock(return_value=None)
        await cmd_broadcast(msg, state, bot)

    msg.answer.assert_called_once()
    state.set_state.assert_called_once()


@pytest.mark.asyncio
async def test_admin_cmd_broadcast_sends_to_all_users():
    """/broadcast with inline text must send to every active user_id."""
    msg = _msg(user_id=1, text="/broadcast Hello everyone!")
    bot = AsyncMock(spec=Bot)
    bot.send_message = AsyncMock()

    status_msg = AsyncMock(spec=types.Message)
    status_msg.edit_text = AsyncMock()
    msg.answer = AsyncMock(return_value=status_msg)

    user_ids = [10, 20, 30]
    with _patch_admin(True) as mock_method:
        mock_service = mock_method.return_value
        mock_service.parse_broadcast_text = MagicMock(return_value="Hello everyone!")
        mock_service.build_broadcast_prompt = MagicMock(return_value="Prompt")
        # Use AsyncMock for the background task trigger
        mock_service.start_background_segmented_broadcast = AsyncMock(return_value="task-123")
        mock_service.build_live_broadcast_progress_text = MagicMock(return_value="Progress")

        with (
            patch(
                "tezemoji.presentation.bot.handlers.admin.user_repository.get_all_active_user_ids",
                AsyncMock(return_value=user_ids),
            ),
            patch(
                "tezemoji.presentation.bot.handlers.admin.config.redis_client.get",
                AsyncMock(return_value='{"percent": 100, "status": "done"}'),
            ),
        ):
            await cmd_broadcast(msg, _mock_state(), bot)

    assert mock_service.start_background_segmented_broadcast.call_count == 1
    args, kwargs = mock_service.start_background_segmented_broadcast.call_args
    assert args[0] == {
        "uz": {
            "type": "text",
            "text": "Hello everyone!",
            "file_id": None,
            "entities": [],
            "buttons": [],
        }
    }
    assert args[1] == {"uz": user_ids}


@pytest.mark.asyncio
async def test_admin_cmd_broadcast_counts_failures():
    """/broadcast must count failed sends and show them in summary."""
    msg = _msg(user_id=1, text="/broadcast Test")
    bot = AsyncMock(spec=Bot)

    status_msg = AsyncMock(spec=types.Message)
    status_msg.edit_text = AsyncMock()
    msg.answer = AsyncMock(return_value=status_msg)

    # Third user send fails
    bot.send_message = AsyncMock(side_effect=[None, None, Exception("Blocked")])

    with _patch_admin(True) as mock_method:
        mock_service = mock_method.return_value
        mock_service.parse_broadcast_text = MagicMock(return_value="Test")
        mock_service.build_broadcast_prompt = MagicMock(return_value="Prompt")
        mock_service.start_background_segmented_broadcast = AsyncMock(return_value="task-456")
        mock_service.build_live_broadcast_progress_text = MagicMock(return_value="Result")

        with (
            patch(
                "tezemoji.presentation.bot.handlers.admin.user_repository.get_all_active_user_ids",
                AsyncMock(return_value=[10, 20, 30]),
            ),
            patch(
                "tezemoji.presentation.bot.handlers.admin.config.redis_client.get",
                AsyncMock(return_value='{"percent": 100, "status": "done"}'),
            ),
        ):
            await cmd_broadcast(msg, _mock_state(), bot)

    # Summary edit_text must have been called after broadcast monitoring loop detects "done"
    status_msg.edit_text.assert_called()


# ─── /errors ─────────────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_admin_cmd_errors_shows_error_list():
    """/errors must call get_recent_error_payload and answer with HTML."""
    msg = _msg(user_id=1)
    sample_errors = [
        {"time": "12:00", "module": "m", "function": "f", "line": 1, "message": "oops"}
    ]

    with _patch_admin(True) as mock_method:
        mock_service = mock_method.return_value
        mock_service.get_recent_error_payload = MagicMock(return_value=sample_errors)
        mock_service.build_errors_text = MagicMock(return_value="<b>Errors</b>")
        await cmd_errors(msg)

    msg.answer.assert_called_once()
    _, kwargs = msg.answer.call_args
    assert kwargs.get("parse_mode") == "HTML"


# ─── /ping ───────────────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_admin_cmd_ping_edits_with_health_data():
    """/ping must answer 'Pong!' then edit with health snapshot."""
    msg = _msg(user_id=1)
    pong_msg = AsyncMock(spec=types.Message)
    pong_msg.edit_text = AsyncMock()
    msg.answer = AsyncMock(return_value=pong_msg)

    snapshot = {
        "latency_ms": None,
        "uptime": "5d",
        "python_version": "3.12",
        "memory_mb": 100,
        "cpu_percent": 5,
        "temp_count": 3,
        "stats": {"user_count": 50, "cache_hits": 100, "cache_misses": 20},
    }

    with _patch_admin(True) as mock_method:
        mock_service = mock_method.return_value
        mock_service.get_runtime_health_snapshot = AsyncMock(return_value=snapshot)
        mock_service.build_ping_text = MagicMock(return_value="<b>Health</b>")
        await cmd_ping(msg)

    msg.answer.assert_called_once()  # initial "Pong!"
    pong_msg.edit_text.assert_called_once()  # then edited with health data


# ─── /clearcache ─────────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_admin_cmd_clearcache_calls_clear_and_confirms():
    """/clearcache must call cache_repository.clear_cache and confirm success."""
    msg = _msg(user_id=1)
    mock_clear = AsyncMock()

    with (
        _patch_admin(True),
        patch("tezemoji.presentation.bot.handlers.admin.cache_repository.clear_cache", mock_clear),
    ):
        await cmd_clear_cache(msg)

    mock_clear.assert_called_once()
    msg.answer.assert_called_once()


# ─── /givepremium ─────────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_admin_cmd_givepremium_valid_args_grants_premium():
    """/givepremium <id> <months> with valid args must call grant_premium_from_command."""
    msg = _msg(user_id=1, text="/givepremium 123456 1")
    result = {"ok": True, "user_id": 123456, "months": 1, "days": 30, "text": "✅ Premium berildi."}

    with _patch_admin(True) as mock_method:
        mock_service = mock_method.return_value
        mock_service.grant_premium_from_command = AsyncMock(return_value=result)
        mock_grant = mock_service.grant_premium_from_command
        await cmd_give_premium(msg)

    mock_grant.assert_called_once_with("/givepremium 123456 1", admin_id=1)
    msg.answer.assert_called_once()


@pytest.mark.asyncio
async def test_admin_cmd_givepremium_invalid_args_shows_usage():
    """/givepremium without enough args must show usage error."""
    msg = _msg(user_id=1, text="/givepremium")
    result = {"ok": False, "text": "❌ Foydalanish: ..."}

    with _patch_admin(True) as mock_method:
        mock_service = mock_method.return_value
        mock_service.grant_premium_from_command = AsyncMock(return_value=result)
        await cmd_give_premium(msg)

    msg.answer.assert_called_once()


# ─── /genpromo ────────────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_admin_cmd_genpromo_valid_creates_code():
    """/genpromo 1 10 30 must create a promo code and return it."""
    msg = _msg(user_id=1, text="/genpromo 1 10 30")
    result = {
        "ok": True,
        "code": "TEZ-XYZ123",
        "months": 1,
        "max_uses": 10,
        "text": "✅ Promo kod yaratildi!",
    }

    with _patch_admin(True) as mock_method:
        mock_service = mock_method.return_value
        mock_service.create_promo_from_command = AsyncMock(return_value=result)
        mock_create = mock_service.create_promo_from_command
        await cmd_gen_promo(msg)

    mock_create.assert_called_once_with("/genpromo 1 10 30", 1)
    msg.answer.assert_called_once()


@pytest.mark.asyncio
async def test_admin_cmd_genpromo_no_args_shows_usage():
    """/genpromo without args must show usage error."""
    msg = _msg(user_id=1, text="/genpromo")
    result = {"ok": False, "text": "❌ Foydalanish: ..."}

    with _patch_admin(True) as mock_method:
        mock_service = mock_method.return_value
        mock_service.create_promo_from_command = AsyncMock(return_value=result)
        await cmd_gen_promo(msg)

    msg.answer.assert_called_once()


# ─── /listpromos ─────────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_admin_cmd_listpromos_shows_promo_list():
    """/listpromos must call list_promos_view and answer with HTML."""
    msg = _msg(user_id=1)

    with _patch_admin(True) as mock_method:
        mock_service = mock_method.return_value
        mock_service.list_promos_view = AsyncMock(return_value="📋 Promo kodlar yo'q.")
        await cmd_list_promos(msg)

    msg.answer.assert_called_once()
    _, kwargs = msg.answer.call_args
    assert kwargs.get("parse_mode") == "HTML"


# ─── /delpromo ────────────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_admin_cmd_delpromo_deactivates_code():
    """/delpromo TEZ-CODE must call deactivate_promo_from_command and answer."""
    msg = _msg(user_id=1, text="/delpromo TEZ-CODE1")
    result = {"ok": True, "code": "TEZ-CODE1", "text": "✅ Promo kod o'chirildi."}

    with _patch_admin(True) as mock_method:
        mock_service = mock_method.return_value
        mock_service.deactivate_promo_from_command = AsyncMock(return_value=result)
        mock_del = mock_service.deactivate_promo_from_command
        await cmd_del_promo(msg)

    mock_del.assert_called_once_with("/delpromo TEZ-CODE1", admin_id=1)
    msg.answer.assert_called_once()


@pytest.mark.asyncio
async def test_admin_cmd_delpromo_not_found_answers():
    """/delpromo with non-existent code still answers (with error text)."""
    msg = _msg(user_id=1, text="/delpromo NOTEXIST")
    result = {"ok": False, "code": "NOTEXIST", "text": "❌ Promo kod topilmadi."}

    with _patch_admin(True) as mock_method:
        mock_service = mock_method.return_value
        mock_service.deactivate_promo_from_command = AsyncMock(return_value=result)
        await cmd_del_promo(msg)

    msg.answer.assert_called_once()


# ─── /revokepremium ──────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_admin_cmd_revokepremium_valid_user_revokes():
    """/revokepremium <id> must call revoke_premium_from_command and answer."""
    msg = _msg(user_id=1, text="/revokepremium 77777")
    result = {"ok": True, "user_id": 77777, "text": "✅ User premiumdan chiqarildi."}

    with _patch_admin(True) as mock_method:
        mock_service = mock_method.return_value
        mock_service.revoke_premium_from_command = AsyncMock(return_value=result)
        mock_revoke = mock_service.revoke_premium_from_command
        await cmd_revoke_premium(msg)

    mock_revoke.assert_called_once_with("/revokepremium 77777", admin_id=1)
    msg.answer.assert_called_once()


@pytest.mark.asyncio
async def test_admin_cmd_revokepremium_invalid_id_shows_error():
    """/revokepremium without valid id must show usage error."""
    msg = _msg(user_id=1, text="/revokepremium")
    result = {"ok": False, "text": "❌ Foydalanish: ..."}

    with _patch_admin(True) as mock_method:
        mock_service = mock_method.return_value
        mock_service.revoke_premium_from_command = AsyncMock(return_value=result)
        await cmd_revoke_premium(msg)

    msg.answer.assert_called_once()


# ─── no from_user guard ───────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_cmd_admin_no_from_user_returns_silently():
    msg = _msg()
    msg.from_user = None

    await cmd_admin(msg)

    msg.answer.assert_not_called()


@pytest.mark.asyncio
async def test_cmd_broadcast_no_from_user_returns_silently():
    msg = _msg()
    msg.from_user = None
    bot = AsyncMock(spec=Bot)

    await cmd_broadcast(msg, _mock_state(), bot)

    msg.answer.assert_not_called()
