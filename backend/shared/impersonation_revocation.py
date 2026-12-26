"""Impersonation token revocation store (Sprint 661; PostgreSQL since Sprint 988).

``POST /internal/admin/impersonate/stop`` records the token's ``jti`` here, and
``auth.require_current_user`` rejects an impersonation token whose ``jti`` is
recorded, on every method.

Sprint 988 (council 2026-11-25 O-5): revocations moved from Render Key Value
into the ``impersonation_revocations`` table. The Key Value instance is free,
non-persistent and ``allkeys_lru``: a restart or an eviction could drop a
revocation and bring an ended session back. Its in-process fallback was not
shared between workers either (Sprints 877 and 914 made both cases fail closed).
A database row has neither problem, and every environment — production,
development, tests — now uses the same store.

Failure semantics (no weaker than before):

* ``is_revoked`` answers True when the database cannot be read (fail closed).
  Only impersonation tokens — superadmin, read-only, 15 minutes — reach it, so
  no ordinary sign-in depends on it, and no ordinary request pays a query.
* ``revoke`` raises ``RevocationUnavailable`` when the row cannot be written;
  the stop endpoint answers 503 and the admin retries.
"""

from __future__ import annotations

import logging
from datetime import UTC, datetime, timedelta
from typing import Optional

from sqlalchemy import delete, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from impersonation_revocation_model import ImpersonationRevocation

_logger = logging.getLogger(__name__)

# A row outlives its token by this much, so a clock difference between workers
# can never let a row go while its token still decodes.
EXPIRY_MARGIN = timedelta(minutes=1)


class RevocationUnavailable(RuntimeError):
    """The revocation could not be recorded where every worker will see it."""


def _utcnow_naive() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)


def _insert_ignoring_duplicates(db: Session, values: dict) -> None:
    """Insert one row; a second stop of the same token is a no-op, not an error."""
    dialect = db.get_bind().dialect.name
    if dialect == "postgresql":
        from sqlalchemy.dialects.postgresql import insert as pg_insert

        db.execute(pg_insert(ImpersonationRevocation).values(**values).on_conflict_do_nothing(index_elements=["jti"]))
    elif dialect == "sqlite":
        from sqlalchemy.dialects.sqlite import insert as sqlite_insert

        db.execute(
            sqlite_insert(ImpersonationRevocation).values(**values).on_conflict_do_nothing(index_elements=["jti"])
        )
    else:  # pragma: no cover - only PostgreSQL and SQLite are supported
        if db.get(ImpersonationRevocation, values["jti"]) is None:
            db.add(ImpersonationRevocation(**values))
            db.flush()


def revoke(db: Session, jti: str, token_expires_at: datetime, revoked_by_user_id: Optional[int] = None) -> None:
    """Record that the impersonation token ``jti`` has been ended.

    The row is written in ``db``'s transaction; the caller commits it (the stop
    endpoint commits it together with the admin audit entry).

    Args:
        token_expires_at: the token's ``exp``. The row is kept until a minute
            after it (or a minute from now, for a token that has already expired).

    Raises:
        RevocationUnavailable: the row could not be written.
    """
    if not jti:
        return
    if token_expires_at.tzinfo is not None:
        token_expires_at = token_expires_at.astimezone(UTC).replace(tzinfo=None)
    now = _utcnow_naive()
    expires_at = max(token_expires_at, now) + EXPIRY_MARGIN
    try:
        _insert_ignoring_duplicates(
            db,
            {"jti": jti, "revoked_by_user_id": revoked_by_user_id, "revoked_at": now, "expires_at": expires_at},
        )
    except SQLAlchemyError as exc:
        _logger.warning("Impersonation revocation could not be written: %s", type(exc).__name__)
        db.rollback()
        raise RevocationUnavailable("Impersonation revocation could not be recorded") from exc


def is_revoked(db: Session, jti: Optional[str]) -> bool:
    """True when ``jti`` has been revoked — or when that cannot be confirmed.

    A recorded row means revoked whether or not its ``expires_at`` has passed:
    only the cleanup job removes rows, and only after the token has expired.
    """
    if not jti:
        return False
    try:
        found = db.execute(
            select(ImpersonationRevocation.jti).where(ImpersonationRevocation.jti == jti).limit(1)
        ).first()
    except SQLAlchemyError as exc:
        # Fail closed: "cannot confirm" must mean "revoked", not "valid".
        _logger.warning("Impersonation revocation check failed: %s", type(exc).__name__)
        try:
            db.rollback()
        except SQLAlchemyError:  # pragma: no cover - the connection is already gone
            pass
        return True
    return found is not None


def cleanup_expired_impersonation_revocations(db: Session) -> int:
    """Delete revocations whose token has expired. Returns the number deleted."""
    result = db.execute(delete(ImpersonationRevocation).where(ImpersonationRevocation.expires_at < _utcnow_naive()))
    count = int(getattr(result, "rowcount", 0) or 0)
    if count:
        db.commit()
    return count
