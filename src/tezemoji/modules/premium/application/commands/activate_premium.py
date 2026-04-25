from __future__ import annotations
from typing import Optional, Union

from dataclasses import dataclass

from tezemoji.infrastructure.interfaces import IAuditRepository, IPremiumRepository, IUserRepository
from tezemoji.modules.shared.cqrs import Command, CommandHandler


@dataclass(frozen=True)
class ActivatePremiumCommand(Command):
    user_id: int
    payload: str
    charge_id: str


@dataclass(frozen=True)
class ActivatePremiumResult:
    plan_key: str
    days: int
    text: str


class ActivatePremiumHandler(CommandHandler[ActivatePremiumCommand]):
    def __init__(
        self,
        premium_repo: IPremiumRepository,
        user_repo: IUserRepository,
        audit_repo: IAuditRepository,
    ) -> None:
        self._premium_repo = premium_repo
        self._user_repo = user_repo
        self._audit_repo = audit_repo

    async def handle(self, command: ActivatePremiumCommand) -> Optional[ActivatePremiumResult]:
        from tezemoji.modules.premium.application import premium_service

        result = await premium_service.activate_successful_payment(
            command.user_id, command.payload, command.charge_id
        )
        if result is None:
            return None
        return ActivatePremiumResult(
            plan_key=result["plan_key"],
            days=result["days"],
            text=result["text"],
        )
