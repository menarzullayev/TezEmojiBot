from __future__ import annotations

"""Unit tests for admin_service pure/sync functions.

These functions have no I/O dependencies — they just transform data — so they
are easy to test directly without mocking.
"""
from unittest.mock import patch

from tezemoji.modules.admin.application.admin_service import (
    build_admin_error,
    build_broadcast_prompt,
    build_broadcast_result,
    build_errors_text,
    format_uptime,
    generate_promo_code,
    is_admin,
    parse_broadcast_text,
    parse_gen_promo,
    parse_give_premium,
)

# ─── is_admin ─────────────────────────────────────────────────────────────────

def test_is_admin_returns_true_for_configured_admin():
    with patch("tezemoji.modules.admin.application.admin_service.config") as mock_cfg:
        mock_cfg.ADMIN_IDS = [111, 222]
        assert is_admin(111) is True
        assert is_admin(222) is True


def test_is_admin_returns_false_for_unknown_user():
    with patch("tezemoji.modules.admin.application.admin_service.config") as mock_cfg:
        mock_cfg.ADMIN_IDS = [111]
        assert is_admin(999) is False


def test_is_admin_empty_admin_list_always_false():
    with patch("tezemoji.modules.admin.application.admin_service.config") as mock_cfg:
        mock_cfg.ADMIN_IDS = []
        assert is_admin(0) is False


# ─── format_uptime ────────────────────────────────────────────────────────────

def test_format_uptime_minutes_only():
    result = format_uptime(150)  # 2m30s
    assert "2" in result
    assert "d" in result  # dakika


def test_format_uptime_hours_and_minutes():
    result = format_uptime(3700)  # 1h 1m
    assert "1s" in result  # soat
    assert "d" in result


def test_format_uptime_days_hours_minutes():
    result = format_uptime(90061)  # 1d 1h 1m
    assert "1k" in result  # kun
    assert "1s" in result
    assert "1d" in result


def test_format_uptime_zero():
    result = format_uptime(0)
    assert "0d" in result


# ─── parse_give_premium ───────────────────────────────────────────────────────

def test_parse_give_premium_valid_args():
    result = parse_give_premium("/givepremium 123456 1")
    assert result["ok"] is True
    assert result["user_id"] == 123456
    assert result["months"] == 1
    assert result["days"] == 30


def test_parse_give_premium_valid_3_months():
    result = parse_give_premium("/givepremium 777 3")
    assert result["ok"] is True
    assert result["months"] == 3
    assert result["days"] == 90


def test_parse_give_premium_missing_args():
    result = parse_give_premium("/givepremium")
    assert result["ok"] is False
    assert "user_id" not in result


def test_parse_give_premium_only_one_arg():
    result = parse_give_premium("/givepremium 123456")
    assert result["ok"] is False


def test_parse_give_premium_non_integer_user_id():
    result = parse_give_premium("/givepremium abc 1")
    assert result["ok"] is False


def test_parse_give_premium_invalid_months():
    result = parse_give_premium("/givepremium 123 5")  # 5 is not in VALID_MONTHS
    assert result["ok"] is False


def test_parse_give_premium_none_text():
    result = parse_give_premium(None)
    assert result["ok"] is False


# ─── parse_gen_promo ──────────────────────────────────────────────────────────

def test_parse_gen_promo_months_only():
    result = parse_gen_promo("/genpromo 1")
    assert result["ok"] is True
    assert result["months"] == 1
    assert result["max_uses"] == 1
    assert result["valid_days"] is None


def test_parse_gen_promo_all_args():
    result = parse_gen_promo("/genpromo 3 10 30")
    assert result["ok"] is True
    assert result["months"] == 3
    assert result["max_uses"] == 10
    assert result["valid_days"] == 30


def test_parse_gen_promo_no_args():
    result = parse_gen_promo("/genpromo")
    assert result["ok"] is False


def test_parse_gen_promo_invalid_months():
    result = parse_gen_promo("/genpromo 5")  # 5 not in VALID_MONTHS
    assert result["ok"] is False


def test_parse_gen_promo_non_integer_args():
    result = parse_gen_promo("/genpromo abc")
    assert result["ok"] is False


def test_parse_gen_promo_none_text():
    result = parse_gen_promo(None)
    assert result["ok"] is False


# ─── generate_promo_code ──────────────────────────────────────────────────────

def test_generate_promo_code_starts_with_prefix():
    code = generate_promo_code()
    assert code.startswith("TEZ-")


def test_generate_promo_code_has_correct_length():
    code = generate_promo_code()
    assert len(code) == 10  # "TEZ-" (4) + 6 random chars


def test_generate_promo_code_is_uppercase():
    code = generate_promo_code()
    assert code == code.upper()


def test_generate_promo_code_is_unique():
    codes = {generate_promo_code() for _ in range(50)}
    # With 36^6 ≈ 2.1B possibilities, 50 draws should all be unique
    assert len(codes) == 50


# ─── parse_broadcast_text ─────────────────────────────────────────────────────

def test_parse_broadcast_text_extracts_message():
    result = parse_broadcast_text("/broadcast Hello everyone!")
    assert result == "Hello everyone!"


def test_parse_broadcast_text_empty():
    result = parse_broadcast_text("/broadcast")
    assert result == ""


def test_parse_broadcast_text_none():
    result = parse_broadcast_text(None)
    assert result == ""


# ─── build_broadcast_prompt / result ─────────────────────────────────────────

def test_build_broadcast_prompt_contains_total():
    result = build_broadcast_prompt(150)
    assert "150" in result


def test_build_broadcast_result_contains_all_counts():
    result = build_broadcast_result(success_count=90, failed_count=10, total_users=100)
    assert "90" in result
    assert "10" in result
    assert "100" in result


# ─── build_errors_text ───────────────────────────────────────────────────────

def test_build_errors_text_empty_list():
    result = build_errors_text([])
    assert "bo'sh" in result or "empty" in result.lower() or len(result) > 0


def test_build_errors_text_single_error():
    errors = [{"time": "12:00", "module": "tasks", "function": "run",
               "line": 42, "message": "connection refused"}]
    result = build_errors_text(errors)
    assert "connection refused" in result
    assert "tasks" in result


def test_build_errors_text_truncates_long_message():
    long_msg = "x" * 300
    errors = [{"time": "12:00", "module": "m", "function": "f",
               "line": 1, "message": long_msg}]
    result = build_errors_text(errors)
    # Message is truncated to 200 chars in the template
    assert "x" * 201 not in result


# ─── build_admin_error ────────────────────────────────────────────────────────

def test_build_admin_error_prepends_icon():
    result = build_admin_error("Something went wrong")
    assert "Something went wrong" in result
    assert len(result) > len("Something went wrong")
