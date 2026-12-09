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

    mock_svc = MagicMock()
    mock_svc.get_premium_view = AsyncMock(
        return_value={"lang": "uz", "active": False, "expires": None}
    )
    mock_svc.promo_keyboard = MagicMock(return_value="premium-kb")

    from tezemoji.infrastructure.container import container

    with container.premium_service.override(mock_svc):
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

    mock_svc = MagicMock()
    mock_svc.build_invoice_payload = AsyncMock(
        return_value={
            "chat_id": 55,
            "title": "Premium",
            "description": "desc",
            "payload": "premium:monthly:55",
            "currency": "XTR",
            "prices": 99,
        }
    )

    from tezemoji.infrastructure.container import container

    with container.premium_service.override(mock_svc):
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

    async def fake_execute_broadcast(b, payload, user_ids):
        success = failed = 0
        for uid in user_ids:
            try:
                await b.send_message(uid, payload.get("text", ""))
                success += 1
            except Exception:
                failed += 1
        return {"success": success, "failed": failed, "total": len(user_ids)}

    mock_svc = MagicMock()
    mock_svc.is_admin.return_value = True
    mock_svc.parse_broadcast_text.return_value = "Hello team"
    mock_svc.build_broadcast_prompt.return_value = "Sending to 3 users..."
    mock_svc.start_background_segmented_broadcast = AsyncMock(return_value="task-999")
    mock_svc.build_live_broadcast_progress_text.return_value = "Done"

    from tezemoji.infrastructure.container import container

    with (
        container.admin_service.override(mock_svc),
        patch(
            "tezemoji.presentation.bot.handlers.admin.user_repository.get_all_active_user_ids",
            AsyncMock(return_value=[1, 2, 3]),
        ),
        patch(
            "tezemoji.presentation.bot.handlers.admin.config.redis_client.get",
            AsyncMock(return_value='{"percent": 100, "status": "done"}'),
        ),
    ):
        await cmd_broadcast(message, state, bot)

    status_message.edit_text.assert_called()


@pytest.mark.asyncio
async def test_ready_endpoint_reports_degraded_components():
    request = MagicMock()
    with (
        patch(
            "tezemoji.infrastructure.observability.readiness.check_db",
            AsyncMock(return_value=False),
        ),
        patch(
            "tezemoji.config.settings.redis_client.ping",
            AsyncMock(side_effect=ConnectionError("down")),
        ),
    ):
        response = await internal_api.handle_ready(request)

    payload = json.loads(response.text or "")
    assert response.status == 503
    assert payload["ready"] is False
    # /ready also reports Telegram: no successful getMe in the last five minutes here.
    assert payload["components"] == {"db": False, "redis": False, "telegram": False}


@pytest.mark.asyncio
async def test_health_endpoint_reports_ready_components():
    request = MagicMock()
    with (
        patch(
            "tezemoji.infrastructure.observability.readiness.check_db", AsyncMock(return_value=True)
        ),
        patch(
            "tezemoji.config.settings.redis_client.ping",
            AsyncMock(return_value=True),
        ),
    ):
        response = await internal_api.handle_health(request)

    payload = json.loads(response.text or "")
    assert response.status == 200
    assert payload["status"] == "ok"
    assert payload["db"] is True
    assert payload["redis"] is True
