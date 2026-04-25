from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from aiogram import Bot

from tezemoji.modules.users.application.user_service import (
    build_format_selection_view,
    build_welcome_view,
    get_history_view,
    get_stats_view,
    onboarding_keyboard,
    parse_deep_link,
    register_user_and_handle_referral,
)


def test_parse_deep_link():
    assert parse_deep_link("/start ref_123") == {"type": "referral", "referrer_id": 123}
    assert parse_deep_link("/start promo_abc") == {"type": "promo", "code": "TEZ-ABC"}
    assert parse_deep_link("/start campaign_summer") == {"type": "campaign", "name": "summer"}
    assert parse_deep_link("") == {"type": None}

@pytest.mark.asyncio
async def test_register_user_and_handle_referral(mock_bot):
    user = MagicMock()
    user.id = 123
    user.username = "test"
    user.first_name = "test"
    
    with patch("tezemoji.infrastructure.db.repositories.user_repository.user_exists", AsyncMock(return_value=False)):
        with patch("tezemoji.infrastructure.db.repositories.user_repository.upsert_user", AsyncMock()):
            with patch("tezemoji.infrastructure.events.get_event_bus") as mock_bus:
                res = await register_user_and_handle_referral(user, "/start", mock_bot)
                assert res["is_new"] is True

@pytest.mark.asyncio
async def test_get_stats_view():
    with patch("tezemoji.infrastructure.db.repositories.user_repository.get_user_lang", AsyncMock(return_value="uz")):
        with patch("tezemoji.infrastructure.db.repositories.user_repository.get_user_stats", AsyncMock(return_value={"total_downloads": 10, "joined_at": None, "preferred_format": "png", "referral_count": 0, "formats": []})):
            with patch("tezemoji.modules.premium.application.limits.get_daily_usage", AsyncMock(return_value=0)):
                with patch("tezemoji.infrastructure.db.repositories.premium_repository.get_premium_info", AsyncMock(return_value=None)):
                    res = await get_stats_view(123)
                    assert "statistikangiz" in res["text"].lower()

@pytest.mark.asyncio
async def test_get_history_view():
    with patch("tezemoji.infrastructure.db.repositories.user_repository.get_user_lang", AsyncMock(return_value="uz")):
        with patch("tezemoji.infrastructure.db.repositories.user_repository.get_user_history", AsyncMock(return_value=[])):
            res = await get_history_view(123)
            assert "yo'q" in res["text"]

def test_onboarding_keyboard():
    kb = onboarding_keyboard("uz")
    assert kb.inline_keyboard
    assert len(kb.inline_keyboard) == 2

@pytest.mark.asyncio
async def test_build_welcome_view_new():
    with patch("tezemoji.infrastructure.db.repositories.user_repository.get_user_lang", AsyncMock(return_value="uz")):
        with patch("tezemoji.infrastructure.db.repositories.user_repository.get_lang_confirmed", AsyncMock(return_value=False)):
            res = await build_welcome_view(123, True, "Test")
            assert res["reply_markup"] is not None

@pytest.mark.asyncio
async def test_build_format_selection_view():
    res = build_format_selection_view("uz", "id123", "static_webp", "set123", "png")
    assert "PNG" in res["text"]
    assert res["reply_markup"] is not None
