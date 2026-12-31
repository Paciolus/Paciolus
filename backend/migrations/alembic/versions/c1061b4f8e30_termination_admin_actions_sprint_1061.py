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

``ADDED_ENUM_LABELS`` declares the additions so
``tests/test_migration_baseline_matches_orm.py`` can apply them to the baseline's
labels. PostgreSQL cannot drop an enum label, so the downgrade rebuilds the type
without them; it refuses while an admin audit entry uses one, because those
entries are append-only.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "c1061b4f8e30"
down_revision: str | Sequence[str] | None = "c1060a7e5d21"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

ADDED_ENUM_LABELS: dict[str, tuple[str, ...]] = {
    "adminactiontype": ("ACCOUNT_TERMINATED", "ACCOUNT_REINSTATED"),
}


def upgrade() -> None:
    if op.get_bind().dialect.name != "postgresql":
        return
    for type_name, labels in ADDED_ENUM_LABELS.items():
        for label in labels:
            op.execute(f"ALTER TYPE {type_name} ADD VALUE IF NOT EXISTS '{label}'")


def downgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name != "postgresql":
        return
    added = ADDED_ENUM_LABELS["adminactiontype"]
    in_use = bind.execute(
        sa.text("SELECT count(*) FROM admin_audit_logs WHERE action_type::text = ANY(:labels)"),
        {"labels": list(added)},
    ).scalar()
    if in_use:
        raise RuntimeError(
            f"{in_use} admin audit entries use {', '.join(added)}; the audit log is append-only, "
            "so this downgrade will not remove those labels."
        )
    kept = [
        row[0]
        for row in bind.execute(
            sa.text(
                "SELECT e.enumlabel FROM pg_enum e JOIN pg_type t ON t.oid = e.enumtypid "
                "WHERE t.typname = 'adminactiontype' ORDER BY e.enumsortorder"
            )
        )
        if row[0] not in added
    ]
    labels_sql = ", ".join(f"'{label}'" for label in kept)
    op.execute("ALTER TYPE adminactiontype RENAME TO adminactiontype_sprint1061_old")
    op.execute(f"CREATE TYPE adminactiontype AS ENUM ({labels_sql})")
    op.execute(
        "ALTER TABLE admin_audit_logs ALTER COLUMN action_type TYPE adminactiontype "
        "USING action_type::text::adminactiontype"
    )
    op.execute("DROP TYPE adminactiontype_sprint1061_old")
