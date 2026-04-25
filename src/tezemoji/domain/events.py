from __future__ import annotations
"""Domain Events — immutable facts about what happened in the domain.

Events are raised by entities/aggregates and handled by application services
or event bus subscribers. No infrastructure imports.
"""


import datetime
from dataclasses import dataclass, field
from typing import Optional, Union


def _now() -> datetime.datetime:
    return datetime.datetime.now()


@dataclass(frozen=True)
class DomainEvent:
    """Base class for all domain events."""
    pass


@dataclass(frozen=True)
class UserRegistered(DomainEvent):
    user_id: int
    referrer_id: Optional[int] = None
    occurred_at: datetime.datetime = field(default_factory=_now, compare=False)


@dataclass(frozen=True)
class ReferralDetected(DomainEvent):
    user_id: int
    referrer_id: int
    occurred_at: datetime.datetime = field(default_factory=_now, compare=False)


@dataclass(frozen=True)
class PremiumActivated(DomainEvent):
    user_id: int
    days: int
    stars: int
    source: str  # "payment", "promo:<code>", "referral_milestone", "admin"
    occurred_at: datetime.datetime = field(default_factory=_now, compare=False)


@dataclass(frozen=True)
class PremiumRevoked(DomainEvent):
    user_id: int
    revoked_by: int
    occurred_at: datetime.datetime = field(default_factory=_now, compare=False)


@dataclass(frozen=True)
class PromoRedeemed(DomainEvent):
    user_id: int
    code: str
    months: int
    days: int
    occurred_at: datetime.datetime = field(default_factory=_now, compare=False)


@dataclass(frozen=True)
class ReferralMilestoneReached(DomainEvent):
    referrer_id: int
    referral_count: int
    reward_days: int
    occurred_at: datetime.datetime = field(default_factory=_now, compare=False)


@dataclass(frozen=True)
class StickerConverted(DomainEvent):
    user_id: int
    emoji_id: str
    format: str
    quality: str
    occurred_at: datetime.datetime = field(default_factory=_now, compare=False)


@dataclass(frozen=True)
class DailyLimitExceeded(DomainEvent):
    user_id: int
    used: int
    limit: int
    occurred_at: datetime.datetime = field(default_factory=_now, compare=False)


@dataclass(frozen=True)
class UserBanned(DomainEvent):
    user_id: int
    banned_by: int
    reason: str
    occurred_at: datetime.datetime = field(default_factory=_now, compare=False)


@dataclass(frozen=True)
class UserUnbanned(DomainEvent):
    user_id: int
    unbanned_by: int
    occurred_at: datetime.datetime = field(default_factory=_now, compare=False)
