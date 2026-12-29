"""Sprint 1135: scheduler_locks remembers each job's last run.

Revision ID: c1135e6b7d40
Revises: c1077d2a9b64
Create Date: 2026-12-28

The row a scheduled job locks now stays after the run and records when it last
finished, how (``ok`` or ``error``), when it last succeeded, and, for the account
deletion job, since when it has been switched on. All times are UTC.

Additive: four nullable columns. The previous release ignores them.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "c1135e6b7d40"
down_revision: str | Sequence[str] | None = "c1077d2a9b64"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("scheduler_locks") as batch:
        batch.add_column(sa.Column("last_finished_at", sa.DateTime(), nullable=True))
        batch.add_column(sa.Column("last_outcome", sa.String(length=10), nullable=True))
        batch.add_column(sa.Column("last_ok_at", sa.DateTime(), nullable=True))
        batch.add_column(sa.Column("watched_since", sa.DateTime(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("scheduler_locks") as batch:
        batch.drop_column("watched_since")
        batch.drop_column("last_ok_at")
        batch.drop_column("last_outcome")
        batch.drop_column("last_finished_at")
