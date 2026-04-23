from __future__ import annotations

"""Property-based validation tests for premium emoji configuration.

These tests verify structural invariants of the PREMIUM_EMOJIS dictionary
and the get_emoji() helper — catching misconfiguration before it reaches
production (broken HTML, duplicate IDs, missing required keys).
"""
import re

from tezemoji.config.settings import PREMIUM_EMOJIS, get_emoji

# ─── Required emoji keys ─────────────────────────────────────────────────────

REQUIRED_KEYS = {
    # Used in premium handler / keyboard buttons
    "STAR", "GIFT",
    # Used in admin dashboard / ping
    "STATS", "USER", "ROCKET", "ERROR", "CHECK",
    "PING", "UPTIME", "PYTHON", "RAM", "CPU", "TEMP",
    # Used in broadcast prompt / results
    "WAIT",
    # Language flags (used in set-lang keyboard)
    "RU", "UZ", "US",
}


def test_all_required_emoji_keys_are_present():
    """Every key consumed by the bot code must exist in PREMIUM_EMOJIS."""
    missing = REQUIRED_KEYS - set(PREMIUM_EMOJIS.keys())
    assert not missing, f"Missing required emoji keys: {missing}"


# ─── Value type and format ────────────────────────────────────────────────────

def test_all_emoji_ids_are_non_empty_strings():
    """Every PREMIUM_EMOJIS value must be a non-empty string."""
    for key, value in PREMIUM_EMOJIS.items():
        assert isinstance(value, str) and value.strip(), (
            f"PREMIUM_EMOJIS[{key!r}] is empty or not a string: {value!r}"
        )


def test_all_emoji_ids_are_numeric():
    """Telegram custom emoji IDs are purely numeric strings.
    Any non-numeric value would silently produce a broken <tg-emoji> tag."""
    non_numeric = {k: v for k, v in PREMIUM_EMOJIS.items() if not v.isdigit()}
    assert not non_numeric, (
        f"Non-numeric emoji IDs found (Telegram requires all-digit IDs): {non_numeric}"
    )


def test_all_emoji_ids_have_reasonable_length():
    """Telegram custom emoji IDs are typically 18-20 digits long.
    Shorter values are likely truncated; longer are clearly wrong."""
    bad_length = {
        k: v for k, v in PREMIUM_EMOJIS.items()
        if not (15 <= len(v) <= 22)
    }
    assert not bad_length, (
        f"Emoji IDs with unexpected length (expected 15-22 digits): {bad_length}"
    )


def test_no_duplicate_emoji_ids():
    """Each Telegram emoji ID must appear at most once.
    Duplicates indicate copy-paste errors and are wasteful/confusing."""
    seen: dict[str, str] = {}
    duplicates: dict[str, list[str]] = {}
    for key, value in PREMIUM_EMOJIS.items():
        if value in seen:
            duplicates.setdefault(value, [seen[value]]).append(key)
        else:
            seen[value] = key
    assert not duplicates, f"Duplicate emoji IDs found: {duplicates}"


def test_emoji_dict_has_minimum_expected_entries():
    """PREMIUM_EMOJIS must have at least 20 entries to cover all UI elements."""
    assert len(PREMIUM_EMOJIS) >= 20, (
        f"Expected at least 20 emoji entries, got {len(PREMIUM_EMOJIS)}"
    )


# ─── get_emoji() HTML structure ──────────────────────────────────────────────

def test_get_emoji_known_key_returns_tg_emoji_tag():
    """get_emoji() for a known key must return a valid <tg-emoji> HTML element."""
    result = get_emoji("STAR", "⭐")
    # Must contain the custom emoji opening tag
    assert result.startswith('<tg-emoji emoji-id="'), f"Expected <tg-emoji ...> tag, got: {result!r}"
    assert result.endswith('">' + "⭐" + "</tg-emoji>") or "</tg-emoji>" in result
    assert 'emoji-id="' in result
    # Embedded ID must be the numeric value for STAR
    match = re.search(r'emoji-id="(\d+)"', result)
    assert match, f"No numeric emoji-id found in: {result!r}"
    assert match.group(1) == PREMIUM_EMOJIS["STAR"]


def test_get_emoji_unknown_key_returns_fallback():
    """get_emoji() for an unknown key must return the plain fallback string."""
    result = get_emoji("NONEXISTENT_KEY_XYZ", "🔥")
    assert result == "🔥"
    assert "<tg-emoji" not in result


def test_get_emoji_html_is_well_formed():
    """The generated <tg-emoji> HTML must be parseable (no unclosed tags)."""
    for key, emoji_id in list(PREMIUM_EMOJIS.items())[:5]:
        result = get_emoji(key, "X")
        assert result.startswith("<tg-emoji"), f"[{key}] missing opening tag"
        assert result.endswith("</tg-emoji>"), f"[{key}] missing closing tag"
        # emoji-id attribute must contain the correct ID
        assert f'emoji-id="{emoji_id}"' in result, (
            f"[{key}] wrong emoji-id in HTML: {result!r}"
        )


def test_get_emoji_fallback_is_embedded_in_tag():
    """The fallback text must appear inside the <tg-emoji> tag body.
    This lets Telegram clients that don't support custom emoji show the fallback."""
    result = get_emoji("CHECK", "✅")
    # Structure: <tg-emoji emoji-id="...">✅</tg-emoji>
    assert ">✅<" in result, f"Fallback text not embedded in tag body: {result!r}"


def test_get_emoji_all_keys_produce_valid_tags():
    """Every key in PREMIUM_EMOJIS must produce a valid HTML tag via get_emoji()."""
    for key, emoji_id in PREMIUM_EMOJIS.items():
        result = get_emoji(key, "X")
        assert f'emoji-id="{emoji_id}"' in result, (
            f"get_emoji({key!r}) produced wrong emoji-id. Got: {result!r}"
        )
        assert result.endswith("X</tg-emoji>"), (
            f"get_emoji({key!r}) has malformed closing. Got: {result!r}"
        )


# ─── Key name conventions ─────────────────────────────────────────────────────

def test_all_emoji_keys_are_uppercase():
    """All PREMIUM_EMOJIS keys should be UPPER_CASE for consistent usage."""
    non_upper = [k for k in PREMIUM_EMOJIS if k != k.upper()]
    assert not non_upper, f"Non-uppercase keys found: {non_upper}"


def test_all_emoji_keys_are_valid_identifiers():
    """All PREMIUM_EMOJIS keys must be valid Python identifiers for safe access."""
    invalid = [k for k in PREMIUM_EMOJIS if not k.replace("_", "a").isidentifier()]
    assert not invalid, f"Invalid identifier keys found: {invalid}"
