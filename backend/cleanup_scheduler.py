"""
Recurring Cleanup Scheduler — Sprint 307

In-process APScheduler BackgroundScheduler that runs cleanup jobs on fixed
intervals.  Supplements the cold-start cleanup in main.py lifespan so that
long-running servers don't accumulate stale tokens, sessions, or metadata.

Architecture:
- APScheduler 3.x BackgroundScheduler with a single ThreadPoolExecutor worker
- coalesce=True + max_instances=1: missed triggers coalesce, no overlap
- All cleanup functions are idempotent (DELETE WHERE ts < cutoff)
- Each job creates its own SessionLocal() — not request-scoped
- AUDIT-06 FIX 3: DB-backed execution lock prevents multi-worker duplication
- Each job has one scheduler_locks row, kept between runs. It holds the lock, the
  earliest time the next run may start (so each interval has one run across all
  workers) and how the last run ended

Telemetry:
- Structured logging only (aggregate counts, durations) — Zero-Storage compliant
- No financial data, PII, or account details in any log entry

Watchdog:
- Runs every 5 minutes, warns if any job is overdue by >2x its interval, or
  has not finished its first run after startup within FIRST_RUN_GRACE of it
- It runs in this process, so it cannot report a dead scheduler. For the account
  deletion job, GET /health/deletion-job answers that from the database
"""

from __future__ import annotations

import itertools
import logging
import os
import time
from collections.abc import Callable, Generator
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Any

from config import (
    CLEANUP_REFRESH_TOKEN_INTERVAL_MINUTES,
    CLEANUP_RETENTION_INTERVAL_HOURS,
    CLEANUP_SCHEDULER_ENABLED,
    CLEANUP_TOOL_SESSION_INTERVAL_MINUTES,
    CLEANUP_VERIFICATION_TOKEN_INTERVAL_MINUTES,
)

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Module-level state
# ---------------------------------------------------------------------------

_scheduler = None
_scheduler_started_at: datetime | None = None

# Every interval job's interval (job_name → timedelta): the watchdog's overdue
# check and the minimum gap between two runs both come from it.
_EXPECTED_INTERVALS: dict[str, timedelta] = {
    "refresh_tokens": timedelta(minutes=CLEANUP_REFRESH_TOKEN_INTERVAL_MINUTES),
    "verification_tokens": timedelta(minutes=CLEANUP_VERIFICATION_TOKEN_INTERVAL_MINUTES),
    "tool_sessions": timedelta(minutes=CLEANUP_TOOL_SESSION_INTERVAL_MINUTES),
    "retention_cleanup": timedelta(hours=CLEANUP_RETENTION_INTERVAL_HOURS),
    "verify_database_tls": timedelta(hours=24),
    "expired_export_shares": timedelta(minutes=10),
    "reconcile_export_share_objects": timedelta(hours=1),
    "account_deletion": timedelta(hours=1),  # Sprint 1062
    "reset_upload_quotas": timedelta(hours=1),
    "team_activity_cleanup": timedelta(hours=24),
    "expired_upload_dedup": timedelta(hours=1),
    "dunning_grace_period": timedelta(hours=1),
}

# Every worker runs its own scheduler, so each interval has one trigger per
# worker, seconds or minutes apart. A job may start again only once this share
# of its interval has passed since its last start. Below 1 so that jitter and a
# late start never make a worker skip its own next run.
MIN_GAP_FRACTION = 0.8

# Sprint 880 (DH-08): a dead share link's file must be gone within one hour of
# the link stopping. A 10-minute pass leaves 50 minutes for failed deletes to be
# retried; past one hour the purge warns.
EXPORT_SHARE_PURGE_INTERVAL_MINUTES = 10
EXPORT_SHARE_DELETE_DEADLINE = timedelta(hours=1)
# Sprint 880 (DH-09): a share row is committed "pending" before its upload. A
# pending row older than this belongs to a create that failed or died; the purge
# removes its file and then the row. The reconciliation pass leaves bucket
# objects younger than this alone, since their create may still be in flight.
EXPORT_SHARE_PENDING_GRACE = timedelta(minutes=10)

WATCHDOG_INTERVAL_MINUTES = 5

# Sprint 1143: every interval job first runs this long after startup, then once
# per interval. It used to wait one whole interval, and Render restarts the
# server on every deploy: with a deploy most days, the daily jobs (team activity
# purge, database TLS evidence, scheduled retention) never ran. The lock's
# minimum gap still holds each job to one run per interval across restarts and
# workers, so a restart soon after a run does not repeat it.
FIRST_RUN_DELAY = timedelta(minutes=5)
FIRST_RUN_STAGGER = timedelta(seconds=20)
# A job that is due at its first run after startup and has not finished one this
# long after that is overdue, whatever its interval.
FIRST_RUN_GRACE = timedelta(minutes=30)


def _min_gap(job_name: str) -> timedelta:
    """The least time between two starts of a job, whichever workers run it."""
    return _EXPECTED_INTERVALS.get(job_name, timedelta(0)) * MIN_GAP_FRACTION


# ---------------------------------------------------------------------------
# Telemetry
# ---------------------------------------------------------------------------


@dataclass
class CleanupTelemetry:
    """Structured telemetry for a single cleanup job run."""

    job_name: str
    started_at: str  # ISO 8601
    duration_ms: float
    records_processed: int
    error: str | None = field(default=None)
    # Sprint 732: fully-qualified exception type (e.g.
    # ``sqlalchemy.exc.InternalError``) to disambiguate the bare class
    # name in `error`. ``sanitize_exception`` strips the actual message
    # to keep PII / secrets out of logs, so the class name alone was
    # ambiguous — Python, SQLAlchemy, and psycopg2 all expose
    # ``InternalError`` types. The FQN is module-path metadata, not a
    # message, so it carries no PII risk.
    error_type_fqn: str | None = field(default=None)
    # Sprint 732 follow-up: ``error_type_fqn`` resolved the ambiguity to
    # ``sqlalchemy.exc.InternalError`` but that's the SQLAlchemy wrapper.
    # The actual leaf cause lives in ``caught_exc.__cause__`` (explicit
    # ``raise X from Y`` chain) and ``caught_exc.orig`` (SQLAlchemy
    # DBAPIError attribute holding the wrapped psycopg2 exception). For
    # psycopg2 errors, ``orig.pgcode`` is the Postgres SQLSTATE
    # (e.g. ``08006`` connection_failure, ``57P01`` admin_shutdown) —
    # standardized error codes, no PII.
    error_cause_fqn: str | None = field(default=None)
    error_orig_fqn: str | None = field(default=None)
    error_orig_pgcode: str | None = field(default=None)

    def to_log_dict(self) -> dict:
        """Return a dict suitable for structured logging."""
        d: dict = {
            "event": "cleanup_job",
            "job_name": self.job_name,
            "started_at": self.started_at,
            "duration_ms": round(self.duration_ms, 2),
            "records_processed": self.records_processed,
        }
        if self.error is not None:
            d["error"] = self.error
        if self.error_type_fqn is not None:
            d["error_type_fqn"] = self.error_type_fqn
        if self.error_cause_fqn is not None:
            d["error_cause_fqn"] = self.error_cause_fqn
        if self.error_orig_fqn is not None:
            d["error_orig_fqn"] = self.error_orig_fqn
        if self.error_orig_pgcode is not None:
            d["error_orig_pgcode"] = self.error_orig_pgcode
        return d


