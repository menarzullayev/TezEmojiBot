from aiogram import Bot, F, Router, types
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    LabeledPrice,
)
from loguru import logger

import config
import db.database as db
from tezemoji.modules.premium.application import premium_service
import utils.texts as texts
from utils.limits import MONTHS_MAP, build_premium_keyboard

router = Router()

PLANS: dict[str, dict] = {
    "monthly":  {"stars": 99,  "days": 30,  "label": "Premium · 1 oy / 1 мес / 1 mo"},
    "halfyear": {"stars": 499, "days": 180, "label": "Premium · 6 oy / 6 мес / 6 mo"},
    "yearly":   {"stars": 899, "days": 365, "label": "Premium · 1 yil / 1 год / 1 yr"},
}

_PROMO = config.PREMIUM_EMOJIS.get("GIFT", "")
_DIAMOND = config.PREMIUM_EMOJIS.get("DIAMOND", "")


class PromoStates(StatesGroup):
    waiting_code = State()


def _is_command_text(text: str | None) -> bool:
    return bool(text and text.lstrip().startswith("/"))


def _premium_keyboard_with_promo(lang: str) -> InlineKeyboardMarkup:
    kb = build_premium_keyboard(lang)
    promo_btn = InlineKeyboardButton(
        text=texts.get_text("promo_btn", lang),
        callback_data="enter_promo",
        icon_custom_emoji_id=_PROMO,
    )
    return InlineKeyboardMarkup(inline_keyboard=kb.inline_keyboard + [[promo_btn]])


# ─── /premium ────────────────────────────────────────────────────────────────

@router.message(Command("premium"))
async def cmd_premium(message: types.Message, state: FSMContext):
    if not message.from_user:
        return
    await state.clear()
    view = await premium_service.get_premium_view(message.from_user.id)
    lang = view["lang"]
    if view["active"]:
        await message.answer(
            texts.get_text("premium_status", lang, expires=view["expires"]),
            parse_mode="HTML",
        )
    else:
        await message.answer(
            texts.get_text("premium_plans", lang),
            reply_markup=_premium_keyboard_with_promo(lang),
            parse_mode="HTML",
        )


# ─── /promo — Promo kod (to'g'ridan-to'g'ri buyruq) ─────────────────────────

@router.message(Command("promo"))
async def cmd_promo(message: types.Message, state: FSMContext):
    if not message.from_user:
        return
    await state.set_state(PromoStates.waiting_code)
    lang = await db.get_user_lang(message.from_user.id)
    cancel_kb = InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(
            text=texts.get_text("promo_cancel_btn", lang),
            callback_data="cancel_promo",
        )
    ]])
    await message.answer(
        texts.get_text("promo_enter_code", lang),
        reply_markup=cancel_kb,
        parse_mode="HTML",
    )


# ─── Buy callback → send invoice ─────────────────────────────────────────────

@router.callback_query(F.data.startswith("buy:"))
async def handle_buy(callback: CallbackQuery, bot: Bot):
    if not callback.from_user:
        return
    plan_key = callback.data.split(":")[1]  # type: ignore[union-attr]
    plan = PLANS.get(plan_key)
    if not plan:
        await callback.answer("Unknown plan", show_alert=True)
        return

    lang = await db.get_user_lang(callback.from_user.id)
    await callback.answer()
    await bot.send_invoice(
        chat_id=callback.from_user.id,
        title=plan["label"],
        description=texts.get_text("premium_desc", lang),
        payload=f"premium:{plan_key}:{callback.from_user.id}",
        currency="XTR",
        prices=[LabeledPrice(label=plan["label"], amount=plan["stars"])],
        provider_token="",
    )


# ─── Pre-checkout ─────────────────────────────────────────────────────────────

@router.pre_checkout_query()
async def pre_checkout(query: types.PreCheckoutQuery, bot: Bot):
    await bot.answer_pre_checkout_query(query.id, ok=True)


# ─── Successful payment ───────────────────────────────────────────────────────

@router.message(F.successful_payment)
async def successful_payment(message: types.Message):
    if not message.from_user or not message.successful_payment:
        return
    payload = message.successful_payment.invoice_payload
    charge_id = message.successful_payment.telegram_payment_charge_id

    try:
        _, plan_key, _ = payload.split(":", 2)
        plan = PLANS[plan_key]
    except (ValueError, KeyError):
        logger.error("Unknown payment payload: {}", payload)
        return

    await db.activate_premium(
        message.from_user.id,
        plan["days"],
        plan["stars"],
        charge_id,
    )

    lang = await db.get_user_lang(message.from_user.id)
    await message.answer(
        texts.get_text("premium_activated", lang, days=plan["days"]),
        parse_mode="HTML",
    )
    logger.info(
        "Premium activated: user_id={}, plan={}, days={}, charge_id={}",
        message.from_user.id, plan_key, plan["days"], charge_id,
    )


# ─── Promo code flow ──────────────────────────────────────────────────────────

@router.callback_query(F.data == "enter_promo")
async def handle_enter_promo(callback: CallbackQuery, state: FSMContext):
    if not callback.from_user:
        return
    lang = await db.get_user_lang(callback.from_user.id)
    await state.set_state(PromoStates.waiting_code)
    await callback.answer()
    cancel_kb = InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(
            text=texts.get_text("promo_cancel_btn", lang),
            callback_data="cancel_promo",
        )
    ]])
    await callback.message.answer(  # type: ignore[union-attr]
        texts.get_text("promo_enter_code", lang),
        reply_markup=cancel_kb,
        parse_mode="HTML",
    )


@router.callback_query(F.data == "cancel_promo")
async def handle_cancel_promo(callback: CallbackQuery, state: FSMContext):
    if not callback.from_user:
        return
    await state.clear()
    await callback.answer()
    await callback.message.delete()  # type: ignore[union-attr]


@router.message(PromoStates.waiting_code, ~F.text.func(_is_command_text))
async def handle_promo_code(message: types.Message, state: FSMContext):
    if not message.from_user or not message.text:
        return
    await state.clear()
    code = message.text.strip().upper()
    result = await premium_service.redeem_promo(message.from_user.id, code)
    await message.answer(result["text"], parse_mode="HTML")
    if result["ok"]:
        logger.info("Promo activated: user_id={}, code={}, months={}", message.from_user.id, code, result["months"])
