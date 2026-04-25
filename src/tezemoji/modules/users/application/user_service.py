from __future__ import annotations

from aiogram import Bot
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup
from loguru import logger

from tezemoji.config import settings as config
from tezemoji.domain.events import ReferralMilestoneReached, UserRegistered
from tezemoji.infrastructure.db.repositories import premium_repository, user_repository
from tezemoji.infrastructure.events import get_event_bus
from tezemoji.modules.premium.application.limits import (
    DAILY_FREE_LIMIT,
    MONTHS_MAP,
    REFERRAL_MILESTONE,
    get_daily_usage,
)
from tezemoji.modules.shared import texts


def parse_deep_link(raw_text: str | None) -> dict:
    """Parse /start deep link parameter into structured context.

    Supported formats:
      - ref_123456          → {"type": "referral", "referrer_id": 123456}
      - promo_XXXXXX        → {"type": "promo", "code": "TEZ-XXXXXX"}
      - campaign_summer2026 → {"type": "campaign", "name": "summer2026"}
      - (empty / unknown)   → {"type": None}
    """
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
        # Normalize: "TEZ123" → "TEZ-123", keep "TEZ-123" as is
        if not code.startswith("TEZ-"):
            code = f"TEZ-{code}"
        return {"type": "promo", "code": code}

    if param.startswith("campaign_"):
        return {"type": "campaign", "name": param[9:]}

    return {"type": None}


async def register_user_and_handle_referral(user, raw_text: str | None, bot: Bot) -> dict:
    """Register user, handle referral/deep-link, return structured result.

    Returns:
        {"is_new": bool, "deep_link": dict}
    """
    is_new = not await user_repository.user_exists(user.id)
    await user_repository.upsert_user(
        user.id,
        username=user.username,
        first_name=user.first_name,
    )

    bus = get_event_bus()
    deep_link = parse_deep_link(raw_text)

    if is_new:
        await bus.publish(UserRegistered(user_id=user.id))

    if deep_link["type"] != "referral" or not is_new:
        logger.debug("Deep link context: user_id={}, ctx={}", user.id, deep_link)
        return {"is_new": is_new, "deep_link": deep_link}

    # Handle referral
    referrer_id = deep_link["referrer_id"]
    if referrer_id == user.id:
        return {"is_new": is_new, "deep_link": deep_link}

    added = await user_repository.add_referral(referrer_id, user.id)
    if not added:
        return {"is_new": is_new, "deep_link": deep_link}

    new_count = await user_repository.get_referral_count(referrer_id)
    if new_count % REFERRAL_MILESTONE != 0:
        return {"is_new": is_new, "deep_link": deep_link}

    # Publish milestone event — handler activates premium + notifies referrer
    days = MONTHS_MAP[1]
    await bus.publish(ReferralMilestoneReached(
        referrer_id=referrer_id,
        referral_count=new_count,
        reward_days=days,
    ))
    return {"is_new": is_new, "deep_link": deep_link}


async def get_stats_view(user_id: int) -> dict:
    lang = await user_repository.get_user_lang(user_id)
    stats = await user_repository.get_user_stats(user_id)
    used = await get_daily_usage(user_id)
    premium_info = await premium_repository.get_premium_info(user_id)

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
    lang = await user_repository.get_user_lang(user_id)
    bot_username = config.BOT_USERNAME.lstrip("@")
    link = f"https://t.me/{bot_username}?start=ref_{user_id}"
    count = await user_repository.get_referral_count(user_id)
    return {"lang": lang, "text": texts.get_text("invite_text", lang, link=link, count=count)}


async def get_history_view(user_id: int, limit: int = 10) -> dict:
    lang = await user_repository.get_user_lang(user_id)
    history = await user_repository.get_user_history(user_id, limit=limit)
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


def language_keyboard(active_lang: str = "uz") -> InlineKeyboardMarkup:
    """Returning-user lang selector — callback: setlang:XX."""
    keys = ["uz", "ru", "en", "tr"]
    if active_lang in keys:
        keys.remove(active_lang)
        keys.insert(0, active_lang)

    buttons = {
        "uz": InlineKeyboardButton(text="O'zbekcha", callback_data="setlang:uz", icon_custom_emoji_id=config.EMOJI_TO_ID.get("🇺🇿")),
        "ru": InlineKeyboardButton(text="Русский", callback_data="setlang:ru", icon_custom_emoji_id=config.EMOJI_TO_ID.get("🇷🇺")),
        "en": InlineKeyboardButton(text="English", callback_data="setlang:en", icon_custom_emoji_id=config.EMOJI_TO_ID.get("🇺🇸")),
        "tr": InlineKeyboardButton(text="Türkçe", callback_data="setlang:tr", icon_custom_emoji_id=config.EMOJI_TO_ID.get("🇹🇷")),
    }
    return InlineKeyboardMarkup(inline_keyboard=[
        [buttons[keys[0]], buttons[keys[1]]],
        [buttons[keys[2]], buttons[keys[3]]],
    ])


