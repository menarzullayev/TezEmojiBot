from __future__ import annotations

import json
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from aiogram import types

from tezemoji.presentation.bot.handlers.admin import cmd_broadcast
from tezemoji.presentation.bot.handlers.premium import cmd_premium, handle_buy
from tezemoji.runtime import internal_api


@pytest.mark.asyncio
async def test_premium_free_user_journey_shows_plans():
    message = AsyncMock(spec=types.Message)
    message.from_user = MagicMock(spec=types.User)
    message.from_user.id = 100
    message.answer = AsyncMock()
    state = AsyncMock()

    with patch(
        "tezemoji.modules.premium.application.premium_service.get_premium_view",
        AsyncMock(return_value={"lang": "uz", "active": False, "expires": None}),
    ), patch(
        "tezemoji.modules.premium.application.premium_service.promo_keyboard",
        return_value="premium-kb",
    ):
        await cmd_premium(message, state)

    state.clear.assert_called_once()
    message.answer.assert_called_once()
    _, kwargs = message.answer.call_args
    assert kwargs["reply_markup"] == "premium-kb"


@pytest.mark.asyncio
async def test_buy_callback_sends_invoice():
    callback = AsyncMock(spec=types.CallbackQuery)
    callback.data = "buy:monthly"
    callback.from_user = MagicMock(spec=types.User)
    callback.from_user.id = 55
    callback.answer = AsyncMock()

    bot = AsyncMock()

    with patch(
        "tezemoji.modules.premium.application.premium_service.build_invoice_payload",
        AsyncMock(
            return_value={
                "chat_id": 55,
                "title": "Premium",
                "description": "desc",
                "payload": "premium:monthly:55",
                "currency": "XTR",
                "prices": 99,
            }
        ),
    ):
        await handle_buy(callback, bot)

    callback.answer.assert_called_once()
    bot.send_invoice.assert_called_once()


@pytest.mark.asyncio
async def test_admin_broadcast_journey_reports_results():
    message = AsyncMock(spec=types.Message)
    message.from_user = MagicMock(spec=types.User)
    message.from_user.id = 999
    message.text = "/broadcast Hello team"
    message.entities = []
    status_message = AsyncMock()
    status_message.edit_text = AsyncMock()
    message.answer = AsyncMock(return_value=status_message)

    bot = AsyncMock()
    bot.send_message = AsyncMock(side_effect=[None, Exception("blocked"), None])

    state = AsyncMock()
    state.set_state = AsyncMock()

    with patch("tezemoji.modules.admin.application.admin_service.is_admin", return_value=True), patch(
        "tezemoji.presentation.bot.handlers.admin.user_repository.get_all_active_user_ids",
        AsyncMock(return_value=[1, 2, 3]),
    ):
        await cmd_broadcast(message, state, bot)

    status_message.edit_text.assert_called_once()
    assert bot.send_message.await_count == 3


@pytest.mark.asyncio
async def test_ready_endpoint_reports_degraded_components():
    request = MagicMock()
    with patch("tezemoji.runtime.internal_api.get_pool", return_value=None), patch(
        "tezemoji.config.settings.redis_client.ping",
        AsyncMock(side_effect=ConnectionError("down")),
    ):
        response = await internal_api.handle_ready(request)

    payload = json.loads(response.text)
    assert response.status == 503
    assert payload["ready"] is False
    assert payload["components"] == {"db": False, "redis": False}


@pytest.mark.asyncio
async def test_health_endpoint_reports_ready_components():
    request = MagicMock()
    with patch("tezemoji.runtime.internal_api.get_pool", return_value=object()), patch(
        "tezemoji.config.settings.redis_client.ping",
        AsyncMock(return_value=True),
    ):
        response = await internal_api.handle_health(request)

    payload = json.loads(response.text)
    assert response.status == 200
    assert payload["status"] == "ok"
    assert payload["db"] is True
    assert payload["redis"] is True
