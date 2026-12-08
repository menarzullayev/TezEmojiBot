from __future__ import annotations

from datetime import datetime
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from aiogram import types
from aiogram.types import InlineKeyboardMarkup

from tezemoji.infrastructure.container import container
from tezemoji.presentation.bot.handlers.admin import (
    cmd_ban,
    cmd_server,
    cmd_unban,
    cmd_user_profile,
)
from tezemoji.presentation.bot.middleware.ban_check import BanCheckMiddleware

# ─── helpers ─────────────────────────────────────────────────────────────────


def _msg(user_id=1, text="/admin", username="admin", first_name="Admin"):
    msg = AsyncMock(spec=types.Message)
    msg.from_user = MagicMock(spec=types.User)
    msg.from_user.id = user_id
    msg.from_user.username = username
    msg.from_user.first_name = first_name
    msg.text = text
    msg.photo = None
    msg.video = None
    msg.entities = None
    msg.caption = None
    msg.caption_entities = None
    msg.answer = AsyncMock()
    return msg


@pytest.fixture
def admin_service():
    return container.admin_service()


def _patch_admin(is_admin: bool) -> Any:
    return patch(
        "tezemoji.presentation.bot.handlers.admin.container.admin_service",
        return_value=MagicMock(is_admin=MagicMock(return_value=is_admin)),
    )


# ─── parse_schedbroadcast_args ────────────────────────────────────────────────


def test_parse_schedbroadcast_args_valid(admin_service):
    result = admin_service.parse_schedbroadcast_args("/schedbroadcast 2026-04-21 18:00")
    assert result["ok"] is True
    assert isinstance(result["scheduled_at"], datetime)
    assert result["scheduled_at"].hour == 18
    assert result["scheduled_at"].minute == 0


def test_parse_schedbroadcast_args_missing_time(admin_service):
    result = admin_service.parse_schedbroadcast_args("/schedbroadcast 2026-04-21")
    assert result["ok"] is False
    assert "Foydalanish" in result["text"]


def test_parse_schedbroadcast_args_no_args(admin_service):
    result = admin_service.parse_schedbroadcast_args("/schedbroadcast")
    assert result["ok"] is False


def test_parse_schedbroadcast_args_invalid_format(admin_service):
    result = admin_service.parse_schedbroadcast_args("/schedbroadcast 21/04/2026 18:00")
    assert result["ok"] is False


def test_parse_schedbroadcast_args_none(admin_service):
    result = admin_service.parse_schedbroadcast_args(None)
    assert result["ok"] is False


# ─── build_user_profile_text ─────────────────────────────────────────────────


def test_build_user_profile_text_active_user(admin_service):
    profile = {
        "user_id": 123,
        "first_name": "Test",
        "username": "testuser",
        "joined_at": datetime(2025, 1, 1),
        "total_downloads": 42,
        "referral_count": 3,
        "is_premium": False,
        "is_banned": False,
        "ban_reason": None,
    }
    text = admin_service.build_user_profile_text(profile)
    assert "123" in text
    assert "testuser" in text
    assert "42" in text
    assert "Faol" in text


def test_build_user_profile_text_banned_with_reason(admin_service):
    profile = {
        "user_id": 456,
        "first_name": "Banned",
        "username": None,
        "joined_at": None,
        "total_downloads": 0,
        "referral_count": 0,
        "is_premium": False,
        "is_banned": True,
        "ban_reason": "Spam",
    }
    text = admin_service.build_user_profile_text(profile)
    assert "Bloklangan" in text
    assert "Spam" in text


def test_build_user_profile_text_premium_user(admin_service):
    profile = {
        "user_id": 789,
        "first_name": "VIP",
        "username": "vip",
        "joined_at": datetime(2024, 6, 1),
        "total_downloads": 100,
        "referral_count": 10,
        "is_premium": True,
        "is_banned": False,
        "ban_reason": None,
    }
    text = admin_service.build_user_profile_text(profile)
    assert "Premium" in text


# ─── build_server_health_text ─────────────────────────────────────────────────


def test_build_server_health_text_redis_ok(admin_service):
    snapshot = {
        "uptime": "1k 2s 3d",
        "python_version": "3.12.0",
        "memory_mb": 128.5,
        "cpu_percent": 10.0,
        "disk_used_gb": 5.0,
        "disk_total_gb": 50.0,
        "disk_pct": 10.0,
        "redis_ok": True,
        "redis_ms": 2,
        "temp_count": 5,
        "stats": {"user_count": 1000},
    }
    text = admin_service.build_server_health_text(snapshot)
    assert "Server Health" in text
    assert "128.5 MB" in text
    assert "1000" in text


def test_build_server_health_text_redis_down(admin_service):
    snapshot = {
        "uptime": "5d",
        "python_version": "3.12.0",
        "memory_mb": 64,
        "cpu_percent": 5,
        "disk_used_gb": "?",
        "disk_total_gb": "?",
        "disk_pct": "?",
        "redis_ok": False,
        "redis_ms": "?",
        "temp_count": 0,
        "stats": {"user_count": 0},
    }
    text = admin_service.build_server_health_text(snapshot)
    assert "Server Health" in text


# ─── build_broadcast_keyboard ─────────────────────────────────────────────────