# ---------------------------------------------------------------------------
# AUDIT-06 FIX 3: DB-backed execution lock
# ---------------------------------------------------------------------------

_WORKER_ID = f"worker-{os.getpid()}"
LOCK_TTL_SECONDS = 600


def _utc_now() -> datetime:
    """Naive UTC, which is what the scheduler_locks columns hold."""
    return datetime.now(UTC).replace(tzinfo=None)


@contextmanager
def with_scheduler_lock(
    job_name: str,
    db: Any,
    ttl_seconds: float = LOCK_TTL_SECONDS,
    *,
    min_gap: timedelta = timedelta(0),
    reported_failure: Callable[[], bool] | None = None,
) -> Generator[bool, None, None]:
    """Acquire a DB-backed lock for a scheduled job, and record how the run ended.

    Uses INSERT ... ON CONFLICT to atomically acquire the lock.
    If the lock is held and not expired, skips execution.

    On completion the row stays, with ``expires_at`` moved to ``min_gap`` after
    this run's start: until then a second worker's trigger for the same interval
    is skipped. A run that dies never gets that far, so its lock expires after
    ``ttl_seconds`` as before.

    The outcome is ``error`` when the body raised or ``reported_failure`` (read
    once the body has finished) returns true, else ``ok``.

    Yields True if lock was acquired, False if skipped.
    """
    from sqlalchemy import DateTime, bindparam, text, update

    from scheduler_lock_model import SchedulerLock

    started = _utc_now()

    # Attempt upsert: acquire lock if not held or expired
    # Works on both PostgreSQL (ON CONFLICT) and SQLite (ON CONFLICT)
    result = db.execute(
        text(
            "INSERT INTO scheduler_locks (job_name, locked_at, locked_by, expires_at) "
            "VALUES (:job_name, :locked_at, :locked_by, :expires_at) "
            "ON CONFLICT (job_name) DO UPDATE "
            "SET locked_at = :locked_at, locked_by = :locked_by, expires_at = :expires_at "
            "WHERE scheduler_locks.expires_at <= :locked_at"
        ).bindparams(bindparam("locked_at", type_=DateTime), bindparam("expires_at", type_=DateTime)),
        {
            "job_name": job_name,
            "locked_at": started,
            "locked_by": _WORKER_ID,
            "expires_at": started + timedelta(seconds=ttl_seconds),
        },
    )
    db.commit()

    if result.rowcount == 0:
        # Another worker is running it, or already ran it this interval — skip
        logger.debug("Scheduler lock held for '%s', skipping", job_name)
        yield False
        return

    succeeded = False
    try:
        yield True
        succeeded = not (reported_failure is not None and reported_failure())
    finally:
        finished = _utc_now()
        values: dict[str, Any] = {
            "expires_at": started + min_gap,
            "last_finished_at": finished,
            "last_outcome": "ok" if succeeded else "error",
        }
        if succeeded:
            values["last_ok_at"] = finished
        # locked_at as well as locked_by: two containers can share a process ID,
        # and a run that outlived its lock must not release the next holder's.
        db.execute(
            update(SchedulerLock)
            .where(
                SchedulerLock.job_name == job_name,
                SchedulerLock.locked_by == _WORKER_ID,
                SchedulerLock.locked_at == started,
            )
            .values(**values)
            .execution_options(synchronize_session=False)
        )
        db.commit()


# ---------------------------------------------------------------------------
# Generic job wrapper
# ---------------------------------------------------------------------------


def _run_cleanup_job(
    job_name: str,
    cleanup_func: Callable[..., object],
    *,
    is_retention: bool = False,
    reported_failure: Callable[[], bool] | None = None,
) -> None:
    """Execute a cleanup function with telemetry, DB-backed lock, and its own DB session.

    AUDIT-06 FIX 3: Acquires a DB lock before executing to prevent
    multi-worker duplication under Gunicorn WEB_CONCURRENCY > 1. The lock also
    enforces the job's minimum gap, so each interval has one run.

    Args:
        job_name: Human-readable name for logging.
        cleanup_func: Callable(db) -> int  OR  Callable(db) -> dict[str, int]
            (retention returns a dict of {table: count}).
        is_retention: If True, sum dict values for records_deleted.
        reported_failure: Read after cleanup_func returns; true records the run
            as an error although nothing was raised.
    """
    from database import SessionLocal

    started_at = datetime.now(UTC)
    t0 = time.perf_counter()
    records_processed = 0
    error_msg: str | None = None
    caught_exc: BaseException | None = None
    db = SessionLocal()
    min_gap = _min_gap(job_name)
    # A crashed run's lock must be gone before the next interval's trigger.
    ttl_seconds = min(LOCK_TTL_SECONDS, min_gap.total_seconds()) if min_gap else LOCK_TTL_SECONDS

    try:
        with with_scheduler_lock(
            job_name, db, ttl_seconds, min_gap=min_gap, reported_failure=reported_failure
        ) as acquired:
            if not acquired:
                return  # Another worker is running it, or already ran it this interval

            try:
                result = cleanup_func(db)
                if is_retention and isinstance(result, dict):
                    records_processed = sum(result.values())
                else:
                    records_processed = int(str(result))
            except Exception:
                # Sprint 740: rollback BEFORE the with_scheduler_lock finally
                # block executes its `UPDATE scheduler_locks`. If the
                # cleanup_func body left the session in an aborted-transaction
                # state (Postgres SQLSTATE 25P02, in_failed_sql_transaction),
                # the lock-release UPDATE on that same session fails too — and
                # the 25P02 cascade propagates out, masking the original
                # exception class in `caught_exc.orig` / `__cause__`.
                #
                # Pre-Sprint-740 this masked all real cleanup failures behind
                # the generic `psycopg2.errors.InFailedSqlTransaction` cascade
                # symptom, defeating Sprint 732's leaf-class observability.
                # The rollback here resets the session so the lock release
                # runs cleanly and the original exception's class surfaces in
                # `error_orig_fqn` for triage.
                db.rollback()
                raise
    except Exception as exc:
        from shared.log_sanitizer import sanitize_exception

        error_msg = sanitize_exception(exc, context="scheduled cleanup")
        caught_exc = exc

        # Sprint 711 Bug 2: capture exception explicitly while still inside the
        # except block so the traceback survives. The deferred logger.error
        # below loses sys.exc_info() context; Sentry's logging integration was
        # only attaching the message, dropping the actual exception type +
        # frames (104 events accumulated as untriageable "InternalError").
        try:
            import sentry_sdk

            sentry_sdk.capture_exception(exc)
        except Exception:  # noqa: BLE001 — telemetry must never mask the original
            pass
    finally:
        # Defensive rollback: if cleanup_func or with_scheduler_lock raised
        # mid-transaction, the session can be in an aborted state. close()
        # alone does not always recover the connection cleanly under psycopg2
        # — explicit rollback first prevents subsequent jobs from inheriting
        # a poisoned connection out of the pool.
        try:
            db.rollback()
        except Exception:  # noqa: BLE001 — best-effort cleanup
            pass
        db.close()

    duration_ms = (time.perf_counter() - t0) * 1000

    error_type_fqn: str | None = None
    error_cause_fqn: str | None = None
    error_orig_fqn: str | None = None
    error_orig_pgcode: str | None = None
    if caught_exc is not None:
        # e.g. "sqlalchemy.exc.InternalError" or "psycopg2.errors.SerializationFailure"
        error_type_fqn = f"{type(caught_exc).__module__}.{type(caught_exc).__name__}"
        cause = caught_exc.__cause__
        if cause is not None:
            error_cause_fqn = f"{type(cause).__module__}.{type(cause).__name__}"
        # SQLAlchemy DBAPIError exposes `.orig` with the wrapped DBAPI exception
        # (typically a psycopg2 error). For our Neon pooler failures this is the
        # leaf class — the most diagnostic single field we can capture without
        # leaking the exception message.
        orig = getattr(caught_exc, "orig", None)
        if orig is not None:
            error_orig_fqn = f"{type(orig).__module__}.{type(orig).__name__}"
            pgcode = getattr(orig, "pgcode", None)
            if pgcode:
                error_orig_pgcode = str(pgcode)

    telemetry = CleanupTelemetry(
        job_name=job_name,
        started_at=started_at.isoformat(),
        duration_ms=duration_ms,
        records_processed=records_processed,
        error=error_msg,
        error_type_fqn=error_type_fqn,
        error_cause_fqn=error_cause_fqn,
        error_orig_fqn=error_orig_fqn,
        error_orig_pgcode=error_orig_pgcode,
    )

    if error_msg:
        logger.error("Cleanup job failed: %s", telemetry.to_log_dict(), exc_info=caught_exc)
    elif records_processed > 0:
        logger.info("Cleanup job completed: %s", telemetry.to_log_dict())
    else:
        logger.debug("Cleanup job no-op: %s", telemetry.to_log_dict())


