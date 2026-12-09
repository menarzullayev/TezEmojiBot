from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from tezemoji.modules.shared.cqrs import Query, QueryHandler


@dataclass(frozen=True)
class GetAdminDashboardQuery(Query[dict[str, Any]]):
    pass


class GetAdminDashboardHandler(QueryHandler[GetAdminDashboardQuery, dict[str, Any]]):
    async def handle(self, query: GetAdminDashboardQuery) -> dict[str, Any]:
        from tezemoji.infrastructure.container import container

        return await container.admin_service().get_admin_dashboard()
