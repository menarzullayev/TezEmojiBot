"""Add lang_confirmed to users — tracks onboarding completion."""

revision = "20260425_000006"
down_revision = "20260425_000005"
branch_labels = None
depends_on = None

import sqlalchemy as sa

from alembic import op


def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column("lang_confirmed", sa.Boolean(), nullable=False, server_default="false"),
    )


def downgrade() -> None:
    op.drop_column("users", "lang_confirmed")