# ---------------------------------------------------------------------------
# Thin job wrappers (lazy imports to avoid circular dependencies)
# ---------------------------------------------------------------------------


def _job_refresh_tokens() -> None:
    from auth import cleanup_expired_refresh_tokens

    _run_cleanup_job("refresh_tokens", cleanup_expired_refresh_tokens)


def _job_verification_tokens() -> None:
    from auth import cleanup_expired_verification_tokens

    _run_cleanup_job("verification_tokens", cleanup_expired_verification_tokens)


def _job_tool_sessions() -> None:
    from tool_session_model import cleanup_expired_tool_sessions

    _run_cleanup_job("tool_sessions", cleanup_expired_tool_sessions)


def _job_retention_cleanup() -> None:
    from retention_cleanup import run_retention_cleanup

    _run_cleanup_job("retention_cleanup", run_retention_cleanup, is_retention=True)


def reset_upload_quotas(db: Any) -> int:
    """Zero the upload counter for ACTIVE subscriptions past their billing period end.

    Returns the number of rows updated.

    AUDIT-06 FIX 3: a single atomic UPDATE rather than read-then-write, so a concurrent
    upload increment cannot be lost.

    Sprint 741a: this was raw SQL filtering `WHERE status = 'active'`, and it failed in
    production **every hour** with `22P02 InvalidTextRepresentation`.
    `Subscription.status` is mapped as `Enum(SubscriptionStatus)` with no
    `values_callable`, so SQLAlchemy persists the enum member *name*: the Postgres type's
    labels are `ACTIVE`, `PAST_DUE`, … and the lowercase `.value` is not among them.
    Binding the enum member through the ORM emits whatever representation the mapping
    actually uses, so the comparison cannot drift from the mapping again.

    While this was failing, any subscriber reaching their monthly cap would have stayed
    capped. (Sprint 790: it is no longer the only reset — `sync_subscription_from_stripe`
    also zeroes the counter when a renewal advances the billing period, which this job
    misses whenever the webhook lands before its next run.)
    """
    from sqlalchemy import String, cast, func, update

    from subscription_model import Subscription, SubscriptionStatus

    now = datetime.now(UTC)

    # Match the status by case-folded text rather than by bound enum member.
    #
    # PR #177 review: binding SubscriptionStatus.ACTIVE serialises to the member name
    # 'ACTIVE', which is what production's type contains (the 22P02 this sprint fixed
    # proves production has no 'active' label, i.e. it was built by create_all). But the
    # documented Alembic chain creates `subscriptionstatus` with LOWERCASE labels
    # (d5e6f7a8b9c0:27, extended by f0a1b2c3d4e5), so a chain-built database — a restore,
    # a fresh staging environment — would fail on the bound name exactly where the old
    # lowercase literal worked.
    #
    # lower(status::text) is 'active' under either convention, and on SQLite the VARCHAR
    # holds the member name and folds the same way. Not index-friendly, which does not
    # matter for an hourly maintenance UPDATE already narrowed by period end and a
    # non-zero upload count.
    #
    # The underlying disagreement between the models and the migration chain is Sprint
    # 741c; it needs a read of the live schema before anything can be reconciled.
    result = db.execute(
        update(Subscription)
        .where(
            func.lower(cast(Subscription.status, String)) == SubscriptionStatus.ACTIVE.value,
            Subscription.current_period_end.is_not(None),
            Subscription.current_period_end <= now,
            Subscription.uploads_used_current_period > 0,
        )
        # PR #227 review: assign updated_at to itself so the column's ORM
        # onupdate does not fire. The webhook handler skips Stripe events
        # created at-or-before updated_at, so a maintenance reset bumping it
        # would silently drop a renewal/cancellation event still in flight.
        .values(uploads_used_current_period=0, updated_at=Subscription.updated_at)
    )
    count = int(result.rowcount)
    if count > 0:
        db.commit()
    return count


def _job_reset_upload_quotas() -> None:
    """Scheduler entry point for :func:`reset_upload_quotas`."""
    _run_cleanup_job("reset_upload_quotas", reset_upload_quotas)


def purge_expired_export_shares(db: Any) -> int:
    """Delete expired or revoked export-share rows and their R2 objects.

    Sprint 611: rows whose bytes live in R2 also have the bucket object
    deleted.

    Sprint 840 (S8): a row is deleted only once R2 has confirmed its object
    is gone. The first version deleted every row regardless and called the
    R2 delete "best-effort", so one failed DELETE left the customer's report
    in the bucket with nothing left that pointed at it — the "retry next
    pass" its docstring promised could never happen. A row whose delete
    fails now stays (already expired or revoked, so unservable) and is
    retried on the next pass.

    Module-level (not nested) so the behaviour is directly testable
    without running the full APScheduler wrapper.
    """
    from export_share_model import ExportShare
    from shared import export_share_storage

    now = datetime.now(UTC)
    expired = db.query(ExportShare).filter(ExportShare.expires_at <= now).all()
    revoked = db.query(ExportShare).filter(ExportShare.revoked_at.isnot(None)).all()
    # Sprint 880 (DH-09): creates that committed their pending row and never
    # confirmed the upload.
    abandoned = (
        db.query(ExportShare)
        .filter(ExportShare.upload_pending.is_(True), ExportShare.created_at <= now - EXPORT_SHARE_PENDING_GRACE)
        .all()
    )
    doomed = {s.id: s for s in expired}
    doomed.update({s.id: s for s in revoked})
    doomed.update({s.id: s for s in abandoned})
    if not doomed:
        _record_overdue_share_files(now, [])
        return 0

    purgeable: list[int] = []
    kept: list[Any] = []
    for share_id, share in doomed.items():
        key = share.object_key
        if key and not export_share_storage.delete(key):
            kept.append(share)
            continue
        purgeable.append(share_id)

    if kept:
        logger.warning("Export-share purge: %d row(s) kept for retry — R2 delete not confirmed", len(kept))
    _record_overdue_share_files(now, kept)
    if not purgeable:
        return 0

    db.query(ExportShare).filter(ExportShare.id.in_(purgeable)).delete(synchronize_session=False)
    db.commit()
    return len(purgeable)


