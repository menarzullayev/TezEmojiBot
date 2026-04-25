from __future__ import annotations
from typing import Optional, Union

from dataclasses import dataclass, field


@dataclass(frozen=True)
class StickerConversionDTO:
    chat_id: int
    msg_id: int
    sticker_id: str
    sticker_type: str
    raw_path: str
    formats: list = field(default_factory=list, compare=False, hash=False)
    workspace: str = ""
    lang: str = "uz"
    set_name: Optional[str] = None
    show_reselect: bool = False
    quality: str = "medium"
    idem_key: str = ""


@dataclass(frozen=True)
class ConversionResultDTO:
    ok: bool
    sticker_id: str
    formats_done: list = field(default_factory=list, compare=False, hash=False)
