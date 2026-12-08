from __future__ import annotations

"""Domain layer unit tests — pure, no DB/Redis needed."""

import datetime

import pytest

from tezemoji.domain.entities.subscription import Subscription
from tezemoji.domain.entities.user import DAILY_FREE_LIMIT, User
from tezemoji.domain.events import UserBanned, UserRegistered, UserUnbanned
from tezemoji.domain.exceptions import (
    DailyLimitExceededError,
    InvalidFormatError,
    InvalidLanguageError,
    InvalidPromoCodeError,
    InvalidSubscriptionPlanError,
    UserBannedError,
)
from tezemoji.domain.value_objects import (
    Language,
    PromoCode,
    RenderQuality,
    SubscriptionPlan,
    SupportedFormat,
)

# ── Language ─────────────────────────────────────────────────────────────────


class TestLanguage:
    def test_valid_codes(self):
        assert Language.from_code("uz") == Language.UZ
        assert Language.from_code("RU") == Language.RU
        assert Language.from_code("EN") == Language.EN
        assert Language.from_code("tr") == Language.TR

    def test_invalid_code_raises(self):
        with pytest.raises(InvalidLanguageError):
            Language.from_code("jp")

    def test_default_is_uz(self):
        assert Language.default() == Language.UZ


# ── SupportedFormat ──────────────────────────────────────────────────────────


class TestSupportedFormat:
    def test_animated_formats(self):
        for fmt in ["gif", "mp4", "apng", "webp"]:
            assert SupportedFormat.from_str(fmt).is_animated()

    def test_non_animated_formats(self):
        assert not SupportedFormat.from_str("png").is_animated()

    def test_invalid_format_raises(self):
        with pytest.raises(InvalidFormatError):
            SupportedFormat.from_str("bmp")

    def test_emoji_extension(self):
        assert SupportedFormat.EMOJI.file_extension() == "png"

    def test_tgs_extension(self):
        assert SupportedFormat.TGS.file_extension() == "tgs"


# ── SubscriptionPlan ─────────────────────────────────────────────────────────


class TestSubscriptionPlan:
    def test_known_plans(self):
        plan = SubscriptionPlan.from_key("monthly")
        assert plan.days == 30
        assert plan.stars == 99

    def test_unknown_plan_raises(self):
        with pytest.raises(InvalidSubscriptionPlanError):
            SubscriptionPlan.from_key("biannual")

    def test_invoice_payload_roundtrip(self):
        plan = SubscriptionPlan.from_key("yearly")
        payload = plan.invoice_payload(42)
        parsed_plan, user_id = SubscriptionPlan.parse_payload(payload)
        assert parsed_plan.key == "yearly"
        assert user_id == 42

    def test_invalid_payload_raises(self):
        with pytest.raises(InvalidSubscriptionPlanError):
            SubscriptionPlan.parse_payload("garbage")


# ── PromoCode ────────────────────────────────────────────────────────────────


class TestPromoCode:
    def test_valid_code_normalized(self):
        promo = PromoCode.from_input("tez-abc123")
        assert str(promo) == "TEZ-ABC123"

    def test_already_uppercase(self):
        promo = PromoCode.from_input("TEZ-XYZ789")
        assert str(promo) == "TEZ-XYZ789"

    def test_invalid_pattern_raises(self):
        for bad in ["invalid", "TES-ABC123", "TEZ-AB12", "TEZ-ABCDEFG"]:
            with pytest.raises(InvalidPromoCodeError):
                PromoCode.from_input(bad)


# ── RenderQuality ─────────────────────────────────────────────────────────────


class TestRenderQuality:
    def test_pixel_sizes(self):
        assert RenderQuality.LOW.pixel_size() == 256
        assert RenderQuality.MEDIUM.pixel_size() == 512
        assert RenderQuality.HIGH.pixel_size() == 1024

    def test_from_invalid_falls_back_to_medium(self):
        assert RenderQuality.from_str("ultra") == RenderQuality.MEDIUM

    def test_default(self):
        assert RenderQuality.default() == RenderQuality.MEDIUM


# ── User entity ───────────────────────────────────────────────────────────────


