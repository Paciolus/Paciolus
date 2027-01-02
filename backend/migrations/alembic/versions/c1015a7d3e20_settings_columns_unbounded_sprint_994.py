"""Sprint 994 follow-up: users.settings and clients.settings hold the whole settings document.

Revision ID: c1015a7d3e20
Revises: b987c4d2e1f0
Create Date: 2026-12-23

WHY
---
Both columns were VARCHAR(2000). Since Sprint 994 the practice settings page
saves the five methodology sections it sends (weighted materiality and the JE,
AP, payroll and three-way-match testing configurations), and the full document
is longer than 2,000 characters. PostgreSQL refused the save with a DataError,
so the user saw "An unexpected error occurred". SQLite doesn't enforce VARCHAR
lengths, which is why only the PostgreSQL CI job caught it. Production is
PostgreSQL.

On PostgreSQL, VARCHAR(n) to TEXT is a catalog-only change: no table rewrite,
no data change. Existing values are kept as they are.

The downgrade narrows the columns back to VARCHAR(2000). It fails if any row
now holds a longer document, which is the safe outcome: nothing is truncated.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "c1015a7d3e20"
down_revision: str | Sequence[str] | None = "b987c4d2e1f0"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


# expand-contract: contract step — widening only (VARCHAR(2000) to TEXT); the running release reads and writes the column unchanged, so it is safe before and after the deploy.
def upgrade() -> None:
    for table in ("users", "clients"):
        with op.batch_alter_table(table) as batch:
            batch.alter_column(
                "settings",
                existing_type=sa.String(length=2000),
                type_=sa.Text(),
                existing_nullable=False,
            )


def downgrade() -> None:
    for table in ("users", "clients"):
        with op.batch_alter_table(table) as batch:
            batch.alter_column(
                "settings",
                existing_type=sa.Text(),
                type_=sa.String(length=2000),
                existing_nullable=False,
            )
