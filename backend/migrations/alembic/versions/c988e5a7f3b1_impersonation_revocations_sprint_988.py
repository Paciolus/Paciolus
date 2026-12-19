"""Sprint 988: impersonation revocations live in PostgreSQL (council 2026-11-25 O-5).

Revision ID: c988e5a7f3b1
Revises: a920c7e1d5b3
Create Date: 2026-12-19

WHY
---
Revoked impersonation tokens were a Render Key Value set. That instance is
free, non-persistent and ``allkeys_lru``: a restart or an eviction could drop a
revocation and revive a session a superadmin had ended. The CEO chose not to
pay for a persistent Key Value (2026-11-30), so they move to this table.

Additive: one new, empty table and one index. Nothing existing is touched, and
the release being replaced never reads it (expand/contract safe).

POSTGRESQL (production, Neon): ``CREATE TABLE`` and ``CREATE INDEX`` on a new
empty table take locks only on that table — no existing table is locked.
Expected duration: milliseconds.

DOWNGRADE: drops the table. Revocations recorded in it are lost; the release
the downgrade returns to reads Key Value instead, so an impersonation session
ended in the last 15 minutes before the downgrade would work again until it
expires.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "c988e5a7f3b1"
down_revision: str | Sequence[str] | None = "a920c7e1d5b3"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "impersonation_revocations",
        sa.Column("jti", sa.String(length=64), nullable=False),
        sa.Column("revoked_by_user_id", sa.Integer(), nullable=True),
        sa.Column("revoked_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.Column("expires_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("jti", name="impersonation_revocations_pkey"),
    )
    op.create_index(
        "ix_impersonation_revocations_expires_at", "impersonation_revocations", ["expires_at"], unique=False
    )


def downgrade() -> None:
    op.drop_index("ix_impersonation_revocations_expires_at", table_name="impersonation_revocations")
    op.drop_table("impersonation_revocations")
