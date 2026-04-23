from __future__ import annotations

"""Unit tests for premium_service and limits helper functions.

Tests cover: MONTHS_MAP, VALID_MONTHS, build_premium_keyboard,
activate_successful_payment (payload parsing), and redeem_promo outcomes.
"""
from unittest.mock import AsyncMock, patch

import pytest
from aiogram.types import InlineKeyboardMarkup

from tezemoji.modules.premium.application.limits import (
    DAILY_FREE_LIMIT,
    MONTHS_MAP,
    VALID_MONTHS,
    build_premium_keyboard,
)

# ─── MONTHS_MAP / VALID_MONTHS constants ─────────────────────────────────────

def test_months_map_covers_all_valid_months():
    """Every entry in VALID_MONTHS must have a corresponding MONTHS_MAP entry."""
    for m in VALID_MONTHS:
        assert m in MONTHS_MAP, f"MONTHS_MAP missing entry for {m} months"


def test_months_map_values_are_positive_integers():
    for months, days in MONTHS_MAP.items():
        assert isinstance(days, int) and days > 0, (
            f"MONTHS_MAP[{months}] = {days!r} is not a positive int"
        )


def test_months_map_values_increase_monotonically():
    """More months should always mean more days."""
    sorted_months = sorted(MONTHS_MAP.keys())
    for i in range(len(sorted_months) - 1):
        m_a, m_b = sorted_months[i], sorted_months[i + 1]
        assert MONTHS_MAP[m_a] < MONTHS_MAP[m_b], (
            f"MONTHS_MAP not monotonic: {m_a}→{MONTHS_MAP[m_a]} >= {m_b}→{MONTHS_MAP[m_b]}"
        )


def test_daily_free_limit_is_positive():
    assert DAILY_FREE_LIMIT > 0


def test_valid_months_is_sorted():
    assert VALID_MONTHS == sorted(VALID_MONTHS)


# ─── build_premium_keyboard ──────────────────────────────────────────────────

def test_build_premium_keyboard_returns_inline_markup():
    kb = build_premium_keyboard("uz")
    assert isinstance(kb, InlineKeyboardMarkup)


def test_build_premium_keyboard_has_three_rows():
    kb = build_premium_keyboard("uz")
    assert len(kb.inline_keyboard) == 3


def test_build_premium_keyboard_buttons_have_buy_callbacks():
    kb = build_premium_keyboard("uz")
    callbacks = [btn.callback_data for row in kb.inline_keyboard for btn in row]
    assert "buy:monthly" in callbacks
    assert "buy:halfyear" in callbacks
    assert "buy:yearly" in callbacks


# ─── activate_successful_payment ─────────────────────────────────────────────

@pytest.mark.asyncio
async def test_activate_successful_payment_monthly():
    """Valid monthly payload must activate 30 days and return plan info."""
    mock_activate = AsyncMock()
    mock_lang = AsyncMock(return_value="uz")

    with patch("tezemoji.modules.premium.application.premium_service.premium_repository.activate_premium",
               mock_activate), \
         patch("tezemoji.modules.premium.application.premium_service.user_repository.get_user_lang",
               mock_lang):
        from tezemoji.modules.premium.application.premium_service import activate_successful_payment
        result = await activate_successful_payment(
            user_id=1, payload="premium:monthly:1", charge_id="ch_1"
        )

    assert result is not None
    assert result["plan_key"] == "monthly"
    assert result["days"] == 30
    mock_activate.assert_called_once_with(1, 30, 99, "ch_1")


@pytest.mark.asyncio
async def test_activate_successful_payment_halfyear():
    mock_activate = AsyncMock()
    with patch("tezemoji.modules.premium.application.premium_service.premium_repository.activate_premium",
               mock_activate), \
         patch("tezemoji.modules.premium.application.premium_service.user_repository.get_user_lang",
               AsyncMock(return_value="uz")):
        from tezemoji.modules.premium.application.premium_service import activate_successful_payment
        result = await activate_successful_payment(1, "premium:halfyear:1", "ch_2")

    assert result["days"] == 180
    mock_activate.assert_called_once_with(1, 180, 499, "ch_2")


@pytest.mark.asyncio
async def test_activate_successful_payment_yearly():
    mock_activate = AsyncMock()
    with patch("tezemoji.modules.premium.application.premium_service.premium_repository.activate_premium",
               mock_activate), \
         patch("tezemoji.modules.premium.application.premium_service.user_repository.get_user_lang",
               AsyncMock(return_value="uz")):
        from tezemoji.modules.premium.application.premium_service import activate_successful_payment
        result = await activate_successful_payment(1, "premium:yearly:1", "ch_3")

    assert result["days"] == 365
    mock_activate.assert_called_once_with(1, 365, 899, "ch_3")


