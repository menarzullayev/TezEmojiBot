from __future__ import annotations

"""Tests for db/database.py — premium functions, user ops, stats, referrals."""
from datetime import datetime, timedelta
from unittest.mock import AsyncMock, MagicMock, patch

import pytest


def _mock_pool(fetchrow=None, fetchval=None, fetch=None, execute=None):
    mock_pool = MagicMock()
    mock_conn = AsyncMock()
    mock_conn.fetchrow = AsyncMock(return_value=fetchrow)
    mock_conn.fetchval = AsyncMock(return_value=fetchval)
    mock_conn.fetch = AsyncMock(return_value=fetch or [])
    mock_conn.execute = AsyncMock(return_value=execute)
    mock_pool.acquire.return_value.__aenter__ = AsyncMock(return_value=mock_conn)
    mock_pool.acquire.return_value.__aexit__ = AsyncMock(return_value=False)
    return mock_pool, mock_conn


# ─── is_premium ──────────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_is_premium_user_not_found():
    pool, _ = _mock_pool(fetchrow=None)
    with patch("tezemoji.infrastructure.db.core.get_pool", return_value=pool):
        import tezemoji.infrastructure.db.database as db

        assert await db.is_premium(1) is False


@pytest.mark.asyncio
async def test_is_premium_false_flag():
    pool, _ = _mock_pool(fetchrow={"is_premium": False, "premium_until": None})
    with patch("tezemoji.infrastructure.db.core.get_pool", return_value=pool):
        import tezemoji.infrastructure.db.database as db

        assert await db.is_premium(1) is False


@pytest.mark.asyncio
async def test_is_premium_active():
    future = datetime.now() + timedelta(days=30)
    pool, _ = _mock_pool(fetchrow={"is_premium": True, "premium_until": future})
    with patch("tezemoji.infrastructure.db.core.get_pool", return_value=pool):
        import tezemoji.infrastructure.db.database as db

        assert await db.is_premium(1) is True


@pytest.mark.asyncio
async def test_is_premium_expired_auto_revokes():
    """Expired premium should return False and revoke in DB."""
    past = datetime.now() - timedelta(days=1)
    pool, conn = _mock_pool(fetchrow={"is_premium": True, "premium_until": past})
    with patch("tezemoji.infrastructure.db.core.get_pool", return_value=pool):
        import tezemoji.infrastructure.db.database as db

        result = await db.is_premium(1)
    assert result is False
    conn.execute.assert_called_once()  # UPDATE to revoke
    update_sql = conn.execute.call_args[0][0]
    assert "is_premium = FALSE" in update_sql


@pytest.mark.asyncio
async def test_is_premium_no_until_but_flag_true():
    """is_premium=True with premium_until=None counts as unlimited premium."""
    pool, _ = _mock_pool(fetchrow={"is_premium": True, "premium_until": None})
    with patch("tezemoji.infrastructure.db.core.get_pool", return_value=pool):
        import tezemoji.infrastructure.db.database as db

        result = await db.is_premium(1)
    assert result is True


# ─── activate_premium ────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_activate_premium_new_user():
    """New premium: base = now, expires = now + days."""
    pool, conn = _mock_pool(fetchrow=None)  # no existing premium
    with patch("tezemoji.infrastructure.db.core.get_pool", return_value=pool):
        import tezemoji.infrastructure.db.database as db

        await db.activate_premium(1, days=30, stars=99, charge_id="charge_abc")
    assert conn.execute.call_count == 2  # UPDATE users + INSERT subscription
    update_call = conn.execute.call_args_list[0][0][0]
    assert "is_premium = TRUE" in update_call


@pytest.mark.asyncio
async def test_activate_premium_extends_existing():
    """Existing active premium: expires = current premium_until + days."""
    current_until = datetime.now() + timedelta(days=15)
    pool, conn = _mock_pool(fetchrow={"premium_until": current_until})
    with patch("tezemoji.infrastructure.db.core.get_pool", return_value=pool):
        import tezemoji.infrastructure.db.database as db

        await db.activate_premium(1, days=30, stars=99)
    # expires should be ~45 days from now (15 remaining + 30 new)
    insert_args = conn.execute.call_args_list[1][0]
    expires_at = insert_args[6]  # 6th positional param in INSERT
    expected_min = current_until + timedelta(days=29)
    expected_max = current_until + timedelta(days=31)
    assert expected_min < expires_at < expected_max


