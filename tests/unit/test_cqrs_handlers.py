from __future__ import annotations

"""Unit tests for CQRS command and query handlers."""

from contextlib import asynccontextmanager
from typing import Any, cast
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from tezemoji.domain.exceptions import DomainError
from tezemoji.modules.admin.application.commands.ban_user import (
    BanUserCommand,
    BanUserHandler,
    UnbanUserCommand,
    UnbanUserHandler,
)
from tezemoji.modules.shared.cqrs import Command, CommandHandler, Query, QueryHandler
from tezemoji.modules.users.application.queries.get_user_stats import (
    GetUserStatsQuery,
    GetUserStatsQueryHandler,
)


def _make_uow_factory(conn: AsyncMock) -> Any:
    """Return a factory whose __call__ yields a context manager providing conn."""
    uow = MagicMock()
    uow.conn = conn

    @asynccontextmanager
    async def _factory():
        yield uow

    return _factory


# ─── Base class sanity checks ─────────────────────────────────────────────────


def test_command_is_frozen_dataclass():
    from dataclasses import FrozenInstanceError

    cmd = BanUserCommand(actor_id=1, target_id=2)
    with pytest.raises(FrozenInstanceError):
        cmd.actor_id = 99  # type: ignore[misc]


def test_query_is_frozen_dataclass():
    from dataclasses import FrozenInstanceError

    q = GetUserStatsQuery(user_id=5)
    with pytest.raises(FrozenInstanceError):
        q.user_id = 99  # type: ignore[misc]


@pytest.mark.asyncio
async def test_base_command_handler_raises():
    class Bare(CommandHandler[Command]):
        pass

    with pytest.raises(NotImplementedError):
        await Bare().handle(Command())


@pytest.mark.asyncio
async def test_base_query_handler_raises():
    class Bare(QueryHandler[Query[Any], None]):
        pass

    with pytest.raises(NotImplementedError):
        await Bare().handle(Query())


# ─── BanUserHandler ───────────────────────────────────────────────────────────


@pytest.fixture
def ban_conn():
    return AsyncMock()


@pytest.fixture
def ban_handler(ban_conn):
    return BanUserHandler(uow_factory=_make_uow_factory(ban_conn))


@pytest.mark.asyncio
async def test_ban_user_success(ban_handler, ban_conn):
    ban_conn.execute.return_value = "UPDATE 1"

    cmd = BanUserCommand(actor_id=1, target_id=999, reason="spam")
    with (
        patch(
            "tezemoji.modules.admin.application.commands.ban_user._ban_user_tx",
            AsyncMock(return_value=True),
        ) as mock_ban,
        patch(
            "tezemoji.modules.admin.application.commands.ban_user._log_action_tx",
            AsyncMock(),
        ) as mock_audit,
    ):
        await ban_handler.handle(cmd)

    mock_ban.assert_awaited_once_with(ban_conn, 999, "spam", 1)
    mock_audit.assert_awaited_once()
    call_kwargs = mock_audit.call_args.kwargs
    assert call_kwargs["action"] == "ban_user"
    assert call_kwargs["target_id"] == "999"
    assert call_kwargs["new_value"] == {"reason": "spam"}


@pytest.mark.asyncio
async def test_ban_user_default_reason(ban_handler, ban_conn):
    cmd = BanUserCommand(actor_id=1, target_id=42)

    with (
        patch(
            "tezemoji.modules.admin.application.commands.ban_user._ban_user_tx",
            AsyncMock(return_value=True),
        ) as mock_ban,
        patch(
            "tezemoji.modules.admin.application.commands.ban_user._log_action_tx",
            AsyncMock(),
        ),
    ):
        await ban_handler.handle(cmd)

    mock_ban.assert_awaited_once_with(ban_conn, 42, "Admin tomonidan bloklandi", 1)


@pytest.mark.asyncio
async def test_ban_user_not_found_raises(ban_handler, ban_conn):
    with (
        patch(
            "tezemoji.modules.admin.application.commands.ban_user._ban_user_tx",
            AsyncMock(return_value=False),
        ),
        pytest.raises(DomainError),
    ):
        await ban_handler.handle(BanUserCommand(actor_id=1, target_id=999))


@pytest.mark.asyncio
async def test_ban_admin_raises(ban_handler):
    with patch("tezemoji.modules.admin.application.commands.ban_user.config") as mock_cfg:
        mock_cfg.ADMIN_IDS = [1, 2, 3]
        with pytest.raises(DomainError, match="Cannot ban admin"):
            await ban_handler.handle(BanUserCommand(actor_id=1, target_id=2))


