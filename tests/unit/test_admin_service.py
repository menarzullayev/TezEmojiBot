from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from tezemoji.modules.admin.application.admin_service import (
    build_admin_dashboard_text,
    build_ping_text,
    format_uptime,
    get_admin_dashboard,
    get_runtime_health_snapshot,
    is_admin,
    parse_give_premium,
    grant_premium_from_command,
    generate_promo_code,
    parse_gen_promo,
    create_promo_from_command,
    list_promos_view,
    deactivate_promo_from_command,
    revoke_premium_from_command,
    ban_user_from_command,
    unban_user_from_command,
    get_user_profile_view,
)


def test_is_admin():
    with patch("tezemoji.config.settings.ADMIN_IDS", [123]):
        assert is_admin(123) is True
        assert is_admin(456) is False

def test_format_uptime():
    assert format_uptime(3600) == "1s 0d"
    assert format_uptime(86400 + 3600 + 60) == "1k 1s 1d"

@pytest.mark.asyncio
async def test_get_admin_dashboard():
    with patch("tezemoji.infrastructure.db.repositories.analytics_repository.get_global_stats", AsyncMock(return_value={"cache_hits": 10, "cache_misses": 0, "user_count": 5})):
        res = await get_admin_dashboard()
        assert res["hit_rate"] == 100

def test_build_admin_dashboard_text():
    stats = {"top_emojis": [("👍", 10)], "user_count": 5, "total_uses": 10, "hit_rate": 50.0, "cached_count": 5}
    text = build_admin_dashboard_text(stats)
    assert "5" in text

@pytest.mark.asyncio
async def test_get_runtime_health_snapshot():
    with patch("tezemoji.infrastructure.db.repositories.analytics_repository.get_global_stats", AsyncMock(return_value={})):
        with patch("psutil.Process") as mock_proc:
            mock_proc.return_value.memory_info.return_value.rss = 1024 * 1024
            mock_proc.return_value.cpu_percent.return_value = 5.0
            res = await get_runtime_health_snapshot()
            assert res["memory_mb"] == 1.0

def test_parse_give_premium():
    assert parse_give_premium("/givepremium 123 1")["ok"] is True
    assert parse_give_premium("/givepremium 123 abc")["ok"] is False

@pytest.mark.asyncio
async def test_grant_premium_from_command():
    with patch("tezemoji.infrastructure.db.repositories.premium_repository.activate_premium", AsyncMock()):
        with patch("tezemoji.infrastructure.db.repositories.audit_repository.log_action", AsyncMock()):
            res = await grant_premium_from_command("/givepremium 123 1")
            assert res["ok"] is True

def test_generate_promo_code():
    code = generate_promo_code()
    assert code.startswith("TEZ-")
    assert len(code) == 10

def test_parse_gen_promo():
    assert parse_gen_promo("/genpromo 1 10")["ok"] is True
    assert parse_gen_promo("/genpromo 1 abc")["ok"] is False

@pytest.mark.asyncio
async def test_create_promo_from_command():
    with patch("tezemoji.infrastructure.db.repositories.premium_repository.create_promo_code", AsyncMock()):
        with patch("tezemoji.infrastructure.db.repositories.audit_repository.log_action", AsyncMock()):
            res = await create_promo_from_command("/genpromo 1 10", 1)
            assert res["ok"] is True

@pytest.mark.asyncio
async def test_list_promos_view():
    with patch("tezemoji.infrastructure.db.repositories.premium_repository.get_active_promos", AsyncMock(return_value=[])):
        assert "yo'q" in await list_promos_view()

@pytest.mark.asyncio
async def test_deactivate_promo_from_command():
    with patch("tezemoji.infrastructure.db.repositories.premium_repository.deactivate_promo", AsyncMock(return_value=True)):
        with patch("tezemoji.infrastructure.db.repositories.audit_repository.log_action", AsyncMock()):
            res = await deactivate_promo_from_command("/delpromo TEST", 1)
            assert res["ok"] is True

@pytest.mark.asyncio
async def test_revoke_premium_from_command():
    with patch("tezemoji.infrastructure.db.repositories.premium_repository.revoke_premium", AsyncMock()):
        with patch("tezemoji.infrastructure.db.repositories.audit_repository.log_action", AsyncMock()):
            res = await revoke_premium_from_command("/revokepremium 123", 1)
            assert res["ok"] is True

@pytest.mark.asyncio
async def test_ban_user_from_command():
    with patch("tezemoji.infrastructure.db.repositories.user_repository.ban_user", AsyncMock(return_value=True)):
        with patch("tezemoji.infrastructure.db.repositories.audit_repository.log_action", AsyncMock()):
            res = await ban_user_from_command("/ban 123 test", 1)
            assert res["ok"] is True

@pytest.mark.asyncio
async def test_unban_user_from_command():
    with patch("tezemoji.infrastructure.db.repositories.user_repository.unban_user", AsyncMock(return_value=True)):
        with patch("tezemoji.infrastructure.db.repositories.audit_repository.log_action", AsyncMock()):
            res = await unban_user_from_command("/unban 123", 1)
            assert res["ok"] is True

@pytest.mark.asyncio
async def test_get_user_profile_view():
    with patch("tezemoji.infrastructure.db.repositories.user_repository.get_full_user_profile", AsyncMock(return_value={"user_id": 123})):
        res = await get_user_profile_view("/user 123")
        assert res["ok"] is True
