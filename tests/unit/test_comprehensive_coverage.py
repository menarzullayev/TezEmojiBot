from __future__ import annotations

import json
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from aiogram import Bot, types
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message, User, Video, Animation, Document
from aiohttp import web

from tezemoji.presentation.bot.handlers.user import (
    cmd_format,
    cmd_help,
    cmd_history,
    cmd_invite,
    cmd_lang,
    cmd_quality,
    cmd_start,
    cmd_stats,
    cmd_tosticker,
    cmd_tosticker_receive,
    handle_any_msg,
    handle_cancel,
    handle_custom_emoji_msg,
    handle_format_selection,
    handle_ghost_btn,
    handle_onboard_lang,
    handle_pack_link_msg,
    handle_set_format,
    handle_set_lang,
    handle_set_quality,
    handle_sticker_msg,
    handle_video_msg,
)
from tezemoji.presentation.bot.handlers.admin import (
    BroadcastStates,
    cmd_admin,
    cmd_auditlog,
    cmd_ban,
    cmd_broadcast,
    cmd_clear_cache,
    cmd_del_promo,
    cmd_errors,
    cmd_gen_promo,
    cmd_give_premium,
    cmd_list_promos,
    cmd_ping,
    cmd_revoke_premium,
    cmd_sched_broadcast,
    cmd_server,
    cmd_unban,
    cmd_user_profile,
    handle_bclang_toggle,
    handle_broadcast_dynamic_content,
    handle_sched_broadcast_content,
    SetAdStates,
)


# ─── Helpers ─────────────────────────────────────────────────────────────────

def _msg(user_id=123, text="/cmd", username="testuser"):
    msg = AsyncMock(spec=Message)
    msg.from_user = MagicMock(spec=User)
    msg.from_user.id = user_id
    msg.from_user.username = username
    msg.from_user.first_name = "Test"
    msg.text = text
    msg.entities = []
    msg.photo = None
    msg.video = None
    msg.sticker = None
    msg.animation = None
    msg.document = None
    msg.answer = AsyncMock()
    msg.reply = AsyncMock()
    msg.delete = AsyncMock()
    msg.edit_text = AsyncMock()
    msg.edit_reply_markup = AsyncMock()
    msg.chat = MagicMock()
    msg.chat.id = 123
    return msg

def _mock_state():
    state = AsyncMock(spec=FSMContext)
    state.set_state = AsyncMock()
    state.clear = AsyncMock()
    state.get_data = AsyncMock(return_value={})
    state.update_data = AsyncMock()
    return state

def _patch_admin(is_admin: bool):
    return patch("tezemoji.presentation.bot.handlers.admin.admin_service.is_admin", return_value=is_admin)


# ─── User Handlers ──────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_user_cmd_help():
    msg = _msg()
    with patch("tezemoji.presentation.bot.handlers.user.get_lang", AsyncMock(return_value="uz")):
        await cmd_help(msg)
        msg.answer.assert_awaited()

@pytest.mark.asyncio
async def test_user_cmd_stats():
    msg = _msg()
    with patch("tezemoji.modules.users.application.user_service.get_stats_view", AsyncMock(return_value={"text": "stats"})):
        await cmd_stats(msg)
        msg.answer.assert_awaited()

@pytest.mark.asyncio
async def test_user_handle_set_lang(mock_bot):
    callback = AsyncMock(spec=CallbackQuery)
    callback.data = "setlang:uz"
    callback.from_user = MagicMock(spec=User)
    callback.from_user.id = 123
    callback.message = _msg()
    callback.answer = AsyncMock()
    
    with patch("tezemoji.infrastructure.db.repositories.user_repository.set_user_lang", AsyncMock()):
        with patch("tezemoji.presentation.bot.handlers.user.get_lang", AsyncMock(return_value="uz")):
            with patch("tezemoji.modules.users.application.user_service.build_welcome_view", AsyncMock(return_value={"text": "hi", "reply_markup": None})):
                await handle_set_lang(callback, mock_bot)
                callback.message.edit_text.assert_awaited()
                mock_bot.send_chat_action.assert_awaited()

