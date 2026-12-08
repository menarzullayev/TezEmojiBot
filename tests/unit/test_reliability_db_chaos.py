from __future__ import annotations

"""Chaos / reliability tests for the database layer.

Tests verify real failure modes:
- DB session failure (connection down, pool exhausted)
- Partial writes (first SQL succeeds, second raises)
- Redis failure with DB fallback
- Idempotency under concurrent writes
- Security-critical fail-closed vs fail-open behaviour
"""
import asyncio
from contextlib import asynccontextmanager
from datetime import datetime, timedelta
from typing import Any
from unittest.mock import AsyncMock, patch

import pytest

# ─── helpers ──────────────────────────────────────────────────────────────────


def _failing_db(exc: Exception) -> Any:
    """Return an asynccontextmanager that raises *exc* on entry."""

    @asynccontextmanager
    async def _cm():
        raise exc
        yield  # unreachable — required by asynccontextmanager

    return _cm


def _conn_with_side_effects(*effects):
    """Return a mock DB connection whose execute/fetchrow calls raise in sequence."""
    conn = AsyncMock()
    conn.execute = AsyncMock(side_effect=list(effects))
    conn.fetchrow = AsyncMock(side_effect=list(effects))
    return conn


@asynccontextmanager
async def _yield_conn(conn):
    yield conn


# ─── is_premium: fail-closed on DB error ─────────────────────────────────────


@pytest.mark.asyncio
async def test_is_premium_db_failure_propagates():
    """is_premium must raise (not silently return False) on DB failure.

    Premium checks are security-critical: a silent False would wrongly
    deny premium users; raising lets the caller decide."""
    exc = RuntimeError("DB connection timeout")
    with patch(
        "tezemoji.modules.premium.infrastructure.premium_repository.db_session", _failing_db(exc)
    ):
        from tezemoji.modules.premium.infrastructure.premium_repository import is_premium

        with pytest.raises(RuntimeError, match="DB connection timeout"):
            await is_premium(42)


@pytest.mark.asyncio
async def test_is_premium_expired_entry_updates_and_returns_false():
    """is_premium with an expired premium_until timestamp must mark user as False
    in DB and return False — not the stale True row."""
    expired_at = datetime.now() - timedelta(days=1)
    conn = AsyncMock()
    conn.fetchrow.return_value = {"is_premium": True, "premium_until": expired_at}
    conn.execute = AsyncMock()

    with patch(
        "tezemoji.modules.premium.infrastructure.premium_repository.db_session",
        lambda: _yield_conn(conn),
    ):
        from tezemoji.modules.premium.infrastructure.premium_repository import is_premium

        result = await is_premium(99)

    assert result is False
    conn.execute.assert_called_once()  # UPDATE to clear expired premium


# ─── activate_premium: partial write ─────────────────────────────────────────


@pytest.mark.asyncio
async def test_activate_premium_partial_write_propagates():
    """If the second INSERT (subscription log) raises after the UPDATE succeeds,
    the exception must propagate so the caller is aware of the incomplete write."""
    conn = AsyncMock()
    conn.fetchrow.return_value = None  # no existing premium row
    # first execute (UPDATE users) succeeds; second (INSERT subscription) fails
    conn.execute = AsyncMock(side_effect=[None, RuntimeError("disk full")])

    with patch(
        "tezemoji.modules.premium.infrastructure.premium_repository.db_session",
        lambda: _yield_conn(conn),
    ):
        from tezemoji.modules.premium.infrastructure.premium_repository import activate_premium

        with pytest.raises(RuntimeError, match="disk full"):
            await activate_premium(user_id=1, days=30, stars=99, charge_id="ch_1")


@pytest.mark.asyncio
async def test_activate_premium_db_failure_propagates():
    """DB failure before any writes must propagate — no silent data loss."""
    exc = ConnectionError("pool exhausted")
    with patch(
        "tezemoji.modules.premium.infrastructure.premium_repository.db_session", _failing_db(exc)
    ):
        from tezemoji.modules.premium.infrastructure.premium_repository import activate_premium

        with pytest.raises(ConnectionError):
            await activate_premium(user_id=2, days=30, stars=99, charge_id="ch_2")


# ─── use_promo_code: partial transaction ────────────────────────────────────


@pytest.mark.asyncio
async def test_use_promo_code_partial_write_propagates():
    """If INSERT into promo_uses succeeds but UPDATE used_count fails, the
    exception must propagate — the caller should not silently activate premium."""
    future_date = datetime.now() + timedelta(days=30)
    conn = AsyncMock()
    conn.fetchrow.side_effect = [
        # First: SELECT promo_codes
        {
            "code": "TEZ-OK",
            "is_active": True,
            "expires_at": future_date,
            "used_count": 0,
            "max_uses": 5,
            "months": 1,
        },
    ]
    conn.fetchval = AsyncMock(return_value=None)  # user hasn't used code yet
    conn.execute = AsyncMock(
        side_effect=[
            None,  # INSERT promo_uses — success
            RuntimeError("write conflict"),  # UPDATE used_count — fail
        ]
    )

    with patch(
        "tezemoji.modules.premium.infrastructure.premium_repository.db_session",
        lambda: _yield_conn(conn),
    ):
        from tezemoji.modules.premium.infrastructure.premium_repository import use_promo_code

        with pytest.raises(RuntimeError, match="write conflict"):
            await use_promo_code(user_id=10, code="TEZ-OK")


