from __future__ import annotations

"""Unit tests for premium handler functions.

Tests cover: /premium, /promo, buy callbacks, pre_checkout, successful_payment,
promo FSM flow (enter, cancel, code input), and the critical FSM filter that
prevents commands like /invite from being mistaken for promo codes.
"""
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from aiogram import types
from aiogram.fsm.context import FSMContext

from tezemoji.presentation.bot.handlers.premium import (
    _is_command_text,
    cmd_premium,
    cmd_promo,
    handle_buy,
    handle_cancel_promo,
    handle_enter_promo,
    handle_promo_code,
    pre_checkout,
    successful_payment,
)
from tezemoji.presentation.bot.states import PromoStates

# ─── helpers ─────────────────────────────────────────────────────────────────


def _msg(user_id=1, text="/cmd", username="u", first_name="U"):
    msg = AsyncMock(spec=types.Message)
    msg.from_user = MagicMock(spec=types.User)
    msg.from_user.id = user_id
    msg.from_user.username = username
    msg.from_user.first_name = first_name
    msg.text = text
    msg.answer = AsyncMock()
    return msg


def _cb(data="enter_promo", user_id=1):
    cb = AsyncMock(spec=types.CallbackQuery)
    cb.data = data
    cb.from_user = MagicMock(spec=types.User)
    cb.from_user.id = user_id
    cb.message = AsyncMock(spec=types.Message)
    cb.message.answer = AsyncMock()
    cb.message.delete = AsyncMock()
    cb.answer = AsyncMock()
    return cb


def _state():
    st = AsyncMock(spec=FSMContext)
    st.set_state = AsyncMock()
    st.clear = AsyncMock()
    return st


def _patch_premium():
    mock_service = MagicMock()
    # Path is to the container.premium_service in the premium.py module
    return patch(
        "tezemoji.presentation.bot.handlers.premium.container.premium_service",
        return_value=mock_service,
    )


# ─── _is_command_text filter ─────────────────────────────────────────────────


def test_filter_rejects_slash_commands():
    """All slash-prefixed texts must return True (causing ~filter to block them)."""
    assert _is_command_text("/invite") is True
    assert _is_command_text("/promo") is True
    assert _is_command_text("/start") is True
    assert _is_command_text("/premium") is True
    assert _is_command_text("   /invite") is True  # leading spaces


def test_filter_passes_promo_codes():
    """Regular promo codes must return False (allowed through ~filter)."""
    assert _is_command_text("TEZ-ABC123") is False
    assert _is_command_text("PROMO2024") is False
    assert _is_command_text("hello") is False


def test_filter_passes_empty_and_none():
    """Empty string and None must return False."""
    assert _is_command_text("") is False
    assert _is_command_text(None) is False


def test_critical_invite_after_promo_is_blocked():
    """The key edge case: /invite typed in waiting_code state must be detected
    as a command so the ~F.text.func(_is_command_text) filter rejects it.
    This prevents /invite from ever reaching handle_promo_code."""
    # _is_command_text("/invite") is True → ~True → filter REJECTS → handler NOT called
    assert _is_command_text("/invite") is True
    # Conversely, a real promo code passes:
    assert _is_command_text("TEZ-PROMO1") is False


# ─── /premium command ────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_cmd_premium_active_user_shows_expiry():
    """Active premium user should see their expiry date, not a plans keyboard."""
    msg = _msg(user_id=1, text="/premium")
    state = _state()

    with _patch_premium() as mock_method:
        mock_service = mock_method.return_value
        mock_service.get_premium_view = AsyncMock(
            return_value={"lang": "uz", "active": True, "expires": "01.01.2027"}
        )
        await cmd_premium(msg, state)

    msg.answer.assert_called_once()
    _, kwargs = msg.answer.call_args
    assert kwargs.get("parse_mode") == "HTML"
    assert "reply_markup" not in kwargs


@pytest.mark.asyncio
async def test_cmd_premium_inactive_user_shows_plans_keyboard():
    """Inactive premium user should see the plans keyboard."""
    msg = _msg(user_id=2, text="/premium")
    state = _state()
    mock_kb = MagicMock(spec=types.InlineKeyboardMarkup)

    with _patch_premium() as mock_method:
        mock_service = mock_method.return_value
        mock_service.get_premium_view = AsyncMock(
            return_value={"lang": "uz", "active": False, "expires": None}
        )
        mock_service.promo_keyboard = MagicMock(return_value=mock_kb)
        await cmd_premium(msg, state)

    msg.answer.assert_called_once()
    _, kwargs = msg.answer.call_args
    assert kwargs.get("reply_markup") is mock_kb


