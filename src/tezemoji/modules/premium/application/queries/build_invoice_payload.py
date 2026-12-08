from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from tezemoji.infrastructure.interfaces import IUserRepository
from tezemoji.modules.shared.cqrs import Query, QueryHandler
from tezemoji.modules.shared.dto.premium_dtos import InvoicePayloadDTO


@dataclass(frozen=True)
class BuildInvoicePayloadQuery(Query[Optional[InvoicePayloadDTO]]):
    user_id: int
    plan_key: str


class BuildInvoicePayloadHandler(
    QueryHandler[BuildInvoicePayloadQuery, Optional[InvoicePayloadDTO]]
):
    def __init__(self, user_repo: IUserRepository) -> None:
        self._user_repo = user_repo

    async def handle(self, query: BuildInvoicePayloadQuery) -> InvoicePayloadDTO | None:
        from tezemoji.infrastructure.container import container

        result = await container.premium_service().build_invoice_payload(
            query.user_id, query.plan_key
        )
        if result is None:
            return None
        return InvoicePayloadDTO(
            chat_id=result["chat_id"],
            title=result["title"],
            description=result["description"],
            payload=result["payload"],
            currency=result["currency"],
            prices=result["prices"],
            plan_key=result["plan_key"],
        )
