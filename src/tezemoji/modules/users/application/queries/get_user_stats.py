from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from tezemoji.infrastructure.interfaces import IPremiumRepository, IUserRepository
from tezemoji.modules.shared.cqrs import Query, QueryHandler


@dataclass(frozen=True)
class GetUserStatsQuery(Query[dict[str, Any]]):
    user_id: int


class GetUserStatsQueryHandler(QueryHandler[GetUserStatsQuery, dict[str, Any]]):
    def __init__(
        self,
        user_repo: IUserRepository,
        premium_repo: IPremiumRepository,
    ) -> None:
        self._user_repo = user_repo
        self._premium_repo = premium_repo

    async def handle(self, query: GetUserStatsQuery) -> dict[str, Any]:
        from tezemoji.infrastructure.container import container

        svc = container.user_service()
        return await svc.get_stats_view(query.user_id)
