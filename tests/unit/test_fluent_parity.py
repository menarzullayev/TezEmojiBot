"""Fluent uz bundle must match locales/uz.json: same messages, same output (Fluent parity)."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest
from fluent.syntax import FluentParser
from fluent.syntax import ast as fast

from tezemoji.modules.shared.fluent_texts import load_fluent_bundle

ROOT = Path(__file__).resolve().parents[2]
UZ_JSON = json.loads((ROOT / "locales" / "uz.json").read_text(encoding="utf-8"))
UZ_FTL = (ROOT / "locales" / "fluent" / "uz" / "uz.ftl").read_text(encoding="utf-8")
PLACEHOLDER = re.compile(r"\{(\w+)\}")


def _entries(source: str) -> list[fast.BaseNode]:
    return list(FluentParser().parse(source).body)


def test_uz_ftl_has_no_syntax_errors() -> None:
    junk = [e for e in _entries(UZ_FTL) if isinstance(e, fast.Junk)]
    assert junk == []


def test_uz_ftl_message_ids_match_json_keys() -> None:
    ids = {e.id.name for e in _entries(UZ_FTL) if isinstance(e, fast.Message)}
    assert ids == set(UZ_JSON)


@pytest.mark.parametrize("key", sorted(UZ_JSON))
def test_uz_fluent_output_equals_json_output(key: str) -> None:
    bundle = load_fluent_bundle("uz")
    value = UZ_JSON[key]
    args = {name: f"<{name}>" for name in PLACEHOLDER.findall(value)}
    expected = value.format(**args) if args else value
    message = bundle.get_message(key)
    assert message.value is not None
    rendered, errors = bundle.format_pattern(message.value, args)
    assert errors == []
    assert rendered == expected


def test_missing_placeholder_argument_is_reported() -> None:
    """Negative: a message that needs arguments reports an error when one is missing."""
    bundle = load_fluent_bundle("uz")
    message = bundle.get_message("limit_reached")
    assert message.value is not None
    _, errors = bundle.format_pattern(message.value, {"used": 3})  # "limit" missing
    assert errors


@pytest.mark.parametrize("lang", ["ru", "en"])
def test_drafts_parse_cleanly_and_are_marked(lang: str) -> None:
    path = ROOT / "locales" / "fluent" / lang / f"{lang}.draft.ftl"
    source = path.read_text(encoding="utf-8")
    assert "DRAFT - owner review required" in source
    assert [e for e in _entries(source) if isinstance(e, fast.Junk)] == []
