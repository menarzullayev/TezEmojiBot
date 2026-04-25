from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from tezemoji.infrastructure.interfaces import IUserRepository
from tezemoji.modules.shared.cqrs import Query, QueryHandler
from tezemoji.modules.shared.dto.user_dtos import WelcomeViewDTO


@dataclass(frozen=True)
class GetWelcomeViewQuery(Query[WelcomeViewDTO]):
    user_id: int
    is_new: bool
    first_name: str
    tg_lang: Optional[str] = None
    deep_link: Optional[dict] = None


class GetWelcomeViewHandler(QueryHandler[GetWelcomeViewQuery, WelcomeViewDTO]):
    def __init__(self, user_repo: IUserRepository) -> None:
        self._user_repo = user_repo

    async def handle(self, query: GetWelcomeViewQuery) -> WelcomeViewDTO:
        from tezemoji.infrastructure.container import container

        result = await container.user_service().build_welcome_view(
            user_id=query.user_id,
            is_new=query.is_new,
            first_name=query.first_name,
            tg_lang=query.tg_lang,
            deep_link=query.deep_link,
        )
        return WelcomeViewDTO(
            lang=result["lang"],
            text=result["text"],
            reply_markup=result.get("reply_markup"),
        )