def test_build_broadcast_keyboard_empty(admin_service):
    kb = admin_service.build_broadcast_keyboard([])
    assert kb is None


def test_build_broadcast_keyboard_with_buttons(admin_service):
    buttons = [{"text": "Visit", "url": "https://example.com"}]
    kb = admin_service.build_broadcast_keyboard(buttons)
    assert isinstance(kb, InlineKeyboardMarkup)
    assert len(kb.inline_keyboard) == 1
    assert kb.inline_keyboard[0][0].text == "Visit"
    assert kb.inline_keyboard[0][0].url == "https://example.com"


# ─── BanCheckMiddleware ───────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_ban_check_allows_admin():
    middleware = BanCheckMiddleware()
    handler = AsyncMock()
    event = MagicMock(spec=types.Message)
    event.from_user = MagicMock()
    event.from_user.id = 42

    with patch("tezemoji.presentation.bot.middleware.ban_check.config") as mock_cfg:
        mock_cfg.ADMIN_IDS = [42]
        await middleware(handler, event, {})

    handler.assert_called_once()


@pytest.mark.asyncio
async def test_ban_check_drops_banned_user():
    middleware = BanCheckMiddleware()
    handler = AsyncMock()
    event = MagicMock(spec=types.Message)
    event.from_user = MagicMock()
    event.from_user.id = 9999

    with (
        patch("tezemoji.presentation.bot.middleware.ban_check.config") as mock_cfg,
        patch.object(middleware, "_is_banned_cached", AsyncMock(return_value=True)),
    ):
        mock_cfg.ADMIN_IDS = [1]
        await middleware(handler, event, {})

    handler.assert_not_called()


# ─── New admin handlers ───────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_cmd_ban_non_admin_ignored():
    msg = _msg(user_id=999, text="/ban 123")
    with _patch_admin(False):
        await cmd_ban(msg)
    msg.answer.assert_not_called()


@pytest.mark.asyncio
async def test_cmd_ban_admin_success():
    msg = _msg(user_id=1, text="/ban 123 Spam")
    mock_result = {"ok": True, "user_id": 123, "text": "🚫 User <code>123</code> bloklandi."}
    with (
        _patch_admin(True),
        patch(
            "tezemoji.presentation.bot.handlers.admin.container.admin_service.return_value.ban_user_from_command",
            AsyncMock(return_value=mock_result),
        ),
    ):
        await cmd_ban(msg)
    msg.answer.assert_called_once()


@pytest.mark.asyncio
async def test_cmd_unban_non_admin_ignored():
    msg = _msg(user_id=999, text="/unban 123")
    with _patch_admin(False):
        await cmd_unban(msg)
    msg.answer.assert_not_called()


@pytest.mark.asyncio
async def test_cmd_unban_admin_success():
    msg = _msg(user_id=1, text="/unban 123")
    mock_result = {
        "ok": True,
        "user_id": 123,
        "text": "✅ User <code>123</code> blokdan chiqarildi.",
    }
    with (
        _patch_admin(True),
        patch(
            "tezemoji.presentation.bot.handlers.admin.container.admin_service.return_value.unban_user_from_command",
            AsyncMock(return_value=mock_result),
        ),
    ):
        await cmd_unban(msg)
    msg.answer.assert_called_once()


@pytest.mark.asyncio
async def test_cmd_user_profile_non_admin_ignored():
    msg = _msg(user_id=999, text="/user 123")
    with _patch_admin(False):
        await cmd_user_profile(msg)
    msg.answer.assert_not_called()


@pytest.mark.asyncio
async def test_cmd_user_profile_admin():
    msg = _msg(user_id=1, text="/user 123")
    mock_result = {
        "ok": True,
        "user_id": 123,
        "text": "👤 <b>User profili:</b>\n\n🆔 ID: <code>123</code>",
    }
    with (
        _patch_admin(True),
        patch(
            "tezemoji.presentation.bot.handlers.admin.container.admin_service.return_value.get_user_profile_view",
            AsyncMock(return_value=mock_result),
        ),
    ):
        await cmd_user_profile(msg)
    msg.answer.assert_called_once()


@pytest.mark.asyncio
async def test_cmd_server_admin():
    msg = _msg(user_id=1, text="/server")
    mock_snapshot = {
        "uptime": "1d",
        "python_version": "3.12",
        "memory_mb": 100,
        "cpu_percent": 5,
        "disk_used_gb": 10,
        "disk_total_gb": 50,
        "disk_pct": 20,
        "redis_ok": True,
        "redis_ms": 1,
        "temp_count": 0,
        "stats": {"user_count": 500},
    }
    with (
        _patch_admin(True),
        patch(
            "tezemoji.presentation.bot.handlers.admin.container.admin_service.return_value.get_enhanced_health_snapshot",
            AsyncMock(return_value=mock_snapshot),
        ),
        patch(
            "tezemoji.presentation.bot.handlers.admin.container.admin_service.return_value.build_server_health_text",
            return_value="<b>Server Health</b>",
        ),
    ):
        await cmd_server(msg)
    msg.answer.assert_called_once()
    _, kwargs = msg.answer.call_args
    assert kwargs.get("parse_mode") == "HTML"
