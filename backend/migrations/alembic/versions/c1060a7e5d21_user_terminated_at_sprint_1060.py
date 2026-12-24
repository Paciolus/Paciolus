"""Sprint 1060: users.terminated_at and users.termination_reason.

Revision ID: c1060a7e5d21
Revises: b987c4d2e1f0
Create Date: 2026-12-24

WHY
---
Terms §12.3 says a terminated account's stored data is deleted within 30 days.
Nothing recorded when an account was terminated, so no job could count the 30
days. ``terminated_at`` (UTC) is set by the admin terminate route;
``termination_reason`` holds a fixed code (customer_request, terms_violation,
nonpayment, other), never free text.

Additive: NULL (not terminated) on every existing row.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "c1060a7e5d21"
down_revision: str | Sequence[str] | None = "b987c4d2e1f0"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("users") as batch:
        batch.add_column(sa.Column("terminated_at", sa.DateTime(), nullable=True))
        batch.add_column(sa.Column("termination_reason", sa.String(length=32), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("users") as batch:
        batch.drop_column("termination_reason")
        batch.drop_column("terminated_at")