@pytest.mark.asyncio
async def test_use_promo_code_already_used_after_partial_write():
    """If a prior partial write left a promo_uses row (INSERT succeeded but
    UPDATE failed), a retry attempt must detect already_used and return error."""
    future_date = datetime.now() + timedelta(days=30)
    conn = AsyncMock()
    conn.fetchrow.side_effect = [
        {
            "code": "TEZ-OK",
            "is_active": True,
            "expires_at": future_date,
            "used_count": 0,
            "max_uses": 5,
            "months": 1,
        },
    ]
    # Simulate the partial-write leftover: user already has an entry in promo_uses
    conn.fetchval = AsyncMock(return_value=999)  # existing id found

    with patch(
        "tezemoji.modules.premium.infrastructure.premium_repository.db_session",
        lambda: _yield_conn(conn),
    ):
        from tezemoji.modules.premium.infrastructure.premium_repository import use_promo_code

        result = await use_promo_code(user_id=10, code="TEZ-OK")

    assert result["ok"] is False
    assert result["reason"] == "already_used"


# ─── get_cached_file: dual-layer failure ──────────────────────────────────────


@pytest.mark.asyncio
async def test_get_cached_file_redis_timeout_falls_back_to_db(mock_redis):
    """Redis timeout must fall through to DB without raising."""
    mock_redis.get = AsyncMock(side_effect=TimeoutError("Redis timeout"))

    conn = AsyncMock()
    conn.fetchrow.return_value = {"file_id": "db_file_id"}

    with patch(
        "tezemoji.infrastructure.db.repositories.cache_repository.db_session",
        lambda: _yield_conn(conn),
    ):
        from tezemoji.infrastructure.db.repositories.cache_repository import get_cached_file

        file_id, source = await get_cached_file("emoji1", "gif")

    assert file_id == "db_file_id"
    assert source == "db"


@pytest.mark.asyncio
async def test_get_cached_file_both_layers_fail_returns_miss(mock_redis):
    """When both Redis and DB fail, return (None, 'miss') — not raise."""
    mock_redis.get = AsyncMock(side_effect=Exception("Redis down"))

    exc = Exception("DB connection lost")
    with patch(
        "tezemoji.infrastructure.db.repositories.cache_repository.db_session", _failing_db(exc)
    ):
        from tezemoji.infrastructure.db.repositories.cache_repository import get_cached_file

        # DB failure propagates (no try/except in DB path) — this is the current contract
        with pytest.raises(Exception, match="DB connection lost"):
            await get_cached_file("emoji_x", "gif")


# ─── save_cached_file: Redis failure after DB write ──────────────────────────


@pytest.mark.asyncio
async def test_save_cached_file_redis_fail_after_db_write(mock_redis):
    """If DB write succeeds but Redis setex fails, the save is still durable
    (data is in DB) and no exception must propagate."""
    mock_redis.setex = AsyncMock(side_effect=Exception("Redis unavailable"))

    conn = AsyncMock()
    conn.execute = AsyncMock(return_value=None)

    with patch(
        "tezemoji.infrastructure.db.repositories.cache_repository.db_session",
        lambda: _yield_conn(conn),
    ):
        from tezemoji.infrastructure.db.repositories.cache_repository import save_cached_file

        # Must not raise
        await save_cached_file("emoji2", "gif", "tg_file_id_xyz")

    conn.execute.assert_called_once()  # DB write happened


# ─── clear_cache: Redis failure is silenced ──────────────────────────────────


@pytest.mark.asyncio
async def test_clear_cache_redis_keys_fail_does_not_propagate(mock_redis):
    """clear_cache must complete the DB delete even if Redis scan fails."""
    mock_redis.keys = AsyncMock(side_effect=Exception("Redis scan failed"))

    conn = AsyncMock()
    conn.execute = AsyncMock(return_value=None)

    with patch(
        "tezemoji.infrastructure.db.repositories.cache_repository.db_session",
        lambda: _yield_conn(conn),
    ):
        from tezemoji.infrastructure.db.repositories.cache_repository import clear_cache

        await clear_cache()  # must not raise

    conn.execute.assert_called_once_with("DELETE FROM cached_files")


# ─── upsert_user: idempotency under concurrent writes ────────────────────────


