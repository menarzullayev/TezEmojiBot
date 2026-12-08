from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest

from tezemoji.modules.premium.application.limits import check_limit


@pytest.mark.asyncio
async def test_free_user_limit_enforced(mock_redis):
    """TEST: Oddiy foydalanuvchi limitga yetganda (10 ta), yangi yuklashga ruxsat bermasligi kerak."""
    user_id = 123
    # Simulyatsiya: Foydalanuvchi 10 ta yuklagan
    mock_redis.get.return_value = "10"

    with patch(
        "tezemoji.modules.premium.infrastructure.premium_repository.is_premium",
        AsyncMock(return_value=False),
    ):
        allowed, used, limit = await check_limit(user_id)

        assert allowed is False
        assert used == 10
        assert limit == 10


@pytest.mark.asyncio
async def test_premium_user_unlimited(mock_redis):
    """TEST: Premium foydalanuvchi uchun limit cheksiz bo'lishi kerak."""
    user_id = 456
    # Simulyatsiya: Foydalanuvchi 100 ta yuklagan
    mock_redis.get.return_value = "100"

    with patch(
        "tezemoji.modules.premium.infrastructure.premium_repository.is_premium",
        AsyncMock(return_value=True),
    ):
        allowed, used, limit = await check_limit(user_id)

        assert allowed is True
        assert used == 100
        assert limit == -1  # Unlimited