@pytest.mark.asyncio
async def test_activate_premium_inserts_subscription_record():
    pool, conn = _mock_pool(fetchrow=None)
    with patch("tezemoji.infrastructure.db.core.get_pool", return_value=pool):
        import tezemoji.infrastructure.db.database as db

        await db.activate_premium(2, days=180, stars=499, charge_id="ch_xyz")
    insert_call = conn.execute.call_args_list[1][0]
    insert_sql = insert_call[0]
    assert "premium_subscriptions" in insert_sql
    assert insert_call[2] == 499  # stars_amount
    assert insert_call[3] == 180  # duration_days
    assert insert_call[4] == "ch_xyz"  # charge_id


# ─── get_premium_info ────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_get_premium_info_non_premium():
    pool, _ = _mock_pool(fetchrow={"is_premium": False, "premium_until": None})
    with patch("tezemoji.infrastructure.db.core.get_pool", return_value=pool):
        import tezemoji.infrastructure.db.database as db

        assert await db.get_premium_info(1) is None


@pytest.mark.asyncio
async def test_get_premium_info_user_not_found():
    pool, _ = _mock_pool(fetchrow=None)
    with patch("tezemoji.infrastructure.db.core.get_pool", return_value=pool):
        import tezemoji.infrastructure.db.database as db

        assert await db.get_premium_info(1) is None


@pytest.mark.asyncio
async def test_get_premium_info_active_returns_dict():
    future = datetime.now() + timedelta(days=10)
    pool, _ = _mock_pool(fetchrow={"is_premium": True, "premium_until": future})
    with patch("tezemoji.infrastructure.db.core.get_pool", return_value=pool):
        import tezemoji.infrastructure.db.database as db

        info = await db.get_premium_info(1)
    assert info is not None
    assert "expires_at" in info
    assert info["expires_at"] == future


@pytest.mark.asyncio
async def test_get_premium_info_expired_returns_none():
    past = datetime.now() - timedelta(days=1)
    pool, _ = _mock_pool(fetchrow={"is_premium": True, "premium_until": past})
    with patch("tezemoji.infrastructure.db.core.get_pool", return_value=pool):
        import tezemoji.infrastructure.db.database as db

        assert await db.get_premium_info(1) is None


# ─── add_user ────────────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_add_user_calls_upsert():
    pool, conn = _mock_pool()
    with patch("tezemoji.infrastructure.db.core.get_pool", return_value=pool):
        import tezemoji.infrastructure.db.database as db

        await db.add_user(100, username="testuser", first_name="Test")
    conn.execute.assert_called_once()
    sql = conn.execute.call_args[0][0]
    assert "INSERT INTO users" in sql
    assert "ON CONFLICT" in sql


# ─── get_user_lang ───────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_get_user_lang_found():
    pool, _ = _mock_pool(fetchrow={"language": "ru"})
    with patch("tezemoji.infrastructure.db.core.get_pool", return_value=pool):
        import tezemoji.infrastructure.db.database as db

        lang = await db.get_user_lang(1)
    assert lang == "ru"


@pytest.mark.asyncio
async def test_get_user_lang_not_found_returns_default():
    pool, _ = _mock_pool(fetchrow=None)
    with (
        patch("tezemoji.infrastructure.db.core.get_pool", return_value=pool),
        patch("tezemoji.config.settings.DEFAULT_LANG", "uz"),
    ):
        import tezemoji.infrastructure.db.database as db

        lang = await db.get_user_lang(1)
    assert lang == "uz"


# ─── log_download ─────────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_log_download_inserts_and_increments():
    pool, conn = _mock_pool()
    with patch("tezemoji.infrastructure.db.core.get_pool", return_value=pool):
        import tezemoji.infrastructure.db.database as db

        await db.log_download(1, "emoji_1", "gif", 50000)
    assert conn.execute.call_count == 2
    insert_sql = conn.execute.call_args_list[0][0][0]
    update_sql = conn.execute.call_args_list[1][0][0]
    assert "INSERT INTO downloads" in insert_sql
    assert "total_downloads" in update_sql


