from __future__ import annotations
import os
import pytest
from unittest.mock import MagicMock, patch
from tezemoji.modules.processing.application.processing_service import (
    build_reselect_keyboard,
    format_size,
    resolve_output_formats
)
from tezemoji.modules.users.application.user_service import (
    language_keyboard,
    onboarding_keyboard,
    ghost_keyboard
)

def test_format_size(tmp_path):
    f = tmp_path / "test.txt"
    f.write_text("hello")
    assert format_size(str(f)) == "5 B"
    
    f.write_text("x" * 2000)
    assert format_size(str(f)) == "1 KB"
    
    f.write_text("y" * (2 * 1024 * 1024))
    assert format_size(str(f)) == "2.0 MB"
    
    assert format_size("/non/existent") == ""

def test_resolve_output_formats():
    assert resolve_output_formats("tgs", "zip") == ["zip"]
    assert resolve_output_formats("tgs", "all") == ["zip", "tgs", "gif", "mp4", "webp", "png", "apng", "emoji"]
    assert resolve_output_formats("webm", "all") == ["zip", "gif", "mp4", "webp", "png", "apng", "emoji"]
    assert resolve_output_formats("static_webp", "all") == ["png", "webp", "zip", "emoji"]

def test_build_reselect_keyboard():
    # Basic smoke test for keyboard building
    kb = build_reselect_keyboard("sid", "uz", "tgs", "setname")
    assert kb.inline_keyboard
    # Check if pack button exists
    assert any("pack_preview" in b.callback_data for row in kb.inline_keyboard for b in row)
    
    kb2 = build_reselect_keyboard("sid", "en", "static_webp", None)
    assert kb2.inline_keyboard
    # Check if TGS is NOT in static webp keyboard
    assert not any("fmt:tgs" in b.callback_data for row in kb2.inline_keyboard for b in row)

def test_keyboards_user_service():
    kb = language_keyboard("uz")
    assert len(kb.inline_keyboard) == 2
    assert kb.inline_keyboard[0][0].callback_data == "setlang:uz"
    
    kb2 = onboarding_keyboard("en")
    assert kb2.inline_keyboard[0][0].callback_data == "onboard:en"
    
    kb3 = ghost_keyboard("uz")
    assert len(kb3.inline_keyboard) == 1
    assert len(kb3.inline_keyboard[0]) == 2
