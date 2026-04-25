from __future__ import annotations

from dataclasses import dataclass

from tezemoji.modules.shared.cqrs import Query, QueryHandler


@dataclass(frozen=True)
class GetHealthSnapshotQuery(Query[dict]):
    pass


class GetHealthSnapshotHandler(QueryHandler[GetHealthSnapshotQuery, dict]):
    async def handle(self, query: GetHealthSnapshotQuery) -> dict:
        from tezemoji.infrastructure.container import container

        return await container.admin_service().get_runtime_health_snapshot()
