from __future__ import annotations

"""Injects the DI container into every handler's data dict.

Handlers access repositories via:
    user_repo: IUserRepository = data["container"].user_repo()
    premium_repo: IPremiumRepository = data["container"].premium_repo()
    ...

Or use dependency_injector's @inject + Provide[Container.user_repo] decorator.
"""

from typing import Awaitable, Callable
from typing import Dict, Any

from aiogram import BaseMiddleware
from aiogram.types import TelegramObject

from tezemoji.infrastructure.container import Container


class ContainerMiddleware(BaseMiddleware):
    def __init__(self, app_container: Container) -> None:
        self._container = app_container
        super().__init__()

    async def __call__(
        self,
        handler: Callable[[TelegramObject, Dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: Dict[str, Any],
    ) -> Any:
        data["container"] = self._container
        return await handler(event, data)
