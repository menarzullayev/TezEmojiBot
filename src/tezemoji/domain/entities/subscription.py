from __future__ import annotations

"""Subscription aggregate — encapsulates premium membership business rules."""


import datetime
from dataclasses import dataclass
from typing import Optional

from tezemoji.domain.value_objects import SubscriptionPlan


@dataclass
class Subscription:
    user_id: int
    is_active: bool
    expires_at: Optional[datetime.datetime]

    # ── Business rules ────────────────────────────────────────────────────────

    def is_expired(self) -> bool:
        if not self.is_active or self.expires_at is None:
            return True
        return self.expires_at < datetime.datetime.now()

    def is_valid(self) -> bool:
        return self.is_active and not self.is_expired()

    def effective_expiry(self) -> datetime.datetime:
        """Base date for extension: future expiry if still valid, else now."""
        now = datetime.datetime.now()
        if self.is_valid() and self.expires_at and self.expires_at > now:
            return self.expires_at
        return now

    def extend(self, plan: SubscriptionPlan) -> datetime.datetime:
        """Return new expiry date when plan is applied."""
        base = self.effective_expiry()
        return base + datetime.timedelta(days=plan.days)

    def expires_str(self) -> str:
        if self.expires_at:
            return self.expires_at.strftime("%d.%m.%Y")
        return "?"

    # ── Factory ───────────────────────────────────────────────────────────────

    @classmethod
    def inactive(cls, user_id: int) -> Subscription:
        return cls(user_id=user_id, is_active=False, expires_at=None)

    @classmethod
    def from_db_row(cls, user_id: int, row: Optional[dict]) -> Subscription:
        if not row or not row.get("is_premium"):
            return cls.inactive(user_id)
        return cls(
            user_id=user_id,
            is_active=True,
            expires_at=row.get("premium_until") or row.get("expires_at"),
        )