@pytest.mark.asyncio
async def test_ban_user_audit_not_called_on_failure(ban_handler, ban_conn):
    with (
        patch(
            "tezemoji.modules.admin.application.commands.ban_user._ban_user_tx",
            AsyncMock(return_value=False),
        ),
        patch(
            "tezemoji.modules.admin.application.commands.ban_user._log_action_tx",
            AsyncMock(),
        ) as mock_audit,
        pytest.raises(DomainError),
    ):
        await ban_handler.handle(BanUserCommand(actor_id=1, target_id=999))

    mock_audit.assert_not_awaited()


@pytest.mark.asyncio
async def test_ban_rollback_on_exception(ban_conn):
    """UoW must roll back when an unexpected exception escapes the handler."""
    uow = MagicMock()
    uow.conn = ban_conn
    rolled_back = False

    @asynccontextmanager
    async def failing_factory():
        try:
            yield uow
            raise RuntimeError("DB exploded")
        except Exception:
            nonlocal rolled_back
            rolled_back = True
            raise

    handler = BanUserHandler(uow_factory=cast(Any, failing_factory))
    with (
        patch(
            "tezemoji.modules.admin.application.commands.ban_user._ban_user_tx",
            AsyncMock(return_value=True),
        ),
        patch(
            "tezemoji.modules.admin.application.commands.ban_user._log_action_tx",
            AsyncMock(),
        ),
        pytest.raises(RuntimeError),
    ):
        await handler.handle(BanUserCommand(actor_id=1, target_id=999, reason="x"))

    assert rolled_back


# ─── UnbanUserHandler ─────────────────────────────────────────────────────────


@pytest.fixture
def unban_conn():
    return AsyncMock()


@pytest.fixture
def unban_handler(unban_conn):
    return UnbanUserHandler(uow_factory=_make_uow_factory(unban_conn))


@pytest.mark.asyncio
async def test_unban_user_success(unban_handler, unban_conn):
    cmd = UnbanUserCommand(actor_id=1, target_id=42)

    with (
        patch(
            "tezemoji.modules.admin.application.commands.ban_user._unban_user_tx",
            AsyncMock(return_value=True),
        ) as mock_unban,
        patch(
            "tezemoji.modules.admin.application.commands.ban_user._log_action_tx",
            AsyncMock(),
        ) as mock_audit,
    ):
        await unban_handler.handle(cmd)

    mock_unban.assert_awaited_once_with(unban_conn, 42)
    call_kwargs = mock_audit.call_args.kwargs
    assert call_kwargs["action"] == "unban_user"
    assert call_kwargs["target_id"] == "42"


@pytest.mark.asyncio
async def test_unban_user_not_found_raises(unban_handler):
    with (
        patch(
            "tezemoji.modules.admin.application.commands.ban_user._unban_user_tx",
            AsyncMock(return_value=False),
        ),
        pytest.raises(DomainError),
    ):
        await unban_handler.handle(UnbanUserCommand(actor_id=1, target_id=999))


# ─── GetUserStatsQueryHandler ─────────────────────────────────────────────────


@pytest.fixture
def stats_deps():
    user_repo = AsyncMock()
    premium_repo = AsyncMock()
    handler = GetUserStatsQueryHandler(user_repo=user_repo, premium_repo=premium_repo)
    return handler, user_repo, premium_repo


@pytest.mark.asyncio
async def test_get_user_stats_delegates_to_service(stats_deps):
    handler, _, _ = stats_deps
    expected = {"lang": "uz", "text": "stats text"}

    with patch(
        "tezemoji.infrastructure.container.container.user_service",
    ) as mock_svc_getter:
        mock_svc = mock_svc_getter.return_value
        mock_svc.get_stats_view = AsyncMock(return_value=expected)
        result = await handler.handle(GetUserStatsQuery(user_id=42))

    assert result == expected
    mock_svc.get_stats_view.assert_awaited_once_with(42)


@pytest.mark.asyncio
async def test_get_user_stats_passes_user_id(stats_deps):
    handler, _, _ = stats_deps

    with patch(
        "tezemoji.infrastructure.container.container.user_service",
    ) as mock_svc_getter:
        mock_svc = mock_svc_getter.return_value
        mock_svc.get_stats_view = AsyncMock(return_value={})
        await handler.handle(GetUserStatsQuery(user_id=7777))

    mock_svc.get_stats_view.assert_awaited_once_with(7777)