def _make_user(
    daily_used: int = 0,
    is_premium: bool = False,
    is_banned: bool = False,
    referral_count: int = 0,
) -> User:
    return User(
        user_id=100,
        lang=Language.UZ,
        preferred_format=None,
        quality=RenderQuality.MEDIUM,
        is_premium=is_premium,
        is_banned=is_banned,
        referral_count=referral_count,
        daily_used=daily_used,
    )


class TestUserEntity:
    def test_can_download_within_limit(self):
        user = _make_user(daily_used=5)
        assert user.can_download()

    def test_cannot_download_at_limit(self):
        user = _make_user(daily_used=DAILY_FREE_LIMIT)
        assert not user.can_download()

    def test_premium_user_always_can_download(self):
        user = _make_user(daily_used=DAILY_FREE_LIMIT + 100, is_premium=True)
        assert user.can_download()

    def test_assert_can_download_raises(self):
        user = _make_user(daily_used=DAILY_FREE_LIMIT)
        with pytest.raises(DailyLimitExceededError) as exc:
            user.assert_can_download()
        assert exc.value.used == DAILY_FREE_LIMIT

    def test_banned_user_cannot_download(self):
        user = _make_user(is_banned=True)
        assert not user.can_download()
        with pytest.raises(UserBannedError):
            user.assert_not_banned()

    def test_record_download_increments(self):
        user = _make_user(daily_used=3)
        user.record_download()
        assert user.daily_used == 4

    def test_ban_emits_event(self):
        user = _make_user()
        user.ban(banned_by=1, reason="spam")
        events = user.collect_events()
        assert len(events) == 1
        assert isinstance(events[0], UserBanned)
        assert events[0].reason == "spam"

    def test_unban_emits_event(self):
        user = _make_user(is_banned=True)
        user.unban(unbanned_by=1)
        events = user.collect_events()
        assert isinstance(events[0], UserUnbanned)

    def test_collect_events_clears_list(self):
        user = _make_user()
        user.ban(banned_by=1, reason="test")
        user.collect_events()
        assert user.collect_events() == []

    def test_referral_milestone_10(self):
        user = _make_user(referral_count=10)
        assert user.referral_milestone_reached()

    def test_referral_no_milestone(self):
        user = _make_user(referral_count=9)
        assert not user.referral_milestone_reached()

    def test_register_factory_emits_event(self):
        user = User.register(user_id=42, referrer_id=7)
        events = user.collect_events()
        assert isinstance(events[0], UserRegistered)
        assert events[0].referrer_id == 7


# ── Subscription entity ───────────────────────────────────────────────────────


class TestSubscription:
    def test_inactive_is_not_valid(self):
        sub = Subscription.inactive(1)
        assert not sub.is_valid()

    def test_future_expiry_is_valid(self):
        future = datetime.datetime.now() + datetime.timedelta(days=10)
        sub = Subscription(user_id=1, is_active=True, expires_at=future)
        assert sub.is_valid()

    def test_past_expiry_is_expired(self):
        past = datetime.datetime.now() - datetime.timedelta(days=1)
        sub = Subscription(user_id=1, is_active=True, expires_at=past)
        assert sub.is_expired()
        assert not sub.is_valid()

    def test_extend_from_future_expiry(self):
        future = datetime.datetime.now() + datetime.timedelta(days=5)
        sub = Subscription(user_id=1, is_active=True, expires_at=future)
        plan = SubscriptionPlan.from_key("monthly")
        new_expiry = sub.extend(plan)
        expected = future + datetime.timedelta(days=30)
        delta = abs((new_expiry - expected).total_seconds())
        assert delta < 1

    def test_extend_from_expired_uses_now(self):
        past = datetime.datetime.now() - datetime.timedelta(days=2)
        sub = Subscription(user_id=1, is_active=True, expires_at=past)
        plan = SubscriptionPlan.from_key("monthly")
        new_expiry = sub.extend(plan)
        expected = datetime.datetime.now() + datetime.timedelta(days=30)
        delta = abs((new_expiry - expected).total_seconds())
        assert delta < 2
