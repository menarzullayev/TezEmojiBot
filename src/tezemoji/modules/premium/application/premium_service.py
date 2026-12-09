from __future__ import annotations

from typing import Any

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from tezemoji.config import settings as config
from tezemoji.domain.exceptions import InvalidPromoCodeError, InvalidSubscriptionPlanError
from tezemoji.domain.interfaces import IAuditRepository, IPremiumRepository, IUserRepository
from tezemoji.domain.value_objects import PromoCode, SubscriptionPlan
from tezemoji.modules.premium.application.limits import MONTHS_MAP, build_premium_keyboard
from tezemoji.modules.shared import texts


class PremiumService:
    def __init__(
        self,
        premium_repo: IPremiumRepository,
        user_repo: IUserRepository,
        audit_repo: IAuditRepository,
    ) -> None:
        self._premium_repo = premium_repo
        self._user_repo = user_repo
        self._audit_repo = audit_repo

    async def get_premium_view(self, user_id: int) -> dict[str, Any]:
        lang = await self._user_repo.get_user_lang(user_id)
        info = await self._premium_repo.get_premium_info(user_id)
        if not info:
            return {"lang": lang, "active": False, "expires": None}
        expires = info["expires_at"]
        return {
            "lang": lang,
            "active": True,
            "expires": expires.strftime("%d.%m.%Y") if expires else "?",
        }

    def promo_keyboard(self, lang: str) -> InlineKeyboardMarkup:
        kb = build_premium_keyboard(lang)
        promo_btn = InlineKeyboardButton(
            text=texts.get_text("promo_btn", lang),
            callback_data="enter_promo",
            icon_custom_emoji_id=config.EMOJI_TO_ID.get("📦", ""),
        )
        return InlineKeyboardMarkup(inline_keyboard=[*kb.inline_keyboard, [promo_btn]])

    async def build_promo_entry_view(self, user_id: int) -> dict[str, Any]:
        lang = await self._user_repo.get_user_lang(user_id)
        cancel_kb = InlineKeyboardMarkup(
            inline_keyboard=[
                [
                    InlineKeyboardButton(
                        text=texts.get_text("promo_cancel_btn", lang),
                        callback_data="cancel_promo",
                    )
                ]
            ]
        )
        return {
            "lang": lang,
            "text": texts.get_text("promo_enter_code", lang),
            "reply_markup": cancel_kb,
        }

    async def build_invoice_payload(self, user_id: int, plan_key: str) -> dict[str, Any] | None:
        """Build Telegram invoice params using SubscriptionPlan domain VO."""
        try:
            plan = SubscriptionPlan.from_key(plan_key)
        except InvalidSubscriptionPlanError:
            return None
        lang = await self._user_repo.get_user_lang(user_id)
        return {
            "chat_id": user_id,
            "title": plan.label,
            "description": texts.get_text("premium_desc", lang),
            "payload": plan.invoice_payload(user_id),
            "currency": "XTR",
            "prices": plan.stars,
            "plan_key": plan_key,
        }

    async def activate_successful_payment(
        self, user_id: int, payload: str, charge_id: str
    ) -> dict[str, Any] | None:
        """Parse payload via domain VO, activate premium, emit no side effects."""
        try:
            plan, _ = SubscriptionPlan.parse_payload(payload)
        except InvalidSubscriptionPlanError:
            return None

        await self._premium_repo.activate_premium(user_id, plan.days, plan.stars, charge_id)
        await self._audit_repo.log_action(
            actor_id=user_id,
            action="activate_premium",
            target_type="user",
            target_id=str(user_id),
            new_value={
                "plan_key": plan.key,
                "days": plan.days,
                "stars": plan.stars,
                "charge_id": charge_id,
            },
        )
        lang = await self._user_repo.get_user_lang(user_id)
        return {
            "plan_key": plan.key,
            "days": plan.days,
            "text": texts.get_text("premium_activated", lang, days=plan.days),
        }

    async def redeem_promo(self, user_id: int, code: str) -> dict[str, Any]:
        """Validate promo code via domain VO before hitting DB."""
        lang = await self._user_repo.get_user_lang(user_id)

        try:
            promo = PromoCode.from_input(code)
        except InvalidPromoCodeError:
            return {"ok": False, "lang": lang, "text": texts.get_text("promo_not_found", lang)}

        result = await self._premium_repo.use_promo_code(user_id, str(promo))
        if not result["ok"]:
            return {
                "ok": False,
                "lang": lang,
                "text": texts.get_text(f"promo_{result['reason']}", lang),
            }

        months = result["months"]
        days = MONTHS_MAP.get(months, months * 30)
        source = f"promo:{promo}"
        await self._premium_repo.activate_premium(user_id, days, stars=0, charge_id=source)
        await self._audit_repo.log_action(
            actor_id=user_id,
            action="redeem_promo",
            target_type="promo_code",
            target_id=str(promo),
            new_value={"months": months, "days": days},
        )
        return {
            "ok": True,
            "lang": lang,
            "months": months,
            "days": days,
            "text": texts.get_text("promo_activated", lang, months=months, days=days),
        }
