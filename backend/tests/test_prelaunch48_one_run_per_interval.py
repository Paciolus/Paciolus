"""Pre-launch order 48: each interval job runs once per interval across workers, and records its last run.

Every worker starts its own scheduler. The job lock was deleted when a run
ended, so the second worker, firing seconds later, ran the job again. The lock
row now stays until most of the interval has passed, and records how the run
ended. The alarm that reads the record is in test_prelaunch48_deletion_job_alarm.py.
"""

from __future__ import annotations

import logging
from datetime import UTC, datetime, timedelta
from unittest.mock import patch

import pytest

import cleanup_scheduler as cs
from scheduler_lock_model import SchedulerLock

T0 = datetime(2026, 12, 28, 20, 37, 12)
JOB = "account_deletion"


class _SharedSession:
    """The test session handed out as if it were a new SessionLocal(); close() is a no-op."""

    def __init__(self, db):
        self._db = db

    def __getattr__(self, name):
        return getattr(self._db, name)

    def close(self):
        pass


@pytest.fixture
def clock(db_session, monkeypatch):
    """Drive the scheduler's clock and act as any worker: ``clock.at(seconds, worker)``."""

    class _Clock:
        now = T0

        def at(self, seconds: float, worker: str = "worker-a") -> None:
            self.now = T0 + timedelta(seconds=seconds)
            monkeypatch.setattr(cs, "_WORKER_ID", worker)

    c = _Clock()
    monkeypatch.setattr(cs, "_utc_now", lambda: c.now)
    with patch("database.SessionLocal", side_effect=lambda: _SharedSession(db_session)):
        yield c


def _row(db_session, job: str = JOB) -> SchedulerLock | None:
    db_session.expire_all()
    return db_session.query(SchedulerLock).filter(SchedulerLock.job_name == job).first()


class TestOneRunPerInterval:
    @pytest.mark.parametrize("job", sorted(cs._EXPECTED_INTERVALS))
    def test_two_workers_seconds_apart_run_once_and_the_next_interval_runs(self, clock, job):
        runs: list[str] = []
        interval = cs._EXPECTED_INTERVALS[job].total_seconds()

        def fire(seconds, worker):
            clock.at(seconds, worker)
            cs._run_cleanup_job(job, lambda _db: runs.append(worker) or 0)

        fire(0, "worker-a")
        fire(14, "worker-b")
        fire(25, "worker-b")
        assert runs == ["worker-a"]
        # Next interval: jitter moves a trigger by up to two minutes, either way.
        jitter = min(120, interval * 0.05)
        fire(interval - jitter, "worker-b")
        fire(interval + jitter, "worker-a")
        assert runs == ["worker-a", "worker-b"]

    def test_a_worker_is_never_held_back_by_its_own_last_run(self, clock):
        """The gap counts from the start, so a run that takes minutes does not skip the next one."""
        runs = []

        def slow(_db):
            runs.append(1)
            clock.now += timedelta(minutes=5)
            return 0

        clock.at(0)
        cs._run_cleanup_job(JOB, slow)
        clock.at(3600 - 60)
        cs._run_cleanup_job(JOB, slow)
        assert len(runs) == 2

    def test_a_running_job_keeps_the_other_worker_out(self, clock):
        runs = []

        def body(_db):
            clock.at(20, "worker-b")
            cs._run_cleanup_job(JOB, lambda _db: runs.append("b") or 0)
            clock.at(30, "worker-a")
            return 0

        clock.at(0, "worker-a")
        cs._run_cleanup_job(JOB, body)
        assert runs == []

    @pytest.mark.parametrize("job", ["account_deletion", "expired_export_shares"])
    def test_a_crashed_run_does_not_block_the_next_interval(self, clock, db_session, job):
        clock.at(0, "worker-a")
        ttls = {}
        real = cs.with_scheduler_lock

        def crash_after_acquire(name, db, ttl_seconds=cs.LOCK_TTL_SECONDS, **kwargs):
            ttls[name] = ttl_seconds
            return real(name, db, ttl_seconds, **kwargs)

        # Take the lock exactly as the job does, then die: nothing after the acquire runs.
        with patch.object(cs, "with_scheduler_lock", crash_after_acquire):
            cs._run_cleanup_job(job, lambda _db: 0)
        db_session.query(SchedulerLock).delete()
        db_session.commit()
        lock = real(job, db_session, ttls[job], min_gap=cs._min_gap(job))
        assert lock.__enter__() is True  # never exited: the process is gone

        runs = []
        clock.at(30, "worker-b")
        cs._run_cleanup_job(job, lambda _db: runs.append("too early") or 0)
        assert runs == []
        clock.at(cs._EXPECTED_INTERVALS[job].total_seconds() - 30, "worker-b")
        cs._run_cleanup_job(job, lambda _db: runs.append("next") or 0)
        assert runs == ["next"]
        del lock

    def test_a_run_that_outlived_its_lock_leaves_the_next_holder_alone(self, clock, db_session):
        """Same process ID in two containers: the finish must match the run, not only the worker."""
        clock.at(0, "worker-7")
        with cs.with_scheduler_lock(JOB, db_session, 60) as held:
            assert held is True
            clock.at(120, "worker-7")
            other = cs.with_scheduler_lock(JOB, db_session, 600)
            assert other.__enter__() is True
        row = _row(db_session)
        assert row.expires_at == T0 + timedelta(seconds=720)
        assert row.last_finished_at is None

    def test_every_scheduled_job_has_its_interval_listed(self, monkeypatch):
        """A new interval job with no entry would run once per worker."""
        monkeypatch.setattr(cs, "CLEANUP_SCHEDULER_ENABLED", True)
        monkeypatch.setattr(cs, "_watch_account_deletion", lambda _db: None)
        monkeypatch.setattr(cs, "_scheduler_started_at", None)
        names = {
            "cleanup_refresh_tokens": "refresh_tokens",
            "cleanup_verification_tokens": "verification_tokens",
            "cleanup_tool_sessions": "tool_sessions",
            "cleanup_retention": "retention_cleanup",
        }
        try:
            cs.init_scheduler()
            jobs = {names.get(j.id, j.id): j.trigger.interval for j in cs._scheduler.get_jobs()}
        finally:
            cs.shutdown_scheduler()
        assert jobs.pop("cleanup_watchdog") == timedelta(minutes=cs.WATCHDOG_INTERVAL_MINUTES)
        assert jobs == cs._EXPECTED_INTERVALS

    def test_the_tls_check_runs_once_a_day(self, clock, monkeypatch):
        from unittest.mock import MagicMock

        engine = MagicMock()
        engine.dialect.name = "postgresql"
        url = "postgresql://ep-x-pooler.us-east-1.aws.neon.tech/db?sslmode=require"
        with (
            patch("database.engine", engine),
            patch("config.DATABASE_URL", url),
            patch("security_utils.log_secure_operation") as log,
        ):
            for seconds, worker in ((0, "worker-a"), (40, "worker-b"), (86400 - 120, "worker-b")):
                clock.at(seconds, worker)
                cs._job_verify_database_tls()
        assert log.call_count == 2


