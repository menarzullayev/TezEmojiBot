from __future__ import annotations

"""API v1 route handlers."""


from aiohttp import web

from tezemoji.config import settings as config
from tezemoji.infrastructure.api.middleware import REQUEST_ID_KEY
from tezemoji.infrastructure.db.core import get_pool
from tezemoji.infrastructure.db.repositories import user_repository


def _ok(data: object, request: web.Request) -> web.Response:
    return web.json_response(
        {
            "api_version": "v1",
            "request_id": request.get(REQUEST_ID_KEY, ""),
            "data": data,
        }
    )


def _err(message: str, status: int, request: web.Request) -> web.Response:
    return web.json_response(
        {
            "api_version": "v1",
            "request_id": request.get(REQUEST_ID_KEY, ""),
            "error": message,
        },
        status=status,
    )


# ── Health ────────────────────────────────────────────────────────────────────


async def health(request: web.Request) -> web.Response:
    db_ok = get_pool() is not None
    redis_ok = False
    try:
        await config.redis_client.ping()
        redis_ok = True
    except Exception:
        pass
    status = 200 if (db_ok and redis_ok) else 503
    return _ok(
        {"status": "ok" if status == 200 else "degraded", "db": db_ok, "redis": redis_ok}, request
    )


# ── Stats ─────────────────────────────────────────────────────────────────────


async def stats(request: web.Request) -> web.Response:
    try:
        pool = get_pool()
        if pool is None:
            return _err("Database unavailable", 503, request)
        async with pool.acquire() as conn:
            total_users = await conn.fetchval("SELECT COUNT(*) FROM users")
            total_downloads = await conn.fetchval("SELECT COUNT(*) FROM conversions")
            premium_users = await conn.fetchval(
                "SELECT COUNT(*) FROM premium WHERE expires_at > NOW()"
            )
        redis_info = await config.redis_client.info("memory")
        return _ok(
            {
                "users": {"total": total_users, "premium": premium_users},
                "downloads": {"total": total_downloads},
                "redis_memory": redis_info.get("used_memory_human", "?"),
                "service_version": config.SERVICE_VERSION,
            },
            request,
        )
    except Exception as exc:
        return _err(str(exc), 500, request)


# ── User profile ──────────────────────────────────────────────────────────────


async def user_profile(request: web.Request) -> web.Response:
    try:
        user_id = int(request.match_info["user_id"])
    except KeyError, ValueError:
        return _err("Invalid user_id", 400, request)

    try:
        exists = await user_repository.user_exists(user_id)
        if not exists:
            return _err("User not found", 404, request)
        stats_data = await user_repository.get_user_stats(user_id)
        lang = await user_repository.get_user_lang(user_id)
        return _ok(
            {
                "user_id": user_id,
                "lang": lang,
                "joined_at": stats_data["joined_at"].isoformat()
                if stats_data.get("joined_at")
                else None,
                "total_downloads": stats_data.get("total_downloads", 0),
                "referral_count": stats_data.get("referral_count", 0),
                "preferred_format": stats_data.get("preferred_format"),
            },
            request,
        )
    except Exception as exc:
        return _err(str(exc), 500, request)


# ── Bot info ──────────────────────────────────────────────────────────────────


async def bot_info(request: web.Request) -> web.Response:
    return _ok(
        {
            "bot_username": config.BOT_USERNAME,
            "service_version": config.SERVICE_VERSION,
        },
        request,
    )


# ── Router factory ────────────────────────────────────────────────────────────


def add_routes(router: web.UrlDispatcher) -> None:
    router.add_get("/api/v1/health", health)
    router.add_get("/api/v1/stats", stats)
    router.add_get("/api/v1/users/{user_id}", user_profile)
    router.add_get("/api/v1/bot", bot_info)