@pytest.mark.asyncio
async def test_user_handle_onboard_lang(mock_bot):
    callback = AsyncMock(spec=CallbackQuery)
    callback.data = "onboard:uz"
    callback.from_user = MagicMock(spec=User)
    callback.from_user.id = 123
    callback.from_user.first_name = "Test"
    callback.message = _msg()
    callback.answer = AsyncMock()
    state = _mock_state()
    
    with patch("tezemoji.infrastructure.db.repositories.user_repository.set_user_lang", AsyncMock()):
        with patch("tezemoji.infrastructure.db.repositories.user_repository.set_lang_confirmed", AsyncMock()):
            with patch("tezemoji.presentation.bot.handlers.user.get_lang", AsyncMock(return_value="uz")):
                await handle_onboard_lang(callback, mock_bot, state)
                callback.answer.assert_awaited()

@pytest.mark.asyncio
async def test_user_handle_ghost_btn():
    callback = AsyncMock(spec=CallbackQuery)
    callback.data = "ghost:any"
    callback.from_user = MagicMock(spec=User)
    callback.from_user.id = 123
    callback.message = _msg()
    callback.answer = AsyncMock()
    
    with patch("tezemoji.infrastructure.db.repositories.user_repository.get_user_lang", AsyncMock(return_value="uz")):
        await handle_ghost_btn(callback)
        callback.answer.assert_awaited()

@pytest.mark.asyncio
async def test_user_cmd_invite():
    msg = _msg()
    with patch("tezemoji.presentation.bot.handlers.user.user_service.get_invite_view", AsyncMock(return_value={"text": "invite", "reply_markup": None})):
        await cmd_invite(msg)
        msg.answer.assert_awaited()

@pytest.mark.asyncio
async def test_user_cmd_history():
    msg = _msg()
    with patch("tezemoji.presentation.bot.handlers.user.user_service.get_history_view", AsyncMock(return_value={"text": "history", "reply_markup": None})):
        await cmd_history(msg)
        msg.answer.assert_awaited()

@pytest.mark.asyncio
async def test_user_handle_custom_emoji_msg(mock_bot):
    msg = _msg()
    msg.custom_emoji_id = "emoji123"
    with patch("tezemoji.presentation.bot.handlers.user.get_lang", AsyncMock(return_value="uz")):
        with patch("tezemoji.presentation.bot.handlers.user.show_format_selection", AsyncMock()):
            await handle_custom_emoji_msg(msg, mock_bot)

@pytest.mark.asyncio
async def test_user_handle_any_msg():
    msg = _msg(text="random")
    msg.photo = None
    msg.video = None
    msg.sticker = None
    msg.animation = None
    msg.document = None
    with patch("tezemoji.presentation.bot.handlers.user.get_lang", AsyncMock(return_value="uz")):
        await handle_any_msg(msg)

@pytest.mark.asyncio
async def test_user_cmd_start_ref(mock_bot):
    msg = _msg(text="/start ref_999")
    state = _mock_state()
    with patch("tezemoji.presentation.bot.handlers.user.user_service.register_user_and_handle_referral", AsyncMock(return_value={"is_new": True, "deep_link": {"type": "referral", "referrer_id": 999}})):
        with patch("tezemoji.presentation.bot.handlers.user.user_service.build_welcome_view", AsyncMock(return_value={"text": "hi", "reply_markup": None, "lang": "uz"})):
            with patch("tezemoji.presentation.bot.handlers.user.user_repository.get_lang_confirmed", AsyncMock(return_value=True)):
                await cmd_start(msg, mock_bot, state)
                msg.answer.assert_awaited()

@pytest.mark.asyncio
async def test_user_handle_format_selection_limit(mock_bot):
    callback = AsyncMock(spec=CallbackQuery)
    callback.data = "fmt:png:id123"
    callback.from_user = MagicMock(spec=User)
    callback.from_user.id = 123
    callback.message = _msg()
    callback.answer = AsyncMock()
    
    with patch("tezemoji.presentation.bot.handlers.user.get_lang", AsyncMock(return_value="uz")):
        with patch("tezemoji.presentation.bot.handlers.user.check_limit", AsyncMock(return_value=(False, 10, 10))):
            with patch("tezemoji.modules.premium.application.limits.build_premium_keyboard", return_value=None):
                await handle_format_selection(callback, mock_bot)
                callback.answer.assert_awaited()
                callback.message.answer.assert_awaited()


