from aiogram import Bot, F, Router, types
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import (
    CallbackQuery,
    LabeledPrice,
)
from loguru import logger

from tezemoji.modules.premium.application import premium_service
from tezemoji.modules.shared import texts

router = Router()

PLANS: dict[str, dict] = {
    "monthly":  {"stars": 99,  "days": 30,  "label": "Premium · 1 oy / 1 мес / 1 mo"},
    "halfyear": {"stars": 499, "days": 180, "label": "Premium · 6 oy / 6 мес / 6 mo"},
    "yearly":   {"stars": 899, "days": 365, "label": "Premium · 1 yil / 1 год / 1 yr"},
}

class PromoStates(StatesGroup):
    waiting_code = State()


def _is_command_text(text: str | None) -> bool:
    return bool(text and text.lstrip().startswith("/"))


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
            reply_markup=premium_service.promo_keyboard(lang),
            parse_mode="HTML",
        )


# ─── /promo — Promo kod (to'g'ridan-to'g'ri buyruq) ─────────────────────────

@router.message(Command("promo"))
async def cmd_promo(message: types.Message, state: FSMContext):
    if not message.from_user:
        return
    await state.set_state(PromoStates.waiting_code)
    view = await premium_service.build_promo_entry_view(message.from_user.id)
    await message.answer(
        view["text"],
        reply_markup=view["reply_markup"],
        parse_mode="HTML",
    )


# ─── Buy callback → send invoice ─────────────────────────────────────────────

@router.callback_query(F.data.startswith("buy:"))
async def handle_buy(callback: CallbackQuery, bot: Bot):
    if not callback.from_user:
        return
    plan_key = callback.data.split(":")[1]  # type: ignore[union-attr]
    invoice_payload = await premium_service.build_invoice_payload(callback.from_user.id, plan_key, PLANS)
    if not invoice_payload:
        await callback.answer("Unknown plan", show_alert=True)
        return
    await callback.answer()
    await bot.send_invoice(
        chat_id=invoice_payload["chat_id"],
        title=invoice_payload["title"],
        description=invoice_payload["description"],
        payload=invoice_payload["payload"],
        currency=invoice_payload["currency"],
        prices=[LabeledPrice(label=invoice_payload["title"], amount=invoice_payload["prices"])],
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

    result = await premium_service.activate_successful_payment(message.from_user.id, payload, charge_id)
    if not result:
        logger.error("Unknown payment payload: {}", payload)
        return
    await message.answer(
        result["text"],
        parse_mode="HTML",
    )
    logger.info(
        "Premium activated: user_id={}, plan={}, days={}, charge_id={}",
        message.from_user.id, result["plan_key"], result["days"], charge_id,
    )


# ─── Promo code flow ──────────────────────────────────────────────────────────

@router.callback_query(F.data == "enter_promo")
async def handle_enter_promo(callback: CallbackQuery, state: FSMContext):
    if not callback.from_user:
        return
    await state.set_state(PromoStates.waiting_code)
    await callback.answer()
    view = await premium_service.build_promo_entry_view(callback.from_user.id)
    await callback.message.answer(  # type: ignore[union-attr]
        view["text"],
        reply_markup=view["reply_markup"],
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
