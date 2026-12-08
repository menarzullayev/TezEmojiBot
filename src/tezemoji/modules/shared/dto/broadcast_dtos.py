from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any


@dataclass(frozen=True)
class BroadcastScheduleDTO:
    actor_id: int
    payload: dict[str, Any] = field(default_factory=dict, compare=False, hash=False)
    scheduled_at: datetime | None = None
    lang_filter: str | None = None


@dataclass(frozen=True)
class BroadcastStatusDTO:
    broadcast_id: int
    total: int
    sent: int
    failed: int
    status: str
