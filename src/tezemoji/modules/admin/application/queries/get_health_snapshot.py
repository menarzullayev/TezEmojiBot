from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from tezemoji.modules.shared.cqrs import Query, QueryHandler


@dataclass(frozen=True)
class GetHealthSnapshotQuery(Query[dict[str, Any]]):
    pass


class GetHealthSnapshotHandler(QueryHandler[GetHealthSnapshotQuery, dict[str, Any]]):
    async def handle(self, query: GetHealthSnapshotQuery) -> dict[str, Any]:
        from tezemoji.infrastructure.container import container

        return await container.admin_service().get_runtime_health_snapshot()