@pytest.mark.asyncio
async def test_cmd_premium_clears_fsm_state():
    """/premium must always clear any active FSM state (e.g. waiting_code)."""
    msg = _msg(user_id=3, text="/premium")
    state = _state()

    with _patch_premium() as mock_method:
        mock_service = mock_method.return_value
        mock_service.get_premium_view = AsyncMock(
            return_value={"lang": "uz", "active": False, "expires": None}
        )
        mock_service.promo_keyboard = MagicMock(return_value=MagicMock())
        await cmd_premium(msg, state)

    state.clear.assert_called_once()


@pytest.mark.asyncio
async def test_cmd_premium_no_from_user_returns_silently():
    """/premium with no from_user must return without doing anything."""
    msg = _msg()
    msg.from_user = None
    state = _state()

    await cmd_premium(msg, state)

    msg.answer.assert_not_called()
    state.clear.assert_not_called()


# ─── /promo command ───────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_cmd_promo_sets_waiting_state():
    """/promo must set PromoStates.waiting_code."""
    msg = _msg(user_id=10, text="/promo")
    state = _state()
    mock_kb = MagicMock(spec=types.InlineKeyboardMarkup)

    with _patch_premium() as mock_method:
        mock_service = mock_method.return_value
        mock_service.build_promo_entry_view = AsyncMock(
            return_value={"text": "enter code", "reply_markup": mock_kb}
        )
        await cmd_promo(msg, state)

    state.set_state.assert_called_once_with(PromoStates.waiting_code)


@pytest.mark.asyncio
async def test_cmd_promo_shows_entry_prompt_with_keyboard():
    """/promo must show the promo entry prompt."""
    msg = _msg(user_id=11, text="/promo")
    state = _state()
    mock_kb = MagicMock(spec=types.InlineKeyboardMarkup)

    with _patch_premium() as mock_method:
        mock_service = mock_method.return_value
        mock_service.build_promo_entry_view = AsyncMock(
            return_value={"text": "enter code", "reply_markup": mock_kb}
        )
        await cmd_promo(msg, state)

    msg.answer.assert_called_once()
    _, kwargs = msg.answer.call_args
    assert kwargs.get("reply_markup") is mock_kb
    assert kwargs.get("parse_mode") == "HTML"


@pytest.mark.asyncio
async def test_cmd_promo_no_from_user_returns_silently():
    msg = _msg()
    msg.from_user = None
    state = _state()

    await cmd_promo(msg, state)

    state.set_state.assert_not_called()
    msg.answer.assert_not_called()


# ─── enter_promo callback ─────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_handle_enter_promo_sets_waiting_state():
    """enter_promo callback must set PromoStates.waiting_code."""
    cb = _cb(data="enter_promo", user_id=20)
    state = _state()
    mock_kb = MagicMock(spec=types.InlineKeyboardMarkup)

    with _patch_premium() as mock_method:
        mock_service = mock_method.return_value
        mock_service.build_promo_entry_view = AsyncMock(
            return_value={"text": "enter code", "reply_markup": mock_kb}
        )
        await handle_enter_promo(cb, state)

    state.set_state.assert_called_once_with(PromoStates.waiting_code)
    cb.answer.assert_called_once()


@pytest.mark.asyncio
async def test_handle_enter_promo_sends_prompt():
    """enter_promo callback must send the promo entry message."""
    cb = _cb(data="enter_promo", user_id=21)
    state = _state()
    mock_kb = MagicMock(spec=types.InlineKeyboardMarkup)

    with _patch_premium() as mock_method:
        mock_service = mock_method.return_value
        mock_service.build_promo_entry_view = AsyncMock(
            return_value={"text": "enter code", "reply_markup": mock_kb}
        )
        await handle_enter_promo(cb, state)

    cb.message.answer.assert_called_once()


# ─── cancel_promo callback ────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_handle_cancel_promo_clears_state():
    """cancel_promo must clear the FSM state."""
    cb = _cb(data="cancel_promo", user_id=30)
    state = _state()

    await handle_cancel_promo(cb, state)

    state.clear.assert_called_once()


@pytest.mark.asyncio
async def test_handle_cancel_promo_deletes_message():
    """cancel_promo must delete the promo entry message."""
    cb = _cb(data="cancel_promo", user_id=31)
    state = _state()

    await handle_cancel_promo(cb, state)

    cb.message.delete.assert_called_once()
    cb.answer.assert_called_once()


