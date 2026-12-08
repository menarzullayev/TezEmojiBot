from __future__ import annotations

from unittest.mock import AsyncMock

import pytest
from aiogram.types import InlineKeyboardMarkup

from tezemoji.modules.premium.application.limits import (
    DAILY_FREE_LIMIT,
    MONTHS_MAP,
    VALID_MONTHS,
    build_premium_keyboard,
)
from tezemoji.modules.premium.application.premium_service import PremiumService

# ─── MONTHS_MAP / VALID_MONTHS constants ─────────────────────────────────────


def test_months_map_covers_all_valid_months():
    for m in VALID_MONTHS:
        assert m in MONTHS_MAP, f"MONTHS_MAP missing entry for {m} months"


def test_months_map_values_are_positive_integers():
    for _months, days in MONTHS_MAP.items():
        assert isinstance(days, int) and days > 0


def test_months_map_values_increase_monotonically():
    sorted_months = sorted(MONTHS_MAP.keys())
    for i in range(len(sorted_months) - 1):
        m_a, m_b = sorted_months[i], sorted_months[i + 1]
        assert MONTHS_MAP[m_a] < MONTHS_MAP[m_b]


def test_daily_free_limit_is_positive():
    assert DAILY_FREE_LIMIT > 0


def test_valid_months_is_sorted():
    assert sorted(VALID_MONTHS) == VALID_MONTHS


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


# ─── PremiumService Tests ─────────────────────────────────────────────


@pytest.fixture
def premium_service():
    return PremiumService(
        premium_repo=AsyncMock(),
        user_repo=AsyncMock(),
        audit_repo=AsyncMock(),
    )


@pytest.mark.asyncio
async def test_activate_successful_payment_monthly(premium_service):
    """Valid monthly payload must activate 30 days and return plan info."""
    premium_service._user_repo.get_user_lang.return_value = "uz"

    result = await premium_service.activate_successful_payment(
        user_id=1, payload="premium:monthly:1", charge_id="ch_1"
    )

    assert result is not None
    assert result["plan_key"] == "monthly"
    assert result["days"] == 30
    premium_service._premium_repo.activate_premium.assert_called_once_with(1, 30, 99, "ch_1")


@pytest.mark.asyncio
async def test_activate_successful_payment_halfyear(premium_service):
    premium_service._user_repo.get_user_lang.return_value = "uz"
    result = await premium_service.activate_successful_payment(1, "premium:halfyear:1", "ch_2")

    assert result["days"] == 180
    premium_service._premium_repo.activate_premium.assert_called_once_with(1, 180, 499, "ch_2")


@pytest.mark.asyncio
async def test_activate_successful_payment_yearly(premium_service):
    premium_service._user_repo.get_user_lang.return_value = "uz"
    result = await premium_service.activate_successful_payment(1, "premium:yearly:1", "ch_3")

    assert result["days"] == 365
    premium_service._premium_repo.activate_premium.assert_called_once_with(1, 365, 899, "ch_3")


@pytest.mark.asyncio
async def test_activate_successful_payment_invalid_payload_returns_none(premium_service):
    """Malformed payload (no colons) must return None — no activation."""
    result = await premium_service.activate_successful_payment(1, "invalid", "ch_x")
    assert result is None


@pytest.mark.asyncio
async def test_activate_successful_payment_unknown_plan_returns_none(premium_service):
    """Unknown plan key in payload must return None."""
    result = await premium_service.activate_successful_payment(1, "premium:unknown:1", "ch_x")
    assert result is None


# ─── redeem_promo ─────────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_redeem_promo_success_activates_premium(premium_service):
    """Successful promo redemption must activate premium and return ok=True."""
    premium_service._premium_repo.use_promo_code.return_value = {"ok": True, "months": 1}
    premium_service._user_repo.get_user_lang.return_value = "uz"

    result = await premium_service.redeem_promo(user_id=5, code="TEZ-OK1234")

    assert result["ok"] is True
    assert result["months"] == 1
    assert result["days"] == 30
    premium_service._premium_repo.activate_premium.assert_called_once()


@pytest.mark.asyncio
async def test_redeem_promo_not_found_returns_error(premium_service):
    premium_service._premium_repo.use_promo_code.return_value = {"ok": False, "reason": "not_found"}
    premium_service._user_repo.get_user_lang.return_value = "uz"

    result = await premium_service.redeem_promo(user_id=6, code="BADCODE")

    assert result["ok"] is False
    assert "text" in result


@pytest.mark.asyncio
async def test_redeem_promo_expired_returns_error(premium_service):
    premium_service._premium_repo.use_promo_code.return_value = {"ok": False, "reason": "expired"}
    premium_service._user_repo.get_user_lang.return_value = "uz"

    result = await premium_service.redeem_promo(user_id=7, code="EXPIRED")

    assert result["ok"] is False


@pytest.mark.asyncio
async def test_redeem_promo_already_used_returns_error(premium_service):
    premium_service._premium_repo.use_promo_code.return_value = {
        "ok": False,
        "reason": "already_used",
    }
    premium_service._user_repo.get_user_lang.return_value = "uz"

    result = await premium_service.redeem_promo(user_id=8, code="USED123")

    assert result["ok"] is False


@pytest.mark.asyncio
async def test_redeem_promo_6_months_uses_correct_days(premium_service):
    """6-month promo must map to 180 days via MONTHS_MAP."""
    premium_service._premium_repo.use_promo_code.return_value = {"ok": True, "months": 6}
    premium_service._user_repo.get_user_lang.return_value = "uz"

    result = await premium_service.redeem_promo(user_id=9, code="TEZ-HALF60")

    assert result["days"] == 180
    call_args = premium_service._premium_repo.activate_premium.call_args[0]
    assert call_args[1] == 180