@pytest.mark.asyncio
async def test_activate_successful_payment_invalid_payload_returns_none():
    """Malformed payload (no colons) must return None — no activation."""
    from tezemoji.modules.premium.application.premium_service import activate_successful_payment
    result = await activate_successful_payment(1, "invalid", "ch_x")
    assert result is None


@pytest.mark.asyncio
async def test_activate_successful_payment_unknown_plan_returns_none():
    """Unknown plan key in payload must return None."""
    from tezemoji.modules.premium.application.premium_service import activate_successful_payment
    result = await activate_successful_payment(1, "premium:unknown:1", "ch_x")
    assert result is None


# ─── redeem_promo ─────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_redeem_promo_success_activates_premium():
    """Successful promo redemption must activate premium and return ok=True."""
    mock_use = AsyncMock(return_value={"ok": True, "months": 1})
    mock_activate = AsyncMock()

    with patch("tezemoji.modules.premium.application.premium_service.premium_repository.use_promo_code",
               mock_use), \
         patch("tezemoji.modules.premium.application.premium_service.premium_repository.activate_premium",
               mock_activate), \
         patch("tezemoji.modules.premium.application.premium_service.user_repository.get_user_lang",
               AsyncMock(return_value="uz")):
        from tezemoji.modules.premium.application.premium_service import redeem_promo
        result = await redeem_promo(user_id=5, code="TEZ-OK1234")

    assert result["ok"] is True
    assert result["months"] == 1
    assert result["days"] == 30
    mock_activate.assert_called_once()
    call_args, call_kwargs = mock_activate.call_args
    assert call_args[0] == 5       # user_id
    assert call_args[1] == 30      # days
    assert call_kwargs["charge_id"] == "promo:TEZ-OK1234"


@pytest.mark.asyncio
async def test_redeem_promo_not_found_returns_error():
    with patch("tezemoji.modules.premium.application.premium_service.premium_repository.use_promo_code",
               AsyncMock(return_value={"ok": False, "reason": "not_found"})), \
         patch("tezemoji.modules.premium.application.premium_service.user_repository.get_user_lang",
               AsyncMock(return_value="uz")):
        from tezemoji.modules.premium.application.premium_service import redeem_promo
        result = await redeem_promo(user_id=6, code="BADCODE")

    assert result["ok"] is False
    assert "text" in result


@pytest.mark.asyncio
async def test_redeem_promo_expired_returns_error():
    with patch("tezemoji.modules.premium.application.premium_service.premium_repository.use_promo_code",
               AsyncMock(return_value={"ok": False, "reason": "expired"})), \
         patch("tezemoji.modules.premium.application.premium_service.user_repository.get_user_lang",
               AsyncMock(return_value="uz")):
        from tezemoji.modules.premium.application.premium_service import redeem_promo
        result = await redeem_promo(user_id=7, code="EXPIRED")

    assert result["ok"] is False


@pytest.mark.asyncio
async def test_redeem_promo_already_used_returns_error():
    with patch("tezemoji.modules.premium.application.premium_service.premium_repository.use_promo_code",
               AsyncMock(return_value={"ok": False, "reason": "already_used"})), \
         patch("tezemoji.modules.premium.application.premium_service.user_repository.get_user_lang",
               AsyncMock(return_value="uz")):
        from tezemoji.modules.premium.application.premium_service import redeem_promo
        result = await redeem_promo(user_id=8, code="USED123")

    assert result["ok"] is False


@pytest.mark.asyncio
async def test_redeem_promo_6_months_uses_correct_days():
    """6-month promo must map to 180 days via MONTHS_MAP."""
    mock_use = AsyncMock(return_value={"ok": True, "months": 6})
    mock_activate = AsyncMock()

    with patch("tezemoji.modules.premium.application.premium_service.premium_repository.use_promo_code",
               mock_use), \
         patch("tezemoji.modules.premium.application.premium_service.premium_repository.activate_premium",
               mock_activate), \
         patch("tezemoji.modules.premium.application.premium_service.user_repository.get_user_lang",
               AsyncMock(return_value="uz")):
        from tezemoji.modules.premium.application.premium_service import redeem_promo
        result = await redeem_promo(user_id=9, code="TEZ-HALF60")

    assert result["days"] == 180
    call_args = mock_activate.call_args[0]
    assert call_args[1] == 180
