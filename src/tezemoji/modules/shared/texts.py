from __future__ import annotations

import json
import re
from pathlib import Path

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


def get_text(key: str, lang: str = _DEFAULT_LANG, **kwargs: object) -> str:
    lang_texts = TEXTS.get(lang, TEXTS[_DEFAULT_LANG])
    text: str = lang_texts.get(key, TEXTS[_DEFAULT_LANG].get(key, key)) or key
    if kwargs:
        return text.format(**kwargs)
    return text


def get_progress_bar(percent: int, length: int = 10) -> str:
    filled = int(length * percent // 100)
    return "▓" * filled + "░" * (length - filled)


def strip_html(text: str) -> str:
    return re.sub("<[^<]+?>", "", text)