def _dead_since(share: Any) -> datetime:
    """When a share link stopped working: its revocation or its expiry, whichever came first."""
    moments: list[datetime] = [share.expires_at] + ([share.revoked_at] if share.revoked_at is not None else [])
    return min(m if m.tzinfo else m.replace(tzinfo=UTC) for m in moments)


def _record_overdue_share_files(now: datetime, kept: list[Any]) -> None:
    """Sprint 880 (DH-08): measure how long the oldest dead link's file has outlived it.

    ``kept`` are the dead shares whose file this pass could not delete. Sets the
    gauge every pass (0 when none are left) and warns once the oldest passes the
    one-hour deadline. Logs counts and ages only.
    """
    from shared.parser_metrics import export_share_oldest_undeleted_seconds

    ages = [(now - _dead_since(s)).total_seconds() for s in kept if s.object_key or s.export_data is not None]
    oldest = max(ages, default=0.0)
    export_share_oldest_undeleted_seconds.set(max(oldest, 0.0))
    if oldest > EXPORT_SHARE_DELETE_DEADLINE.total_seconds():
        logger.warning(
            "export_share_file_overdue: oldest_seconds=%d files_overdue=%d",
            int(oldest),
            sum(1 for a in ages if a > EXPORT_SHARE_DELETE_DEADLINE.total_seconds()),
        )


def _job_expired_export_shares() -> None:
    """Scheduler entry-point wrapping ``purge_expired_export_shares``."""
    _run_cleanup_job("expired_export_shares", purge_expired_export_shares)


def reconcile_export_share_objects(db: Any) -> int:
    """Delete stored share files that no share row (live or pending) points at.

    Sprint 880 (DH-09): a backstop. Every create commits its row before the
    upload and every delete removes the file before the row, so an untracked
    file means a bug or an out-of-band write; it is deleted and counted in a
    warning. The bucket is listed BEFORE the rows are read: any file in the
    listing had its row committed first, so a create racing this pass is still
    seen as tracked. Files younger than the pending grace period are left alone
    anyway. Returns the number deleted.
    """
    from export_share_model import ExportShare
    from shared import export_share_storage

    listing = export_share_storage.list_objects(export_share_storage.SHARE_PREFIX)
    if not listing:
        return 0
    tracked = {k for (k,) in db.query(ExportShare.object_key).filter(ExportShare.object_key.isnot(None))}
    cutoff = datetime.now(UTC) - EXPORT_SHARE_PENDING_GRACE
    deleted = 0
    failed = 0
    for key, modified in listing:
        if key in tracked:
            continue
        if (modified if modified.tzinfo else modified.replace(tzinfo=UTC)) > cutoff:
            continue
        if export_share_storage.delete(key):
            deleted += 1
        else:
            failed += 1
    if deleted or failed:
        logger.warning("export_share_untracked_objects: deleted=%d delete_failed=%d", deleted, failed)
    return deleted


def _job_reconcile_export_share_objects() -> None:
    """Scheduler entry-point wrapping ``reconcile_export_share_objects``."""
    _run_cleanup_job("reconcile_export_share_objects", reconcile_export_share_objects)


# ---------------------------------------------------------------------------
# Scheduled deletion of terminated accounts (Sprint 1062, pre-launch order 37C)
# ---------------------------------------------------------------------------

# Terms §12.3: a terminated account's stored data is deleted within 30 days.
# The job erases an account once it is 29.5 days past termination; running
# hourly, every account is erased by 29.5 days plus one interval.
ACCOUNT_DELETION_DEADLINE = timedelta(days=30)
ACCOUNT_DELETION_AFTER = timedelta(days=29, hours=12)
# Accounts are read in small batches, oldest first. A run stops starting new
# erasures after the time budget, well inside the scheduler lock's 600 s TTL;
# what is left is next hour's work.
ACCOUNT_DELETION_BATCH_SIZE = 20
ACCOUNT_DELETION_TIME_BUDGET_SECONDS = 300.0
# Sentry cron monitor: the job going silent for longer than the margin raises an
# alarm, as the backup workflow's check-in does.
ACCOUNT_DELETION_MONITOR_SLUG = "account-deletion-hourly"
ACCOUNT_DELETION_MONITOR_CONFIG: dict[str, Any] = {
    "schedule": {"type": "interval", "value": 1, "unit": "hour"},
    "checkin_margin": 180,  # minutes
    "max_runtime": 30,  # minutes
    "timezone": "UTC",
}


@dataclass
class AccountDeletionRun:
    """Counts from one pass of :func:`purge_terminated_accounts`. No personal data."""

    mode: str
    due: int = 0
    erased: int = 0
    would_erase: int = 0
    errors: dict[str, int] = field(default_factory=dict)
    overdue: int = 0
    oldest_seconds: float = 0.0
    budget_exhausted: bool = False

    @property
    def failed(self) -> int:
        return sum(self.errors.values())


def _as_utc(moment: datetime) -> datetime:
    return moment if moment.tzinfo else moment.replace(tzinfo=UTC)


