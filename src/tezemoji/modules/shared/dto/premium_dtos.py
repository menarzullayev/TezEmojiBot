from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional, Any


@dataclass(frozen=True)
class ActivatePremiumDTO:
    user_id: int
    payload: str
    charge_id: str


@dataclass(frozen=True)
class RedeemPromoDTO:
    user_id: int
    code: str


@dataclass(frozen=True)
class PremiumInfoResponseDTO:
    lang: str
    active: bool
    expires: Optional[str]


@dataclass(frozen=True)
class PromoRedemptionResponseDTO:
    ok: bool
    lang: str
    text: str
    months: Optional[int] = None
    days: Optional[int] = None


@dataclass(frozen=True)
class PromoEntryViewDTO:
    lang: str
    text: str
    reply_markup: Any = field(default=None, compare=False, hash=False)


@dataclass(frozen=True)
class InvoicePayloadDTO:
    chat_id: int
    title: str
    description: str
    payload: str
    currency: str
    prices: Any = field(default=None, compare=False, hash=False)
    plan_key: str = ""
