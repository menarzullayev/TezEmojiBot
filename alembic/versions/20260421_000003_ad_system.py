"""ad_system: bot_settings table for persistent key-value config

Revision ID: 20260421_000003
Revises: 20260421_000002
"""

revision = "20260421_000003"
down_revision = "20260421_000002"
branch_labels = None
depends_on = None

from alembic import op


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE IF NOT EXISTS bot_settings (
            key   TEXT PRIMARY KEY,
            value TEXT NOT NULL
        )
        """
    )


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS bot_settings")
