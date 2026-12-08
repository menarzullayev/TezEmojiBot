from __future__ import annotations

"""Event Bus (EDA) tests."""

from typing import Any, cast
from unittest.mock import AsyncMock

import pytest

from tezemoji.domain.events import (
    StickerConverted,
    UserRegistered,
)
from tezemoji.infrastructure.events.bus import EventBus, get_event_bus, reset_event_bus


@pytest.fixture(autouse=True)
def fresh_bus():
    """Each test gets a fresh bus singleton."""
    reset_event_bus()
    yield
    reset_event_bus()


class TestEventBus:
    @pytest.mark.asyncio
    async def test_subscribe_and_publish(self):
        bus = EventBus()
        handler = AsyncMock()
        bus.subscribe(StickerConverted, handler)
        event = StickerConverted(user_id=1, emoji_id="abc", format="gif", quality="medium")
        await bus.publish(event)
        handler.assert_awaited_once_with(event)

    @pytest.mark.asyncio
    async def test_multiple_handlers_same_event(self):
        bus = EventBus()
        h1, h2 = AsyncMock(), AsyncMock()
        bus.subscribe(StickerConverted, h1)
        bus.subscribe(StickerConverted, h2)
        event = StickerConverted(user_id=1, emoji_id="abc", format="gif", quality="medium")
        await bus.publish(event)
        h1.assert_awaited_once()
        h2.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_handler_error_does_not_block_others(self):
        bus = EventBus()
        broken = AsyncMock(side_effect=RuntimeError("boom"))
        good = AsyncMock()
        bus.subscribe(StickerConverted, broken)
        bus.subscribe(StickerConverted, good)
        event = StickerConverted(user_id=1, emoji_id="abc", format="gif", quality="medium")
        await bus.publish(event)  # Should NOT raise
        good.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_no_handlers_no_error(self):
        bus = EventBus()
        event = UserRegistered(user_id=99)
        await bus.publish(event)  # Silent — no handlers registered

    @pytest.mark.asyncio
    async def test_different_event_types_isolated(self):
        bus = EventBus()
        sticker_handler = AsyncMock()
        user_handler = AsyncMock()
        bus.subscribe(StickerConverted, sticker_handler)
        bus.subscribe(UserRegistered, user_handler)

        await bus.publish(StickerConverted(user_id=1, emoji_id="x", format="gif", quality="low"))
        sticker_handler.assert_awaited_once()
        user_handler.assert_not_awaited()

    @pytest.mark.asyncio
    async def test_publish_many(self):
        bus = EventBus()
        handler = AsyncMock()
        bus.subscribe(StickerConverted, handler)
        events = [
            StickerConverted(user_id=1, emoji_id="a", format="gif", quality="low"),
            StickerConverted(user_id=2, emoji_id="b", format="webp", quality="high"),
        ]
        await bus.publish_many(cast(Any, events))
        assert handler.await_count == 2

    def test_singleton(self):
        bus1 = get_event_bus()
        bus2 = get_event_bus()
        assert bus1 is bus2

    def test_reset_creates_new_singleton(self):
        bus1 = get_event_bus()
        reset_event_bus()
        bus2 = get_event_bus()
        assert bus1 is not bus2
