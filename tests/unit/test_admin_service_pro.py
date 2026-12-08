from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from tezemoji.modules.admin.application.admin_service import AdminService


@pytest.fixture
def admin_service():
    analytics_repo = MagicMock()
    audit_repo = MagicMock()
    premium_repo = MagicMock()
    user_repo = MagicMock()
    return AdminService(
        analytics_repo=analytics_repo,
        audit_repo=audit_repo,
        premium_repo=premium_repo,
        user_repo=user_repo,
    )


def test_is_admin(admin_service):
    with patch("tezemoji.config.settings.ADMIN_IDS", [123]):
        assert admin_service.is_admin(123) is True
        assert admin_service.is_admin(456) is False


def test_format_uptime(admin_service):
    assert "1k 2s 3d" in admin_service.format_uptime(86400 + 3600 * 2 + 60 * 3)
    assert admin_service.format_uptime(300) == "5d"


@pytest.mark.asyncio
async def test_get_admin_dashboard(admin_service):
    admin_service._analytics_repo.get_global_stats = AsyncMock(
        return_value={
            "cache_hits": 80,
            "cache_misses": 20,
            "user_count": 100,
            "total_uses": 500,
            "cached_count": 50,
            "top_emojis": [],
        }
    )
    stats = await admin_service.get_admin_dashboard()
    assert stats["hit_rate"] == 80.0


def test_build_admin_dashboard_text(admin_service):
    stats = {
        "hit_rate": 80.0,
        "user_count": 100,
        "total_uses": 500,
        "cached_count": 50,
        "top_emojis": [("😊", 5)],
    }
    text = admin_service.build_admin_dashboard_text(stats)
    assert "80.0%" in text
    assert "😊" in text


def test_parse_broadcast_text(admin_service):
    assert admin_service.parse_broadcast_text("/broadcast hello world") == "hello world"
    assert admin_service.parse_broadcast_text(None) == ""


def test_parse_give_premium(admin_service):
    with patch("tezemoji.modules.admin.application.admin_service.VALID_MONTHS", [1, 3, 12]):
        res = admin_service.parse_give_premium("/givepremium 123 3")
        assert res["ok"] is True
        assert res["user_id"] == 123
        assert res["months"] == 3

        fail = admin_service.parse_give_premium("/givepremium 123")
        assert fail["ok"] is False


@pytest.mark.asyncio
async def test_grant_premium_from_command(admin_service):
    admin_service._premium_repo.activate_premium = AsyncMock()
    admin_service._audit_repo.log_action = AsyncMock()
    res = await admin_service.grant_premium_from_command("/givepremium 123 1", admin_id=777)
    assert res["ok"] is True
    assert "123" in res["text"]


def test_generate_promo_code(admin_service):
    code = admin_service.generate_promo_code()
    assert code.startswith("TEZ-")
    assert len(code) == 10


def test_parse_gen_promo(admin_service):
    with patch("tezemoji.modules.admin.application.admin_service.VALID_MONTHS", [1, 3]):
        res = admin_service.parse_gen_promo("/genpromo 1 10 30")
        assert res["ok"] is True
        assert res["months"] == 1
        assert res["max_uses"] == 10
        assert res["valid_days"] == 30


@pytest.mark.asyncio
async def test_create_promo_from_command(admin_service):
    admin_service._premium_repo.create_promo_code = AsyncMock()
    admin_service._audit_repo.log_action = AsyncMock()
    res = await admin_service.create_promo_from_command("/genpromo 1 5", created_by=777)
    assert res["ok"] is True
    assert "TEZ-" in res["text"]


@pytest.mark.asyncio
async def test_ban_user_from_command(admin_service):
    admin_service._user_repo.ban_user = AsyncMock(return_value=True)
    admin_service._audit_repo.log_action = AsyncMock()
    res = await admin_service.ban_user_from_command("/ban 456 spam", admin_id=123)
    assert res["ok"] is True
    assert "456" in res["text"]


@pytest.mark.asyncio
async def test_get_user_profile_view(admin_service):
    admin_service._user_repo.get_full_user_profile = AsyncMock(
        return_value={"user_id": 123, "is_premium": True}
    )
    res = await admin_service.get_user_profile_view("/user 123")
    assert res["ok"] is True
    assert "123" in res["text"]


def test_parse_schedbroadcast_args(admin_service):
    res = admin_service.parse_schedbroadcast_args("/schedbroadcast 2026-04-21 18:00")
    assert res["ok"] is True
    assert res["scheduled_at"].year == 2026


@pytest.mark.asyncio
async def test_get_enhanced_health_snapshot(admin_service):
    admin_service.get_runtime_health_snapshot = AsyncMock(
        return_value={
            "uptime": "1d",
            "memory_mb": 100,
            "cpu_percent": 10,
            "temp_count": 0,
            "stats": {},
            "python_version": "3.12",
        }
    )
    with (
        patch(
            "psutil.disk_usage",
            return_value=MagicMock(used=10 * 1024**3, total=100 * 1024**3, percent=10),
        ),
        patch("tezemoji.config.settings.redis_client.ping", AsyncMock()),
    ):
        res = await admin_service.get_enhanced_health_snapshot()
        assert res["redis_ok"] is True
        assert res["disk_pct"] == 10
