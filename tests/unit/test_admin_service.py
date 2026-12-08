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
    assert admin_service.format_uptime(3600) == "1s 0d"
    assert admin_service.format_uptime(86400 + 3600 + 60) == "1k 1s 1d"


@pytest.mark.asyncio
async def test_get_admin_dashboard(admin_service):
    admin_service._analytics_repo.get_global_stats = AsyncMock(
        return_value={"cache_hits": 10, "cache_misses": 0, "user_count": 5}
    )
    res = await admin_service.get_admin_dashboard()
    assert res["hit_rate"] == 100


def test_build_admin_dashboard_text(admin_service):
    stats = {
        "top_emojis": [("👍", 10)],
        "user_count": 5,
        "total_uses": 10,
        "hit_rate": 50.0,
        "cached_count": 5,
    }
    text = admin_service.build_admin_dashboard_text(stats)
    assert "5" in text


@pytest.mark.asyncio
async def test_get_runtime_health_snapshot(admin_service):
    admin_service._analytics_repo.get_global_stats = AsyncMock(return_value={})
    with patch("psutil.Process") as mock_proc:
        mock_proc.return_value.memory_info.return_value.rss = 1024 * 1024
        mock_proc.return_value.cpu_percent.return_value = 5.0
        res = await admin_service.get_runtime_health_snapshot()
        assert res["memory_mb"] == 1.0


def test_parse_give_premium(admin_service):
    assert admin_service.parse_give_premium("/givepremium 123 1")["ok"] is True
    assert admin_service.parse_give_premium("/givepremium 123 abc")["ok"] is False


@pytest.mark.asyncio
async def test_grant_premium_from_command(admin_service):
    admin_service._premium_repo.activate_premium = AsyncMock()
    admin_service._audit_repo.log_action = AsyncMock()
    res = await admin_service.grant_premium_from_command("/givepremium 123 1")
    assert res["ok"] is True


def test_generate_promo_code(admin_service):
    code = admin_service.generate_promo_code()
    assert code.startswith("TEZ-")
    assert len(code) == 10


def test_parse_gen_promo(admin_service):
    assert admin_service.parse_gen_promo("/genpromo 1 10")["ok"] is True
    assert admin_service.parse_gen_promo("/genpromo 1 abc")["ok"] is False


@pytest.mark.asyncio
async def test_create_promo_from_command(admin_service):
    admin_service._premium_repo.create_promo_code = AsyncMock()
    admin_service._audit_repo.log_action = AsyncMock()
    res = await admin_service.create_promo_from_command("/genpromo 1 10", 1)
    assert res["ok"] is True


@pytest.mark.asyncio
async def test_list_promos_view(admin_service):
    admin_service._premium_repo.get_active_promos = AsyncMock(return_value=[])
    assert "yo'q" in await admin_service.list_promos_view()


@pytest.mark.asyncio
async def test_deactivate_promo_from_command(admin_service):
    admin_service._premium_repo.deactivate_promo = AsyncMock(return_value=True)
    admin_service._audit_repo.log_action = AsyncMock()
    res = await admin_service.deactivate_promo_from_command("/delpromo TEST", 1)
    assert res["ok"] is True


@pytest.mark.asyncio
async def test_revoke_premium_from_command(admin_service):
    admin_service._premium_repo.revoke_premium = AsyncMock()
    admin_service._audit_repo.log_action = AsyncMock()
    res = await admin_service.revoke_premium_from_command("/revokepremium 123", 1)
    assert res["ok"] is True


@pytest.mark.asyncio
async def test_ban_user_from_command(admin_service):
    admin_service._user_repo.ban_user = AsyncMock(return_value=True)
    admin_service._audit_repo.log_action = AsyncMock()
    res = await admin_service.ban_user_from_command("/ban 123 test", 1)
    assert res["ok"] is True


@pytest.mark.asyncio
async def test_unban_user_from_command(admin_service):
    admin_service._user_repo.unban_user = AsyncMock(return_value=True)
    admin_service._audit_repo.log_action = AsyncMock()
    res = await admin_service.unban_user_from_command("/unban 123", 1)
    assert res["ok"] is True


@pytest.mark.asyncio
async def test_get_user_profile_view(admin_service):
    admin_service._user_repo.get_full_user_profile = AsyncMock(return_value={"user_id": 123})
    res = await admin_service.get_user_profile_view("/user 123")
    assert res["ok"] is True