def purge_terminated_accounts(
    db: Any,
    *,
    now: datetime | None = None,
    mode: str | None = None,
    batch_size: int = ACCOUNT_DELETION_BATCH_SIZE,
    time_budget_seconds: float = ACCOUNT_DELETION_TIME_BUDGET_SECONDS,
) -> AccountDeletionRun:
    """Erase every account terminated at least 29.5 days ago, oldest first.

    Every erasure goes through ``services.account_erasure.erase_account``; this
    function only chooses the accounts. ``mode`` (default
    ``config.ACCOUNT_DELETION_JOB_MODE``):

    * ``off`` — does nothing.
    * ``dry_run`` — runs ``check_erasable`` on each due account and counts what
      it would erase. Deletes nothing; calls neither R2 nor Stripe.
    * ``on`` — erases each due account.

    A refusal (``ErasureBlocked``) or provider failure (``ErasureProviderError``)
    is counted under its code and the run carries on. A partial R2 cleanup is
    retried on the next run, which resumes where the last one stopped. Logs
    counts and codes only. Sets the ``terminated_account_oldest_seconds`` gauge,
    and logs at ERROR when an account is past 30 days or an erasure failed.
    """
    from sqlalchemy import and_, or_

    from models import User
    from services.account_erasure import ErasureBlocked, ErasureProviderError, check_erasable, erase_account

    if mode is None:
        from config import ACCOUNT_DELETION_JOB_MODE

        mode = ACCOUNT_DELETION_JOB_MODE
    run = AccountDeletionRun(mode=mode)
    if mode == "off":
        return run
    if mode not in ("dry_run", "on"):
        raise ValueError(f"unknown account deletion mode {mode!r}")

    now = now or datetime.now(UTC)
    cutoff = now - ACCOUNT_DELETION_AFTER
    started = time.monotonic()
    last: tuple[datetime, int] | None = None
    while not run.budget_exhausted:
        query = db.query(User.id, User.terminated_at).filter(
            User.terminated_at.is_not(None), User.terminated_at <= cutoff
        )
        if last is not None:
            query = query.filter(
                or_(User.terminated_at > last[0], and_(User.terminated_at == last[0], User.id > last[1]))
            )
        batch = query.order_by(User.terminated_at.asc(), User.id.asc()).limit(batch_size).all()
        if not batch:
            break
        for user_id, terminated_at in batch:
            if time.monotonic() - started > time_budget_seconds:
                run.budget_exhausted = True
                break
            last = (terminated_at, user_id)
            # PR #508 review (Codex P1): re-apply the cutoff and lock the row, so an account an
            # administrator reinstated (or terminated again) after the batch was read is skipped.
            # erase_account re-checks under a lock held through the deletion, because its
            # provider steps commit (and so release this lock) before the rows are deleted.
            user = (
                db.query(User)
                .filter(User.id == user_id, User.terminated_at.is_not(None), User.terminated_at <= cutoff)
                .with_for_update()
                .populate_existing()
                .first()
            )
            if user is None:  # erased, reinstated or terminated again since the batch was read
                continue
            run.due += 1
            try:
                if mode == "dry_run":
                    check_erasable(db, user)
                    run.would_erase += 1
                else:
                    erase_account(db, user, scheduled_termination_at=_as_utc(terminated_at))
                    run.erased += 1
            except (ErasureBlocked, ErasureProviderError) as exc:
                run.errors[exc.code] = run.errors.get(exc.code, 0) + 1

    _record_terminated_account_age(db, now, run)
    _log_account_deletion(run)
    return run


def _record_terminated_account_age(db: Any, now: datetime, run: AccountDeletionRun) -> None:
    """Set the gauge to the age of the oldest terminated account still present (0 when none)."""
    from sqlalchemy import func

    from models import User
    from shared.parser_metrics import terminated_account_oldest_seconds

    oldest = db.query(func.min(User.terminated_at)).filter(User.terminated_at.is_not(None)).scalar()
    run.oldest_seconds = max((now - _as_utc(oldest)).total_seconds(), 0.0) if oldest is not None else 0.0
    run.overdue = int(
        db.query(func.count(User.id))
        .filter(User.terminated_at.is_not(None), User.terminated_at <= now - ACCOUNT_DELETION_DEADLINE)
        .scalar()
        or 0
    )
    terminated_account_oldest_seconds.set(run.oldest_seconds)


def _log_account_deletion(run: AccountDeletionRun) -> None:
    """One line of counts and error codes. Never an email, name or user ID."""
    codes = ",".join(f"{code}={n}" for code, n in sorted(run.errors.items())) or "-"
    args = (
        run.mode,
        run.due,
        run.erased,
        run.would_erase,
        run.failed,
        codes,
        run.overdue,
        int(run.oldest_seconds),
        int(run.budget_exhausted),
    )
    message = (
        "account_deletion: mode=%s due=%d erased=%d would_erase=%d failed=%d errors=%s "
        "overdue=%d oldest_seconds=%d budget_exhausted=%d"
    )
    if run.failed or run.overdue:
        logger.error(message, *args)
    elif run.due:
        logger.info(message, *args)
    else:
        logger.debug(message, *args)


# Sprint 1077 (pre-launch order 41B): an account whose email is still unverified
# is reminded once, 23 days after sign-up, and erased at 30 days.
UNVERIFIED_REMINDER_AFTER = timedelta(days=23)
UNVERIFIED_DELETION_AFTER = timedelta(days=30)


@dataclass
class UnverifiedAccountRun:
    """Counts from one pass of :func:`purge_unverified_accounts`. No personal data."""

    mode: str
    reminders_due: int = 0
    reminded: int = 0
    due: int = 0
    erased: int = 0
    would_erase: int = 0
    errors: dict[str, int] = field(default_factory=dict)
    budget_exhausted: bool = False

    @property
    def failed(self) -> int:
        return sum(self.errors.values())

    def count_error(self, code: str) -> None:
        self.errors[code] = self.errors.get(code, 0) + 1


def purge_unverified_accounts(
    db: Any,
    *,
    now: datetime | None = None,
    mode: str | None = None,
    batch_size: int = ACCOUNT_DELETION_BATCH_SIZE,
    time_budget_seconds: float = ACCOUNT_DELETION_TIME_BUDGET_SECONDS,
) -> UnverifiedAccountRun:
    """Erase accounts still unverified 30 days after sign-up; remind those past 23 days, once.

    Follows the same ``mode`` as :func:`purge_terminated_accounts`. ``dry_run``
    counts both groups, sends no email and changes nothing: the reminder says the
    account will be deleted, which is only true when the mode is ``on``.

    Each account is read again, and in ``on`` mode locked, just before it is
    acted on, so one verified since the batch was read is left alone. Terminated
    accounts follow their own clock and are never selected here.
    """
    from models import User
    from services.account_erasure import ErasureBlocked, ErasureProviderError, check_erasable, erase_account

    if mode is None:
        from config import ACCOUNT_DELETION_JOB_MODE

        mode = ACCOUNT_DELETION_JOB_MODE
    run = UnverifiedAccountRun(mode=mode)
    if mode == "off":
        return run
    if mode not in ("dry_run", "on"):
        raise ValueError(f"unknown account deletion mode {mode!r}")

    now = now or datetime.now(UTC)
    started = time.monotonic()
    waiting = (User.is_verified.is_(False), User.terminated_at.is_(None))
    to_erase = (*waiting, User.created_at <= now - UNVERIFIED_DELETION_AFTER)
    to_remind = (
        *waiting,
        User.unverified_reminder_sent_at.is_(None),
        User.created_at <= now - UNVERIFIED_REMINDER_AFTER,
        User.created_at > now - UNVERIFIED_DELETION_AFTER,
    )

    def _accounts(conditions: tuple[Any, ...]) -> Generator[Any, None, None]:
        last_id = 0
        while True:
            ids = [
                row[0]
                for row in db.query(User.id)
                .filter(*conditions, User.id > last_id)
                .order_by(User.id.asc())
                .limit(batch_size)
            ]
            if not ids:
                return
            for user_id in ids:
                if time.monotonic() - started > time_budget_seconds:
                    run.budget_exhausted = True
                    return
                last_id = user_id
                query = db.query(User).populate_existing().filter(User.id == user_id, *conditions)
                user = (query.with_for_update(of=User) if mode == "on" else query).first()
                if user is not None:
                    yield user

    for user in _accounts(to_erase):
        run.due += 1
        try:
            if mode == "dry_run":
                check_erasable(db, user)
                run.would_erase += 1
            else:
                erase_account(db, user, never_verified=True)
                run.erased += 1
        except (ErasureBlocked, ErasureProviderError) as exc:
            db.rollback()  # releases the row lock
            run.count_error(exc.code)

    for user in _accounts(to_remind):
        run.reminders_due += 1
        try:
            check_erasable(db, user)
        except ErasureBlocked as exc:  # it would not be deleted, so don't say it will
            db.rollback()
            run.count_error(exc.code)
            continue
        if mode == "on":
            _remind_unverified_account(db, user, now, run)

    _record_unverified_accounts(run)
    return run


