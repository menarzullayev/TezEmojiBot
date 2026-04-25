from __future__ import annotations
from typing import Optional, Union

from dataclasses import dataclass

from tezemoji.infrastructure.interfaces import IUserRepository
from tezemoji.modules.shared.cqrs import Query, QueryHandler
from tezemoji.modules.shared.dto.user_dtos import HistoryViewDTO


@dataclass(frozen=True)
class GetHistoryViewQuery(Query[HistoryViewDTO]):
    user_id: int
    limit: int = 10


class GetHistoryViewHandler(QueryHandler[GetHistoryViewQuery, HistoryViewDTO]):
    def __init__(self, user_repo: IUserRepository) -> None:
        self._user_repo = user_repo

    async def handle(self, query: GetHistoryViewQuery) -> HistoryViewDTO:
        from tezemoji.modules.users.application import user_service

        result = await user_service.get_history_view(query.user_id, limit=query.limit)
        return HistoryViewDTO(lang=result["lang"], text=result["text"])
