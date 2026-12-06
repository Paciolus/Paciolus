"""Sprint 914: refresh-token chains carry their sign-in time and "Remember me".

Revision ID: f914b2c6d1a3
Revises: e901a4c7b2d8
Create Date: 2026-12-04

WHY
---
Every rotation issued a fresh 7-day token, so one sign-in could be refreshed
forever, and the refresh route always re-issued a session cookie, so "Remember
me" ended at the first rotation. Each token now records when its chain began
and whether the user chose "Remember me"; rotation copies both forward and
refuses a chain older than the configured maximum (30 days with "Remember me",
7 without).

Both columns are additive. ``session_started_at`` is NULL on existing rows
(the chain then starts at that token's ``created_at``); ``remember_me``
defaults to false, which is what every existing session cookie already is.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "f914b2c6d1a3"
down_revision: str | Sequence[str] | None = "e901a4c7b2d8"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("refresh_tokens") as batch:
        batch.add_column(sa.Column("session_started_at", sa.DateTime(), nullable=True))
        batch.add_column(sa.Column("remember_me", sa.Boolean(), server_default=sa.false(), nullable=False))


def downgrade() -> None:
    with op.batch_alter_table("refresh_tokens") as batch:
        batch.drop_column("remember_me")
        batch.drop_column("session_started_at")
