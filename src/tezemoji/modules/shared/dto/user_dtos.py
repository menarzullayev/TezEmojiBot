from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class RegisterUserDTO:
    user_id: int
    username: str | None
    first_name: str | None
    raw_start_text: str | None
    tg_lang: str | None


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
