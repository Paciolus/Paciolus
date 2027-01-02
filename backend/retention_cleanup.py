"""
Retention cleanup for persisted aggregate metadata. Uses soft-delete, not hard-delete.

Deterministic, idempotent cleanup of time-bounded metadata tables.
Runs at app startup via lifespan. Archives rows older than the
configured retention window by setting ``archived_at``.

ZERO-STORAGE NOTE: These tables store only aggregate metadata
(counts, totals, hashes) — never raw financial data. Retention
cleanup is a privacy/hygiene measure, not a data-loss risk.
"""

import logging
from datetime import UTC, datetime, timedelta

from sqlalchemy.orm import Session

# Retention window (days). Applies to:
#   - activity_logs.timestamp
#   - diagnostic_summaries.timestamp
# Default: 365 days (1 year).  Override via RETENTION_DAYS env var; config
# refuses to start on zero or a negative value.
from config import RETENTION_DAYS

logger = logging.getLogger(__name__)


def cleanup_expired_activity_logs(db: Session, *, cutoff: datetime | None = None) -> int:
    """Archive activity_logs older than the retention cutoff (soft-delete).

    Returns the number of rows archived.  Idempotent: repeated calls
    with the same cutoff archive nothing on second run (already-archived
    rows are skipped).
    """
    from models import ActivityLog

    if cutoff is None:
        cutoff = datetime.now(UTC) - timedelta(days=RETENTION_DAYS)

    archived = (
        db.query(ActivityLog)
        .filter(
            ActivityLog.timestamp < cutoff,
            ActivityLog.archived_at.is_(None),
        )
        .update(
            {
                "archived_at": cutoff,
                "archive_reason": "retention_policy",
            },
            synchronize_session=False,
        )
    )

    if archived > 0:
        db.commit()
    return archived


def cleanup_expired_diagnostic_summaries(db: Session, *, cutoff: datetime | None = None) -> int:
    """Archive diagnostic_summaries older than the retention cutoff (soft-delete).

    Returns the number of rows archived.  Idempotent: repeated calls
    with the same cutoff archive nothing on second run.
    """
    from models import DiagnosticSummary

    if cutoff is None:
        cutoff = datetime.now(UTC) - timedelta(days=RETENTION_DAYS)

    archived = (
        db.query(DiagnosticSummary)
        .filter(
            DiagnosticSummary.timestamp < cutoff,
            DiagnosticSummary.archived_at.is_(None),
        )
        .update(
            {
                "archived_at": cutoff,
                "archive_reason": "retention_policy",
            },
            synchronize_session=False,
        )
    )

    if archived > 0:
        db.commit()
    return archived


def cleanup_legacy_passcode_shares(db: Session) -> int:
    """Revoke live shares whose passcode is a SHA-256 hash.

    An ``export_shares`` row whose ``passcode_hash`` is a 64-char hex SHA-256 cannot be verified at runtime
    and silently 403s any recipient. Shares have ≤48h TTL so such rows drain by themselves, but having the
    nightly job revoke them means owners see "revoked" rather than recipients seeing a silent "invalid
    passcode" wall.

    Best-effort: swallows unexpected exceptions rather than blocking the
    rest of the retention cleanup.  Returns the count of rows revoked.
    """
    try:
        from scripts.invalidate_legacy_passcode_shares import invalidate_legacy_shares

        summary = invalidate_legacy_shares(db, apply=True, verbose=False)
        if summary["count"] > 0:
            db.commit()
        return int(summary["count"])
    except Exception as e:
        logger.warning("Legacy passcode cleanup skipped: %s", e)
        return 0


def purge_old_security_events(db: Session, *, cutoff: datetime | None = None) -> int:
    """Hard-delete security events older than the retention window.

    ``security_events`` is an operational security log, not an audit-trail
    table, so rows past retention are deleted rather than archived.
    """
    from security_event_model import SECURITY_EVENT_RETENTION_DAYS, SecurityEvent

    if cutoff is None:
        cutoff = datetime.now(UTC) - timedelta(days=SECURITY_EVENT_RETENTION_DAYS)
    deleted = db.query(SecurityEvent).filter(SecurityEvent.created_at < cutoff).delete(synchronize_session=False)
    if deleted:
        db.commit()
    return int(deleted)


def run_retention_cleanup(db: Session) -> dict[str, int]:
    """Run all retention cleanup tasks.  Called from app lifespan.

    Returns a dict of {table_name: archived_count} for logging.
    Only logs aggregate counts — no sensitive data.
    """
    results: dict[str, int] = {}

    results["activity_logs"] = cleanup_expired_activity_logs(db)
    results["diagnostic_summaries"] = cleanup_expired_diagnostic_summaries(db)
    results["legacy_passcode_shares"] = cleanup_legacy_passcode_shares(db)
    results["security_events"] = purge_old_security_events(db)

    total = sum(results.values())
    if total > 0:
        logger.info(
            "Retention cleanup: archived %d activity_logs, %d diagnostic_summaries, "
            "revoked %d legacy-passcode shares, deleted %d security events (retention=%d days)",
            results["activity_logs"],
            results["diagnostic_summaries"],
            results["legacy_passcode_shares"],
            results["security_events"],
            RETENTION_DAYS,
        )
    return results
