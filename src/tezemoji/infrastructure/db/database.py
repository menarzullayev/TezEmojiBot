from __future__ import annotations

from typing import Any

from tezemoji.infrastructure.db.core import close_db
from tezemoji.infrastructure.db.core import init_db as _core_init_db
from tezemoji.infrastructure.db.repositories import (
    analytics_repository,
    cache_repository,
)
from tezemoji.modules.premium.infrastructure import premium_repository
from tezemoji.modules.users.infrastructure import user_repository


async def init_db() -> None:
    await _core_init_db()


async def close_db_engine() -> None:
    await close_db()


async def get_cached_file(emoji_id: str, format_name: str) -> str | None:
    result: tuple[str | None, str] = await cache_repository.get_cached_file(emoji_id, format_name)
    file_id, source = result
    if source in {"redis", "db"}:
        await log_cache_stat("hits")
    else:
        await log_cache_stat("misses")
    return file_id


async def save_to_cache(emoji_id: str, format_name: str, file_id: str) -> None:
    await cache_repository.save_cached_file(emoji_id, format_name, file_id)


async def log_cache_stat(stat_type: str) -> None:
    await cache_repository.log_cache_stat(stat_type)


async def clear_cache() -> None:
    await cache_repository.clear_cache()


async def delete_from_cache(emoji_id: str, format_name: str) -> None:
    await cache_repository.delete_cached_file(emoji_id, format_name)


async def add_user(
    user_id: int, username: str | None = None, first_name: str | None = None
) -> None:
    await user_repository.upsert_user(user_id, username=username, first_name=first_name)


async def get_user_lang(user_id: int) -> str:
    return await user_repository.get_user_lang(user_id)


async def user_exists(user_id: int) -> bool:
    return await user_repository.user_exists(user_id)


async def set_user_lang(user_id: int, lang: str) -> None:
    await user_repository.set_user_lang(user_id, lang)


async def get_preferred_format(user_id: int) -> str | None:
    return await user_repository.get_preferred_format(user_id)


async def set_preferred_format(user_id: int, fmt: str | None) -> None:
    await user_repository.set_preferred_format(user_id, fmt)


async def log_emoji_usage(emoji_id: str) -> None:
    await analytics_repository.log_emoji_usage(emoji_id)


async def save_file_id(unique_id: str, file_id: str, set_name: str | None = None) -> None:
    await user_repository.save_file_info(unique_id, file_id, set_name=set_name)


async def get_file_info(unique_id: str) -> tuple[str | None, str | None]:
    info: tuple[str | None, str | None] = await user_repository.get_file_info(unique_id)
    return info


async def log_download(user_id: int, emoji_id: str, format_name: str, file_size: int) -> None:
    await user_repository.log_download(user_id, emoji_id, format_name, file_size)


async def get_user_history(user_id: int, limit: int = 10) -> list[dict[str, Any]]:
    return await user_repository.get_user_history(user_id, limit=limit)


async def get_user_stats(user_id: int) -> dict[str, Any]:
    return await user_repository.get_user_stats(user_id)


async def add_referral(referrer_id: int, referee_id: int) -> bool:
    return await user_repository.add_referral(referrer_id, referee_id)


async def get_referral_count(user_id: int) -> int:
    return await user_repository.get_referral_count(user_id)


async def get_global_stats() -> dict[str, Any]:
    return await analytics_repository.get_global_stats()


async def get_all_user_ids() -> list[int]:
    return await user_repository.get_all_user_ids()


async def is_premium(user_id: int) -> bool:
    return await premium_repository.is_premium(user_id)


async def activate_premium(
    user_id: int, days: int, stars: int, charge_id: str | None = None
) -> None:
    await premium_repository.activate_premium(user_id, days, stars, charge_id)


async def revoke_premium(user_id: int) -> bool:
    return await premium_repository.revoke_premium(user_id)


async def get_premium_info(user_id: int) -> dict[str, Any] | None:
    return await premium_repository.get_premium_info(user_id)


async def create_promo_code(
    code: str,
    months: int,
    max_uses: int,
    valid_days: int | None,
    created_by: int,
) -> None:
    await premium_repository.create_promo_code(code, months, max_uses, valid_days, created_by)


async def use_promo_code(user_id: int, code: str) -> dict[str, Any]:
    return await premium_repository.use_promo_code(user_id, code)


async def get_active_promos() -> list[dict[str, Any]]:
    return await premium_repository.get_active_promos()


async def deactivate_promo(code: str) -> bool:
    return await premium_repository.deactivate_promo(code)
