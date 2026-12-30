"""Sprint 1143: interval jobs first run soon after startup, and the watchdog sees
a job that a restart kept from running.

Each job used to wait one whole interval after startup. Render restarts the
server on every deploy, so with a deploy most days the daily jobs (team activity
purge, database TLS evidence, scheduled retention) never ran, and the watchdog
skipped them because they had never finished a run. On production on 2026-12-30
scheduler_locks held a row for every hourly job and none for the three daily
ones.
"""

from __future__ import annotations

import logging
from datetime import UTC, datetime, timedelta
from unittest.mock import MagicMock, patch

import pytest

import cleanup_scheduler as cs

DAY = timedelta(hours=24)
HOUR = timedelta(hours=1)


@pytest.fixture
def running_scheduler():
    cs.CLEANUP_SCHEDULER_ENABLED = True
    before = datetime.now(UTC)
    cs.init_scheduler()
    try:
        yield before
    finally:
        cs.shutdown_scheduler()


def test_every_interval_job_first_runs_soon_after_startup(running_scheduler):
    jobs = {job.id: job for job in cs._scheduler.get_jobs()}
    interval_jobs = {job_id: job for job_id, job in jobs.items() if job_id != "cleanup_watchdog"}
    assert len(interval_jobs) == len(cs._EXPECTED_INTERVALS)
    latest = running_scheduler + cs.FIRST_RUN_DELAY + cs.FIRST_RUN_STAGGER * len(interval_jobs) + timedelta(seconds=30)
    for job_id, job in interval_jobs.items():
        assert job.next_run_time <= latest, job_id
    first_runs = sorted(job.next_run_time for job in interval_jobs.values())
    gaps = {later - earlier for earlier, later in zip(first_runs, first_runs[1:])}
    assert gaps == {cs.FIRST_RUN_STAGGER}  # staggered, not all queued at one instant


def test_a_job_that_starts_late_behind_the_others_still_runs(running_scheduler):
    """Codex review on #517: one worker thread runs the jobs one after another,
    and APScheduler 3 skips a run that starts over 1 s late unless the job's
    misfire_grace_time is None. Run a job as the executor would, 10 min late."""
    from apscheduler.events import EVENT_JOB_EXECUTED
    from apscheduler.executors.base import run_job

    ran = []
    for job in cs._scheduler.get_jobs():
        assert job.misfire_grace_time is None, job.id
    job = cs._scheduler.get_job("team_activity_cleanup")
    job.modify(func=lambda: ran.append(True))
    late = datetime.now(UTC) - timedelta(minutes=10)
    (event,) = run_job(job, "default", [late], "cleanup_scheduler")
    assert event.code == EVENT_JOB_EXECUTED
    assert ran == [True]


@pytest.mark.parametrize("job_id", ["cleanup_retention", "team_activity_cleanup", "verify_database_tls"])
def test_the_daily_jobs_do_not_wait_a_day(running_scheduler, job_id):
    job = cs._scheduler.get_job(job_id)
    assert job.trigger.interval == DAY
    assert job.next_run_time - running_scheduler < timedelta(minutes=10)


def test_first_run_delay_is_short_against_a_daily_deploy():
    assert timedelta(0) < cs.FIRST_RUN_DELAY <= timedelta(minutes=15)
    assert cs.FIRST_RUN_DELAY < cs.FIRST_RUN_GRACE


# --- when a job is overdue -------------------------------------------------

START = datetime(2026, 12, 30, 12, 0, tzinfo=UTC)
FIRST_DEADLINE = START + cs.FIRST_RUN_DELAY + cs.FIRST_RUN_GRACE


def test_a_job_that_never_ran_is_overdue_after_its_first_run_window():
    assert cs._overdue_after(None, DAY, START) == FIRST_DEADLINE


def test_a_daily_job_last_run_long_before_the_restart_is_due_at_the_first_run():
    assert cs._overdue_after(START - 3 * DAY, DAY, START) == FIRST_DEADLINE


def test_a_daily_job_that_ran_just_before_the_restart_keeps_its_own_schedule():
    last = START - 2 * HOUR
    assert cs._overdue_after(last, DAY, START) == last + 2 * DAY


def test_a_run_since_startup_uses_twice_the_interval():
    last = START + timedelta(minutes=6)
    assert cs._overdue_after(last, DAY, START) == last + 2 * DAY


def test_before_the_scheduler_starts_the_old_rule_applies():
    last = START - 3 * HOUR
    assert cs._overdue_after(last, HOUR, None) == last + 2 * HOUR
    assert cs._overdue_after(None, HOUR, None) is None


def test_a_restart_no_longer_hides_an_overdue_hourly_job():
    last = START - 5 * HOUR  # stopped long before this start
    assert cs._overdue_after(last, HOUR, START) == FIRST_DEADLINE


# --- the watchdog ----------------------------------------------------------


def _run_watchdog(finished, started_at, now, dialect="postgresql"):
    db = MagicMock()
    db.query.return_value.all.return_value = list(finished.items())
    engine = MagicMock()
    engine.dialect.name = dialect

    class _Clock(datetime):
        @classmethod
        def now(cls, tz=None):
            return now

    with (
        patch("database.SessionLocal", return_value=db),
        patch("database.engine", engine),
        patch("cleanup_scheduler._scheduler_started_at", started_at),
        patch("cleanup_scheduler.datetime", _Clock),
        patch("cleanup_scheduler.with_scheduler_lock") as mock_lock,
    ):
        mock_lock.return_value.__enter__ = lambda s: True
        mock_lock.return_value.__exit__ = lambda s, *a: None
        cs._watchdog()


def _all_recent(now):
    return dict.fromkeys(cs._EXPECTED_INTERVALS, now - timedelta(minutes=1))


def test_watchdog_warns_about_a_daily_job_that_never_ran(caplog):
    now = FIRST_DEADLINE + timedelta(minutes=1)
    finished = _all_recent(now) | {"team_activity_cleanup": None}
    with caplog.at_level(logging.WARNING, logger="cleanup_scheduler"):
        _run_watchdog(finished, START, now)
    assert "'team_activity_cleanup' is overdue: last ran never" in caplog.text
    assert caplog.text.count("overdue") == 1


def test_watchdog_waits_for_the_first_run_window(caplog):
    now = FIRST_DEADLINE - timedelta(minutes=1)
    finished = _all_recent(now) | {"team_activity_cleanup": None}
    with caplog.at_level(logging.WARNING, logger="cleanup_scheduler"):
        _run_watchdog(finished, START, now)
    assert "overdue" not in caplog.text


def test_watchdog_skips_the_tls_check_off_postgresql(caplog):
    now = FIRST_DEADLINE + timedelta(hours=1)
    finished = _all_recent(now) | {"verify_database_tls": None}
    with caplog.at_level(logging.WARNING, logger="cleanup_scheduler"):
        _run_watchdog(finished, START, now, dialect="sqlite")
    assert "overdue" not in caplog.text
