from __future__ import annotations

from dataclasses import dataclass, field

from tezemoji.config import settings as config
from tezemoji.domain.exceptions import DomainError
from tezemoji.infrastructure.interfaces import IAuditRepository, IUserRepository
from tezemoji.modules.shared.cqrs import Command, CommandHandler


@dataclass(frozen=True)
class BanUserCommand(Command):
    actor_id: int
    target_id: int
    reason: str = field(default="Admin tomonidan bloklandi")


class BanUserHandler(CommandHandler[BanUserCommand]):
    def __init__(
        self,
        user_repo: IUserRepository,
        audit_repo: IAuditRepository,
    ) -> None:
        self._user_repo = user_repo
        self._audit_repo = audit_repo

    async def handle(self, command: BanUserCommand) -> None:
        if command.target_id in config.ADMIN_IDS:
            raise DomainError(f"Cannot ban admin user {command.target_id}")

        ok = await self._user_repo.ban_user(
            command.target_id, command.reason, command.actor_id
        )
        if not ok:
            raise DomainError(
                f"User {command.target_id} not found or already banned"
            )

        await self._audit_repo.log_action(
            actor_id=command.actor_id,
            action="ban_user",
            target_type="user",
            target_id=str(command.target_id),
            old_value=None,
            new_value={"reason": command.reason},
        )
