from __future__ import annotations
from typing import List, Optional, Union
"""User aggregate root — enforces all user-related business invariants."""


from dataclasses import dataclass, field

from tezemoji.domain.events import DomainEvent, UserBanned, UserRegistered, UserUnbanned
from tezemoji.domain.exceptions import DailyLimitExceededError, UserBannedError
from tezemoji.domain.value_objects import Language, RenderQuality, SupportedFormat

DAILY_FREE_LIMIT = 10
REFERRAL_MILESTONE = 10


@dataclass
class User:
    """Aggregate root for user context.

    Holds domain state reconstructed from persistence.
    Raises domain exceptions on invariant violations.
    Collects domain events for application layer to dispatch.
    """

    user_id: int
    lang: Language
    preferred_format: Optional[SupportedFormat]
    quality: RenderQuality
    is_premium: bool
    is_banned: bool
    referral_count: int
    daily_used: int  # injected from Redis at load time

    _events: List[DomainEvent] = field(default_factory=list, repr=False, compare=False)

    # ── Business rules ────────────────────────────────────────────────────────

    def assert_not_banned(self) -> None:
        if self.is_banned:
            raise UserBannedError(self.user_id)

    def daily_limit(self) -> int:
        return -1 if self.is_premium else DAILY_FREE_LIMIT

    def can_download(self) -> bool:
        if self.is_banned:
            return False
        return self.is_premium or self.daily_used < DAILY_FREE_LIMIT

    def assert_can_download(self) -> None:
        self.assert_not_banned()
        if not self.is_premium and self.daily_used >= DAILY_FREE_LIMIT:
            raise DailyLimitExceededError(self.daily_used, DAILY_FREE_LIMIT)

    def record_download(self) -> None:
        """Increment in-memory counter. Persistence handled by repo."""
        self.daily_used += 1

    def change_language(self, lang: Language) -> None:
        self.lang = lang

    def change_quality(self, quality: RenderQuality) -> None:
        self.quality = quality

    def change_preferred_format(self, fmt: Optional[SupportedFormat]) -> None:
        self.preferred_format = fmt

    def referral_milestone_reached(self) -> bool:
        return self.referral_count > 0 and self.referral_count % REFERRAL_MILESTONE == 0

    def ban(self, banned_by: int, reason: str) -> None:
        self.is_banned = True
        self._events.append(UserBanned(user_id=self.user_id, banned_by=banned_by, reason=reason))

    def unban(self, unbanned_by: int) -> None:
        self.is_banned = False
        self._events.append(UserUnbanned(user_id=self.user_id, unbanned_by=unbanned_by))

    def collect_events(self) -> List[DomainEvent]:
        evts = list(self._events)
        self._events.clear()
        return evts

    # ── Factory ───────────────────────────────────────────────────────────────

    @classmethod
    def register(cls, user_id: int, referrer_id: Optional[int] = None) -> User:
        user = cls(
            user_id=user_id,
            lang=Language.default(),
            preferred_format=None,
            quality=RenderQuality.default(),
            is_premium=False,
            is_banned=False,
            referral_count=0,
            daily_used=0,
        )
        user._events.append(UserRegistered(user_id=user_id, referrer_id=referrer_id))
        return user

    @classmethod
    def from_db_row(cls, row: dict, daily_used: int = 0, quality: str = "medium") -> User:
        fmt_raw = row.get("preferred_format")
        try:
            preferred = SupportedFormat.from_str(fmt_raw) if fmt_raw else None
        except Exception:
            preferred = None

        return cls(
            user_id=row["user_id"],
            lang=Language.from_code(row.get("language") or "uz"),
            preferred_format=preferred,
            quality=RenderQuality.from_str(quality),
            is_premium=bool(row.get("is_premium", False)),
            is_banned=bool(row.get("is_banned", False)),
            referral_count=int(row.get("referral_count", 0)),
            daily_used=daily_used,
        )
