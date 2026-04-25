from __future__ import annotations
from typing import Optional, Union

from dataclasses import dataclass

from tezemoji.infrastructure.interfaces import IUserRepository
from tezemoji.modules.shared.cqrs import Query, QueryHandler
from tezemoji.modules.shared.dto.user_dtos import FormatViewDTO


@dataclass(frozen=True)
class GetFormatViewQuery(Query[FormatViewDTO]):
    user_id: int


class GetFormatViewHandler(QueryHandler[GetFormatViewQuery, FormatViewDTO]):
    def __init__(self, user_repo: IUserRepository) -> None:
        self._user_repo = user_repo

    async def handle(self, query: GetFormatViewQuery) -> FormatViewDTO:
        from tezemoji.modules.users.application import user_service

        result = await user_service.build_format_view(query.user_id)
        return FormatViewDTO(
            lang=result["lang"],
            text=result["text"],
            reply_markup=result.get("reply_markup"),
        )
