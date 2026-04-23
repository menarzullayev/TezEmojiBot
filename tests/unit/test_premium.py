from __future__ import annotations

from tezemoji.presentation.bot.handlers.premium import _is_command_text


def test_is_command_text_detects_bot_commands():
    assert _is_command_text("/stats") is True
    assert _is_command_text("   /invite") is True


def test_is_command_text_ignores_regular_promo_codes():
    assert _is_command_text("TEZ-ABC123") is False
    assert _is_command_text("  TEZ-ABC123  ") is False
    assert _is_command_text("") is False
    assert _is_command_text(None) is False
