from __future__ import annotations

"""API v2 route handlers — extended responses + new endpoints."""


import time
from typing import Any

from aiohttp import web

from tezemoji.config import settings as config
from tezemoji.infrastructure.api.middleware import REQUEST_ID_KEY
from tezemoji.infrastructure.db.core import get_pool
from tezemoji.modules.users.infrastructure import user_repository


def _ok(data: object, request: web.Request, meta: dict[str, Any] | None = None) -> web.Response:
    payload: dict[str, Any] = {
        "api_version": "v2",
        "request_id": request.get(REQUEST_ID_KEY, ""),
        "data": data,
    }
    if meta:
        payload["meta"] = meta
    return web.json_response(payload)


def _err(message: str, status: int, request: web.Request, code: str = "ERROR") -> web.Response:
    return web.json_response(
        {
            "api_version": "v2",
            "request_id": request.get(REQUEST_ID_KEY, ""),
            "error": {"code": code, "message": message},
        },
        status=status,
    )


# ── Health (v2 — extended component matrix) ───────────────────────────────────


async def health(request: web.Request) -> web.Response:
    db_ok = get_pool() is not None
    redis_ok = False
    vault_ok = False
    redis_mem = "?"

    try:
        await config.redis_client.ping()
        redis_ok = True
        info = await config.redis_client.info("memory")
        redis_mem = info.get("used_memory_human", "?")
    except Exception:
        pass

    try:
        from tezemoji.infrastructure.secrets import get_secret_loader

        loader = get_secret_loader()
        vault_ok = loader._client.is_authenticated()
    except Exception:
        pass

    status = 200 if (db_ok and redis_ok) else 503
    return _ok(
        {
            "status": "ok" if status == 200 else "degraded",
            "components": {
                "db": {"ok": db_ok},
                "redis": {"ok": redis_ok, "memory": redis_mem},
                "vault": {"ok": vault_ok},
            },
            "service_version": config.SERVICE_VERSION,
            "uptime_seconds": round(time.time() - config.BOT_START_TIME),
        },
        request,
    )


# ── Stats (v2 — pagination + format breakdown) ────────────────────────────────


async def stats(request: web.Request) -> web.Response:
    try:
        pool = get_pool()
        if pool is None:
            return _err("Database unavailable", 503, request, "DB_UNAVAILABLE")
        async with pool.acquire() as conn:
            total_users = await conn.fetchval("SELECT COUNT(*) FROM users")
            total_downloads = await conn.fetchval("SELECT COUNT(*) FROM conversions")
            premium_users = await conn.fetchval(
                "SELECT COUNT(*) FROM premium WHERE expires_at > NOW()"
            )
            format_rows = await conn.fetch(
                "SELECT format, COUNT(*) AS cnt FROM conversions GROUP BY format ORDER BY cnt DESC LIMIT 10"
            )
        format_breakdown = [{"format": r["format"], "count": r["cnt"]} for r in format_rows]
        return _ok(
            {
                "users": {
                    "total": total_users,
                    "premium": premium_users,
                    "free": total_users - premium_users,
                },
                "downloads": {"total": total_downloads, "by_format": format_breakdown},
                "service_version": config.SERVICE_VERSION,
                "uptime_seconds": round(time.time() - config.BOT_START_TIME),
            },
            request,
        )
    except Exception as exc:
        return _err(str(exc), 500, request, "INTERNAL_ERROR")


# ── User profile (v2 — includes format history) ───────────────────────────────


async def user_profile(request: web.Request) -> web.Response:
    try:
        user_id = int(request.match_info["user_id"])
    except KeyError, ValueError:
        return _err("Invalid user_id", 400, request, "INVALID_PARAM")

    try:
        exists = await user_repository.user_exists(user_id)
        if not exists:
            return _err("User not found", 404, request, "NOT_FOUND")
        stats_data = await user_repository.get_user_stats(user_id)
        lang = await user_repository.get_user_lang(user_id)
        formats = [{"format": f, "count": c} for f, c in (stats_data.get("formats") or [])]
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
                "format_breakdown": formats,
            },
            request,
        )
    except Exception as exc:
        return _err(str(exc), 500, request, "INTERNAL_ERROR")


# ── Router factory ────────────────────────────────────────────────────────────


def add_routes(router: web.UrlDispatcher) -> None:
    router.add_get("/api/v2/health", health)
    router.add_get("/api/v2/stats", stats)
    router.add_get("/api/v2/users/{user_id}", user_profile)