class TestWatchdog:
    def _overdue(self, caplog):
        caplog.clear()
        with caplog.at_level(logging.WARNING, logger="cleanup_scheduler"):
            cs._watchdog()
        return [r.getMessage() for r in caplog.records if "overdue" in r.getMessage()]

    def _finished(self, db_session, job, ago):
        now = datetime.now(UTC).replace(tzinfo=None)
        db_session.add(SchedulerLock(job_name=job, locked_by="w", expires_at=now, last_finished_at=now - ago))
        db_session.commit()

    def test_a_job_another_worker_ran_is_not_overdue_and_an_old_one_is(self, clock, db_session, caplog, monkeypatch):
        monkeypatch.setattr(cs, "_scheduler_started_at", None)
        self._finished(db_session, "refresh_tokens", timedelta(minutes=5))
        self._finished(db_session, "dunning_grace_period", timedelta(hours=5))
        (message,) = self._overdue(caplog)
        assert "dunning_grace_period" in message

    def test_downtime_before_this_start_waits_for_the_first_run_and_a_job_switched_off_is_never_overdue(
        self, clock, db_session, caplog, monkeypatch
    ):
        # Sprint 1143: downtime before this start used to be ignored for good,
        # which hid daily jobs that daily deploys kept from ever running. Every
        # job now first runs FIRST_RUN_DELAY after startup, so until its grace
        # after that has passed nothing is overdue; after it, the stale job is.
        monkeypatch.setattr("config.ACCOUNT_DELETION_JOB_MODE", "off")
        self._finished(db_session, JOB, timedelta(days=9))
        self._finished(db_session, "team_activity_cleanup", timedelta(days=9))
        just_started = datetime.now(UTC) - cs.FIRST_RUN_DELAY
        monkeypatch.setattr(cs, "_scheduler_started_at", just_started)
        assert self._overdue(caplog) == []
        clock.at(600)  # past the watchdog's own minimum gap
        monkeypatch.setattr(cs, "_scheduler_started_at", datetime.now(UTC) - timedelta(hours=3))
        messages = self._overdue(caplog)
        assert any("team_activity_cleanup" in m for m in messages)
        assert not any(JOB in m for m in messages)