def onboarding_keyboard(active_lang: str = "uz") -> InlineKeyboardMarkup:
    """New-user onboarding — callback: onboard:XX. Step 1 of 2."""
    keys = ["uz", "en", "ru", "tr"]
    if active_lang in keys:
        keys.remove(active_lang)
        keys.insert(0, active_lang)

    buttons = {
        "uz": InlineKeyboardButton(text="O'zbekcha", callback_data="onboard:uz", icon_custom_emoji_id=config.EMOJI_TO_ID.get("🇺🇿")),
        "en": InlineKeyboardButton(text="English", callback_data="onboard:en", icon_custom_emoji_id=config.EMOJI_TO_ID.get("🇺🇸")),
        "ru": InlineKeyboardButton(text="Русский", callback_data="onboard:ru", icon_custom_emoji_id=config.EMOJI_TO_ID.get("🇷🇺")),
        "tr": InlineKeyboardButton(text="Türkçe", callback_data="onboard:tr", icon_custom_emoji_id=config.EMOJI_TO_ID.get("🇹🇷")),
    }
    return InlineKeyboardMarkup(inline_keyboard=[
        [buttons[keys[0]], buttons[keys[1]]],
        [buttons[keys[2]], buttons[keys[3]]],
    ])


def ghost_keyboard(lang: str) -> InlineKeyboardMarkup:
    """Subtle secondary nav shown under welcome message.

    Two ghost buttons: Help & Settings. Lightweight so the primary CTA
    (send a sticker) stays the focal point, but saves users from dead-ends.
    Custom emoji IDs sourced from real Telegram Premium emoji set.
    """
    _help = {"uz": "Yordam", "ru": "Помощь", "en": "Help", "tr": "Yardım"}
    _settings = {"uz": "Sozlamalar", "ru": "Настройки", "en": "Settings", "tr": "Ayarlar"}
    lk = lang if lang in _help else "uz"
    return InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(
            text=_help[lk],
            callback_data="ghost:help",
            icon_custom_emoji_id="5217923139043859867",
        ),
        InlineKeyboardButton(
            text=_settings[lk],
            callback_data="ghost:settings",
            icon_custom_emoji_id="5348412779596365405",
        ),
    ]])


async def build_welcome_view(
    user_id: int,
    is_new: bool,
    first_name: str,
    tg_lang: str | None = None,
    deep_link: dict | None = None,
) -> dict:
    lang = await user_repository.get_user_lang(user_id)
    lang_confirmed = await user_repository.get_lang_confirmed(user_id)
    if not lang_confirmed:
        # Step 1: lang not yet chosen — show selector regardless of is_new
        target_lang = tg_lang if tg_lang in ["en", "uz", "ru", "tr"] else "uz"
        return {
            "lang": lang,
            "text": _build_lang_selection_text(target_lang),
            "reply_markup": onboarding_keyboard(target_lang),
        }
    # Onboarding complete: full welcome + ghost secondary nav
    welcome_text = texts.get_text("welcome", lang, bot_username=config.BOT_USERNAME, name=first_name)

    # Dynamic context block for deep links
    dl = deep_link or {}
    if dl.get("type") == "promo":
        welcome_text += "\n\n" + texts.get_text("deep_link_promo", lang, code=dl["code"])
    elif dl.get("type") == "campaign":
        welcome_text += "\n\n" + texts.get_text("deep_link_campaign", lang, name=dl["name"])

    return {
        "lang": lang,
        "text": welcome_text,
        "reply_markup": ghost_keyboard(lang),
    }


async def build_language_selector_view(user_id: int) -> dict:
    lang = await user_repository.get_user_lang(user_id)
    return {
        "lang": lang,
        "text": _build_lang_selection_text(lang),
        "reply_markup": language_keyboard(lang),
    }


async def build_format_view(user_id: int) -> dict:
    lang = await user_repository.get_user_lang(user_id)
    current = await user_repository.get_preferred_format(user_id)
    prompt = texts.get_text("format_current", lang, fmt=current.upper()) if current else texts.get_text("format_not_set", lang)
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text=f"{'★ ' if current=='zip' else ''}ZIP", callback_data="set_fmt:zip"),
            InlineKeyboardButton(text=f"{'★ ' if current=='tgs' else ''}TGS", callback_data="set_fmt:tgs"),
            InlineKeyboardButton(text=f"{'★ ' if current=='gif' else ''}GIF", callback_data="set_fmt:gif"),
        ],
        [
            InlineKeyboardButton(text=f"{'★ ' if current=='webp' else ''}WebP", callback_data="set_fmt:webp"),
            InlineKeyboardButton(text=f"{'★ ' if current=='png' else ''}PNG", callback_data="set_fmt:png"),
            InlineKeyboardButton(text=f"{'★ ' if current=='mp4' else ''}MP4", callback_data="set_fmt:mp4"),
        ],
        [InlineKeyboardButton(
            text=texts.get_text("format_none_btn", lang),
            callback_data="set_fmt:none",
            icon_custom_emoji_id=config.EMOJI_TO_ID["❌"],
        )],
    ])
    return {"lang": lang, "text": prompt, "reply_markup": kb}


