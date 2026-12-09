from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

import structlog

from tezemoji.domain.events import ReferralMilestoneReached, UserRegistered
from tezemoji.infrastructure.interfaces import IUserRepository
from tezemoji.modules.premium.application.limits import MONTHS_MAP, REFERRAL_MILESTONE
from tezemoji.modules.shared.cqrs import Command, CommandHandler

if TYPE_CHECKING:
    from tezemoji.infrastructure.events.broker import IBroker

logger = structlog.get_logger(__name__)


@dataclass(frozen=True)
class RegisterUserCommand(Command):
    user_id: int
    username: str | None
    first_name: str | None
    raw_start_text: str | None
    tg_lang: str | None


@dataclass(frozen=True)
class RegisterUserResult:
    is_new: bool
    deep_link: dict[str, Any]


def _parse_deep_link(raw_text: str | None) -> dict[str, Any]:
    parts = (raw_text or "").split(maxsplit=1)
    if len(parts) != 2:
        return {"type": None}
    param = parts[1]
    if param.startswith("ref_"):
        try:
            return {"type": "referral", "referrer_id": int(param[4:])}
        except ValueError:
            return {"type": None}
    if param.startswith("promo_"):
        code = param[6:].upper()
        if not code.startswith("TEZ-"):
            code = f"TEZ-{code}"
        return {"type": "promo", "code": code}
    if param.startswith("campaign_"):
        return {"type": "campaign", "name": param[9:]}
    return {"type": None}


class RegisterUserHandler(CommandHandler[RegisterUserCommand]):
    def __init__(self, user_repo: IUserRepository, event_bus: IBroker | None) -> None:
        self._user_repo = user_repo
        self._bus = event_bus

    async def handle(self, command: RegisterUserCommand) -> RegisterUserResult:
        is_new = not await self._user_repo.user_exists(command.user_id)
        await self._user_repo.upsert_user(
            command.user_id,
            username=command.username,
            first_name=command.first_name,
        )

        deep_link = _parse_deep_link(command.raw_start_text)

        if is_new and self._bus is not None:
            await self._bus.publish(UserRegistered(user_id=command.user_id))

        if deep_link["type"] != "referral" or not is_new:
            logger.debug("deep_link_context", user_id=command.user_id, context=deep_link)
            return RegisterUserResult(is_new=is_new, deep_link=deep_link)

        referrer_id = deep_link["referrer_id"]
        if referrer_id == command.user_id:
            return RegisterUserResult(is_new=is_new, deep_link=deep_link)

        added = await self._user_repo.add_referral(referrer_id, command.user_id)
        if not added:
            return RegisterUserResult(is_new=is_new, deep_link=deep_link)

        new_count = await self._user_repo.get_referral_count(referrer_id)
        if new_count % REFERRAL_MILESTONE != 0:
            return RegisterUserResult(is_new=is_new, deep_link=deep_link)

        days = MONTHS_MAP[1]
        if self._bus is not None:
            await self._bus.publish(
                ReferralMilestoneReached(
                    referrer_id=referrer_id,
                    referral_count=new_count,
                    reward_days=days,
                )
            )
        return RegisterUserResult(is_new=is_new, deep_link=deep_link)
