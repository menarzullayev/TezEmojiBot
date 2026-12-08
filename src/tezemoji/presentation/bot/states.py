from aiogram.fsm.state import State, StatesGroup


class Onboarding(StatesGroup):
    pending_lang = State()
    ready = State()


class PromoStates(StatesGroup):
    waiting_code = State()


class ToStickerStates(StatesGroup):
    waiting_image = State()
