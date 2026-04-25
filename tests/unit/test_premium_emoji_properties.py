from __future__ import annotations

"""Property-based tests for the centralized premium emoji system.

Validates EMOJI_TO_ID structure and apply_premium_emojis() injection engine.
"""
from tezemoji.config.settings import EMOJI_TO_ID
from tezemoji.modules.shared.texts import apply_premium_emojis

# ─── EMOJI_TO_ID structural invariants ───────────────────────────────────────

REQUIRED_UNICODE = {
    # Core UI emojis (locales + admin)
    "✅", "❌", "⏳", "⚠️", "💎", "⭐",
    # Language flags
    "🇺🇿", "🇷🇺", "🇬🇧", "🇺🇸", "🇹🇷",
    # Admin panel
    "📊", "🚀", "👤", "👥",
}


def test_all_required_unicode_in_emoji_to_id():
    """Every UI emoji must have a mapping in EMOJI_TO_ID."""
    missing = REQUIRED_UNICODE - set(EMOJI_TO_ID.keys())
    assert not missing, f"Missing required emoji chars: {missing}"


def test_emoji_to_id_values_are_numeric_strings():
    for char, eid in EMOJI_TO_ID.items():
        assert isinstance(eid, str) and eid.isdigit(), (
            f"EMOJI_TO_ID[{char!r}] is not a numeric string: {eid!r}"
        )


def test_emoji_to_id_values_have_reasonable_length():
    bad = {c: i for c, i in EMOJI_TO_ID.items() if not (15 <= len(i) <= 22)}
    assert not bad, f"IDs with unexpected length: {bad}"


def test_emoji_to_id_has_minimum_entries():
    assert len(EMOJI_TO_ID) >= 38, (
        f"Expected at least 38 entries, got {len(EMOJI_TO_ID)}"
    )


# ─── apply_premium_emojis() injection tests ──────────────────────────────────

def test_apply_replaces_known_emoji():
    result = apply_premium_emojis("✅ Done")
    assert "<tg-emoji" in result
    assert "✅" in result
    assert EMOJI_TO_ID["✅"] in result


def test_apply_leaves_unknown_emoji_unchanged():
    result = apply_premium_emojis("🔥 Hot stuff")
    assert "<tg-emoji" not in result
    assert "🔥" in result


def test_apply_handles_plain_text():
    result = apply_premium_emojis("no emojis here")
    assert result == "no emojis here"


def test_apply_injects_correct_id():
    for char, eid in list(EMOJI_TO_ID.items())[:5]:
        result = apply_premium_emojis(char)
        assert f"emoji-id='{eid}'" in result, (
            f"Wrong ID for {char!r}. Got: {result!r}"
        )


def test_apply_preserves_surrounding_text():
    result = apply_premium_emojis("Hello ✅ World")
    assert result.startswith("Hello ")
    assert "World" in result
    assert "<tg-emoji" in result


def test_apply_handles_multiple_emojis():
    result = apply_premium_emojis("✅ done ❌ error")
    assert result.count("<tg-emoji") == 2
    assert EMOJI_TO_ID["✅"] in result
    assert EMOJI_TO_ID["❌"] in result


def test_apply_produces_well_formed_tags():
    result = apply_premium_emojis("✅")
    assert result.startswith("<tg-emoji emoji-id='")
    assert result.endswith("</tg-emoji>")


def test_apply_double_call_is_idempotent():
    """Already-injected text must not get double-wrapped."""
    once = apply_premium_emojis("✅ Done")
    twice = apply_premium_emojis(once)
    assert once.count("<tg-emoji") == twice.count("<tg-emoji"), (
        "Double-calling apply_premium_emojis() wrapped emoji twice"
    )


# ─── EMOJI_TO_ID key format ───────────────────────────────────────────────────

def test_emoji_to_id_keys_are_unicode_chars():
    """All EMOJI_TO_ID keys must be Unicode emoji characters or FMT_ constants."""
    # Exclude technical FMT_ constants from the Unicode-only check
    long_keys = [k for k in EMOJI_TO_ID if len(k) > 3 and not k.startswith("FMT_")]
    assert not long_keys, f"Non-emoji keys found (expected Unicode chars): {long_keys}"
