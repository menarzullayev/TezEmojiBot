from __future__ import annotations

"""DI Container tests — shows how to swap real repos for mocks."""

from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest

from tezemoji.infrastructure.container import Container
from tezemoji.infrastructure.interfaces import IUserRepository


class MockUserRepo:
    """Minimal mock satisfying IUserRepository for testing."""

    async def get_user_lang(self, user_id: int) -> str:
        return "uz"

    async def user_exists(self, user_id: int) -> bool:
        return True

    async def upsert_user(self, user_id, username, first_name):
        pass

    async def set_user_lang(self, user_id, lang):
        pass

    async def get_preferred_format(self, user_id):
        return None

    async def set_preferred_format(self, user_id, fmt):
        pass

    async def log_download(self, user_id, emoji_id, format_name, file_size):
        pass

    async def get_user_history(self, user_id, limit=10):
        return []

    async def get_user_stats(self, user_id):
        return {
            "total_downloads": 0,
            "joined_at": None,
            "preferred_format": None,
            "referral_count": 0,
            "formats": [],
        }

    async def add_referral(self, referrer_id, referee_id):
        return False

    async def get_referral_count(self, user_id):
        return 0

    async def get_all_user_ids(self):
        return []

    async def get_all_active_user_ids(self):
        return []

    async def is_banned(self, user_id):
        return False

    async def ban_user(self, user_id, reason, banned_by):
        return True

    async def unban_user(self, user_id):
        return True

    async def get_full_user_profile(self, user_id):
        return None

    async def get_lang_confirmed(self, user_id: int) -> bool:
        return False

    async def set_lang_confirmed(self, user_id: int) -> None:
        pass

    async def get_active_users_grouped_by_lang(self) -> dict[str, list[int]]:
        return {}

    async def save_file_info(self, unique_id, file_id, set_name=None):
        pass

    async def get_file_info(self, unique_id):
        return (None, None)


def make_test_container() -> Container:
    """Container with all DB/Redis resources overridden — no real infra needed."""
    c = Container()
    c.db_pool.override(MagicMock())
    c.redis.override(MagicMock())
    c.user_repo.override(MockUserRepo())
    return c


class TestContainerProtocolCompliance:
    def test_mock_user_repo_satisfies_protocol(self):
        assert isinstance(MockUserRepo(), IUserRepository)

    def test_container_has_expected_providers(self):
        c = make_test_container()
        assert c.user_repo() is not None
        assert c.premium_repo() is not None
        assert c.cache_repo() is not None
        assert c.analytics_repo() is not None
        assert c.ad_repo() is not None


class TestContainerOverride:
    @pytest.mark.asyncio
    async def test_override_user_repo(self):
        c = make_test_container()
        repo = c.user_repo()
        lang = await repo.get_user_lang(123)
        assert lang == "uz"

    @pytest.mark.asyncio
    async def test_override_replaces_singleton(self):
        c = make_test_container()
        custom = AsyncMock()
        custom.get_user_lang = AsyncMock(return_value="en")

        with c.user_repo.override(custom):
            repo = c.user_repo()
            lang = await repo.get_user_lang(456)
            assert lang == "en"

        # After context: original mock restored
        repo_after = c.user_repo()
        assert isinstance(repo_after, MockUserRepo)


class TestContainerMiddlewareInjection:
    @pytest.mark.asyncio
    async def test_middleware_injects_container(self):

        from tezemoji.presentation.bot.middleware.container_middleware import ContainerMiddleware

        c = make_test_container()
        middleware = ContainerMiddleware(c)

        captured_data: dict[str, Any] = {}

        async def fake_handler(event, data):
            captured_data.update(data)

        await middleware(fake_handler, MagicMock(), {"existing_key": "val"})

        assert "container" in captured_data
        assert captured_data["container"] is c
        assert captured_data["existing_key"] == "val"
