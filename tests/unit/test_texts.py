from __future__ import annotations

"""Tests for utils/texts.py — get_text, get_progress_bar, strip_html, coverage of all langs."""
import pytest

from tezemoji.modules.shared.texts import TEXTS, get_progress_bar, get_text, strip_html

LANGS = ["uz", "ru", "en"]

# ─── strip_html ───────────────────────────────────────────────────────────────


def test_strip_html_removes_tags():
    assert strip_html("<b>bold</b>") == "bold"


def test_strip_html_nested():
    assert strip_html("<b><i>text</i></b>") == "text"


def test_strip_html_no_tags():
    assert strip_html("plain text") == "plain text"


def test_strip_html_tg_emoji_tag():
    raw = "<tg-emoji emoji-id='123'>👋</tg-emoji> Hello"
    assert strip_html(raw) == "👋 Hello"


def test_strip_html_preserves_content():
    assert strip_html("<code>some_value</code>") == "some_value"


# ─── get_text ─────────────────────────────────────────────────────────────────


def test_get_text_returns_string():
    result = get_text("welcome", "uz", bot_username="@TestBot", name="TestUser")
    assert isinstance(result, str)
    assert "@TestBot" in result


def test_get_text_unknown_lang_falls_back_to_uz():
    uz_result = get_text("done", "uz")
    unknown_result = get_text("done", "xx")
    assert uz_result == unknown_result


def test_get_text_unknown_key_returns_key():
    result = get_text("nonexistent_key_xyz", "uz")
    assert result == "nonexistent_key_xyz"


def test_get_text_format_substitution():
    result = get_text("limit_reached", "uz", used=7, limit=10)
    assert "7" in result
    assert "10" in result


def test_get_text_premium_activated_days():
    result = get_text("premium_activated", "uz", days=30)
    assert "30" in result


def test_get_text_free_line_substitution():
    result = get_text("free_line", "uz", used=3, limit=10)
    assert "3" in result
    assert "10" in result


def test_get_text_processing_format_substitution():
    result = get_text("processing", "uz", progress_bar="▓▓▓░░", percent=30)
    assert "▓▓▓░░" in result
    assert "30" in result


# ─── Key coverage across all langs ───────────────────────────────────────────

REQUIRED_KEYS = [
    "welcome",
    "help",
    "select_lang",
    "lang_updated",
    "select_format",
    "processing",
    "done",
    "error",
    "error_timeout",
    "cancelled",
    "limit_reached",
    "upgrade_prompt",
    "premium_plans",
    "premium_desc",
    "premium_activated",
    "premium_status",
    "premium_line",
    "free_line",
    "stats_user",
]


@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize("key", REQUIRED_KEYS)
def test_all_langs_have_required_key(lang, key):
    assert key in TEXTS[lang], f"Key '{key}' missing in lang '{lang}'"


@pytest.mark.parametrize("lang", LANGS)
def test_limit_reached_has_placeholders(lang):
    text = TEXTS[lang]["limit_reached"]
    assert "{used}" in text
    assert "{limit}" in text


@pytest.mark.parametrize("lang", LANGS)
def test_premium_activated_has_days_placeholder(lang):
    assert "{days}" in TEXTS[lang]["premium_activated"]


@pytest.mark.parametrize("lang", LANGS)
def test_premium_status_has_expires_placeholder(lang):
    assert "{expires}" in TEXTS[lang]["premium_status"]


@pytest.mark.parametrize("lang", LANGS)
def test_stats_user_has_subscription_placeholder(lang):
    assert "{subscription}" in TEXTS[lang]["stats_user"]


@pytest.mark.parametrize("lang", LANGS)
def test_free_line_has_used_and_limit(lang):
    assert "{used}" in TEXTS[lang]["free_line"]
    assert "{limit}" in TEXTS[lang]["free_line"]


# ─── get_progress_bar ────────────────────────────────────────────────────────


def test_progress_bar_0_percent():
    bar = get_progress_bar(0)
    assert bar == "░" * 10


def test_progress_bar_100_percent():
    bar = get_progress_bar(100)
    assert bar == "▓" * 10


def test_progress_bar_50_percent():
    bar = get_progress_bar(50)
    assert bar == "▓" * 5 + "░" * 5


def test_progress_bar_custom_length():
    bar = get_progress_bar(50, length=20)
    assert len(bar) == 20
    assert bar.count("▓") == 10


def test_progress_bar_total_length_correct():
    for pct in [0, 10, 33, 50, 75, 99, 100]:
        bar = get_progress_bar(pct, length=10)
        assert len(bar) == 10, f"Wrong length at {pct}%"


def test_progress_bar_only_valid_chars():
    bar = get_progress_bar(60)
    assert all(c in "▓░" for c in bar)
