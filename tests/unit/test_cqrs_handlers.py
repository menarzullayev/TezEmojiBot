from __future__ import annotations

"""Unit tests for CQRS command and query handlers."""

from unittest.mock import AsyncMock, patch

import pytest

from tezemoji.domain.exceptions import DomainError
from tezemoji.modules.admin.application.commands.ban_user import (
    BanUserCommand,
    BanUserHandler,
)
from tezemoji.modules.shared.cqrs import Command, CommandHandler, Query, QueryHandler
from tezemoji.modules.users.application.queries.get_user_stats import (
    GetUserStatsQuery,
    GetUserStatsQueryHandler,
)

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
    class Bare(QueryHandler[Query, None]):
        pass

    with pytest.raises(NotImplementedError):
        await Bare().handle(Query())


# ─── BanUserHandler ───────────────────────────────────────────────────────────

@pytest.fixture
def ban_deps():
    user_repo = AsyncMock()
    audit_repo = AsyncMock()
    handler = BanUserHandler(user_repo=user_repo, audit_repo=audit_repo)
    return handler, user_repo, audit_repo


@pytest.mark.asyncio
async def test_ban_user_success(ban_deps):
    handler, user_repo, audit_repo = ban_deps
    user_repo.ban_user.return_value = True

    cmd = BanUserCommand(actor_id=1, target_id=999, reason="spam")
    await handler.handle(cmd)

    user_repo.ban_user.assert_awaited_once_with(999, "spam", 1)
    audit_repo.log_action.assert_awaited_once()
    call_kwargs = audit_repo.log_action.call_args.kwargs
    assert call_kwargs["action"] == "ban_user"
    assert call_kwargs["target_id"] == "999"
    assert call_kwargs["new_value"] == {"reason": "spam"}


@pytest.mark.asyncio
async def test_ban_user_default_reason(ban_deps):
    handler, user_repo, audit_repo = ban_deps
    user_repo.ban_user.return_value = True

    cmd = BanUserCommand(actor_id=1, target_id=42)
    await handler.handle(cmd)

    user_repo.ban_user.assert_awaited_once_with(42, "Admin tomonidan bloklandi", 1)


@pytest.mark.asyncio
async def test_ban_user_not_found_raises(ban_deps):
    handler, user_repo, _ = ban_deps
    user_repo.ban_user.return_value = False

    with pytest.raises(DomainError):
        await handler.handle(BanUserCommand(actor_id=1, target_id=999))


@pytest.mark.asyncio
async def test_ban_admin_raises(ban_deps):
    handler, user_repo, _ = ban_deps

    with patch("tezemoji.modules.admin.application.commands.ban_user.config") as mock_cfg:
        mock_cfg.ADMIN_IDS = [1, 2, 3]
        with pytest.raises(DomainError, match="Cannot ban admin"):
            await handler.handle(BanUserCommand(actor_id=1, target_id=2))

    user_repo.ban_user.assert_not_awaited()


@pytest.mark.asyncio
async def test_ban_user_audit_not_called_on_failure(ban_deps):
    handler, user_repo, audit_repo = ban_deps
    user_repo.ban_user.return_value = False

    with pytest.raises(DomainError):
        await handler.handle(BanUserCommand(actor_id=1, target_id=999))

    audit_repo.log_action.assert_not_awaited()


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
        "tezemoji.modules.users.application.user_service.get_stats_view",
        AsyncMock(return_value=expected),
    ) as mock_svc:
        result = await handler.handle(GetUserStatsQuery(user_id=42))

    assert result == expected
    mock_svc.assert_awaited_once_with(42)


@pytest.mark.asyncio
async def test_get_user_stats_passes_user_id(stats_deps):
    handler, _, _ = stats_deps

    with patch(
        "tezemoji.modules.users.application.user_service.get_stats_view",
        AsyncMock(return_value={}),
    ) as mock_svc:
        await handler.handle(GetUserStatsQuery(user_id=7777))

    mock_svc.assert_awaited_once_with(7777)
