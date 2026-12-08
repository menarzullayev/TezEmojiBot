from __future__ import annotations

"""Smoke tests — verify every VSA module slice can be imported cleanly.

These tests have no runtime logic: they simply import the slice __init__.py
and assert the advertised symbols are present. A missing export or circular
import will cause collection failure, which counts as a test failure.
"""

import importlib

import pytest

_SLICE_SYMBOLS: list[tuple[str, list[str]]] = [
    (
        "tezemoji.modules.admin.domain",
        ["User", "UserBanned", "UserUnbanned", "DomainError", "UserBannedError"],
    ),
    (
        "tezemoji.modules.admin.infrastructure",
        ["UserRepositoryAdapter", "AuditRepositoryAdapter", "IUserRepository", "IAuditRepository"],
    ),
    (
        "tezemoji.modules.users.domain",
        [
            "User",
            "UserRegistered",
            "ReferralMilestoneReached",
            "StickerConverted",
            "DailyLimitExceeded",
            "DomainError",
            "DailyLimitExceededError",
            "UserBannedError",
            "Language",
            "SupportedFormat",
            "RenderQuality",
        ],
    ),
    (
        "tezemoji.modules.users.infrastructure",
        [
            "UserRepositoryAdapter",
            "PremiumRepositoryAdapter",
            "IUserRepository",
            "IPremiumRepository",
        ],
    ),
    (
        "tezemoji.modules.premium.domain",
        [
            "Subscription",
            "PremiumActivated",
            "PremiumRevoked",
            "PromoRedeemed",
            "InvalidSubscriptionPlanError",
            "InvalidPromoCodeError",
            "SubscriptionPlan",
            "PromoCode",
        ],
    ),
    (
        "tezemoji.modules.premium.infrastructure",
        ["PremiumRepositoryAdapter", "IPremiumRepository"],
    ),
    (
        "tezemoji.modules.processing.domain",
        ["StickerConverted", "InvalidFormatError", "SupportedFormat", "RenderQuality"],
    ),
    (
        "tezemoji.modules.processing.infrastructure",
        ["ITaskQueue", "CeleryTaskQueueAdapter", "clean_temp_on_startup"],
    ),
]


@pytest.mark.parametrize("module_path,symbols", _SLICE_SYMBOLS)
def test_slice_importable_and_exports_symbols(module_path: str, symbols: list[str]) -> None:
    mod = importlib.import_module(module_path)
    missing = [s for s in symbols if not hasattr(mod, s)]
    assert not missing, f"{module_path} is missing exports: {missing}"
