from __future__ import annotations
import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from tezemoji.modules.admin.application.admin_service import (
    is_admin, format_uptime, get_admin_dashboard, build_admin_dashboard_text,
    get_runtime_health_snapshot, build_errors_text, build_ping_text,
    parse_broadcast_text, build_broadcast_result, parse_give_premium,
    grant_premium_from_command, generate_promo_code, parse_gen_promo,
    create_promo_from_command, list_promos_view, deactivate_promo_from_command,
    revoke_premium_from_command, ban_user_from_command, unban_user_from_command,
    get_user_profile_view, build_user_profile_text, get_enhanced_health_snapshot,
    build_server_health_text, parse_schedbroadcast_args
)

def test_is_admin():
    with patch("tezemoji.modules.admin.application.admin_service.config.ADMIN_IDS", [123]):
        assert is_admin(123) is True
        assert is_admin(456) is False

def test_format_uptime():
    assert "1k 2s 3d" in format_uptime(86400 + 3600*2 + 60*3)
    assert "5d" == format_uptime(300)

@pytest.mark.asyncio
async def test_get_admin_dashboard():
    with patch("tezemoji.infrastructure.db.repositories.analytics_repository.get_global_stats", AsyncMock(return_value={
        "cache_hits": 80, "cache_misses": 20, "user_count": 100, "total_uses": 500, "cached_count": 50, "top_emojis": []
    })):
        stats = await get_admin_dashboard()
        assert stats["hit_rate"] == 80.0

def test_build_admin_dashboard_text():
    stats = {"hit_rate": 80.0, "user_count": 100, "total_uses": 500, "cached_count": 50, "top_emojis": [("😊", 5)]}
    text = build_admin_dashboard_text(stats)
    assert "80.0%" in text
    assert "😊" in text

def test_parse_broadcast_text():
    assert parse_broadcast_text("/broadcast hello world") == "hello world"
    assert parse_broadcast_text(None) == ""

def test_parse_give_premium():
    with patch("tezemoji.modules.admin.application.admin_service.VALID_MONTHS", [1, 3, 12]):
        res = parse_give_premium("/givepremium 123 3")
        assert res["ok"] is True
        assert res["user_id"] == 123
        assert res["months"] == 3
        
        fail = parse_give_premium("/givepremium 123")
        assert fail["ok"] is False

@pytest.mark.asyncio
async def test_grant_premium_from_command():
    with patch("tezemoji.infrastructure.db.repositories.premium_repository.activate_premium", AsyncMock()):
        with patch("tezemoji.infrastructure.db.repositories.audit_repository.log_action", AsyncMock()):
            res = await grant_premium_from_command("/givepremium 123 1", admin_id=777)
            assert res["ok"] is True
            assert "123" in res["text"]

def test_generate_promo_code():
    code = generate_promo_code()
    assert code.startswith("TEZ-")
    assert len(code) == 10

def test_parse_gen_promo():
    with patch("tezemoji.modules.admin.application.admin_service.VALID_MONTHS", [1, 3]):
        res = parse_gen_promo("/genpromo 1 10 30")
        assert res["ok"] is True
        assert res["months"] == 1
        assert res["max_uses"] == 10
        assert res["valid_days"] == 30

@pytest.mark.asyncio
async def test_create_promo_from_command():
    with patch("tezemoji.infrastructure.db.repositories.premium_repository.create_promo_code", AsyncMock()):
        with patch("tezemoji.infrastructure.db.repositories.audit_repository.log_action", AsyncMock()):
            res = await create_promo_from_command("/genpromo 1 5", created_by=777)
            assert res["ok"] is True
            assert "TEZ-" in res["text"]

@pytest.mark.asyncio
async def test_ban_user_from_command():
    with patch("tezemoji.infrastructure.db.repositories.user_repository.ban_user", AsyncMock(return_value=True)):
        with patch("tezemoji.infrastructure.db.repositories.audit_repository.log_action", AsyncMock()):
            res = await ban_user_from_command("/ban 456 spam", admin_id=123)
            assert res["ok"] is True
            assert "456" in res["text"]

@pytest.mark.asyncio
async def test_get_user_profile_view():
    with patch("tezemoji.infrastructure.db.repositories.user_repository.get_full_user_profile", AsyncMock(return_value={"user_id": 123, "is_premium": True})):
        res = await get_user_profile_view("/user 123")
        assert res["ok"] is True
        assert "123" in res["text"]

def test_parse_schedbroadcast_args():
    res = parse_schedbroadcast_args("/schedbroadcast 2026-04-21 18:00")
    assert res["ok"] is True
    assert res["scheduled_at"].year == 2026

@pytest.mark.asyncio
async def test_get_enhanced_health_snapshot():
    with patch("tezemoji.modules.admin.application.admin_service.get_runtime_health_snapshot", AsyncMock(return_value={"uptime": "1d", "memory_mb": 100, "cpu_percent": 10, "temp_count": 0, "stats": {}, "python_version": "3.12"})):
        with patch("psutil.disk_usage", return_value=MagicMock(used=10*1024**3, total=100*1024**3, percent=10)):
            with patch("tezemoji.config.settings.redis_client.ping", AsyncMock()):
                res = await get_enhanced_health_snapshot()
                assert res["redis_ok"] is True
                assert res["disk_pct"] == 10
