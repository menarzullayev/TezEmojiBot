from __future__ import annotations
import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from tezemoji.modules.users.application.user_service import (
    parse_deep_link, register_user_and_handle_referral, get_stats_view,
    get_invite_view, get_history_view, language_keyboard, onboarding_keyboard,
    ghost_keyboard, build_welcome_view, build_language_selector_view,
    build_format_view, build_batch_keyboard, build_format_keyboard,
    build_format_selection_view, _build_lang_selection_text
)

@pytest.mark.parametrize("raw,expected", [
    ("/start ref_123", {"type": "referral", "referrer_id": 123}),
    ("/start ref_abc", {"type": None}),
    ("/start promo_sale", {"type": "promo", "code": "TEZ-SALE"}),
    ("/start promo_TEZ-SAFE", {"type": "promo", "code": "TEZ-SAFE"}),
    ("/start campaign_summer", {"type": "campaign", "name": "summer"}),
    ("/start", {"type": None}),
    (None, {"type": None}),
    ("random text", {"type": None}),
])
def test_parse_deep_link(raw, expected):
    assert parse_deep_link(raw) == expected

@pytest.mark.asyncio
async def test_register_user_and_handle_referral_new():
    user = MagicMock()
    user.id = 123
    user.username = "test"
    user.first_name = "Test"
    bot = AsyncMock()
    
    with patch("tezemoji.infrastructure.db.repositories.user_repository.user_exists", AsyncMock(return_value=False)):
        with patch("tezemoji.infrastructure.db.repositories.user_repository.upsert_user", AsyncMock()):
            with patch("tezemoji.infrastructure.events.get_event_bus") as mock_bus:
                mock_bus.return_value.publish = AsyncMock()
                res = await register_user_and_handle_referral(user, "/start ref_456", bot)
                assert res["is_new"] is True
                assert res["deep_link"]["type"] == "referral"
                # Should publish UserRegistered and ReferralMilestoneReached if milestone met
                # Let's mock milestone to NOT be met first
                with patch("tezemoji.infrastructure.db.repositories.user_repository.add_referral", AsyncMock(return_value=True)):
                    with patch("tezemoji.infrastructure.db.repositories.user_repository.get_referral_count", AsyncMock(return_value=5)): # REFERRAL_MILESTONE is 10?
                        res = await register_user_and_handle_referral(user, "/start ref_456", bot)
                        assert res["is_new"] is True

@pytest.mark.asyncio
async def test_get_stats_view():
    with patch("tezemoji.infrastructure.db.repositories.user_repository.get_user_lang", AsyncMock(return_value="uz")):
        with patch("tezemoji.infrastructure.db.repositories.user_repository.get_user_stats", AsyncMock(return_value={
            "joined_at": None, "total_downloads": 10, "referral_count": 2, "formats": [("png", 5)],
            "preferred_format": "png"
        })):
            with patch("tezemoji.modules.users.application.user_service.get_daily_usage", AsyncMock(return_value=1)):
                with patch("tezemoji.infrastructure.db.repositories.premium_repository.get_premium_info", AsyncMock(return_value=None)):
                    res = await get_stats_view(123)
                    assert res["lang"] == "uz"
                    assert "10" in res["text"]

@pytest.mark.asyncio
async def test_build_welcome_view_new_user_no_lang():
    with patch("tezemoji.infrastructure.db.repositories.user_repository.get_user_lang", AsyncMock(return_value="uz")):
        with patch("tezemoji.infrastructure.db.repositories.user_repository.get_lang_confirmed", AsyncMock(return_value=False)):
            res = await build_welcome_view(123, True, "Test")
            assert "reply_markup" in res
            assert "text" in res

def test_keyboards():
    assert language_keyboard("uz") is not None
    assert onboarding_keyboard("en") is not None
    assert ghost_keyboard("uz") is not None
    assert build_batch_keyboard("uuid") is not None
    assert build_format_keyboard("sid", "uz", "tgs", "set", "png") is not None

def test_build_lang_selection_text():
    text = _build_lang_selection_text("uz")
    assert "<b>" in text
    text_en = _build_lang_selection_text("en")
    assert "<b>" in text_en
    text_invalid = _build_lang_selection_text("fr")
    assert text_invalid is not None
