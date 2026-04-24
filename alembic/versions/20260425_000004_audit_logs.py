"""audit_logs: persistent audit trail for admin and premium actions

Revision ID: 20260425_000004
Revises: 20260421_000003
"""

revision = "20260425_000004"
down_revision = "20260421_000003"
branch_labels = None
depends_on = None

from alembic import op


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE IF NOT EXISTS audit_logs (
            id          BIGSERIAL PRIMARY KEY,
            actor_id    BIGINT NOT NULL,
            action      VARCHAR(64) NOT NULL,
            target_type VARCHAR(32),
            target_id   TEXT,
            old_value   JSONB,
            new_value   JSONB,
            created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW()
        )
        """
    )
    op.execute("CREATE INDEX IF NOT EXISTS ix_audit_logs_actor ON audit_logs(actor_id)")
    op.execute(
        "CREATE INDEX IF NOT EXISTS ix_audit_logs_action ON audit_logs(action, created_at DESC)"
    )


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS audit_logs")
