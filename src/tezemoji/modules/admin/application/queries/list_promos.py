from __future__ import annotations

from dataclasses import dataclass

from tezemoji.modules.shared.cqrs import Query, QueryHandler


@dataclass(frozen=True)
class ListPromosQuery(Query[str]):
    pass


class ListPromosHandler(QueryHandler[ListPromosQuery, str]):
    async def handle(self, query: ListPromosQuery) -> str:
        from tezemoji.infrastructure.container import container

        return await container.admin_service().list_promos_view()
