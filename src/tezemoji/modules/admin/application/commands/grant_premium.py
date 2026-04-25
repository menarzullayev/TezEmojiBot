from __future__ import annotations
from typing import Optional, Union

from dataclasses import dataclass

from tezemoji.modules.shared.cqrs import Command, CommandHandler
from tezemoji.modules.shared.dto.admin_dtos import AdminActionResponseDTO


@dataclass(frozen=True)
class GrantPremiumCommand(Command):
    actor_id: int
    raw_text: Optional[str]


class GrantPremiumHandler(CommandHandler[GrantPremiumCommand]):
    async def handle(self, command: GrantPremiumCommand) -> AdminActionResponseDTO:
        from tezemoji.modules.admin.application import admin_service

        result = await admin_service.grant_premium_from_command(
            command.raw_text, admin_id=command.actor_id
        )
        return AdminActionResponseDTO(
            ok=result.get("ok", True),
            text=result["text"],
            user_id=result.get("user_id"),
        )
