"""Initial schema."""

from alembic import op


revision = "20260421_000001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE IF NOT EXISTS users (
            user_id BIGINT PRIMARY KEY,
            joined_at TIMESTAMP,
            language TEXT DEFAULT 'uz',
            username TEXT,
            first_name TEXT,
            last_active TIMESTAMP,
            total_downloads INTEGER DEFAULT 0,
            preferred_format TEXT DEFAULT NULL,
            referral_count INTEGER DEFAULT 0,
            is_premium BOOLEAN DEFAULT FALSE,
            premium_until TIMESTAMP DEFAULT NULL
        )
        """
    )
    op.execute(
        """
        CREATE TABLE IF NOT EXISTS stats (
            emoji_id TEXT PRIMARY KEY,
            use_count INTEGER DEFAULT 0
        )
        """
    )
    op.execute(
        """
        CREATE TABLE IF NOT EXISTS file_cache (
            unique_id TEXT PRIMARY KEY,
            file_id TEXT,
            set_name TEXT
        )
        """
    )
    op.execute(
        """
        CREATE TABLE IF NOT EXISTS emoji_cache (
            emoji_id TEXT PRIMARY KEY,
            set_name TEXT,
            file_type TEXT,
            cached_at TIMESTAMP
        )
        """
    )
    op.execute(
        """
        CREATE TABLE IF NOT EXISTS downloads (
            id BIGSERIAL PRIMARY KEY,
            user_id BIGINT,
            emoji_id TEXT,
            format TEXT,
            file_size INTEGER,
            created_at TIMESTAMP
        )
        """
    )
    op.execute(
        """
        CREATE TABLE IF NOT EXISTS cached_files (
            emoji_id TEXT,
            format TEXT,
            file_id TEXT,
            created_at TIMESTAMP,
            PRIMARY KEY (emoji_id, format)
        )
        """
    )
    op.execute(
        """
        CREATE TABLE IF NOT EXISTS referrals (
            id BIGSERIAL PRIMARY KEY,
            referrer_id BIGINT NOT NULL,
            referee_id BIGINT NOT NULL UNIQUE,
            created_at TIMESTAMP
        )
        """
    )
    op.execute(
        """
        CREATE TABLE IF NOT EXISTS premium_subscriptions (
            id BIGSERIAL PRIMARY KEY,
            user_id BIGINT NOT NULL,
            stars_amount INTEGER NOT NULL,
            duration_days INTEGER NOT NULL,
            telegram_charge_id TEXT,
            activated_at TIMESTAMP NOT NULL,
            expires_at TIMESTAMP NOT NULL
        )
        """
    )
    op.execute(
        """
        CREATE TABLE IF NOT EXISTS promo_codes (
            id BIGSERIAL PRIMARY KEY,
            code TEXT UNIQUE NOT NULL,
            months INTEGER NOT NULL,
            max_uses INTEGER NOT NULL DEFAULT 1,
            used_count INTEGER NOT NULL DEFAULT 0,
            created_by BIGINT,
            created_at TIMESTAMP NOT NULL,
            expires_at TIMESTAMP,
            is_active BOOLEAN NOT NULL DEFAULT TRUE
        )
        """
    )
    op.execute(
        """
        CREATE TABLE IF NOT EXISTS promo_uses (
            id BIGSERIAL PRIMARY KEY,
            code TEXT NOT NULL,
            user_id BIGINT NOT NULL,
            used_at TIMESTAMP NOT NULL,
            UNIQUE(code, user_id)
        )
        """
    )


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS promo_uses")
    op.execute("DROP TABLE IF EXISTS promo_codes")
    op.execute("DROP TABLE IF EXISTS premium_subscriptions")
    op.execute("DROP TABLE IF EXISTS referrals")
    op.execute("DROP TABLE IF EXISTS cached_files")
    op.execute("DROP TABLE IF EXISTS downloads")
    op.execute("DROP TABLE IF EXISTS emoji_cache")
    op.execute("DROP TABLE IF EXISTS file_cache")
    op.execute("DROP TABLE IF EXISTS stats")
    op.execute("DROP TABLE IF EXISTS users")

