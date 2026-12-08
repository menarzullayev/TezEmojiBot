from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field

from tezemoji.config import settings as config
from tezemoji.domain.exceptions import DomainError
from tezemoji.infrastructure.db.repositories.audit_repository import _log_action_tx
from tezemoji.infrastructure.db.repositories.user_repository import (
    _ban_user_tx,
    _unban_user_tx,
)
from tezemoji.infrastructure.db.uow import UnitOfWork
from tezemoji.modules.shared.cqrs import Command, CommandHandler


@dataclass(frozen=True)
class BanUserCommand(Command):
    actor_id: int
    target_id: int
    reason: str = field(default="Admin tomonidan bloklandi")


@dataclass(frozen=True)
class UnbanUserCommand(Command):
    actor_id: int
    target_id: int


class BanUserHandler(CommandHandler[BanUserCommand]):
    """Atomically bans a user and writes an audit entry in one transaction."""

    def __init__(self, uow_factory: Callable[[], UnitOfWork] | None = None) -> None:
        self._uow_factory: Callable[[], UnitOfWork] = (
            uow_factory if uow_factory is not None else UnitOfWork
        )

    async def handle(self, command: BanUserCommand) -> None:
        if command.target_id in config.ADMIN_IDS:
            raise DomainError(f"Cannot ban admin user {command.target_id}")

        async with self._uow_factory() as uow:
            ok = await _ban_user_tx(uow.conn, command.target_id, command.reason, command.actor_id)
            if not ok:
                raise DomainError(f"User {command.target_id} not found or already banned")
            await _log_action_tx(
                uow.conn,
                actor_id=command.actor_id,
                action="ban_user",
                target_type="user",
                target_id=str(command.target_id),
                new_value={"reason": command.reason},
            )


class UnbanUserHandler(CommandHandler[UnbanUserCommand]):
    """Atomically unbans a user and writes an audit entry in one transaction."""

    def __init__(self, uow_factory: Callable[[], UnitOfWork] | None = None) -> None:
        self._uow_factory: Callable[[], UnitOfWork] = (
            uow_factory if uow_factory is not None else UnitOfWork
        )

    async def handle(self, command: UnbanUserCommand) -> None:
        async with self._uow_factory() as uow:
            ok = await _unban_user_tx(uow.conn, command.target_id)
            if not ok:
                raise DomainError(f"User {command.target_id} not found or not banned")
            await _log_action_tx(
                uow.conn,
                actor_id=command.actor_id,
                action="unban_user",
                target_type="user",
                target_id=str(command.target_id),
            )