def _remind_unverified_account(db: Any, user: Any, now: datetime, run: UnverifiedAccountRun) -> None:
    """Send the one reminder, with a fresh verification link.

    The link comes from the same function as "Resend Verification": only the
    token's hash is stored, so an earlier link can't be sent again. The reminder
    is recorded in the same commit as the new token, before the send, so a crash
    can't send it twice; a refused send clears the record and the next run retries.
    """
    from math import ceil

    from email_service import is_email_service_configured, send_unverified_account_reminder_email
    from services.auth.registration import VerificationCooldownError, resend_verification_email

    if not is_email_service_configured():
        db.rollback()
        run.count_error("REMINDER_EMAIL_NOT_CONFIGURED")
        return
    deletion_at = _as_utc(user.created_at) + UNVERIFIED_DELETION_AFTER
    user.unverified_reminder_sent_at = now
    try:
        resend = resend_verification_email(db, user)
    except VerificationCooldownError:  # they asked for a link minutes ago; the next run reminds them
        db.rollback()
        return
    result = send_unverified_account_reminder_email(
        resend.target_email,
        resend.token,
        days_left=max(ceil((deletion_at - now) / timedelta(days=1)), 1),
        deletion_date=deletion_at.date(),
        user_name=user.name,
    )
    if result.success:
        run.reminded += 1
        return
    user.unverified_reminder_sent_at = None
    db.commit()
    run.count_error("REMINDER_SEND_FAILED")


def _record_unverified_accounts(run: UnverifiedAccountRun) -> None:
    """Metrics, and one line of counts and error codes. Never an email, name or user ID."""
    from shared.parser_metrics import unverified_accounts_total

    unverified_accounts_total.labels(action="reminded").inc(run.reminded)
    unverified_accounts_total.labels(action="erased").inc(run.erased)

    codes = ",".join(f"{code}={n}" for code, n in sorted(run.errors.items())) or "-"
    # A dry run always logs at INFO: the owner checks one in the production logs
    # before switching the job on.
    if run.failed:
        level = logging.ERROR
    elif run.due or run.reminders_due or run.mode == "dry_run":
        level = logging.INFO
    else:
        level = logging.DEBUG
    logger.log(
        level,
        "unverified_accounts: mode=%s reminders_due=%d reminded=%d due=%d erased=%d would_erase=%d "
        "failed=%d errors=%s budget_exhausted=%d",
        run.mode,
        run.reminders_due,
        run.reminded,
        run.due,
        run.erased,
        run.would_erase,
        run.failed,
        codes,
        int(run.budget_exhausted),
    )


def _account_deletion_checkin(status: str) -> None:
    """Check in to the Sentry cron monitor when the SDK and a DSN are available."""
    try:
        from config import SENTRY_DSN

        if not SENTRY_DSN:
            return
        from sentry_sdk.crons import capture_checkin

        capture_checkin(
            monitor_slug=ACCOUNT_DELETION_MONITOR_SLUG,
            status=status,
            monitor_config=ACCOUNT_DELETION_MONITOR_CONFIG,  # type: ignore[arg-type]
        )
    except Exception:  # noqa: BLE001 — telemetry must never fail the job
        pass


def _job_account_deletion() -> None:
    """Hourly, under the job lock: erase terminated accounts, then never-verified ones.

    Both passes share one time budget, so the run stays inside the lock's TTL.
    """
    from config import ACCOUNT_DELETION_JOB_MODE

    if ACCOUNT_DELETION_JOB_MODE == "off":
        return

    failed = False

    def _purge(db: Any) -> int:
        nonlocal failed
        started = time.monotonic()
        try:
            run = purge_terminated_accounts(db, mode=ACCOUNT_DELETION_JOB_MODE)
            unverified = purge_unverified_accounts(
                db,
                mode=ACCOUNT_DELETION_JOB_MODE,
                time_budget_seconds=ACCOUNT_DELETION_TIME_BUDGET_SECONDS - (time.monotonic() - started),
            )
        except Exception:
            _account_deletion_checkin("error")
            raise
        failed = bool(run.failed or run.overdue or unverified.failed)
        _account_deletion_checkin("error" if failed else "ok")
        return run.erased + unverified.erased

    _run_cleanup_job("account_deletion", _purge, reported_failure=lambda: failed)


# ---------------------------------------------------------------------------
# Outside alarm for the account deletion job
# ---------------------------------------------------------------------------

# How long the job may go without a successful run before it reads as stale.
# Three hours: one missed hourly run does not alarm.
ACCOUNT_DELETION_FRESH_WINDOW = timedelta(hours=3)


@dataclass(frozen=True)
class AccountDeletionHealth:
    """Whether the deletion job is running. Freshness only: no counts, no account data."""

    status: str  # off | waiting | ok | error | stale
    mode: str
    age_minutes: int | None  # since the last successful run; None when there is none


