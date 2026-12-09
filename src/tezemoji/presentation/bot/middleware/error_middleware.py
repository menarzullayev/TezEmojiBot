from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Any

import structlog
from aiogram import BaseMiddleware
from aiogram.types import CallbackQuery, Message, TelegramObject
from opentelemetry import trace

from tezemoji.domain.exceptions import DomainError
from tezemoji.modules.shared.texts import get_text
from tezemoji.modules.users.infrastructure import user_repository

logger = structlog.get_logger(__name__)


class ErrorMiddleware(BaseMiddleware):
    """Outer middleware: converts unhandled exceptions into user-friendly messages.

    DomainError subclasses carry an i18n_key that maps to a locale string.
    All other exceptions are logged to the tracing span and shown as a generic error.
    """

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        try:
            return await handler(event, data)
        except DomainError as exc:
            user_id = _get_user_id(event)
            lang = await _get_lang_safe(user_id)
            key = getattr(exc, "i18n_key", "error_generic")
            logger.warning(
                "domain_error",
                error_type=type(exc).__name__,
                user_id=user_id,
                error=str(exc),
            )
            await _reply(event, get_text(key, lang))
        except Exception as exc:
            user_id = _get_user_id(event)
            lang = await _get_lang_safe(user_id)
            span = trace.get_current_span()
            if span.is_recording():
                span.record_exception(exc)

            logger.exception("unhandled_handler_error", user_id=user_id)

            # Show technical error to the user for debugging
            from aiogram.exceptions import TelegramAPIError

            if isinstance(exc, TelegramAPIError):
                error_detail = f"\n\n<code>{exc.method}: {exc.message}</code>"
            else:
                error_detail = f"\n\n<code>{type(exc).__name__}: {str(exc)[:200]}</code>"

            await _reply(event, get_text("error_generic", lang) + error_detail)


def _get_user_id(event: Message | CallbackQuery | object) -> int | None:
    if isinstance(event, Message):
        return event.from_user.id if event.from_user else None
    if isinstance(event, CallbackQuery):
        return event.from_user.id
    return None


async def _get_lang_safe(user_id: int | None) -> str:
    if user_id is None:
        return "uz"
    try:
        return await user_repository.get_user_lang(user_id)
    except Exception:
        return "uz"


async def _reply(event: Message | CallbackQuery | object, text: str) -> None:
    try:
        if isinstance(event, Message):
            await event.answer(text, parse_mode="HTML")
        elif isinstance(event, CallbackQuery) and isinstance(event.message, Message):
            await event.message.answer(text, parse_mode="HTML")
    except Exception:
        pass
