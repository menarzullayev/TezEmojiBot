"""Domain Events — immutable facts about what happened in the domain.

Events are raised by entities/aggregates and handled by application services
or event bus subscribers. No infrastructure imports.
"""

from __future__ import annotations

import datetime
from dataclasses import dataclass, field


def _now() -> datetime.datetime:
    return datetime.datetime.now()


@dataclass(frozen=True)
class DomainEvent:
    occurred_at: datetime.datetime = field(default_factory=_now, compare=False)


# All subclasses put required fields first, occurred_at last (inherited default).
# Use kw_only=True on each subclass to avoid ordering issues.

@dataclass(frozen=True, kw_only=True)
class UserRegistered(DomainEvent):
    user_id: int
    referrer_id: int | None = None


@dataclass(frozen=True, kw_only=True)
class PremiumActivated(DomainEvent):
    user_id: int
    days: int
    source: str  # "payment", "promo:<code>", "referral_milestone", "admin"


@dataclass(frozen=True, kw_only=True)
class PremiumRevoked(DomainEvent):
    user_id: int
    revoked_by: int


@dataclass(frozen=True, kw_only=True)
class PromoRedeemed(DomainEvent):
    user_id: int
    code: str
    months: int
    days: int


@dataclass(frozen=True, kw_only=True)
class ReferralMilestoneReached(DomainEvent):
    referrer_id: int
    referral_count: int
    reward_days: int


@dataclass(frozen=True, kw_only=True)
class StickerConverted(DomainEvent):
    user_id: int
    emoji_id: str
    format: str
    quality: str


@dataclass(frozen=True, kw_only=True)
class DailyLimitExceeded(DomainEvent):
    user_id: int
    used: int
    limit: int


@dataclass(frozen=True, kw_only=True)
class UserBanned(DomainEvent):
    user_id: int
    banned_by: int
    reason: str


@dataclass(frozen=True, kw_only=True)
class UserUnbanned(DomainEvent):
    user_id: int
    unbanned_by: int