class TestDeletionJobHealth:
    @pytest.fixture(autouse=True)
    def _on(self, monkeypatch):
        monkeypatch.setattr("config.ACCOUNT_DELETION_JOB_MODE", "on")

    def _health(self, db_session, minutes):
        return cs.account_deletion_health(db_session, now=T0 + timedelta(minutes=minutes))

    def test_fresh_then_stale_after_three_hours(self, clock, db_session):
        clock.at(0)
        cs._job_account_deletion()
        fresh = self._health(db_session, 125)
        assert (fresh.status, fresh.mode, fresh.age_minutes) == ("ok", "on", 125)
        assert self._health(db_session, 180).status == "ok"
        stale = self._health(db_session, 181)
        assert (stale.status, stale.age_minutes) == ("stale", 181)

    def test_a_run_that_raised_reads_as_error_and_a_success_clears_it(self, clock, db_session):
        clock.at(0)
        cs._job_account_deletion()
        clock.at(3600)
        with patch.object(cs, "purge_terminated_accounts", side_effect=RuntimeError("boom")):
            cs._job_account_deletion()
        failing = self._health(db_session, 65)
        assert (failing.status, failing.age_minutes) == ("error", 65)
        clock.at(7200)
        cs._job_account_deletion()
        assert self._health(db_session, 125).status == "ok"

    @pytest.mark.parametrize("problem", [{"errors": {"ERASURE_R2": 1}}, {"overdue": 1}])
    def test_a_failed_or_overdue_account_reads_as_error(self, clock, db_session, problem):
        clock.at(0)
        with patch.object(cs, "purge_terminated_accounts", return_value=cs.AccountDeletionRun(mode="on", **problem)):
            cs._job_account_deletion()
        assert self._health(db_session, 5).status == "error"

    def test_a_job_that_failed_and_then_stopped_reads_as_stale(self, clock, db_session):
        clock.at(0)
        with patch.object(cs, "purge_terminated_accounts", side_effect=RuntimeError("boom")):
            cs._job_account_deletion()
        assert self._health(db_session, 200).status == "stale"

    def test_a_run_that_never_finishes_goes_stale(self, clock, db_session):
        clock.at(0)
        cs._job_account_deletion()
        died = []  # held, so that collecting them does not run the lock's cleanup
        for hour in (1, 2, 3, 4):
            clock.at(hour * 3600)
            died.append(cs.with_scheduler_lock(JOB, db_session, 600))
            assert died[-1].__enter__() is True
        assert self._health(db_session, 245).status == "stale"

    def test_dry_run_reads_as_running(self, clock, db_session, monkeypatch):
        monkeypatch.setattr("config.ACCOUNT_DELETION_JOB_MODE", "dry_run")
        clock.at(0)
        cs._job_account_deletion()
        health = self._health(db_session, 10)
        assert (health.status, health.mode) == ("ok", "dry_run")

    def test_off_reads_as_off_however_old_the_last_run_is(self, clock, db_session, monkeypatch):
        clock.at(0)
        cs._job_account_deletion()
        monkeypatch.setattr("config.ACCOUNT_DELETION_JOB_MODE", "off")
        health = self._health(db_session, 60 * 24 * 30)
        assert (health.status, health.age_minutes) == ("off", None)

    def test_no_record_at_all_is_stale(self, db_session):
        assert self._health(db_session, 0).status == "stale"

    def test_first_deploy_waits_for_the_first_run_and_a_restart_does_not_reset_it(self, clock, db_session):
        clock.at(0)
        cs._watch_account_deletion(db_session)
        assert self._health(db_session, 100).status == "waiting"
        clock.at(170 * 60, "worker-restarted")
        cs._watch_account_deletion(db_session)
        assert self._health(db_session, 181).status == "stale"

    def test_the_startup_mark_never_holds_the_lock(self, clock, db_session):
        clock.at(0)
        cs._watch_account_deletion(db_session)
        cs._job_account_deletion()
        assert _row(db_session).last_outcome == "ok"

    def test_switching_off_and_on_again_starts_a_new_wait(self, clock, db_session, monkeypatch):
        clock.at(0)
        cs._watch_account_deletion(db_session)
        cs._job_account_deletion()
        monkeypatch.setattr("config.ACCOUNT_DELETION_JOB_MODE", "off")
        clock.at(3600)
        cs._watch_account_deletion(db_session)
        monkeypatch.setattr("config.ACCOUNT_DELETION_JOB_MODE", "on")
        clock.at(10 * 86400)
        cs._watch_account_deletion(db_session)
        assert self._health(db_session, 10 * 1440 + 30).status == "waiting"
