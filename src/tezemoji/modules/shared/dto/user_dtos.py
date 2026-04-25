from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional, Any


@dataclass(frozen=True)
class RegisterUserDTO:
    user_id: int
    username: Optional[str]
    first_name: Optional[str]
    raw_start_text: Optional[str]
    tg_lang: Optional[str]


@dataclass(frozen=True)
class UserStatsResponseDTO:
    lang: str
    text: str


@dataclass(frozen=True)
class WelcomeViewDTO:
    lang: str
    text: str
    reply_markup: Any = field(default=None, compare=False, hash=False)


@dataclass(frozen=True)
class InviteViewDTO:
    lang: str
    text: str


@dataclass(frozen=True)
class HistoryViewDTO:
    lang: str
    text: str


@dataclass(frozen=True)
class FormatViewDTO:
    lang: str
    text: str
    reply_markup: Any = field(default=None, compare=False, hash=False)