def account_deletion_health(db: Any, *, now: datetime | None = None, mode: str | None = None) -> AccountDeletionHealth:
    """Read the deletion job's state from its scheduler_locks row.

    * ``off`` — the mode is off.
    * ``error`` — the last run finished inside the window and ended in error.
    * ``ok`` — a run succeeded inside the window (``dry_run`` included).
    * ``waiting`` — no success yet, but the job was switched on inside the window.
    * ``stale`` — none of these, a missing row included.
    """
    from scheduler_lock_model import SchedulerLock

    if mode is None:
        from config import ACCOUNT_DELETION_JOB_MODE

        mode = ACCOUNT_DELETION_JOB_MODE
    if mode == "off":
        return AccountDeletionHealth(status="off", mode=mode, age_minutes=None)

    now = _as_utc(now or datetime.now(UTC))

    row = (
        db.query(
            SchedulerLock.last_finished_at,
            SchedulerLock.last_outcome,
            SchedulerLock.last_ok_at,
            SchedulerLock.watched_since,
        )
        .filter(SchedulerLock.job_name == "account_deletion")
        .first()
    )
    if row is None:
        return AccountDeletionHealth(status="stale", mode=mode, age_minutes=None)

    def _fresh(moment: datetime | None) -> bool:
        return moment is not None and now - _as_utc(moment) <= ACCOUNT_DELETION_FRESH_WINDOW

    age = max(int((now - _as_utc(row.last_ok_at)).total_seconds() // 60), 0) if row.last_ok_at else None
    if row.last_outcome == "error" and _fresh(row.last_finished_at):
        status = "error"
    elif _fresh(row.last_ok_at):
        status = "ok"
    elif _fresh(row.watched_since):
        status = "waiting"
    else:
        status = "stale"
    return AccountDeletionHealth(status=status, mode=mode, age_minutes=age)


def _watch_account_deletion(db: Any) -> None:
    """Record at startup since when the job has been switched on.

    The first run comes FIRST_RUN_DELAY after startup; without this mark a first
    deploy, or a switch from ``off``, would read as stale until then. A restart
    keeps the existing mark, so restarting never hides a job that stopped.
    """
    from sqlalchemy import DateTime, bindparam, text, update

    from config import ACCOUNT_DELETION_JOB_MODE
    from scheduler_lock_model import SchedulerLock

    row = SchedulerLock.job_name == "account_deletion"
    now = _utc_now()
    if ACCOUNT_DELETION_JOB_MODE == "off":
        db.execute(update(SchedulerLock).where(row).values(watched_since=None))
    else:
        db.execute(
            text(
                "INSERT INTO scheduler_locks (job_name, locked_at, locked_by, expires_at) "
                "VALUES ('account_deletion', :now, :locked_by, :now) ON CONFLICT (job_name) DO NOTHING"
            ).bindparams(bindparam("now", type_=DateTime)),
            {"now": now, "locked_by": _WORKER_ID},
        )
        db.execute(update(SchedulerLock).where(row, SchedulerLock.watched_since.is_(None)).values(watched_since=now))
    db.commit()


def _job_team_activity_cleanup() -> None:
    """Purge team activity logs older than 90 days."""

    def _purge(db: Any) -> int:
        from team_activity_model import TeamActivityLog

        cutoff = datetime.now(UTC) - timedelta(days=90)
        count = int(
            db.query(TeamActivityLog).filter(TeamActivityLog.created_at < cutoff).delete(synchronize_session=False)
        )
        if count:
            db.commit()
        return count

    _run_cleanup_job("team_activity_cleanup", _purge)


def _job_expired_upload_dedup() -> None:
    """Purge expired upload dedup rows (5-minute TTL).

    AUDIT-06 FIX 4: Piggybacks on the scheduler to keep the dedup table lean.
    """

    def _purge(db: Any) -> int:
        from sqlalchemy import text

        now = datetime.now(UTC)
        result = db.execute(
            text("DELETE FROM upload_dedup WHERE expires_at <= :now"),
            {"now": now},
        )
        count = int(result.rowcount)
        if count > 0:
            db.commit()
        return count

    _run_cleanup_job("expired_upload_dedup", _purge)


# ---------------------------------------------------------------------------
# Dunning grace period expiration (Sprint 591)
# ---------------------------------------------------------------------------


def _job_dunning_grace_period() -> None:
    """Cancel subscriptions whose dunning grace period has expired."""

    def _process(db: Any) -> int:
        from billing.dunning_engine import process_grace_period_expirations

        return process_grace_period_expirations(db)

    _run_cleanup_job("dunning_grace_period", _process)


# ---------------------------------------------------------------------------
# Daily DB TLS verification (continuous evidence)
# ---------------------------------------------------------------------------


def _job_verify_database_tls() -> None:
    """Daily TLS verification — writes HMAC-signed evidence artifact.

    Queries pg_stat_ssl to confirm the database connection is encrypted,
    then emits a signed structured security event as continuous audit evidence.

    Sprint 859: on a transparent pooler (Neon's ``-pooler`` hosts) pg_stat_ssl
    describes the pooler-to-backend hop, not ours, and reads ssl=false. The
    job used to sign ``tls=INACTIVE — database connection is unencrypted``
    into its evidence every day on production. It now applies the startup
    check's rule (``database._is_pooled_hostname``): on a pooled host it
    records ``pooler-skip`` with the ``sslmode`` DATABASE_URL enforces, or
    ``pooler-skip-UNENFORCED`` at WARNING when that sslmode is not a secure
    one — the evidence never claims more than the configuration does.
    """
    import hashlib
    import hmac

    from sqlalchemy import text

    from config import DATABASE_URL
    from database import SECURE_SSL_MODES, SessionLocal, _database_sslmode, _is_pooled_hostname, engine
    from security_utils import log_secure_operation

    if engine.dialect.name != "postgresql":
        return  # SQLite in dev — nothing to verify

    pooled = _is_pooled_hostname(DATABASE_URL)
    sslmode = _database_sslmode(DATABASE_URL)

    def _check(db: Any) -> None:
        if pooled:
            status = "pooler-skip" if sslmode in SECURE_SSL_MODES else "pooler-skip-UNENFORCED"
            secure = sslmode in SECURE_SSL_MODES
        else:
            ssl_row = db.execute(text("SELECT ssl FROM pg_stat_ssl WHERE pid = pg_backend_pid()")).fetchone()
            secure = bool(ssl_row and ssl_row[0])
            status = "active" if secure else "INACTIVE"

        timestamp = datetime.now(UTC).isoformat()

        # HMAC-sign the evidence using audit chain secret for tamper evidence
        from config import AUDIT_CHAIN_SECRET_KEY

        evidence_payload = f"db_tls_check|{status}|sslmode={sslmode}|{timestamp}"
        signature = hmac.new(AUDIT_CHAIN_SECRET_KEY.encode(), evidence_payload.encode(), hashlib.sha256).hexdigest()[
            :16
        ]

        log_secure_operation(
            "db_tls_daily_check",
            f"tls={status}, sslmode={sslmode}, timestamp={timestamp}, sig={signature}",
        )

        if secure:
            logger.info("Daily DB TLS check: tls=%s, sslmode=%s, sig=%s", status, sslmode, signature)
        elif pooled:
            logger.warning(
                "Daily DB TLS check: tls=%s — pooled host and DATABASE_URL sslmode=%s does not require TLS. sig=%s",
                status,
                sslmode,
                signature,
            )
        else:
            logger.warning(
                "Daily DB TLS check: tls=INACTIVE — database connection is unencrypted. sig=%s",
                signature,
            )

    db = SessionLocal()
    try:
        with with_scheduler_lock("verify_database_tls", db, min_gap=_min_gap("verify_database_tls")) as acquired:
            if not acquired:
                return
            try:
                _check(db)
            except Exception:
                db.rollback()  # so the lock release runs on a clean session
                raise
    except Exception:
        logger.warning("Daily DB TLS verification check failed", exc_info=True)
    finally:
        db.close()


# ---------------------------------------------------------------------------
# Watchdog
# ---------------------------------------------------------------------------


def _overdue_after(last_run: datetime | None, interval: timedelta, started_at: datetime | None) -> datetime | None:
    """When a job with this last finish becomes overdue; None when it cannot be.

    ``started_at`` is when this scheduler started, or None when it has not (the
    old rule then applies, and a job that never ran is not judged).
    """
    if started_at is None:
        return last_run + interval * 2 if last_run is not None else None
    if last_run is not None and last_run >= started_at:
        return last_run + interval * 2
    first_run = started_at + FIRST_RUN_DELAY
    if last_run is None or last_run + interval <= first_run:
        return first_run + FIRST_RUN_GRACE
    return last_run + interval * 2


def _watchdog() -> None:
    """Check if any cleanup job is overdue by more than 2x its expected interval.

    Reads the last finish by any worker from the database: with one run per
    interval, a worker may rarely or never run a given job itself.

    Sprint 1143: a restart no longer resets the clock. A job that has not
    finished a run since this scheduler started is due at its first run
    (FIRST_RUN_DELAY after startup) or one interval after its last finish,
    whichever is later. Due at the first run, it is overdue FIRST_RUN_GRACE
    later; otherwise one more interval later. A job that has never finished a
    run counts too: before, it was skipped, which hid the daily jobs that never
    ran while daily deploys kept restarting the server.

    AUDIT-06 FIX 3: DB-locked to prevent multi-worker duplication.
    """
    from config import ACCOUNT_DELETION_JOB_MODE
    from database import SessionLocal, engine
    from scheduler_lock_model import SchedulerLock

    gap = timedelta(minutes=WATCHDOG_INTERVAL_MINUTES) * MIN_GAP_FRACTION
    db = SessionLocal()
    try:
        with with_scheduler_lock("cleanup_watchdog", db, ttl_seconds=60, min_gap=gap) as acquired:
            if not acquired:
                return

            now = datetime.now(UTC)
            finished = dict(db.query(SchedulerLock.job_name, SchedulerLock.last_finished_at).all())
            for job_name, expected_interval in _EXPECTED_INTERVALS.items():
                if job_name == "account_deletion" and ACCOUNT_DELETION_JOB_MODE == "off":
                    continue
                if job_name == "verify_database_tls" and engine.dialect.name != "postgresql":
                    continue  # The job checks only PostgreSQL and records no run elsewhere
                raw = finished.get(job_name)
                last_run = _as_utc(raw) if raw is not None else None
                deadline = _overdue_after(last_run, expected_interval, _scheduler_started_at)
                if deadline is not None and now > deadline:
                    logger.warning(
                        "Cleanup job '%s' is overdue: last ran %s (expected every %s)",
                        job_name,
                        f"{now - last_run} ago" if last_run is not None else "never",
                        expected_interval,
                    )
    finally:
        db.close()


# ---------------------------------------------------------------------------
# Scheduler lifecycle
# ---------------------------------------------------------------------------


def init_scheduler() -> None:
    """Start the background cleanup scheduler.

    No-op if CLEANUP_SCHEDULER_ENABLED is False.
    Called from main.py lifespan after startup cleanup.
    """
    global _scheduler, _scheduler_started_at

    if not CLEANUP_SCHEDULER_ENABLED:
        logger.info("Cleanup scheduler disabled (CLEANUP_SCHEDULER_ENABLED=false)")
        return

    from apscheduler.executors.pool import ThreadPoolExecutor
    from apscheduler.schedulers.background import BackgroundScheduler

    _scheduler = BackgroundScheduler(
        executors={"default": ThreadPoolExecutor(max_workers=1)},
        # misfire_grace_time=None: a job queued behind others on the one worker
        # thread runs however late it starts. APScheduler 3 otherwise skips a run
        # that starts over 1 s late, which would push a daily job back a whole day.
        job_defaults={"coalesce": True, "max_instances": 1, "misfire_grace_time": None},
    )

    # Sprint 1143: first runs come FIRST_RUN_DELAY after startup (see the constant),
    # FIRST_RUN_STAGGER apart so they do not all queue at once.
    first_run = datetime.now(UTC) + FIRST_RUN_DELAY
    first_runs = (first_run + FIRST_RUN_STAGGER * i for i in itertools.count())

    _scheduler.add_job(
        _job_refresh_tokens,
        "interval",
        minutes=CLEANUP_REFRESH_TOKEN_INTERVAL_MINUTES,
        id="cleanup_refresh_tokens",
        next_run_time=next(first_runs),
        jitter=30,
    )
    _scheduler.add_job(
        _job_verification_tokens,
        "interval",
        minutes=CLEANUP_VERIFICATION_TOKEN_INTERVAL_MINUTES,
        id="cleanup_verification_tokens",
        next_run_time=next(first_runs),
        jitter=30,
    )
    _scheduler.add_job(
        _job_tool_sessions,
        "interval",
        minutes=CLEANUP_TOOL_SESSION_INTERVAL_MINUTES,
        id="cleanup_tool_sessions",
        next_run_time=next(first_runs),
        jitter=30,
    )
    _scheduler.add_job(
        _job_retention_cleanup,
        "interval",
        hours=CLEANUP_RETENTION_INTERVAL_HOURS,
        id="cleanup_retention",
        next_run_time=next(first_runs),
        jitter=60,
    )
    _scheduler.add_job(
        _job_reset_upload_quotas,
        "interval",
        hours=1,
        id="reset_upload_quotas",
        next_run_time=next(first_runs),
        jitter=30,
    )
    _scheduler.add_job(
        _job_expired_export_shares,
        "interval",
        minutes=EXPORT_SHARE_PURGE_INTERVAL_MINUTES,
        id="expired_export_shares",
        next_run_time=next(first_runs),
        jitter=30,
    )
    _scheduler.add_job(
        _job_reconcile_export_share_objects,
        "interval",
        hours=1,
        id="reconcile_export_share_objects",
        next_run_time=next(first_runs),
        jitter=60,
    )
    _scheduler.add_job(
        _job_team_activity_cleanup,
        "interval",
        hours=24,
        id="team_activity_cleanup",
        next_run_time=next(first_runs),
        jitter=120,
    )
    _scheduler.add_job(
        _job_expired_upload_dedup,
        "interval",
        hours=1,
        id="expired_upload_dedup",
        next_run_time=next(first_runs),
        jitter=30,
    )
    # Sprint 591: Dunning grace period expiration — runs hourly
    _scheduler.add_job(
        _job_dunning_grace_period,
        "interval",
        hours=1,
        id="dunning_grace_period",
        next_run_time=next(first_runs),
        jitter=60,
    )
    # Sprint 1062: erase terminated accounts before day 30, and (Sprint 1077)
    # accounts never verified 30 days after sign-up — runs hourly
    # (ACCOUNT_DELETION_JOB_MODE: off / dry_run / on)
    _scheduler.add_job(
        _job_account_deletion,
        "interval",
        hours=1,
        id="account_deletion",
        next_run_time=next(first_runs),
        jitter=60,
    )
    # Daily DB TLS verification — continuous evidence for audit
    _scheduler.add_job(
        _job_verify_database_tls,
        "interval",
        hours=24,
        id="verify_database_tls",
        next_run_time=next(first_runs),
        jitter=120,
    )

    _scheduler.add_job(
        _watchdog,
        "interval",
        minutes=WATCHDOG_INTERVAL_MINUTES,
        id="cleanup_watchdog",
    )

    from database import SessionLocal

    db = SessionLocal()
    try:
        _watch_account_deletion(db)
    except Exception as exc:  # noqa: BLE001 — bookkeeping must not stop the jobs from being scheduled
        db.rollback()
        logger.warning("Could not record the account deletion job's start: %s", type(exc).__name__)
    finally:
        db.close()

    _scheduler_started_at = datetime.now(UTC)
    _scheduler.start()
    logger.info(
        "Cleanup scheduler started: refresh=%dmin, verification=%dmin, "
        "tool_sessions=%dmin, retention=%dh, watchdog=%dmin",
        CLEANUP_REFRESH_TOKEN_INTERVAL_MINUTES,
        CLEANUP_VERIFICATION_TOKEN_INTERVAL_MINUTES,
        CLEANUP_TOOL_SESSION_INTERVAL_MINUTES,
        CLEANUP_RETENTION_INTERVAL_HOURS,
        WATCHDOG_INTERVAL_MINUTES,
    )


def shutdown_scheduler() -> None:
    """Stop the background cleanup scheduler.

    Safe to call even if scheduler was never started or already shut down.
    Called from main.py lifespan shutdown.
    """
    global _scheduler

    if _scheduler is not None:
        _scheduler.shutdown(wait=False)
        _scheduler = None
        logger.info("Cleanup scheduler stopped")
