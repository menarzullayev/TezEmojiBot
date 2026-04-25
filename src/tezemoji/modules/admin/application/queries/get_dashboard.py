from __future__ import annotations
from typing import Optional, Union

from dataclasses import dataclass

from tezemoji.modules.shared.cqrs import Query, QueryHandler


@dataclass(frozen=True)
class GetAdminDashboardQuery(Query[dict]):
    pass


class GetAdminDashboardHandler(QueryHandler[GetAdminDashboardQuery, dict]):
    async def handle(self, query: GetAdminDashboardQuery) -> dict:
        from tezemoji.modules.admin.application import admin_service

        return await admin_service.get_admin_dashboard()
