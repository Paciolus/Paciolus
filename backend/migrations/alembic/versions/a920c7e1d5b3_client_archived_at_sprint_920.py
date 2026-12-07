"""Sprint 920: "Delete client" archives the client.

Revision ID: a920c7e1d5b3
Revises: f914b2c6d1a3
Create Date: 2026-12-07

WHY
---
Deleting a client issued a physical DELETE. SQLAlchemy first tried to null
``engagements.client_id`` and ``diagnostic_summaries.client_id`` (both NOT
NULL; engagements are RESTRICT by design), so any client that had ever had a
workspace or a saved analysis crashed with an IntegrityError (production,
2026-12-07). Engagement records are archived, never deleted, so a client is
now archived the same way: ``archived_at`` set, out of ``client_scope``.
Account erasure still removes archived clients physically.

Additive: NULL (active) on every existing row.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "a920c7e1d5b3"
down_revision: str | Sequence[str] | None = "f914b2c6d1a3"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("clients") as batch:
        batch.add_column(sa.Column("archived_at", sa.DateTime(), nullable=True))
        batch.create_index("ix_clients_archived_at", ["archived_at"], unique=False)


def downgrade() -> None:
    with op.batch_alter_table("clients") as batch:
        batch.drop_index("ix_clients_archived_at")
        batch.drop_column("archived_at")
