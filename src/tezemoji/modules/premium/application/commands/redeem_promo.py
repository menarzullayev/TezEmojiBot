from __future__ import annotations
from typing import Optional, Union

from dataclasses import dataclass

from tezemoji.infrastructure.interfaces import IAuditRepository, IPremiumRepository, IUserRepository
from tezemoji.modules.shared.cqrs import Command, CommandHandler
from tezemoji.modules.shared.dto.premium_dtos import PromoRedemptionResponseDTO


@dataclass(frozen=True)
class RedeemPromoCommand(Command):
    user_id: int
    code: str


class RedeemPromoHandler(CommandHandler[RedeemPromoCommand]):
    def __init__(
        self,
        premium_repo: IPremiumRepository,
        user_repo: IUserRepository,
        audit_repo: IAuditRepository,
    ) -> None:
        self._premium_repo = premium_repo
        self._user_repo = user_repo
        self._audit_repo = audit_repo

    async def handle(self, command: RedeemPromoCommand) -> PromoRedemptionResponseDTO:
        from tezemoji.modules.premium.application import premium_service

        result = await premium_service.redeem_promo(command.user_id, command.code)
        return PromoRedemptionResponseDTO(
            ok=result["ok"],
            lang=result["lang"],
            text=result["text"],
            months=result.get("months"),
            days=result.get("days"),
        )
