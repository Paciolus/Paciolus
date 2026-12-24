"""Sprint 1061: add ACCOUNT_TERMINATED and ACCOUNT_REINSTATED to adminactiontype.

Revision ID: c1061b4f8e30
Revises: c1060a7e5d21
Create Date: 2026-12-24

The superadmin terminate and reinstate routes
(``POST /internal/admin/users/{id}/terminate`` and ``.../reinstate``) record
admin audit entries. ``admin_audit_logs.action_type`` is
``Enum(AdminActionType)`` with no ``values_callable``, so SQLAlchemy binds the
member NAME; those are the labels added here (as Sprint 844's b9d3f6a2c418 did
for ACCOUNT_ERASED). SQLite stores the column as VARCHAR, so this is a no-op
there. ``IF NOT EXISTS`` keeps it safe on a schema built by ``create_all()``.
"""

from collections.abc import Sequence

from alembic import op

revision: str = "c1061b4f8e30"
down_revision: str | Sequence[str] | None = "c1060a7e5d21"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    if op.get_bind().dialect.name == "postgresql":
        op.execute("ALTER TYPE adminactiontype ADD VALUE IF NOT EXISTS 'ACCOUNT_TERMINATED'")
        op.execute("ALTER TYPE adminactiontype ADD VALUE IF NOT EXISTS 'ACCOUNT_REINSTATED'")


def downgrade() -> None:
    # PostgreSQL cannot drop an enum label without recreating the type; the
    # additions are harmless to leave in place.
    pass