# ─── Admin Handlers ──────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_admin_cmd_ping():
    msg = _msg()
    with _patch_admin(True):
        with patch("tezemoji.modules.admin.application.admin_service.get_runtime_health_snapshot", AsyncMock(return_value={"uptime": "1s", "python_version": "3", "memory_mb": 1, "cpu_percent": 1, "temp_count": 0, "stats": {"user_count": 1, "cache_hits": 1, "cache_misses": 1}})):
            await cmd_ping(msg)
            msg.answer.assert_awaited()

@pytest.mark.asyncio
async def test_admin_cmd_server():
    msg = _msg()
    with _patch_admin(True):
        with patch("tezemoji.modules.admin.application.admin_service.get_enhanced_health_snapshot", AsyncMock(return_value={"uptime": "1s", "python_version": "3", "memory_mb": 1, "cpu_percent": 1, "disk_used_gb": 1, "disk_total_gb": 2, "disk_pct": 50, "redis_ok": True, "redis_ms": 1, "temp_count": 0, "stats": {}})):
            await cmd_server(msg)
            msg.answer.assert_awaited()

@pytest.mark.asyncio
async def test_admin_cmd_admin_dash():
    msg = _msg()
    with _patch_admin(True), patch("tezemoji.modules.admin.application.admin_service.get_admin_dashboard", AsyncMock(return_value={})):
        with patch("tezemoji.modules.admin.application.admin_service.build_admin_dashboard_text", return_value="dash"):
            await cmd_admin(msg)
            msg.answer.assert_awaited()

@pytest.mark.asyncio
async def test_admin_handle_bclang_toggle():
    callback = AsyncMock(spec=CallbackQuery)
    callback.data = "bclang:uz"
    callback.from_user = MagicMock(spec=User)
    callback.from_user.id = 1
    callback.message = _msg()
    callback.answer = AsyncMock()
    state = _mock_state()
    state.get_data = AsyncMock(return_value={"selected_langs": []})
    
    with _patch_admin(True):
        await handle_bclang_toggle(callback, state)
        state.update_data.assert_called()
        callback.answer.assert_awaited()
        callback.message.edit_reply_markup.assert_awaited()

@pytest.mark.asyncio
async def test_admin_cmd_broadcast_start(mock_bot):
    msg = _msg(text="/broadcast")
    state = _mock_state()
    with _patch_admin(True):
        await cmd_broadcast(msg, state, mock_bot)
        state.set_state.assert_called_with(BroadcastStates.waiting_lang_selection)
        msg.answer.assert_awaited()

@pytest.mark.asyncio
async def test_admin_cmd_ban_unban():
    msg = _msg(text="/ban 123")
    with _patch_admin(True):
        with patch("tezemoji.modules.admin.application.admin_service.ban_user_from_command", AsyncMock(return_value={"text": "ok", "ok": True, "user_id": 123})):
            await cmd_ban(msg)
            msg.answer.assert_awaited()
        
        msg.text = "/unban 123"
        with patch("tezemoji.modules.admin.application.admin_service.unban_user_from_command", AsyncMock(return_value={"text": "ok", "ok": True, "user_id": 123})):
            await cmd_unban(msg)
            msg.answer.assert_awaited()

@pytest.mark.asyncio
async def test_admin_cmd_give_premium():
    msg = _msg(text="/givepremium 123 3")
    with _patch_admin(True):
        with patch("tezemoji.modules.admin.application.admin_service.grant_premium_from_command", AsyncMock(return_value={"text": "ok", "ok": True, "user_id": 123, "months": 3, "days": 0})):
            await cmd_give_premium(msg)
            msg.answer.assert_awaited()
