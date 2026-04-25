from __future__ import annotations

from unittest.mock import AsyncMock

import pytest

from tezemoji.modules.users.application.commands.register_user import (
    RegisterUserCommand,
    RegisterUserHandler,
)


@pytest.mark.asyncio
async def test_register_user_handler():
    repo = AsyncMock()
    repo.user_exists.return_value = False
    bus = AsyncMock()
    
    handler = RegisterUserHandler(repo, bus)
    cmd = RegisterUserCommand(
        user_id=123,
        username="test",
        first_name="test",
        raw_start_text="/start",
        tg_lang="en"
    )
    
    result = await handler.handle(cmd)
    assert result.is_new is True
    repo.upsert_user.assert_called()
    bus.publish.assert_called()

@pytest.mark.asyncio
async def test_register_user_handler_referral():
    repo = AsyncMock()
    repo.user_exists.return_value = False
    repo.add_referral.return_value = True
    repo.get_referral_count.return_value = 5 # Milestone
    bus = AsyncMock()
    
    handler = RegisterUserHandler(repo, bus)
    cmd = RegisterUserCommand(
        user_id=123,
        username="test",
        first_name="test",
        raw_start_text="/start ref_456",
        tg_lang="en"
    )
    
    result = await handler.handle(cmd)
    assert result.is_new is True
    repo.add_referral.assert_called_with(456, 123)
    bus.publish.assert_called()
