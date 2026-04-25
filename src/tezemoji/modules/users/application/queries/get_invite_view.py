from __future__ import annotations
from typing import Optional, Union

from dataclasses import dataclass

from tezemoji.infrastructure.interfaces import IUserRepository
from tezemoji.modules.shared.cqrs import Query, QueryHandler
from tezemoji.modules.shared.dto.user_dtos import InviteViewDTO


@dataclass(frozen=True)
class GetInviteViewQuery(Query[InviteViewDTO]):
    user_id: int


class GetInviteViewHandler(QueryHandler[GetInviteViewQuery, InviteViewDTO]):
    def __init__(self, user_repo: IUserRepository) -> None:
        self._user_repo = user_repo

    async def handle(self, query: GetInviteViewQuery) -> InviteViewDTO:
        from tezemoji.modules.users.application import user_service

        result = await user_service.get_invite_view(query.user_id)
        return InviteViewDTO(lang=result["lang"], text=result["text"])
