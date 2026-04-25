from __future__ import annotations
from typing import Optional, Union

from dataclasses import dataclass

from tezemoji.infrastructure.interfaces import IPremiumRepository, IUserRepository
from tezemoji.modules.shared.cqrs import Query, QueryHandler
from tezemoji.modules.shared.dto.premium_dtos import PremiumInfoResponseDTO


@dataclass(frozen=True)
class GetPremiumViewQuery(Query[PremiumInfoResponseDTO]):
    user_id: int


class GetPremiumViewHandler(QueryHandler[GetPremiumViewQuery, PremiumInfoResponseDTO]):
    def __init__(self, user_repo: IUserRepository, premium_repo: IPremiumRepository) -> None:
        self._user_repo = user_repo
        self._premium_repo = premium_repo

    async def handle(self, query: GetPremiumViewQuery) -> PremiumInfoResponseDTO:
        from tezemoji.modules.premium.application import premium_service

        result = await premium_service.get_premium_view(query.user_id)
        return PremiumInfoResponseDTO(
            lang=result["lang"],
            active=result["active"],
            expires=result.get("expires"),
        )
