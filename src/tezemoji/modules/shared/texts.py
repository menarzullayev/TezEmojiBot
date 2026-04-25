from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Dict

_LOCALES_DIR = Path(__file__).resolve().parents[4] / "locales"
_DEFAULT_LANG = "uz"

# Injected at startup via configure_emoji_map() — zero config dependency in this module
_EMOJI_TO_ID: Dict[str, str] = {}


def configure_emoji_map(emoji_map: Dict[str, str]) -> None:
    """Inject Premium emoji ID mapping at startup. Call once from bot_app.py:main()."""
    global _EMOJI_TO_ID
    _EMOJI_TO_ID = {k.replace("\ufe0f", ""): v for k, v in emoji_map.items()}


def _load_locales() -> Dict[str, Dict[str, str]]:
    locales: Dict[str, Dict[str, str]] = {}
    for path in sorted(_LOCALES_DIR.glob("*.json")):
        lang = path.stem
        with path.open(encoding="utf-8") as f:
            locales[lang] = json.load(f)
    return locales


TEXTS: Dict[str, Dict[str, str]] = _load_locales()


def apply_premium_emojis(text: str) -> str:
    """Replace plain Unicode emojis with Telegram Premium custom emoji tags.

    Source of truth: EMOJI_TO_ID in settings.py.
    Idempotent: emojis already inside a <tg-emoji> tag are not re-wrapped.
    Handles variation selectors (U+FE0F) by matching them along with the emoji.
    """
    if not text:
        return ""
        
    # Split on existing tg-emoji tags so we never double-wrap
    parts = re.split(r"(<tg-emoji[^>]*>.*?</tg-emoji>)", text, flags=re.DOTALL)
    result = []
    
    for part in parts:
        if part.startswith("<tg-emoji"):
            result.append(part)
        else:
            for char, eid in _EMOJI_TO_ID.items():
                # Match emoji followed by an optional variation selector (FE0F)
                pattern = re.escape(char) + r"\ufe0f?"
                part = re.sub(pattern, f"<tg-emoji emoji-id='{eid}'>{char}</tg-emoji>", part)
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


def get_ab_variant(user_id: int, experiment: str = "welcome") -> str:
    """Deterministic A/B variant selection based on user_id hash.

    Always returns the same variant for the same user — no flickering.
    50/50 split: 'v1' or 'v2'.
    """
    h = hashlib.md5(f"{experiment}:{user_id}".encode()).hexdigest()
    return "v1" if int(h, 16) % 2 == 0 else "v2"


def get_ab_text(key: str, user_id: int, lang: str = _DEFAULT_LANG, **kwargs: object) -> str:
    """Return A/B variant text if available, else fallback to base key.

    Looks for '{key}_v1' or '{key}_v2' in locale. If the variant key
    doesn't exist, falls back to the base '{key}' — safe for gradual rollout.
    """
    variant = get_ab_variant(user_id, experiment=key)
    variant_key = f"{key}_{variant}"
    lang_texts = TEXTS.get(lang, TEXTS[_DEFAULT_LANG])
    if variant_key in lang_texts:
        return get_text(variant_key, lang, **kwargs)
    return get_text(key, lang, **kwargs)
