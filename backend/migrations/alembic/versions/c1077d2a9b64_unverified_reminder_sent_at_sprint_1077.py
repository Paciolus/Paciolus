"""Sprint 1077: users.unverified_reminder_sent_at.

Revision ID: c1077d2a9b64
Revises: c1061b4f8e30
Create Date: 2026-12-24

An account still unverified 23 days after sign-up gets one reminder that it will
be deleted at 30 days. This column (UTC) records that it was sent, so the hourly
job sends it once.

Additive: NULL (no reminder sent) on every existing row.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "c1077d2a9b64"
down_revision: str | Sequence[str] | None = "c1061b4f8e30"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("users") as batch:
        batch.add_column(sa.Column("unverified_reminder_sent_at", sa.DateTime(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("users") as batch:
        batch.drop_column("unverified_reminder_sent_at")
