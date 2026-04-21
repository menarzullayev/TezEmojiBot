from __future__ import annotations

from tezemoji.infrastructure.db.repositories import premium_repository, user_repository
from tezemoji.modules.premium.application.limits import MONTHS_MAP
from tezemoji.modules.shared import texts


async def get_premium_view(user_id: int) -> dict:
    lang = await user_repository.get_user_lang(user_id)
    info = await premium_repository.get_premium_info(user_id)
    if not info:
        return {"lang": lang, "active": False, "expires": None}
    expires = info["expires_at"]
    return {
        "lang": lang,
        "active": True,
        "expires": expires.strftime("%d.%m.%Y") if expires else "?",
    }


async def redeem_promo(user_id: int, code: str) -> dict:
    lang = await user_repository.get_user_lang(user_id)
    result = await premium_repository.use_promo_code(user_id, code)
    if not result["ok"]:
        return {
            "ok": False,
            "lang": lang,
            "text": texts.get_text(f"promo_{result['reason']}", lang),
        }
    months = result["months"]
    days = MONTHS_MAP.get(months, months * 30)
    await premium_repository.activate_premium(user_id, days, stars=0, charge_id=f"promo:{code.strip().upper()}")
    return {
        "ok": True,
        "lang": lang,
        "months": months,
        "days": days,
        "text": texts.get_text("promo_activated", lang, months=months, days=days),
    }

