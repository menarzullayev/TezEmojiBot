from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from tezemoji.modules.users.application.user_service import (
    parse_deep_link,
    register_user_and_handle_referral,
)


def test_parse_deep_link_empty():
    assert parse_deep_link(None) == {"type": None}
    assert parse_deep_link("") == {"type": None}
    assert parse_deep_link("/start") == {"type": None}

def test_parse_deep_link_referral():
    assert parse_deep_link("/start ref_12345") == {"type": "referral", "referrer_id": 12345}
    assert parse_deep_link("/start ref_abc") == {"type": None}

def test_parse_deep_link_promo():
    assert parse_deep_link("/start promo_abc") == {"type": "promo", "code": "TEZ-ABC"}
    assert parse_deep_link("/start promo_tez-def") == {"type": "promo", "code": "TEZ-DEF"}

def test_parse_deep_link_campaign():
    assert parse_deep_link("/start campaign_summer") == {"type": "campaign", "name": "summer"}

@pytest.mark.asyncio
async def test_register_user_existing():
    user = MagicMock()
    user.id = 1
    user.username = "test"
    user.first_name = "Test"
    
    with patch("tezemoji.infrastructure.db.repositories.user_repository.user_exists", AsyncMock(return_value=True)):
        with patch("tezemoji.infrastructure.db.repositories.user_repository.upsert_user", AsyncMock()) as mock_upsert:
            res = await register_user_and_handle_referral(user, "/start", MagicMock())
            assert res["is_new"] is False
            mock_upsert.assert_called_once()

@pytest.mark.asyncio
async def test_register_user_new_with_referral():
    user = MagicMock()
    user.id = 100
    user.username = "new"
    user.first_name = "New"
    bot = MagicMock()
    
    with patch("tezemoji.infrastructure.db.repositories.user_repository.user_exists", AsyncMock(return_value=False)):
        with patch("tezemoji.infrastructure.db.repositories.user_repository.upsert_user", AsyncMock()):
            with patch("tezemoji.infrastructure.db.repositories.user_repository.add_referral", AsyncMock(return_value=True)):
                with patch("tezemoji.infrastructure.db.repositories.user_repository.get_referral_count", AsyncMock(return_value=1)):
                    res = await register_user_and_handle_referral(user, "/start ref_200", bot)
                    assert res["is_new"] is True
                    assert res["deep_link"]["type"] == "referral"
                    assert res["deep_link"]["referrer_id"] == 200