# ─── handle_promo_code (FSM message handler) ─────────────────────────────────


@pytest.mark.asyncio
async def test_handle_promo_code_valid_activates_and_replies():
    """Valid promo code must activate premium and send success message."""
    msg = _msg(user_id=40, text="TEZ-VALID1")
    state = _state()

    with _patch_premium() as mock_method:
        mock_service = mock_method.return_value
        mock_service.redeem_promo = AsyncMock(
            return_value={"ok": True, "months": 1, "days": 30, "text": "✅ Premium!"}
        )
        await handle_promo_code(msg, state)

    state.clear.assert_called_once()
    msg.answer.assert_called_once()


@pytest.mark.asyncio
async def test_handle_promo_code_not_found_shows_error():
    """Promo code with 'not_found' reason must send an error message."""
    msg = _msg(user_id=41, text="BADCODE")
    state = _state()

    with _patch_premium() as mock_method:
        mock_service = mock_method.return_value
        mock_service.redeem_promo = AsyncMock(
            return_value={"ok": False, "text": "❌ Promo kod topilmadi."}
        )
        await handle_promo_code(msg, state)

    state.clear.assert_called_once()
    msg.answer.assert_called_once()


@pytest.mark.asyncio
async def test_handle_promo_code_already_used_shows_error():
    """Already-used promo code must send an 'already used' error message."""
    msg = _msg(user_id=42, text="USEDCODE")
    state = _state()

    with _patch_premium() as mock_method:
        mock_service = mock_method.return_value
        mock_service.redeem_promo = AsyncMock(
            return_value={"ok": False, "text": "❌ Siz bu kodni avval ishlatgansiz."}
        )
        await handle_promo_code(msg, state)

    msg.answer.assert_called_once()


@pytest.mark.asyncio
async def test_handle_promo_code_always_clears_state():
    """FSM state must be cleared regardless of promo redemption outcome."""
    for outcome in [
        {"ok": True, "months": 1, "days": 30, "text": "✅"},
        {"ok": False, "text": "❌"},
    ]:
        msg = _msg(user_id=43, text="ANYCODE")
        state = _state()

        with _patch_premium() as mock_method:
            mock_service = mock_method.return_value
            mock_service.redeem_promo = AsyncMock(return_value=outcome)
            await handle_promo_code(msg, state)

        state.clear.assert_called_once()


@pytest.mark.asyncio
async def test_handle_promo_code_no_from_user_returns_silently():
    """handle_promo_code with no from_user must return without doing anything."""
    msg = _msg(user_id=44, text="CODE123")
    msg.from_user = None
    state = _state()

    await handle_promo_code(msg, state)

    msg.answer.assert_not_called()


@pytest.mark.asyncio
async def test_handle_promo_code_strips_and_uppercases_input():
    """Promo code text must be stripped and uppercased before redemption."""
    msg = _msg(user_id=45, text="  tez-abc123  ")
    state = _state()

    with _patch_premium() as mock_method:
        mock_service = mock_method.return_value
        mock_redeem = AsyncMock(return_value={"ok": True, "months": 1, "days": 30, "text": "✅"})
        mock_service.redeem_promo = mock_redeem
        await handle_promo_code(msg, state)

    call_args = mock_redeem.call_args[0]
    assert call_args[1] == "TEZ-ABC123"


# ─── buy callback ─────────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_handle_buy_monthly_sends_invoice_with_correct_stars():
    """buy:monthly must call bot.send_invoice with 99 stars."""
    cb = _cb(data="buy:monthly", user_id=50)
    bot = AsyncMock()
    bot.send_invoice = AsyncMock()

    with _patch_premium() as mock_method:
        mock_service = mock_method.return_value
        mock_service.build_invoice_payload = AsyncMock(
            return_value={
                "chat_id": 50,
                "title": "Monthly",
                "description": "desc",
                "payload": "premium:monthly:50",
                "currency": "XTR",
                "prices": 99,
            }
        )
        await handle_buy(cb, bot)

    bot.send_invoice.assert_called_once()
    call_kwargs = bot.send_invoice.call_args[1]
    assert call_kwargs["prices"][0].amount == 99
    assert call_kwargs["currency"] == "XTR"


