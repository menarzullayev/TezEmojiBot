from __future__ import annotations

"""Adapter classes wrapping module-level repository functions.

These satisfy the IXxxRepository Protocols so the DI container can
provide real implementations or swappable mocks in tests.
"""

from typing import Any

from tezemoji.infrastructure.db.repositories import (
    ad_repository,
    analytics_repository,
    cache_repository,
)
from tezemoji.modules.admin.infrastructure import audit_repository
from tezemoji.modules.premium.infrastructure import premium_repository
from tezemoji.modules.users.infrastructure import user_repository


class UserRepositoryAdapter:
    async def upsert_user(
        self, user_id: int, username: str | None = None, first_name: str | None = None
    ) -> None:
        return await user_repository.upsert_user(user_id, username, first_name)

    async def user_exists(self, user_id: int) -> bool:
        return await user_repository.user_exists(user_id)

    async def get_user_lang(self, user_id: int) -> str:
        return await user_repository.get_user_lang(user_id)

    async def set_user_lang(self, user_id: int, lang: str) -> None:
        return await user_repository.set_user_lang(user_id, lang)

    async def get_preferred_format(self, user_id: int) -> str | None:
        return await user_repository.get_preferred_format(user_id)

    async def set_preferred_format(self, user_id: int, fmt: str | None) -> None:
        return await user_repository.set_preferred_format(user_id, fmt)

    async def log_download(
        self, user_id: int, emoji_id: str, format_name: str, file_size: int
    ) -> None:
        return await user_repository.log_download(user_id, emoji_id, format_name, file_size)

    async def get_user_history(self, user_id: int, limit: int = 10) -> list[dict[str, Any]]:
        return await user_repository.get_user_history(user_id, limit=limit)

    async def get_user_stats(self, user_id: int) -> dict[str, Any]:
        return await user_repository.get_user_stats(user_id)

    async def add_referral(self, referrer_id: int, referee_id: int) -> bool:
        return await user_repository.add_referral(referrer_id, referee_id)

    async def get_referral_count(self, user_id: int) -> int:
        return await user_repository.get_referral_count(user_id)

    async def get_all_user_ids(self) -> list[int]:
        return await user_repository.get_all_user_ids()

    async def get_all_active_user_ids(self) -> list[int]:
        return await user_repository.get_all_active_user_ids()

    async def is_banned(self, user_id: int) -> bool:
        return await user_repository.is_banned(user_id)

    async def ban_user(self, user_id: int, reason: str, banned_by: int) -> bool:
        return await user_repository.ban_user(user_id, reason, banned_by)

    async def unban_user(self, user_id: int) -> bool:
        return await user_repository.unban_user(user_id)

    async def get_full_user_profile(self, user_id: int) -> dict[str, Any] | None:
        return await user_repository.get_full_user_profile(user_id)

    async def save_file_info(
        self, unique_id: str, file_id: str, set_name: str | None = None
    ) -> None:
        return await user_repository.save_file_info(unique_id, file_id, set_name=set_name)

    async def get_file_info(self, unique_id: str) -> tuple[str | None, str | None]:
        info: tuple[str | None, str | None] = await user_repository.get_file_info(unique_id)
        return info


class PremiumRepositoryAdapter:
    async def is_premium(self, user_id: int) -> bool:
        return await premium_repository.is_premium(user_id)

    async def activate_premium(
        self, user_id: int, days: int, stars: int, charge_id: str | None = None
    ) -> None:
        return await premium_repository.activate_premium(user_id, days, stars, charge_id)

    async def revoke_premium(self, user_id: int) -> bool:
        return await premium_repository.revoke_premium(user_id)

    async def get_premium_info(self, user_id: int) -> dict[str, Any] | None:
        return await premium_repository.get_premium_info(user_id)

    async def create_promo_code(
        self, code: str, months: int, max_uses: int, valid_days: int | None, created_by: int
    ) -> None:
        return await premium_repository.create_promo_code(
            code, months, max_uses, valid_days, created_by
        )

    async def use_promo_code(self, user_id: int, code: str) -> dict[str, Any]:
        return await premium_repository.use_promo_code(user_id, code)

    async def get_active_promos(self) -> list[dict[str, Any]]:
        return await premium_repository.get_active_promos()

    async def deactivate_promo(self, code: str) -> bool:
        return await premium_repository.deactivate_promo(code)


class CacheRepositoryAdapter:
    async def get_cached_file(self, emoji_id: str, format_name: str) -> tuple[Any, str]:
        return await cache_repository.get_cached_file(emoji_id, format_name)

    async def save_cached_file(self, emoji_id: str, format_name: str, file_id: str) -> None:
        return await cache_repository.save_cached_file(emoji_id, format_name, file_id)

    async def delete_cached_file(self, emoji_id: str, format_name: str) -> None:
        return await cache_repository.delete_cached_file(emoji_id, format_name)

    async def clear_cache(self) -> None:
        return await cache_repository.clear_cache()

    async def log_cache_stat(self, stat_type: str) -> None:
        return await cache_repository.log_cache_stat(stat_type)


class AnalyticsRepositoryAdapter:
    async def log_emoji_usage(self, emoji_id: str) -> None:
        return await analytics_repository.log_emoji_usage(emoji_id)

    async def get_global_stats(self) -> dict[str, Any]:
        return await analytics_repository.get_global_stats()


class AdRepositoryAdapter:
    async def get_ad_payload(self) -> dict[str, Any] | None:
        return await ad_repository.get_ad_payload()

    async def set_ad_payload(self, payload: dict[str, Any] | None) -> None:
        return await ad_repository.set_ad_payload(payload)

    async def get_ad_interval(self) -> int:
        return await ad_repository.get_ad_interval()

    async def set_ad_interval(self, interval: int) -> None:
        return await ad_repository.set_ad_interval(interval)


class AuditRepositoryAdapter:
    async def log_action(
        self,
        actor_id: int,
        action: str,
        target_type: str | None = None,
        target_id: str | None = None,
        old_value: dict[str, Any] | None = None,
        new_value: dict[str, Any] | None = None,
    ) -> None:
        return await audit_repository.log_action(
            actor_id, action, target_type, target_id, old_value, new_value
        )

    async def get_recent_actions(self, limit: int = 50) -> list[dict[str, Any]]:
        return await audit_repository.get_recent_actions(limit)

    async def get_actor_actions(self, actor_id: int, limit: int = 20) -> list[dict[str, Any]]:
        return await audit_repository.get_actor_actions(actor_id, limit)
