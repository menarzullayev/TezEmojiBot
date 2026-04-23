from __future__ import annotations

"""Unit tests for Admin Panel Pro additions.

Covers: ban_user_from_command, unban_user_from_command, get_user_profile_view,
build_user_profile_text, get_enhanced_health_snapshot, build_server_health_text,
build_broadcast_keyboard, execute_broadcast, parse_schedbroadcast_args,
BanCheckMiddleware, and new admin handlers.
"""
from datetime import datetime
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from aiogram import types
from aiogram.types import InlineKeyboardMarkup

from tezemoji.modules.admin.application.admin_service import (
    ban_user_from_command,
    build_broadcast_keyboard,
    build_server_health_text,
    build_user_profile_text,
    get_user_profile_view,
    parse_schedbroadcast_args,
    unban_user_from_command,
)
from tezemoji.presentation.bot.handlers.admin import (
    _parse_button_lines,
    _parse_message_as_payload,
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


def _patch_admin(is_admin: bool):
    return patch("tezemoji.presentation.bot.handlers.admin.admin_service.is_admin",
                 return_value=is_admin)


# ─── parse_schedbroadcast_args ────────────────────────────────────────────────

def test_parse_schedbroadcast_args_valid():
    result = parse_schedbroadcast_args("/schedbroadcast 2026-04-21 18:00")
    assert result["ok"] is True
    assert isinstance(result["scheduled_at"], datetime)
    assert result["scheduled_at"].hour == 18
    assert result["scheduled_at"].minute == 0


def test_parse_schedbroadcast_args_missing_time():
    result = parse_schedbroadcast_args("/schedbroadcast 2026-04-21")
    assert result["ok"] is False
    assert "Foydalanish" in result["text"]


def test_parse_schedbroadcast_args_no_args():
    result = parse_schedbroadcast_args("/schedbroadcast")
    assert result["ok"] is False


def test_parse_schedbroadcast_args_invalid_format():
    result = parse_schedbroadcast_args("/schedbroadcast 21/04/2026 18:00")
    assert result["ok"] is False


def test_parse_schedbroadcast_args_none():
    result = parse_schedbroadcast_args(None)
    assert result["ok"] is False


# ─── build_user_profile_text ─────────────────────────────────────────────────

def test_build_user_profile_text_active_user():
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
    text = build_user_profile_text(profile)
    assert "123" in text
    assert "testuser" in text
    assert "42" in text
    assert "Faol" in text


def test_build_user_profile_text_banned_with_reason():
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
    text = build_user_profile_text(profile)
    assert "Bloklangan" in text
    assert "Spam" in text


def test_build_user_profile_text_premium_user():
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
    text = build_user_profile_text(profile)
    assert "Premium" in text


# ─── build_server_health_text ─────────────────────────────────────────────────

def test_build_server_health_text_redis_ok():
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
    text = build_server_health_text(snapshot)
    assert "Server Health" in text
    assert "128.5 MB" in text
    assert "1000" in text


def test_build_server_health_text_redis_down():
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
    text = build_server_health_text(snapshot)
    assert "Server Health" in text


# ─── build_broadcast_keyboard ─────────────────────────────────────────────────

def test_build_broadcast_keyboard_empty():
    kb = build_broadcast_keyboard([])
    assert kb is None


def test_build_broadcast_keyboard_with_buttons():
    buttons = [{"text": "Visit", "url": "https://example.com"}]
    kb = build_broadcast_keyboard(buttons)
    assert isinstance(kb, InlineKeyboardMarkup)
    assert len(kb.inline_keyboard) == 1
    assert kb.inline_keyboard[0][0].text == "Visit"
    assert kb.inline_keyboard[0][0].url == "https://example.com"


def test_build_broadcast_keyboard_multiple():
    buttons = [
        {"text": "A", "url": "https://a.com"},
        {"text": "B", "url": "https://b.com"},
    ]
    kb = build_broadcast_keyboard(buttons)
    assert isinstance(kb, InlineKeyboardMarkup)
    assert len(kb.inline_keyboard) == 2


# ─── _parse_button_lines ─────────────────────────────────────────────────────

def test_parse_button_lines_no_buttons():
    text, buttons = _parse_button_lines("Hello world")
    assert text == "Hello world"
    assert buttons == []


def test_parse_button_lines_one_button():
    text, buttons = _parse_button_lines("Hello\n[Click me|https://example.com]")
    assert "Click me" not in text
    assert len(buttons) == 1
    assert buttons[0]["text"] == "Click me"
    assert buttons[0]["url"] == "https://example.com"


def test_parse_button_lines_multiple_buttons():
    raw = "Message body\n[Btn1|https://a.com]\n[Btn2|https://b.com]"
    text, buttons = _parse_button_lines(raw)
    assert len(buttons) == 2
    assert "Message body" in text


# ─── _parse_message_as_payload ───────────────────────────────────────────────

def test_parse_message_as_payload_text():
    msg = _msg(text="Hello [Link|https://t.me]")
    payload = _parse_message_as_payload(msg)
    assert payload is not None
    assert payload["type"] == "text"
    assert payload["file_id"] is None
    assert len(payload["buttons"]) == 1


def test_parse_message_as_payload_photo():
    msg = _msg()
    msg.text = None
    photo = MagicMock()
    photo.file_id = "photo_file_id_xyz"
    msg.photo = [photo]
    msg.caption = "Caption text"
    msg.caption_entities = []
    payload = _parse_message_as_payload(msg)
    assert payload is not None
    assert payload["type"] == "photo"
    assert payload["file_id"] == "photo_file_id_xyz"


def test_parse_message_as_payload_video():
    msg = _msg()
    msg.text = None
    video = MagicMock()
    video.file_id = "video_file_id_abc"
    msg.video = video
    msg.caption = None
    msg.caption_entities = None
    payload = _parse_message_as_payload(msg)
    assert payload is not None
    assert payload["type"] == "video"
    assert payload["file_id"] == "video_file_id_abc"


def test_parse_message_as_payload_unsupported_returns_none():
    msg = _msg()
    msg.text = None
    msg.photo = None
    msg.video = None
    payload = _parse_message_as_payload(msg)
    assert payload is None


# ─── ban_user_from_command ────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_ban_user_from_command_no_args():
    result = await ban_user_from_command("/ban", admin_id=1)
    assert result["ok"] is False
    assert "Foydalanish" in result["text"]


@pytest.mark.asyncio
async def test_ban_user_from_command_non_integer():
    result = await ban_user_from_command("/ban abc", admin_id=1)
    assert result["ok"] is False


@pytest.mark.asyncio
async def test_ban_user_from_command_admin_protected():
    with patch("tezemoji.modules.admin.application.admin_service.is_admin", return_value=True):
        result = await ban_user_from_command("/ban 999", admin_id=1)
    assert result["ok"] is False
    assert "Admin" in result["text"]


@pytest.mark.asyncio
async def test_ban_user_from_command_success():
    with patch("tezemoji.modules.admin.application.admin_service.is_admin", return_value=False), \
         patch("tezemoji.modules.admin.application.admin_service.user_repository.ban_user",
               AsyncMock(return_value=True)):
        result = await ban_user_from_command("/ban 123456 Spam", admin_id=1)
    assert result["ok"] is True
    assert "123456" in result["text"]


@pytest.mark.asyncio
async def test_ban_user_from_command_user_not_found():
    with patch("tezemoji.modules.admin.application.admin_service.is_admin", return_value=False), \
         patch("tezemoji.modules.admin.application.admin_service.user_repository.ban_user",
               AsyncMock(return_value=False)):
        result = await ban_user_from_command("/ban 999999", admin_id=1)
    assert result["ok"] is False


# ─── unban_user_from_command ──────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_unban_user_from_command_no_args():
    result = await unban_user_from_command("/unban")
    assert result["ok"] is False


@pytest.mark.asyncio
async def test_unban_user_from_command_success():
    with patch("tezemoji.modules.admin.application.admin_service.user_repository.unban_user",
               AsyncMock(return_value=True)):
        result = await unban_user_from_command("/unban 123456")
    assert result["ok"] is True
    assert "123456" in result["text"]


@pytest.mark.asyncio
async def test_unban_user_from_command_not_banned():
    with patch("tezemoji.modules.admin.application.admin_service.user_repository.unban_user",
               AsyncMock(return_value=False)):
        result = await unban_user_from_command("/unban 123456")
    assert result["ok"] is False


# ─── get_user_profile_view ────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_get_user_profile_view_no_args():
    result = await get_user_profile_view("/user")
    assert result["ok"] is False


@pytest.mark.asyncio
async def test_get_user_profile_view_not_found():
    with patch("tezemoji.modules.admin.application.admin_service.user_repository.get_full_user_profile",
               AsyncMock(return_value=None)):
        result = await get_user_profile_view("/user 99999")
    assert result["ok"] is False


@pytest.mark.asyncio
async def test_get_user_profile_view_found():
    profile = {
        "user_id": 111,
        "first_name": "Alice",
        "username": "alice",
        "joined_at": datetime(2025, 1, 1),
        "total_downloads": 5,
        "referral_count": 0,
        "is_premium": False,
        "is_banned": False,
        "ban_reason": None,
    }
    with patch("tezemoji.modules.admin.application.admin_service.user_repository.get_full_user_profile",
               AsyncMock(return_value=profile)):
        result = await get_user_profile_view("/user 111")
    assert result["ok"] is True
    assert "111" in result["text"]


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

    with patch("tezemoji.presentation.bot.middleware.ban_check.config") as mock_cfg, \
         patch.object(middleware, "_is_banned_cached", AsyncMock(return_value=True)):
        mock_cfg.ADMIN_IDS = [1]
        await middleware(handler, event, {})

    handler.assert_not_called()


@pytest.mark.asyncio
async def test_ban_check_allows_non_banned_user():
    middleware = BanCheckMiddleware()
    handler = AsyncMock()
    event = MagicMock(spec=types.Message)
    event.from_user = MagicMock()
    event.from_user.id = 1234

    with patch("tezemoji.presentation.bot.middleware.ban_check.config") as mock_cfg, \
         patch.object(middleware, "_is_banned_cached", AsyncMock(return_value=False)):
        mock_cfg.ADMIN_IDS = [1]
        await middleware(handler, event, {})

    handler.assert_called_once()


@pytest.mark.asyncio
async def test_ban_check_no_from_user_passes_through():
    middleware = BanCheckMiddleware()
    handler = AsyncMock()
    event = MagicMock()
    del event.from_user  # no from_user attribute

    with patch("tezemoji.presentation.bot.middleware.ban_check.config"):
        await middleware(handler, event, {})

    handler.assert_called_once()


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
    with _patch_admin(True), \
         patch("tezemoji.presentation.bot.handlers.admin.admin_service.ban_user_from_command",
               AsyncMock(return_value=mock_result)):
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
    mock_result = {"ok": True, "user_id": 123, "text": "✅ User <code>123</code> blokdan chiqarildi."}
    with _patch_admin(True), \
         patch("tezemoji.presentation.bot.handlers.admin.admin_service.unban_user_from_command",
               AsyncMock(return_value=mock_result)):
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
    mock_result = {"ok": True, "user_id": 123, "text": "👤 <b>User profili:</b>\n\n🆔 ID: <code>123</code>"}
    with _patch_admin(True), \
         patch("tezemoji.presentation.bot.handlers.admin.admin_service.get_user_profile_view",
               AsyncMock(return_value=mock_result)):
        await cmd_user_profile(msg)
    msg.answer.assert_called_once()


@pytest.mark.asyncio
async def test_cmd_server_non_admin_ignored():
    msg = _msg(user_id=999)
    with _patch_admin(False):
        await cmd_server(msg)
    msg.answer.assert_not_called()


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
    with _patch_admin(True), \
         patch("tezemoji.presentation.bot.handlers.admin.admin_service.get_enhanced_health_snapshot",
               AsyncMock(return_value=mock_snapshot)), \
         patch("tezemoji.presentation.bot.handlers.admin.admin_service.build_server_health_text",
               return_value="<b>Server Health</b>"):
        await cmd_server(msg)
    msg.answer.assert_called_once()
    _, kwargs = msg.answer.call_args
    assert kwargs.get("parse_mode") == "HTML"
