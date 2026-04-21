from __future__ import annotations

from aiogram import Bot

import config
import db.database as db
from tezemoji.modules.premium.application.limits import (
    DAILY_FREE_LIMIT,
    MONTHS_MAP,
    REFERRAL_MILESTONE,
    get_daily_usage,
)
from tezemoji.modules.shared import texts


async def register_user_and_handle_referral(user, raw_text: str | None, bot: Bot) -> bool:
    is_new = not await db.user_exists(user.id)
    await db.add_user(
        user.id,
        username=user.username,
        first_name=user.first_name,
    )

    text_parts = (raw_text or "").split(maxsplit=1)
    if not is_new or len(text_parts) != 2 or not text_parts[1].startswith("ref_"):
        return is_new

    try:
        referrer_id = int(text_parts[1][4:])
    except ValueError:
        return is_new
    if referrer_id == user.id:
        return is_new

    added = await db.add_referral(referrer_id, user.id)
    if not added:
        return is_new

    new_count = await db.get_referral_count(referrer_id)
    if new_count % REFERRAL_MILESTONE != 0:
        return is_new

    days = MONTHS_MAP[1]
    await db.activate_premium(referrer_id, days, stars=0, charge_id="referral_milestone")
    referrer_lang = await db.get_user_lang(referrer_id)
    try:
        await bot.send_message(
            referrer_id,
            texts.get_text("referral_milestone", referrer_lang, count=new_count),
            parse_mode="HTML",
        )
    except Exception:
        pass
    return is_new


async def get_stats_view(user_id: int) -> dict:
    lang = await db.get_user_lang(user_id)
    stats = await db.get_user_stats(user_id)
    used = await get_daily_usage(user_id)
    premium_info = await db.get_premium_info(user_id)

    joined = stats["joined_at"].strftime("%d.%m.%Y") if stats["joined_at"] else "?"
    fav_fmt = stats["formats"][0][0].upper() if stats["formats"] else "—"
    pref_fmt = stats["preferred_format"].upper() if stats["preferred_format"] else "—"
    if stats["formats"]:
        fmt_items = "\n".join(
            texts.get_text("stats_format_item", lang, fmt=fmt.upper(), count=count)
            for fmt, count in stats["formats"]
        )
        format_stats = texts.get_text("stats_formats", lang, items=fmt_items)
    else:
        format_stats = texts.get_text("stats_no_downloads", lang)

    subscription_line = (
        texts.get_text("premium_line", lang)
        if premium_info
        else texts.get_text("free_line", lang, used=used, limit=DAILY_FREE_LIMIT)
    )
    text = texts.get_text(
        "stats_user",
        lang,
        total=stats["total_downloads"],
        joined=joined,
        fav_format=fav_fmt,
        pref_format=pref_fmt,
        referrals=stats["referral_count"],
        format_stats=format_stats,
        subscription=subscription_line,
    )
    return {"lang": lang, "text": text}


async def get_invite_view(user_id: int) -> dict:
    lang = await db.get_user_lang(user_id)
    bot_username = config.BOT_USERNAME.lstrip("@")
    link = f"https://t.me/{bot_username}?start=ref_{user_id}"
    count = await db.get_referral_count(user_id)
    return {"lang": lang, "text": texts.get_text("invite_text", lang, link=link, count=count)}


async def get_history_view(user_id: int, limit: int = 10) -> dict:
    lang = await db.get_user_lang(user_id)
    history = await db.get_user_history(user_id, limit=limit)
    if not history:
        return {"lang": lang, "text": texts.get_text("history_empty", lang)}
    items = []
    for index, row in enumerate(history, 1):
        dt = row["created_at"]
        date_str = dt.strftime("%d.%m %H:%M") if dt else "?"
        emoji_id = str(row["emoji_id"])[:12] + "…"
        items.append(
            texts.get_text(
                "history_item",
                lang,
                n=index,
                fmt=row["format"].upper(),
                emoji_id=emoji_id,
                date=date_str,
            )
        )
    return {
        "lang": lang,
        "text": texts.get_text("history", lang, count=len(history), items="\n".join(items)),
    }