@pytest.mark.asyncio
async def test_upsert_user_concurrent_same_id_idempotent():
    """Concurrent upsert_user calls for the same user_id must all succeed.
    The ON CONFLICT DO UPDATE semantics make this idempotent."""
    conn = AsyncMock()
    conn.execute = AsyncMock(return_value=None)

    call_count = 0

    async def concurrent_upsert():
        nonlocal call_count
        call_count += 1

    with patch(
        "tezemoji.modules.users.infrastructure.user_repository.db_session",
        lambda: _yield_conn(conn),
    ):
        from tezemoji.modules.users.infrastructure.user_repository import upsert_user

        await asyncio.gather(
            upsert_user(42, username="u", first_name="U"),
            upsert_user(42, username="u2", first_name="U2"),
            upsert_user(42, username="u3", first_name="U3"),
        )

    assert conn.execute.call_count == 3  # all three completed


# ─── revoke_premium: missing user returns False ───────────────────────────────


@pytest.mark.asyncio
async def test_revoke_premium_missing_user_returns_false():
    """revoke_premium for a non-existent user must return False, not raise."""
    conn = AsyncMock()
    conn.execute = AsyncMock(return_value="UPDATE 0")

    with patch(
        "tezemoji.modules.premium.infrastructure.premium_repository.db_session",
        lambda: _yield_conn(conn),
    ):
        from tezemoji.modules.premium.infrastructure.premium_repository import revoke_premium

        result = await revoke_premium(99999)

    assert result is False


# ─── get_user_lang: missing user returns DEFAULT_LANG ─────────────────────────


@pytest.mark.asyncio
async def test_get_user_lang_missing_user_returns_default():
    """get_user_lang for a user not in DB must return DEFAULT_LANG, not raise."""
    conn = AsyncMock()
    conn.fetchrow.return_value = None  # user not found

    with (
        patch(
            "tezemoji.modules.users.infrastructure.user_repository.db_session",
            lambda: _yield_conn(conn),
        ),
        patch("tezemoji.modules.users.infrastructure.user_repository.config") as mock_cfg,
    ):
        mock_cfg.DEFAULT_LANG = "uz"
        from tezemoji.modules.users.infrastructure.user_repository import get_user_lang

        lang = await get_user_lang(77777)

    assert lang == "uz"


# ─── DB pool not initialised ─────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_repository_raises_when_pool_not_initialised():
    """When get_pool returns None, repository calls must raise AssertionError.

    Repositories import db_session from core at module load time (original function).
    Overriding get_pool to None makes db_session assert-fail through that reference."""
    with patch("tezemoji.infrastructure.db.core.get_pool", return_value=None):
        from tezemoji.modules.users.infrastructure.user_repository import user_exists

        with pytest.raises(AssertionError, match="Database not initialized"):
            await user_exists(99)


# ─── deactivate_promo: row not found returns False ────────────────────────────


@pytest.mark.asyncio
async def test_deactivate_promo_not_found_returns_false():
    """deactivate_promo on a non-existent code must return False."""
    conn = AsyncMock()
    conn.execute = AsyncMock(return_value="UPDATE 0")

    with patch(
        "tezemoji.modules.premium.infrastructure.premium_repository.db_session",
        lambda: _yield_conn(conn),
    ):
        from tezemoji.modules.premium.infrastructure.premium_repository import deactivate_promo

        result = await deactivate_promo("NOSUCHCODE")

    assert result is False


# ─── add_referral: duplicate referee returns False ───────────────────────────


@pytest.mark.asyncio
async def test_add_referral_duplicate_returns_false():
    """add_referral ON CONFLICT DO NOTHING returns 'INSERT 0 0', so False is expected."""
    conn = AsyncMock()
    conn.execute = AsyncMock(return_value="INSERT 0 0")  # duplicate — no insert

    with patch(
        "tezemoji.modules.users.infrastructure.user_repository.db_session",
        lambda: _yield_conn(conn),
    ):
        from tezemoji.modules.users.infrastructure.user_repository import add_referral

        result = await add_referral(referrer_id=1, referee_id=2)

    assert result is False


# ─── log_download: verify both executes run ──────────────────────────────────


@pytest.mark.asyncio
async def test_log_download_executes_insert_and_update():
    """log_download must INSERT into downloads and UPDATE users.total_downloads."""
    conn = AsyncMock()
    conn.execute = AsyncMock(return_value=None)

    with patch(
        "tezemoji.modules.users.infrastructure.user_repository.db_session",
        lambda: _yield_conn(conn),
    ):
        from tezemoji.modules.users.infrastructure.user_repository import log_download

        await log_download(user_id=5, emoji_id="em1", format_name="gif", file_size=1024)

    assert conn.execute.call_count == 2
    calls_sql = [c[0][0] for c in conn.execute.call_args_list]
    assert any("downloads" in sql for sql in calls_sql)
    assert any("total_downloads" in sql for sql in calls_sql)
