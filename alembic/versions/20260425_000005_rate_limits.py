"""rate_limits: insert default role-based rate limits into bot_settings

Revision ID: 20260425_000005
Revises: 20260425_000004
"""

revision = "20260425_000005"
down_revision = "20260425_000004"
branch_labels = None
depends_on = None

from alembic import op


def upgrade() -> None:
    op.execute(
        """
        INSERT INTO bot_settings (key, value) VALUES
            ('rate_limit_free',    '1.0'),
            ('rate_limit_premium', '3.0'),
            ('rate_limit_admin',   '0.0')
        ON CONFLICT (key) DO NOTHING
        """
    )


def downgrade() -> None:
    op.execute(
        """
        DELETE FROM bot_settings
        WHERE key IN ('rate_limit_free', 'rate_limit_premium', 'rate_limit_admin')
        """
    )
