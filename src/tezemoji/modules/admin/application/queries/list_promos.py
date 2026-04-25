from __future__ import annotations
from typing import Optional, Union

from dataclasses import dataclass

from tezemoji.modules.shared.cqrs import Query, QueryHandler


@dataclass(frozen=True)
class ListPromosQuery(Query[str]):
    pass


class ListPromosHandler(QueryHandler[ListPromosQuery, str]):
    async def handle(self, query: ListPromosQuery) -> str:
        from tezemoji.modules.admin.application import admin_service

        return await admin_service.list_promos_view()