@pytest.mark.asyncio
async def test_handle_buy_halfyear_sends_invoice_with_499_stars():
    """buy:halfyear must call bot.send_invoice with 499 stars."""
    cb = _cb(data="buy:halfyear", user_id=51)
    bot = AsyncMock()
    bot.send_invoice = AsyncMock()

    with _patch_premium() as mock_method:
        mock_service = mock_method.return_value
        mock_service.build_invoice_payload = AsyncMock(
            return_value={
                "chat_id": 51,
                "title": "Half Year",
                "description": "desc",
                "payload": "premium:halfyear:51",
                "currency": "XTR",
                "prices": 499,
            }
        )
        await handle_buy(cb, bot)

    call_kwargs = bot.send_invoice.call_args[1]
    assert call_kwargs["prices"][0].amount == 499


@pytest.mark.asyncio
async def test_handle_buy_yearly_sends_invoice_with_899_stars():
    """buy:yearly must call bot.send_invoice with 899 stars."""
    cb = _cb(data="buy:yearly", user_id=52)
    bot = AsyncMock()
    bot.send_invoice = AsyncMock()

    with _patch_premium() as mock_method:
        mock_service = mock_method.return_value
        mock_service.build_invoice_payload = AsyncMock(
            return_value={
                "chat_id": 52,
                "title": "Yearly",
                "description": "desc",
                "payload": "premium:yearly:52",
                "currency": "XTR",
                "prices": 899,
            }
        )
        await handle_buy(cb, bot)

    call_kwargs = bot.send_invoice.call_args[1]
    assert call_kwargs["prices"][0].amount == 899


@pytest.mark.asyncio
async def test_handle_buy_unknown_plan_shows_alert():
    """Unknown plan key must call callback.answer with show_alert=True."""
    cb = _cb(data="buy:nonexistent", user_id=53)
    bot = AsyncMock()
    bot.send_invoice = AsyncMock()

    with _patch_premium() as mock_method:
        mock_service = mock_method.return_value
        mock_service.build_invoice_payload = AsyncMock(return_value=None)
        await handle_buy(cb, bot)

    bot.send_invoice.assert_not_called()
    cb.answer.assert_called_once()
    _, kwargs = cb.answer.call_args
    assert kwargs.get("show_alert") is True


# ─── pre_checkout ─────────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_pre_checkout_answers_ok_true():
    """pre_checkout_query must be answered with ok=True."""
    query = AsyncMock(spec=types.PreCheckoutQuery)
    query.id = "query_id_123"
    bot = AsyncMock()
    bot.answer_pre_checkout_query = AsyncMock()

    await pre_checkout(query, bot)

    bot.answer_pre_checkout_query.assert_called_once_with("query_id_123", ok=True)


# ─── successful_payment ───────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_successful_payment_monthly_activates_30_days():
    """Payment for monthly plan must activate premium with 30 days."""
    msg = _msg(user_id=60, text="")
    msg.successful_payment = MagicMock(spec=types.SuccessfulPayment)
    msg.successful_payment.invoice_payload = "premium:monthly:60"
    msg.successful_payment.telegram_payment_charge_id = "charge_abc"

    with _patch_premium() as mock_method:
        mock_service = mock_method.return_value
        mock_activate = AsyncMock(
            return_value={"plan_key": "monthly", "days": 30, "text": "✅ 30 kunlik premium!"}
        )
        mock_service.activate_successful_payment = mock_activate
        await successful_payment(msg)

    mock_activate.assert_called_once_with(60, "premium:monthly:60", "charge_abc")
    msg.answer.assert_called_once()


@pytest.mark.asyncio
async def test_successful_payment_invalid_payload_does_not_answer():
    """Invalid payment payload must not send any message to the user."""
    msg = _msg(user_id=61, text="")
    msg.successful_payment = MagicMock(spec=types.SuccessfulPayment)
    msg.successful_payment.invoice_payload = "invalid_payload"
    msg.successful_payment.telegram_payment_charge_id = "charge_xyz"

    with _patch_premium() as mock_method:
        mock_service = mock_method.return_value
        mock_service.activate_successful_payment = AsyncMock(return_value=None)
        await successful_payment(msg)

    msg.answer.assert_not_called()


@pytest.mark.asyncio
async def test_successful_payment_no_from_user_returns_silently():
    msg = _msg()
    msg.from_user = None
    msg.successful_payment = MagicMock(spec=types.SuccessfulPayment)
    msg.successful_payment.invoice_payload = "premium:monthly:0"
    msg.successful_payment.telegram_payment_charge_id = "charge_1"

    await successful_payment(msg)

    msg.answer.assert_not_called()
