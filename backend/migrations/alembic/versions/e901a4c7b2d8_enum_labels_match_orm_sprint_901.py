"""Sprint 901: five enum types get the labels the ORM writes.

Revision ID: e901a4c7b2d8
Revises: d881b3c5e7f9
Create Date: 2026-11-30

WHY
---
``Enum(PyEnum)`` with no ``values_callable`` binds the member NAME
(``ACCOUNT``). The old chain created these five types after production's
``create_all`` build, spelled lowercase (``account``), so on production every
insert into ``analytical_expectations`` and ``uncorrected_misstatements`` was
rejected (``invalid input value for enum``). Found by diffing a schema-only
restore of the 2026-11-29 backup against the models; neither table held a row.

``ALTER TYPE ... RENAME VALUE`` keeps each label's identity, so stored rows and
the two column defaults (``not_evaluated``, ``not_yet_reviewed``) follow the
rename. Each rename runs only if the old label is present, so this is safe to
re-run. PostgreSQL only: SQLite stores the ORM's strings as VARCHAR.
"""

from collections.abc import Sequence

from alembic import op
from sqlalchemy import text

revision: str = "e901a4c7b2d8"
down_revision: str | Sequence[str] | None = "d881b3c5e7f9"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


LOWERCASE_TYPES: dict[str, tuple[str, ...]] = {
    "expectationresultstatus": ("not_evaluated", "within_threshold", "exceeds_threshold"),
    "expectationtargettype": ("account", "balance", "ratio", "flux_line"),
    "misstatementclassification": ("factual", "judgmental", "projected"),
    "misstatementdisposition": ("not_yet_reviewed", "auditor_proposes_correction", "auditor_accepts_as_immaterial"),
    "misstatementsourcetype": ("adjusting_entry_passed", "sample_projection", "known_error"),
}


def _labels(type_name: str) -> set[str]:
    rows = op.get_bind().execute(
        text("SELECT e.enumlabel FROM pg_enum e JOIN pg_type t ON t.oid = e.enumtypid WHERE t.typname = :name"),
        {"name": type_name},
    )
    return {r[0] for r in rows}


def _rename(to_upper: bool) -> None:
    if op.get_bind().dialect.name != "postgresql":
        return
    for type_name, labels in LOWERCASE_TYPES.items():
        present = _labels(type_name)
        for label in labels:
            old, new = (label, label.upper()) if to_upper else (label.upper(), label)
            if old in present and new not in present:
                op.execute(f"ALTER TYPE {type_name} RENAME VALUE '{old}' TO '{new}'")


def upgrade() -> None:
    _rename(to_upper=True)


def downgrade() -> None:
    _rename(to_upper=False)
