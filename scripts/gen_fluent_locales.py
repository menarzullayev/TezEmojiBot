"""Generate Fluent (.ftl) locale files from the JSON locales.

Usage:
    python scripts/gen_fluent_locales.py uz            -> locales/fluent/uz/uz.ftl
    python scripts/gen_fluent_locales.py ru --draft    -> locales/fluent/ru/ru.draft.ftl
    python scripts/gen_fluent_locales.py en --draft    -> locales/fluent/en/en.draft.ftl

uz is parity-gated; ru and en drafts await owner review.

The JSON files stay the runtime source for now. tests/unit/test_fluent_parity.py fails when
uz.ftl and uz.json disagree, so a JSON edit must be followed by a regeneration.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PLACEHOLDER = re.compile(r"\{(\w+)\}")
# A line that starts with one of these would be read as a variant, attribute or select syntax.
SPECIAL_START = {".": '{"."}', "[": '{"["}', "*": '{"*"}'}

DRAFT_HEADER = (
    "# DRAFT - owner review required.\n"
    "# Generated from locales/{lang}.json. Not loaded at runtime; parity is not enforced.\n\n"
)
UZ_HEADER = (
    "# uz: generated from locales/uz.json by scripts/gen_fluent_locales.py.\n"
    "# tests/unit/test_fluent_parity.py enforces that the message set and the output match.\n\n"
)


def _text_to_fluent(text: str) -> str:
    """Escape one line of plain text for Fluent. Placeholders become { $name }."""
    out = []
    pos = 0
    for match in PLACEHOLDER.finditer(text):
        out.append(_plain(text[pos : match.start()]))
        out.append("{ $" + match.group(1) + " }")
        pos = match.end()
    out.append(_plain(text[pos:]))
    return "".join(out)


def _plain(chunk: str) -> str:
    """Literal text. Leading/trailing spaces go in string placeables (Fluent trims them)."""
    if not chunk:
        return ""
    if not chunk.strip(" "):
        return '{" "}' * len(chunk)  # spaces only: emit each once
    lead = len(chunk) - len(chunk.lstrip(" "))
    trail = len(chunk) - len(chunk.rstrip(" "))
    core = chunk[lead : len(chunk) - trail]
    body = core
    if core[:1] in SPECIAL_START and lead == 0:
        body = SPECIAL_START[core[0]] + core[1:]
    prefix = '{" "}' * lead
    suffix = '{" "}' * trail
    return prefix + body + suffix


def _message(key: str, value: str) -> str:
    lines = value.split("\n")
    if len(lines) == 1:
        return f"{key} = {_text_to_fluent(value)}\n"
    # Multi-line: the pattern starts on the next line, indented.
    rendered = []
    for line in lines:
        text = _text_to_fluent(line)
        rendered.append(f"    {text}" if text else "    ")
    return f"{key} =\n" + "\n".join(rendered) + "\n"


def generate(lang: str, draft: bool) -> Path:
    data: dict[str, str] = json.loads((ROOT / "locales" / f"{lang}.json").read_text("utf-8"))
    header = (DRAFT_HEADER.format(lang=lang)) if draft else UZ_HEADER
    body = "".join(_message(k, v) for k, v in data.items())
    target_dir = ROOT / "locales" / "fluent" / lang
    target_dir.mkdir(parents=True, exist_ok=True)
    target = target_dir / (f"{lang}.draft.ftl" if draft else f"{lang}.ftl")
    target.write_text(header + body, encoding="utf-8", newline="\n")
    return target


def main(argv: list[str]) -> int:
    if not argv or argv[0] not in {"uz", "ru", "en"}:
        sys.stdout.write(__doc__ or "")
        return 2
    lang = argv[0]
    draft = "--draft" in argv[1:]
    if lang == "uz" and draft:
        sys.stdout.write("uz is parity-gated and is never a draft" + chr(10))
        return 2
    sys.stdout.write(f"{generate(lang, draft)}" + chr(10))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