def build_batch_keyboard(batch_uuid: str) -> InlineKeyboardMarkup:
    icons = {
        "zip":   config.EMOJI_TO_ID.get("FMT_ZIP"),
        "gif":   config.EMOJI_TO_ID.get("FMT_GIF"),
        "mp4":   config.EMOJI_TO_ID.get("FMT_MP4"),
        "webp":  config.EMOJI_TO_ID.get("FMT_WEBP"),
        "png":   config.EMOJI_TO_ID.get("FMT_PNG"),
        "apng":  config.EMOJI_TO_ID.get("FMT_APNG"),
        "emoji": config.EMOJI_TO_ID.get("FMT_EMOJI"),
    }
    def btn(label: str, fmt: str) -> InlineKeyboardButton:
        return InlineKeyboardButton(text=label, callback_data=f"bfmt:{fmt}:{batch_uuid}", icon_custom_emoji_id=icons.get(fmt))
    return InlineKeyboardMarkup(inline_keyboard=[
        [btn("ZIP", "zip"), btn("GIF", "gif"), btn("MP4", "mp4")],
        [btn("WebP", "webp"), btn("PNG", "png"), btn("APNG", "apng")],
        [btn("Emoji", "emoji")],
        [InlineKeyboardButton(text="ALL", callback_data=f"bfmt:all:{batch_uuid}", icon_custom_emoji_id=config.EMOJI_TO_ID.get("✅"))],
    ])


def build_format_keyboard(sticker_id: str, lang: str, sticker_type: str, set_name: str | None, preferred_fmt: str | None) -> InlineKeyboardMarkup:
    icons = {
        "png":   config.EMOJI_TO_ID.get("FMT_PNG"),
        "webp":  config.EMOJI_TO_ID.get("FMT_WEBP"),
        "zip":   config.EMOJI_TO_ID.get("FMT_ZIP"),
        "gif":   config.EMOJI_TO_ID.get("FMT_GIF"),
        "mp4":   config.EMOJI_TO_ID.get("FMT_MP4"),
        "apng":  config.EMOJI_TO_ID.get("FMT_APNG"),
        "tgs":   config.EMOJI_TO_ID.get("FMT_TGS"),
        "emoji": config.EMOJI_TO_ID.get("FMT_EMOJI"),
    }

    def btn(text: str, fmt: str) -> InlineKeyboardButton:
        label = f"★ {text}" if preferred_fmt == fmt else text
        return InlineKeyboardButton(text=label, callback_data=f"fmt:{fmt}:{sticker_id}", icon_custom_emoji_id=icons.get(fmt))

    all_btn = InlineKeyboardButton(
        text="★ ALL" if preferred_fmt else "ALL",
        callback_data=f"fmt:all:{sticker_id}",
        icon_custom_emoji_id=config.EMOJI_TO_ID.get("✅"),
    )
    if sticker_type == "static_webp":
        rows = [
            [btn("PNG", "png"), btn("WebP", "webp"), btn("ZIP", "zip")],
            [btn("Emoji", "emoji")],
            [all_btn],
        ]
    else:
        row2 = [btn("WebP", "webp"), btn("PNG", "png"), btn("APNG", "apng")]
        if sticker_type == "tgs":
            row2.append(btn("TGS", "tgs"))
        rows = [
            [btn("ZIP", "zip"), btn("GIF", "gif"), btn("MP4", "mp4")],
            row2,
            [btn("Emoji", "emoji")],
            [all_btn],
        ]

    if set_name:
        rows.append([InlineKeyboardButton(
            text=texts.get_text("pack_btn", lang),
            callback_data=f"pack_preview:{set_name}",
        )])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def build_format_selection_view(lang: str, sticker_id: str, sticker_type: str, set_name: str | None, preferred_fmt: str | None) -> dict:
    if preferred_fmt:
        prompt = texts.get_text("select_format_default", lang, fmt=preferred_fmt.upper())
    elif sticker_type == "static_webp":
        prompt = texts.get_text("select_format_static", lang)
    elif sticker_type == "webm":
        prompt = texts.get_text("select_format_video", lang)
    else:
        prompt = texts.get_text("select_format", lang)
    return {
        "text": prompt,
        "reply_markup": build_format_keyboard(sticker_id, lang, sticker_type, set_name, preferred_fmt),
    }

def _build_lang_selection_text(active_lang: str) -> str:
    """Helper to build multi-language prompt with dynamic bolding for active lang."""
    # Ensure active_lang is supported, fallback to uz if not
    if active_lang not in ["en", "uz", "ru", "tr"]:
        active_lang = "uz"

    kwargs = {
        "en_b": "<b>" if active_lang == "en" else "",
        "en_e": "</b>" if active_lang == "en" else "",
        "uz_b": "<b>" if active_lang == "uz" else "",
        "uz_e": "</b>" if active_lang == "uz" else "",
        "ru_b": "<b>" if active_lang == "ru" else "",
        "ru_e": "</b>" if active_lang == "ru" else "",
        "tr_b": "<b>" if active_lang == "tr" else "",
        "tr_e": "</b>" if active_lang == "tr" else "",
    }
    return texts.get_text("lang_select_prompt", "uz", **kwargs)
