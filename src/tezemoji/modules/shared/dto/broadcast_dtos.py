from __future__ import annotations
from typing import Optional, Union

from dataclasses import dataclass, field
from datetime import datetime


@dataclass(frozen=True)
class BroadcastScheduleDTO:
    actor_id: int
    payload: dict = field(default_factory=dict, compare=False, hash=False)
    scheduled_at: Optional[datetime] = None
    lang_filter: Optional[str] = None


@dataclass(frozen=True)
class BroadcastStatusDTO:
    broadcast_id: int
    total: int
    sent: int
    failed: int
    status: str
