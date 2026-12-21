"""Sprint 987: drop 38 indexes that duplicate another index; add 2 the models expect.

Revision ID: b987c4d2e1f0
Revises: a920c7e1d5b3
Create Date: 2026-12-19

WHY
---
Every index is written on every INSERT/UPDATE/DELETE and takes disk and
cache. These 38 serve no query that another index on the same table does not
already serve (Sprint 821, item 1):

* 28 ``ix_<table>_id`` — the models declared ``primary_key=True, index=True``,
  so each table carried the primary key's own unique index plus a second,
  non-unique index on the same column.
* 10 single-column indexes whose column is the leading column of a composite
  index or unique constraint on the same table. A B-tree on ``(a, b)`` answers
  every lookup on ``a`` alone, including the foreign-key lookups that
  ``ON DELETE CASCADE`` and the parent-row check run; each of the ten columns
  keeps that composite, so no foreign key loses its index.

The models no longer declare any of them (``index=True`` removed).

It also creates the two ``archived_at`` indexes the models have always
declared (``SoftDeleteMixin``) and the chain never built:
``ix_analytical_expectations_archived_at`` and
``ix_uncorrected_misstatements_archived_at``. Production lacks both (they are
absent from the baseline, which was reflected from production). With them,
``create_all()`` and this chain build exactly the same index set, which
``tests/test_sprint_987_duplicate_indexes.py`` now checks.

SAFETY ON POSTGRESQL (production, Neon)
---------------------------------------
* Index-only: no table, column, constraint or row changes. The release being
  replaced runs unchanged without these indexes (expand/contract safe).
* ``DROP INDEX`` takes an ACCESS EXCLUSIVE lock on its table until the
  migration's transaction commits. The tables are small (pre-launch), so each
  drop is a catalog change measured in milliseconds. ``lock_timeout`` is set to
  5 s for this migration: if a long transaction holds a table, the migration
  fails and rolls back whole (PostgreSQL DDL is transactional) instead of
  queueing every query on that table behind it; the deploy then fails and
  Render keeps the running release. Re-deploy to retry.
* ``DROP INDEX CONCURRENTLY`` is not used: it cannot run inside the
  transaction ``env.py`` opens, a failure part-way would leave a partial
  state, and there is no precedent for it in this chain. At this table size
  it would buy nothing.
* The two ``CREATE INDEX`` statements block writes (not reads) on their tables
  while they build; both tables held no rows when the baseline was taken.

DOWNGRADE
---------
Recreates all 38 with the names and columns the baseline gave them
(``CREATE INDEX``, non-unique, ``IF NOT EXISTS``) and drops the two
``archived_at`` indexes. A plain ``CREATE INDEX`` blocks writes (not reads) on
its table while it builds; at this size, well under a second per index.
"""

from collections.abc import Sequence

from alembic import op

revision: str = "b987c4d2e1f0"
down_revision: str | Sequence[str] | None = "a920c7e1d5b3"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


# (table, index) — each duplicates the table's primary-key index on ``id``.
PRIMARY_KEY_DUPLICATES: tuple[tuple[str, str], ...] = tuple(
    (table, f"ix_{table}_id")
    for table in (
        "activity_logs",
        "admin_audit_logs",
        "analytical_expectations",
        "billing_events",
        "checkout_attempts",
        "clients",
        "diagnostic_summaries",
        "dunning_episodes",
        "email_verification_tokens",
        "engagements",
        "export_shares",
        "firm_branding",
        "follow_up_item_comments",
        "follow_up_items",
        "organization_invites",
        "organization_members",
        "organizations",
        "password_reset_tokens",
        "promo_redemptions",
        "refresh_tokens",
        "subscriptions",
        "team_activity_logs",
        "tool_activities",
        "tool_runs",
        "tool_sessions",
        "uncorrected_misstatements",
        "users",
        "waitlist_signups",
    )
)

# (table, index, column, the composite that keeps serving lookups on column)
COMPOSITE_PREFIXES: tuple[tuple[str, str, str, str], ...] = (
    (
        "analytical_expectations",
        "ix_analytical_expectations_engagement_id",
        "engagement_id",
        "ix_analytical_expectations_eng_status",
    ),
    ("dunning_episodes", "ix_dunning_episodes_subscription_id", "subscription_id", "ix_dunning_sub_state"),
    (
        "follow_up_item_comments",
        "ix_follow_up_item_comments_follow_up_item_id",
        "follow_up_item_id",
        "ix_comment_item_parent",
    ),
    ("follow_up_items", "ix_follow_up_items_engagement_id", "engagement_id", "ix_follow_up_engagement_severity"),
    ("promo_redemptions", "ix_promo_redemptions_user_id", "user_id", "uq_promo_redemptions_user_code"),
    (
        "team_activity_logs",
        "ix_team_activity_logs_organization_id",
        "organization_id",
        "ix_team_activity_org_created",
    ),
    ("tool_activities", "ix_tool_activities_user_id", "user_id", "ix_tool_activities_user_timestamp"),
    ("tool_runs", "ix_tool_runs_engagement_id", "engagement_id", "ix_tool_runs_engagement_tool"),
    ("tool_sessions", "ix_tool_sessions_user_id", "user_id", "uq_tool_session_user_tool"),
    (
        "uncorrected_misstatements",
        "ix_uncorrected_misstatements_engagement_id",
        "engagement_id",
        "ix_uncorrected_misstatements_eng_classification",
    ),
)

# (table, index, column) for every index this revision drops.
DROPPED: tuple[tuple[str, str, str], ...] = tuple((t, i, "id") for t, i in PRIMARY_KEY_DUPLICATES) + tuple(
    (t, i, c) for t, i, c, _ in COMPOSITE_PREFIXES
)


# (table, index, column) the models declare and the chain never created.
CREATED: tuple[tuple[str, str, str], ...] = (
    ("analytical_expectations", "ix_analytical_expectations_archived_at", "archived_at"),
    ("uncorrected_misstatements", "ix_uncorrected_misstatements_archived_at", "archived_at"),
)


def _is_postgresql() -> bool:
    return op.get_context().dialect.name == "postgresql"


def upgrade() -> None:
    if _is_postgresql():
        op.execute("SET LOCAL lock_timeout = '5s'")
    for table, index, _column in DROPPED:
        op.drop_index(index, table_name=table, if_exists=True)
    for table, index, column in CREATED:
        op.create_index(index, table, [column], unique=False, if_not_exists=True)
    if _is_postgresql():
        op.execute("SET LOCAL lock_timeout = DEFAULT")


def downgrade() -> None:
    for table, index, _column in CREATED:
        op.drop_index(index, table_name=table, if_exists=True)
    for table, index, column in DROPPED:
        op.create_index(index, table, [column], unique=False, if_not_exists=True)
