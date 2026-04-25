from __future__ import annotations

"""Domain event handlers — react to events, no direct coupling to publishers.

Each handler is independent. Failure in one does not affect others.
"""

from loguru import logger

from tezemoji.config import settings as config
from tezemoji.domain.events import (
    PremiumActivated,
    ReferralDetected,
    ReferralMilestoneReached,
    StickerConverted,
    UserBanned,
    UserRegistered,
    UserUnbanned,
)
from tezemoji.infrastructure.observability.metrics import tasks_total

# ── StickerConverted ──────────────────────────────────────────────────────────

async def on_sticker_converted_ad(event: StickerConverted) -> None:
    """Check ad counter — send ad every N downloads."""
    try:
        from aiogram import Bot

        from tezemoji.infrastructure.container import container
        from tezemoji.infrastructure.db.repositories import ad_repository

        interval = await ad_repository.get_ad_interval()
        counter_key = f"ad_counter:{event.user_id}"
        count = await config.redis_client.incr(counter_key)
        if count == 1:
            await config.redis_client.expire(counter_key, 604800)
        if count >= interval:
            await config.redis_client.delete(counter_key)
            bot = Bot(token=config.BOT_TOKEN)
            try:
                payload = await ad_repository.get_ad_payload()
                if payload:
                    await container.admin_service().execute_broadcast(bot, payload, [event.user_id])
            finally:
                await bot.session.close()
    except Exception as exc:
        logger.warning("on_sticker_converted_ad failed for {}: {}", event.user_id, exc)


async def on_sticker_converted_metrics(event: StickerConverted) -> None:
    """Update conversion metrics."""
    tasks_total.labels(task_type=event.format, status="success").inc()


# ── UserRegistered ────────────────────────────────────────────────────────────

async def on_user_registered(event: UserRegistered) -> None:
    logger.info(
        "New user registered: user_id={}, referrer_id={}",
        event.user_id,
        event.referrer_id,
    )


# ── ReferralDetected ──────────────────────────────────────────────────────────

async def on_referral_detected(event: ReferralDetected) -> None:
    """Add referral and check for milestone rewards."""
    from tezemoji.infrastructure.db.repositories import user_repository
    from tezemoji.infrastructure.events import get_event_bus
    from tezemoji.modules.premium.application.limits import MONTHS_MAP, REFERRAL_MILESTONE

    try:
        added = await user_repository.add_referral(event.referrer_id, event.user_id)
        if not added:
            return

        new_count = await user_repository.get_referral_count(event.referrer_id)
        if new_count % REFERRAL_MILESTONE == 0:
            bus = get_event_bus()
            days = MONTHS_MAP[1]
            await bus.publish(ReferralMilestoneReached(
                referrer_id=event.referrer_id,
                referral_count=new_count,
                reward_days=days,
            ))
            logger.info("Referral milestone triggered for {}: count={}", event.referrer_id, new_count)
    except Exception as exc:
        logger.exception("on_referral_detected failed for {}: {}", event.referrer_id, exc)


# ── ReferralMilestoneReached ──────────────────────────────────────────────────

async def on_referral_milestone(event: ReferralMilestoneReached) -> None:
    """Activate premium for referrer + notify them."""
    from aiogram import Bot

    from tezemoji.infrastructure.db.repositories import premium_repository, user_repository
    from tezemoji.modules.shared import texts

    try:
        await premium_repository.activate_premium(
            event.referrer_id,
            event.reward_days,
            stars=0,
            charge_id="referral_milestone",
        )
        lang = await user_repository.get_user_lang(event.referrer_id)
        bot = Bot(token=config.BOT_TOKEN)
        try:
            await bot.send_message(
                event.referrer_id,
                texts.get_text("referral_milestone", lang, count=event.referral_count),
                parse_mode="HTML",
            )
        finally:
            await bot.session.close()
        logger.info(
            "Referral milestone: referrer={}, count={}, days={}",
            event.referrer_id, event.referral_count, event.reward_days,
        )
    except Exception as exc:
        logger.exception("on_referral_milestone failed for {}: {}", event.referrer_id, exc)


# ── PremiumActivated ──────────────────────────────────────────────────────────

async def on_premium_activated(event: PremiumActivated) -> None:
    logger.info(
        "Premium activated: user_id={}, days={}, source={}",
        event.user_id, event.days, event.source,
    )


# ── UserBanned / UserUnbanned ─────────────────────────────────────────────────

async def on_user_banned(event: UserBanned) -> None:
    """Immediately invalidate ban cache so middleware blocks on next request."""
    try:
        await config.redis_client.setex(f"ban:{event.user_id}", 300, "1")
        logger.info("Ban cache set: user_id={}, reason={}", event.user_id, event.reason)
    except Exception as exc:
        logger.warning("on_user_banned cache failed: {}", exc)


async def on_user_unbanned(event: UserUnbanned) -> None:
    """Remove ban cache so user is unblocked immediately."""
    try:
        await config.redis_client.delete(f"ban:{event.user_id}")
        logger.info("Ban cache cleared: user_id={}", event.user_id)
    except Exception as exc:
        logger.warning("on_user_unbanned cache failed: {}", exc)
