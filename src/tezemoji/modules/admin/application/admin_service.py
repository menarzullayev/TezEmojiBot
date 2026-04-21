from __future__ import annotations

import os
import platform
import time

import psutil

import config
from tezemoji.infrastructure.db.repositories import analytics_repository


def is_admin(user_id: int) -> bool:
    return user_id in config.ADMIN_IDS


def format_uptime(seconds: float) -> str:
    days = int(seconds // 86400)
    hours = int((seconds % 86400) // 3600)
    minutes = int((seconds % 3600) // 60)
    parts = []
    if days:
        parts.append(f"{days}k")
    if hours:
        parts.append(f"{hours}s")
    parts.append(f"{minutes}d")
    return " ".join(parts)


async def get_admin_dashboard() -> dict:
    stats = await analytics_repository.get_global_stats()
    total_cache_events = stats["cache_hits"] + stats["cache_misses"]
    stats["hit_rate"] = (stats["cache_hits"] / total_cache_events * 100) if total_cache_events > 0 else 0
    return stats


async def get_runtime_health_snapshot() -> dict:
    uptime = time.time() - config.BOT_START_TIME
    try:
        process = psutil.Process(os.getpid())
        mem_mb = round(process.memory_info().rss / 1024 / 1024, 1)
        cpu_pct = process.cpu_percent(interval=0.1)
    except Exception:
        mem_mb = "?"
        cpu_pct = "?"

    temp_count = len(os.listdir(config.TEMP_DIR)) if os.path.exists(config.TEMP_DIR) else 0
    stats = await analytics_repository.get_global_stats()
    return {
        "latency_ms": None,
        "uptime": format_uptime(uptime),
        "python_version": platform.python_version(),
        "memory_mb": mem_mb,
        "cpu_percent": cpu_pct,
        "temp_count": temp_count,
        "stats": stats,
    }

