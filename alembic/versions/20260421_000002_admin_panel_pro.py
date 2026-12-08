"""Admin Panel Pro: ban columns + scheduled_broadcasts table."""

from alembic import op

revision = "20260421_000002"
down_revision = "20260421_000001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        "ALTER TABLE users ADD COLUMN IF NOT EXISTS is_banned BOOLEAN NOT NULL DEFAULT FALSE"
    )
    op.execute("ALTER TABLE users ADD COLUMN IF NOT EXISTS ban_reason TEXT DEFAULT NULL")
    op.execute("ALTER TABLE users ADD COLUMN IF NOT EXISTS banned_at TIMESTAMP DEFAULT NULL")
    op.execute("ALTER TABLE users ADD COLUMN IF NOT EXISTS banned_by BIGINT DEFAULT NULL")
    op.execute(
        """
        CREATE TABLE IF NOT EXISTS scheduled_broadcasts (
            id BIGSERIAL PRIMARY KEY,
            created_by BIGINT NOT NULL,
            scheduled_at TIMESTAMP NOT NULL,
            payload JSONB NOT NULL,
            status TEXT NOT NULL DEFAULT 'pending',
            created_at TIMESTAMP NOT NULL DEFAULT NOW(),
            started_at TIMESTAMP DEFAULT NULL,
            finished_at TIMESTAMP DEFAULT NULL,
            sent_count INTEGER DEFAULT 0,
            fail_count INTEGER DEFAULT 0
        )
        """
    )
    op.execute(
        """
        CREATE INDEX IF NOT EXISTS ix_schedbroadcast_status_time
            ON scheduled_broadcasts (status, scheduled_at) WHERE status = 'pending'
        """
    )


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS ix_schedbroadcast_status_time")
    op.execute("DROP TABLE IF EXISTS scheduled_broadcasts")
    op.execute("ALTER TABLE users DROP COLUMN IF EXISTS banned_by")
    op.execute("ALTER TABLE users DROP COLUMN IF EXISTS banned_at")
    op.execute("ALTER TABLE users DROP COLUMN IF EXISTS ban_reason")
    op.execute("ALTER TABLE users DROP COLUMN IF EXISTS is_banned")
