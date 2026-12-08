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
    assert user_service.parse_deep_link("/start ref_123") == {
        "type": "referral",
        "referrer_id": 123,
    }
    assert user_service.parse_deep_link("/start promo_abc") == {"type": "promo", "code": "TEZ-ABC"}
    assert user_service.parse_deep_link("/start campaign_summer") == {
        "type": "campaign",
        "name": "summer",
    }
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
    user_service._user_repo.get_user_stats = AsyncMock(
        return_value={
            "total_downloads": 10,
            "joined_at": None,
            "preferred_format": "png",
            "referral_count": 0,
            "formats": [],
        }
    )
    user_service._premium_repo.get_premium_info = AsyncMock(return_value=None)

    with patch(
        "tezemoji.modules.premium.application.limits.get_daily_usage", AsyncMock(return_value=0)
    ):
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
async def test_get_invite_view(user_service):
    user_service._user_repo.get_user_lang = AsyncMock(return_value="uz")
    user_service._user_repo.get_referral_count = AsyncMock(return_value=5)
    res = await user_service.get_invite_view(123)
    assert "t.me" in res["text"]
    assert "5" in res["text"]


def test_language_keyboard(user_service):
    kb = user_service.language_keyboard("uz")
    assert kb.inline_keyboard
    assert len(kb.inline_keyboard) == 2


def test_ghost_keyboard(user_service):
    kb = user_service.ghost_keyboard("uz")
    assert kb.inline_keyboard
    assert len(kb.inline_keyboard) == 1


@pytest.mark.asyncio
async def test_build_language_selector_view(user_service):
    user_service._user_repo.get_user_lang = AsyncMock(return_value="uz")
    res = await user_service.build_language_selector_view(123)
    assert res["reply_markup"] is not None


@pytest.mark.asyncio
async def test_build_format_view(user_service):
    user_service._user_repo.get_user_lang = AsyncMock(return_value="uz")
    user_service._user_repo.get_preferred_format = AsyncMock(return_value="png")
    res = await user_service.build_format_view(123)
    assert "PNG" in res["text"]
    assert res["reply_markup"] is not None


def test_build_batch_keyboard(user_service):
    kb = user_service.build_batch_keyboard("uuid123")
    assert kb.inline_keyboard
    assert any("uuid123" in b.callback_data for row in kb.inline_keyboard for b in row)
