from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class StickerConversionDTO:
    chat_id: int
    msg_id: int
    sticker_id: str
    sticker_type: str
    raw_path: str
    formats: list[str] = field(default_factory=list, compare=False, hash=False)
    workspace: str = ""
    lang: str = "uz"
    set_name: str | None = None
    show_reselect: bool = False
    quality: str = "medium"
    idem_key: str = ""


@dataclass(frozen=True)
class ConversionResultDTO:
    ok: bool
    sticker_id: str
    formats_done: list[str] = field(default_factory=list, compare=False, hash=False)