# ─── get_global_stats ────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_get_global_stats_returns_all_keys():
    pool = MagicMock()
    conn = AsyncMock()
    conn.fetchval = AsyncMock(side_effect=[10, 500, 200, 8, 2, 50])
    conn.fetch = AsyncMock(
        return_value=[
            MagicMock(**{"__getitem__": lambda s, k: {"emoji_id": "e1", "use_count": 100}[k]})
        ]
    )
    conn.fetchrow = AsyncMock(
        side_effect=[
            {"use_count": 8},  # cache_hits row
            {"use_count": 2},  # cache_misses row
        ]
    )
    pool.acquire.return_value.__aenter__ = AsyncMock(return_value=conn)
    pool.acquire.return_value.__aexit__ = AsyncMock(return_value=False)

    with patch("tezemoji.infrastructure.db.core.get_pool", return_value=pool):
        import tezemoji.infrastructure.db.database as db

        stats = await db.get_global_stats()

    expected_keys = {
        "user_count",
        "total_uses",
        "top_emojis",
        "total_downloads",
        "cache_hits",
        "cache_misses",
        "cached_count",
    }
    assert expected_keys.issubset(stats.keys())


# ─── get_all_user_ids ─────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_get_all_user_ids_returns_list():
    pool = MagicMock()
    conn = AsyncMock()
    r1 = MagicMock()
    r1.__getitem__ = MagicMock(side_effect=lambda k: 10 if k == "user_id" else None)
    r2 = MagicMock()
    r2.__getitem__ = MagicMock(side_effect=lambda k: 20 if k == "user_id" else None)
    conn.fetch = AsyncMock(return_value=[r1, r2])
    pool.acquire.return_value.__aenter__ = AsyncMock(return_value=conn)
    pool.acquire.return_value.__aexit__ = AsyncMock(return_value=False)
    with patch("tezemoji.infrastructure.db.core.get_pool", return_value=pool):
        import tezemoji.infrastructure.db.database as db

        ids = await db.get_all_user_ids()
    assert ids == [10, 20]


# ─── add_referral ────────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_add_referral_new_inserts_and_increments():
    pool, conn = _mock_pool(execute="INSERT 0 1")
    with patch("tezemoji.infrastructure.db.core.get_pool", return_value=pool):
        import tezemoji.infrastructure.db.database as db

        await db.add_referral(referrer_id=10, referee_id=20)
    assert conn.execute.call_count == 2
    insert_sql = conn.execute.call_args_list[0][0][0]
    assert "INSERT INTO referrals" in insert_sql


@pytest.mark.asyncio
async def test_add_referral_conflict_no_increment():
    """If referee already referred (INSERT 0 0), referral_count must NOT increase."""
    pool, conn = _mock_pool(execute="INSERT 0 0")
    with patch("tezemoji.infrastructure.db.core.get_pool", return_value=pool):
        import tezemoji.infrastructure.db.database as db

        await db.add_referral(referrer_id=10, referee_id=20)
    assert conn.execute.call_count == 1  # only the INSERT, no UPDATE


# ─── get_referral_count ──────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_get_referral_count_returns_count():
    pool, _conn = _mock_pool(fetchval=5)
    with patch("tezemoji.infrastructure.db.core.get_pool", return_value=pool):
        import tezemoji.infrastructure.db.database as db

        count = await db.get_referral_count(10)
    assert count == 5


@pytest.mark.asyncio
async def test_get_referral_count_none_returns_zero():
    pool, _conn = _mock_pool(fetchval=None)
    with patch("tezemoji.infrastructure.db.core.get_pool", return_value=pool):
        import tezemoji.infrastructure.db.database as db

        count = await db.get_referral_count(10)
    assert count == 0


# ─── clear_cache ─────────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_clear_cache_deletes_db_and_redis():
    pool, conn = _mock_pool()
    with (
        patch("tezemoji.infrastructure.db.core.get_pool", return_value=pool),
        patch("tezemoji.config.settings.redis_client") as mock_redis,
    ):
        mock_redis.keys = AsyncMock(return_value=["cache:a", "cache:b"])
        mock_redis.delete = AsyncMock()
        import tezemoji.infrastructure.db.database as db

        await db.clear_cache()
    conn.execute.assert_called_once()
    mock_redis.delete.assert_called_once_with("cache:a", "cache:b")


@pytest.mark.asyncio
async def test_clear_cache_no_redis_keys():
    pool, _conn = _mock_pool()
    with (
        patch("tezemoji.infrastructure.db.core.get_pool", return_value=pool),
        patch("tezemoji.config.settings.redis_client") as mock_redis,
    ):
        mock_redis.keys = AsyncMock(return_value=[])
        mock_redis.delete = AsyncMock()
        import tezemoji.infrastructure.db.database as db

        await db.clear_cache()
    mock_redis.delete.assert_not_called()
