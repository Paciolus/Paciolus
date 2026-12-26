"""Revoked impersonation tokens (Sprint 988, council 2026-11-25 O-5).

One row per impersonation token a superadmin has ended through
``POST /internal/admin/impersonate/stop``. ``require_current_user`` rejects an
impersonation token whose ``jti`` has a row here, on every method.

This replaced a Render Key Value set. That instance is free, non-persistent and
``allkeys_lru``, so a restart or an eviction could drop a revocation and bring
an ended session back to life. A row here survives both and is shared by every
worker.

Rows are deleted by the cleanup scheduler once ``expires_at`` has passed; by
then the token itself has expired (``expires_at`` is the token's ``exp`` plus
a margin), so a deleted row can never revive a token.

ZERO-STORAGE: a random token id, the admin's user id and two timestamps.
"""

from datetime import UTC, datetime

from sqlalchemy import DateTime, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column

from database import Base


def _utcnow_naive() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)


class ImpersonationRevocation(Base):
    """An impersonation token that has been ended before it expired."""

    __tablename__ = "impersonation_revocations"

    # The token's ``jti`` (32 hex characters today). The primary key's index is
    # the lookup ``require_current_user`` makes.
    jti: Mapped[str] = mapped_column(String(64), primary_key=True)
    # The superadmin who ended it. No foreign key: the row lives at most a day
    # and the admin audit log is the permanent record.
    revoked_by_user_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    revoked_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=_utcnow_naive, server_default=func.now()
    )
    # Naive UTC. Safe to delete after this moment: the token has expired.
    expires_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, index=True)

    def __repr__(self) -> str:
        return f"<ImpersonationRevocation(jti={self.jti[:8]}…, expires_at={self.expires_at})>"
