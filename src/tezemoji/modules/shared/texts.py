from __future__ import annotations

import json
import re
from pathlib import Path

from tezemoji.config.settings import EMOJI_TO_ID

_LOCALES_DIR = Path(__file__).resolve().parents[4] / "locales"
_DEFAULT_LANG = "uz"


def _load_locales() -> dict[str, dict[str, str]]:
    locales: dict[str, dict[str, str]] = {}
    for path in sorted(_LOCALES_DIR.glob("*.json")):
        lang = path.stem
        with path.open(encoding="utf-8") as f:
            locales[lang] = json.load(f)
    return locales


TEXTS: dict[str, dict[str, str]] = _load_locales()


def apply_premium_emojis(text: str) -> str:
    """Replace plain Unicode emojis with Telegram Premium custom emoji tags.

    Source of truth: EMOJI_TO_ID in settings.py.
    Idempotent: emojis already inside a <tg-emoji> tag are not re-wrapped.
    Add new mappings to settings.EMOJI_TO_ID — no other file changes needed.
    """
    # Split on existing tg-emoji tags so we never double-wrap already-injected text
    parts = re.split(r"(<tg-emoji[^>]*>.*?</tg-emoji>)", text, flags=re.DOTALL)
    result = []
    for part in parts:
        if part.startswith("<tg-emoji"):
            result.append(part)
        else:
            for char, eid in EMOJI_TO_ID.items():
                if char in part:
                    part = part.replace(char, f"<tg-emoji emoji-id='{eid}'>{char}</tg-emoji>")
            result.append(part)
    return "".join(result)


def get_text(key: str, lang: str = _DEFAULT_LANG, **kwargs: object) -> str:
    lang_texts = TEXTS.get(lang, TEXTS[_DEFAULT_LANG])
    # Fallback cascade: Target Lang -> Default Lang -> Slug
    text: str = lang_texts.get(key) or TEXTS[_DEFAULT_LANG].get(key) or key
    
    if kwargs:
        try:
            text = text.format(**kwargs)
        except Exception:
            # If formatting fails (e.g. missing placeholder in translation), fallback to slug
            text = key
            
    return apply_premium_emojis(text)


def get_progress_bar(percent: int, length: int = 10) -> str:
    filled = int(length * percent // 100)
    return "▓" * filled + "░" * (length - filled)


def strip_html(text: str) -> str:
    return re.sub("<[^<]+?>", "", text)
