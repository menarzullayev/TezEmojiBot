from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from aiogram import types

from tezemoji.presentation.bot.handlers.premium import cmd_promo
from tezemoji.presentation.bot.handlers.user import cmd_invite, cmd_start, cmd_stats


@pytest.mark.asyncio
async def test_start_stats_invite_journey():
    message = AsyncMock(spec=types.Message)
    message.from_user = MagicMock(spec=types.User)
    message.from_user.id = 12345
    message.from_user.username = "tester"
    message.from_user.first_name = "Tester"
    message.text = "/start ref_999"
    message.answer = AsyncMock()

    with patch("tezemoji.modules.users.application.user_service.register_user_and_handle_referral", AsyncMock(return_value={"is_new": True, "deep_link": {"type": None}})), \
         patch("tezemoji.modules.users.application.user_service.build_welcome_view", AsyncMock(return_value={"text": "welcome", "lang": "uz", "reply_markup": None})):
        state = AsyncMock()
        await cmd_start(message, AsyncMock(), state)

    assert message.answer.called

    stats_message = AsyncMock(spec=types.Message)
    stats_message.from_user = message.from_user
    stats_message.answer = AsyncMock()
    with patch("tezemoji.modules.users.application.user_service.get_stats_view", AsyncMock(return_value={"text": "stats", "lang": "uz"})):
        await cmd_stats(stats_message)
    stats_message.answer.assert_called_once_with("stats", parse_mode="HTML")

    invite_message = AsyncMock(spec=types.Message)
    invite_message.from_user = message.from_user
    invite_message.answer = AsyncMock()
    with patch("tezemoji.modules.users.application.user_service.get_invite_view", AsyncMock(return_value={"text": "invite", "lang": "uz"})):
        await cmd_invite(invite_message)
    invite_message.answer.assert_called_once_with("invite", parse_mode="HTML")


@pytest.mark.asyncio
async def test_promo_command_enters_waiting_state():
    message = AsyncMock(spec=types.Message)
    message.from_user = MagicMock(spec=types.User)
    message.from_user.id = 777
    message.answer = AsyncMock()
    state = AsyncMock()

    with patch(
        "tezemoji.modules.premium.application.premium_service.build_promo_entry_view",
        AsyncMock(return_value={"text": "promo", "lang": "uz", "reply_markup": None}),
    ):
        await cmd_promo(message, state)

    state.set_state.assert_called_once()
    assert message.answer.called
