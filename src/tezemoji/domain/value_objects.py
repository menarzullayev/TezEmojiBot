from __future__ import annotations
from typing import Tuple, Dict, Optional, Union
"""Immutable Value Objects — equality by value, not identity.

These encode domain invariants: invalid state cannot be constructed.
"""


import re
from dataclasses import dataclass
from enum import Enum

from .exceptions import (
    InvalidFormatError,
    InvalidLanguageError,
    InvalidPromoCodeError,
    InvalidSubscriptionPlanError,
)

# ── Language ─────────────────────────────────────────────────────────────────

class Language(str, Enum):
    UZ = "uz"
    RU = "ru"
    EN = "en"
    TR = "tr"

    @classmethod
    def from_code(cls, code: str) -> Language:
        try:
            return cls(code.lower().strip())
        except ValueError:
            raise InvalidLanguageError(code)

    @classmethod
    def default(cls) -> Language:
        return cls.UZ


# ── SupportedFormat ──────────────────────────────────────────────────────────

class SupportedFormat(str, Enum):
    ZIP  = "zip"
    TGS  = "tgs"
    GIF  = "gif"
    WEBP = "webp"
    MP4  = "mp4"
    PNG  = "png"
    APNG = "apng"
    EMOJI = "emoji"

    @classmethod
    def from_str(cls, fmt: str) -> SupportedFormat:
        try:
            return cls(fmt.lower().strip())
        except ValueError:
            raise InvalidFormatError(fmt)

    def is_animated(self) -> bool:
        return self in {self.GIF, self.MP4, self.APNG, self.TGS, self.WEBP}

    def is_lossless(self) -> bool:
        return self in {self.PNG, self.WEBP, self.TGS, self.ZIP}

    def file_extension(self) -> str:
        return self.value if self != SupportedFormat.EMOJI else "png"


# ── SubscriptionPlan ─────────────────────────────────────────────────────────

@dataclass(frozen=True)
class SubscriptionPlan:
    key: str
    stars: int
    days: int
    label: str

    _PLANS: Dict[str, SubscriptionPlan] = None  # type: ignore[assignment]

    @classmethod
    def all_plans(cls) -> Dict[str, SubscriptionPlan]:
        return {
            "monthly":  cls("monthly",  stars=99,  days=30,  label="99 Stars · 1 oy"),
            "halfyear": cls("halfyear", stars=499, days=180, label="499 Stars · 6 oy"),
            "yearly":   cls("yearly",   stars=899, days=365, label="899 Stars · 1 yil"),
        }

    @classmethod
    def from_key(cls, key: str) -> SubscriptionPlan:
        plans = cls.all_plans()
        if key not in plans:
            raise InvalidSubscriptionPlanError(key)
        return plans[key]

    def invoice_payload(self, user_id: int) -> str:
        return f"premium:{self.key}:{user_id}"

    @classmethod
    def parse_payload(cls, payload: str) -> Tuple[SubscriptionPlan, int]:
        """Parse 'premium:monthly:123' → (plan, user_id). Raises InvalidSubscriptionPlanError."""
        parts = payload.split(":", 2)
        if len(parts) != 3 or parts[0] != "premium":
            raise InvalidSubscriptionPlanError(payload)
        plan = cls.from_key(parts[1])
        try:
            user_id = int(parts[2])
        except ValueError:
            raise InvalidSubscriptionPlanError(payload)
        return plan, user_id


# ── PromoCode ────────────────────────────────────────────────────────────────

_PROMO_RE = re.compile(r"^TEZ-[A-Z0-9]{6}$")

@dataclass(frozen=True)
class PromoCode:
    value: str

    def __post_init__(self) -> None:
        if not _PROMO_RE.match(self.value):
            raise InvalidPromoCodeError(self.value)

    @classmethod
    def from_input(cls, raw: str) -> PromoCode:
        normalized = raw.strip().upper()
        return cls(normalized)

    def __str__(self) -> str:
        return self.value


# ── Quality ──────────────────────────────────────────────────────────────────

class RenderQuality(str, Enum):
    LOW    = "low"
    MEDIUM = "medium"
    HIGH   = "high"

    def pixel_size(self) -> int:
        return {"low": 256, "medium": 512, "high": 1024}[self.value]

    @classmethod
    def default(cls) -> RenderQuality:
        return cls.MEDIUM

    @classmethod
    def from_str(cls, s: str) -> RenderQuality:
        try:
            return cls(s.lower().strip())
        except ValueError:
            return cls.MEDIUM
