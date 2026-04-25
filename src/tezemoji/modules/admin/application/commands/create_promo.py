from __future__ import annotations
from typing import Optional, Union

from dataclasses import dataclass

from tezemoji.modules.shared.cqrs import Command, CommandHandler
from tezemoji.modules.shared.dto.admin_dtos import AdminActionResponseDTO


@dataclass(frozen=True)
class CreatePromoCommand(Command):
    actor_id: int
    raw_text: Optional[str]


class CreatePromoHandler(CommandHandler[CreatePromoCommand]):
    async def handle(self, command: CreatePromoCommand) -> AdminActionResponseDTO:
        from tezemoji.modules.admin.application import admin_service

        result = await admin_service.create_promo_from_command(
            command.raw_text, created_by=command.actor_id
        )
        return AdminActionResponseDTO(
            ok=result.get("ok", True),
            text=result["text"],
        )
