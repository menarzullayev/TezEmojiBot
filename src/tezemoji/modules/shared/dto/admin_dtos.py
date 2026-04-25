from __future__ import annotations
from typing import Optional, Union

from dataclasses import dataclass, field


@dataclass(frozen=True)
class GrantPremiumDTO:
    actor_id: int
    target_user_id: int
    months: int


@dataclass(frozen=True)
class BanUserDTO:
    actor_id: int
    target_user_id: int
    reason: str = "Admin tomonidan bloklandi"


@dataclass(frozen=True)
class BroadcastPayloadDTO:
    type: str
    text: str
    entities: list = field(default_factory=list, compare=False, hash=False)
    buttons: list = field(default_factory=list, compare=False, hash=False)
    file_id: Optional[str] = None
    lang: Optional[str] = None


@dataclass(frozen=True)
class AdminActionResponseDTO:
    ok: bool
    text: str
    user_id: Optional[int] = None
