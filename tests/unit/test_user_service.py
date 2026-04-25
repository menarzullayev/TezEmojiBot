from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from tezemoji.modules.users.application.user_service import UserService


@pytest.fixture
def user_service():
    user_repo = MagicMock()
    premium_repo = MagicMock()
    return UserService(user_repo=user_repo, premium_repo=premium_repo)


def test_parse_deep_link(user_service):
    assert user_service.parse_deep_link("/start ref_123") == {"type": "referral", "referrer_id": 123}
    assert user_service.parse_deep_link("/start promo_abc") == {"type": "promo", "code": "TEZ-ABC"}
    assert user_service.parse_deep_link("/start campaign_summer") == {"type": "campaign", "name": "summer"}
    assert user_service.parse_deep_link("") == {"type": None}


@pytest.mark.asyncio
async def test_register_user_and_handle_referral(user_service, mock_bot):
    user = MagicMock()
    user.id = 123
    user.username = "test"
    user.first_name = "test"

    user_service._user_repo.user_exists = AsyncMock(return_value=False)
    user_service._user_repo.upsert_user = AsyncMock()

    with patch("tezemoji.infrastructure.events.get_event_bus"):
        res = await user_service.register_user_and_handle_referral(user, "/start", mock_bot)
        assert res["is_new"] is True


@pytest.mark.asyncio
async def test_get_stats_view(user_service):
    user_service._user_repo.get_user_lang = AsyncMock(return_value="uz")
    user_service._user_repo.get_user_stats = AsyncMock(return_value={
        "total_downloads": 10, "joined_at": None, "preferred_format": "png", "referral_count": 0, "formats": []
    })
    user_service._premium_repo.get_premium_info = AsyncMock(return_value=None)

    with patch("tezemoji.modules.premium.application.limits.get_daily_usage", AsyncMock(return_value=0)):
        res = await user_service.get_stats_view(123)
        assert "statistikangiz" in res["text"].lower()


@pytest.mark.asyncio
async def test_get_history_view(user_service):
    user_service._user_repo.get_user_lang = AsyncMock(return_value="uz")
    user_service._user_repo.get_user_history = AsyncMock(return_value=[])
    res = await user_service.get_history_view(123)
    assert "yo'q" in res["text"]


def test_onboarding_keyboard(user_service):
    kb = user_service.onboarding_keyboard("uz")
    assert kb.inline_keyboard
    assert len(kb.inline_keyboard) == 2


@pytest.mark.asyncio
async def test_build_welcome_view_new(user_service):
    user_service._user_repo.get_user_lang = AsyncMock(return_value="uz")
    user_service._user_repo.get_lang_confirmed = AsyncMock(return_value=False)
    res = await user_service.build_welcome_view(123, True, "Test")
    assert res["reply_markup"] is not None


@pytest.mark.asyncio
async def test_build_format_selection_view(user_service):
    res = user_service.build_format_selection_view("uz", "id123", "static_webp", "set123", "png")
    assert "PNG" in res["text"]
    assert res["reply_markup"] is not None
