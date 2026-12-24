"""Sprint 1062 (pre-launch order 37C): terminated accounts are erased on schedule.

Terms §12.3 promises a terminated account's stored data is deleted within 30
days, and nothing deleted it. ``cleanup_scheduler.purge_terminated_accounts``
erases every account terminated 29.5+ days ago through ``erase_account``; the
hourly job then meets the 30-day deadline. It ships in ``dry_run``.
"""

from __future__ import annotations

import logging
import re
from datetime import UTC, datetime, timedelta
from unittest.mock import MagicMock, patch

import pytest
from sqlalchemy import select

import cleanup_scheduler as cs
from cleanup_scheduler import purge_terminated_accounts, with_scheduler_lock
from database import Base
from export_share_model import ExportShare
from models import User
from organization_model import Organization, OrganizationMember, OrgRole
from security_event_model import SecurityEvent
from shared.parser_metrics import terminated_account_oldest_seconds

NOW = datetime.now(UTC).replace(microsecond=0)
DAY = 86400


@pytest.fixture
def terminated(db_session, make_user):
    """Factory: an account terminated ``days`` before NOW."""
    counter = {"n": 0}

    def _make(days: float, *, email: str | None = None) -> User:
        counter["n"] += 1
        user = make_user(email=email or f"terminated_{counter['n']}_1062@example.com")
        user.terminated_at = NOW - timedelta(days=days)
        user.termination_reason = "terms_violation"
        user.is_active = False
        db_session.commit()
        return user

    return _make


def _exists(db_session, user_id: int) -> bool:
    return db_session.query(User.id).filter(User.id == user_id).first() is not None


def _add_shares(db_session, user: User, n: int) -> None:
    for i in range(n):
        db_session.add(
            ExportShare(
                user_id=user.id,
                share_token_hash=f"{user.id:032d}{i:032d}",
                tool_name="trial_balance",
                export_format="pdf",
                object_key=f"shares/1062/{user.id}/{i}",
                expires_at=NOW + timedelta(hours=1),
            )
        )
    db_session.commit()


def _snapshot(db_session) -> dict[str, list[tuple]]:
    out = {}
    for name, table in sorted(Base.metadata.tables.items()):
        out[name] = sorted((tuple(row) for row in db_session.execute(select(table))), key=repr)
    return out


class TestWhoIsErased:
    def test_29_days_untouched_31_days_erased(self, db_session, terminated):
        young = terminated(29)
        old = terminated(31)
        young_id, old_id = young.id, old.id
        run = purge_terminated_accounts(db_session, now=NOW, mode="on")
        assert run.erased == 1 and run.due == 1
        assert _exists(db_session, young_id)
        assert not _exists(db_session, old_id)

    def test_the_cutoff_is_29_and_a_half_days(self, db_session, terminated):
        before = terminated(29.5 - 1 / 24)
        after = terminated(29.5 + 1 / 24)
        before_id, after_id = before.id, after.id
        purge_terminated_accounts(db_session, now=NOW, mode="on")
        assert _exists(db_session, before_id)
        assert not _exists(db_session, after_id)

    def test_open_accounts_are_never_selected(self, db_session, make_user):
        open_user = make_user(email="open_1062@example.com")
        db_session.commit()
        run = purge_terminated_accounts(db_session, now=NOW, mode="on")
        assert run.due == 0 and _exists(db_session, open_user.id)

    def test_running_twice_erases_nothing_the_second_time(self, db_session, terminated):
        terminated(31)
        terminated(40)
        first = purge_terminated_accounts(db_session, now=NOW, mode="on")
        second = purge_terminated_accounts(db_session, now=NOW, mode="on")
        assert first.erased == 2
        assert second.erased == 0 and second.due == 0 and second.errors == {}

    def test_small_batches_still_reach_every_due_account(self, db_session, terminated):
        ids = [terminated(31 + i).id for i in range(3)]
        run = purge_terminated_accounts(db_session, now=NOW, mode="on", batch_size=1)
        assert run.erased == 3
        assert not any(_exists(db_session, i) for i in ids)

    def test_a_run_stops_at_its_time_budget(self, db_session, terminated):
        user = terminated(31)
        run = purge_terminated_accounts(db_session, now=NOW, mode="on", time_budget_seconds=-1)
        assert run.budget_exhausted is True and run.erased == 0
        assert _exists(db_session, user.id)

    def test_each_scheduled_erasure_records_its_source_user_and_date(self, db_session, terminated):
        user = terminated(31)
        user_id, day = user.id, user.terminated_at.date().isoformat()
        purge_terminated_accounts(db_session, now=NOW, mode="on")
        events = db_session.query(SecurityEvent).filter(SecurityEvent.event_type == "account_erased").all()
        assert len(events) == 1
        assert events[0].user_id is None
        assert events[0].details == (
            f"Account erased; source=scheduled termination; erased_user_id={user_id}; terminated_at={day}"
        )


class TestFailures:
    def test_partial_r2_failure_is_retried_and_completes_next_run(self, db_session, terminated, monkeypatch):
        from shared import export_share_storage

        user = terminated(31)
        user_id = user.id
        _add_shares(db_session, user, 2)
        calls: list[str] = []

        def flaky(key):
            calls.append(key)
            return len(calls) < 2  # the first delete succeeds, the second fails

        monkeypatch.setattr(export_share_storage, "delete", flaky)
        first = purge_terminated_accounts(db_session, now=NOW, mode="on")
        assert first.erased == 0 and first.errors == {"ERASURE_PARTIAL_CLEANUP": 1}
        assert _exists(db_session, user_id)
        assert db_session.query(ExportShare).filter(ExportShare.user_id == user_id).count() == 1

        monkeypatch.setattr(export_share_storage, "delete", lambda key: True)
        second = purge_terminated_accounts(db_session, now=NOW, mode="on")
        assert second.erased == 1 and second.errors == {}
        assert not _exists(db_session, user_id)

    def test_a_blocked_account_is_counted_and_the_rest_are_erased(self, db_session, terminated, make_user, caplog):
        owner = terminated(35, email="blocked_owner_1062@example.com")
        member = make_user(email="firm_member_1062@example.com")
        org = Organization(name="Firm 1062", slug="firm-1062", owner_user_id=owner.id)
        db_session.add(org)
        db_session.flush()
        db_session.add(OrganizationMember(organization_id=org.id, user_id=owner.id, role=OrgRole.OWNER))
        db_session.add(OrganizationMember(organization_id=org.id, user_id=member.id, role=OrgRole.MEMBER))
        db_session.commit()
        others = [terminated(31).id, terminated(32).id]
        owner_id, owner_name = owner.id, owner.name

        with caplog.at_level(logging.INFO, logger="cleanup_scheduler"):
            run = purge_terminated_accounts(db_session, now=NOW, mode="on")

        assert run.erased == 2
        assert run.errors == {"ERASURE_ORG_HAS_MEMBERS": 1}
        assert _exists(db_session, owner_id)
        assert not any(_exists(db_session, i) for i in others)
        errors = [r for r in caplog.records if r.levelno == logging.ERROR and r.name == "cleanup_scheduler"]
        assert len(errors) == 1
        message = errors[0].getMessage()
        # Counts and codes only: the whole line matches this pattern, so no email, name or ID fits in it.
        assert re.fullmatch(
            r"account_deletion: mode=on due=3 erased=2 would_erase=0 failed=1 "
            r"errors=ERASURE_ORG_HAS_MEMBERS=1 overdue=1 oldest_seconds=\d+ budget_exhausted=0",
            message,
        ), message
        assert "@" not in message and owner_name not in message


class TestModes:
    def test_dry_run_changes_no_row_and_calls_neither_r2_nor_stripe(self, db_session, terminated, monkeypatch):
        from shared import export_share_storage
        from subscription_model import BillingInterval, Subscription, SubscriptionStatus

        user = terminated(31)
        _add_shares(db_session, user, 1)
        db_session.add(
            Subscription(
                user_id=user.id,
                tier="solo",
                status=SubscriptionStatus.ACTIVE,
                billing_interval=BillingInterval.MONTHLY,
                stripe_customer_id="cus_1062",
                stripe_subscription_id="sub_1062",
            )
        )
        db_session.commit()
        r2_delete = MagicMock(return_value=True)
        stripe = MagicMock()
        monkeypatch.setattr(export_share_storage, "delete", r2_delete)
        before = _snapshot(db_session)

        with patch("billing.stripe_client.get_stripe", stripe):
            run = purge_terminated_accounts(db_session, now=NOW, mode="dry_run")

        assert run.would_erase == 1 and run.erased == 0 and run.due == 1
        assert _snapshot(db_session) == before
        r2_delete.assert_not_called()
        stripe.assert_not_called()

    def test_dry_run_counts_a_blocked_account_under_its_code(self, db_session, terminated):
        admin = terminated(31)
        admin.is_superadmin = True
        db_session.commit()
        run = purge_terminated_accounts(db_session, now=NOW, mode="dry_run")
        assert run.errors == {"ERASURE_SUPERADMIN": 1} and run.would_erase == 0

    def test_off_does_nothing(self, db_session, terminated):
        user = terminated(31)
        terminated_account_oldest_seconds.set(12345)
        run = purge_terminated_accounts(db_session, now=NOW, mode="off")
        assert run.due == 0 and run.erased == 0
        assert _exists(db_session, user.id)
        assert terminated_account_oldest_seconds._value.get() == 12345

    def test_unknown_mode_is_refused(self, db_session):
        with pytest.raises(ValueError):
            purge_terminated_accounts(db_session, now=NOW, mode="yes")


class TestGauge:
    def test_reads_the_oldest_overdue_age_then_zero_when_none_are_left(self, db_session, terminated):
        admin = terminated(31)  # refused (superadmin), so it stays and is overdue
        admin.is_superadmin = True
        db_session.commit()
        terminated(20)  # younger, still present

        run = purge_terminated_accounts(db_session, now=NOW, mode="on")
        assert run.overdue == 1
        assert terminated_account_oldest_seconds._value.get() == pytest.approx(31 * DAY, abs=1)

        admin.is_superadmin = False
        admin.terminated_at = None  # reinstated
        db_session.commit()
        later = purge_terminated_accounts(db_session, now=NOW + timedelta(days=11), mode="on")
        assert later.erased == 1  # the 20-day account, now 31 days old
        assert terminated_account_oldest_seconds._value.get() == 0
        assert later.overdue == 0 and later.oldest_seconds == 0


class _SharedSession:
    """The test session handed to the scheduler as if it were a new SessionLocal(); close() is a no-op."""

    def __init__(self, db):
        self._db = db

    def __getattr__(self, name):
        return getattr(self._db, name)

    def close(self):
        pass


class TestSchedulerJob:
    def test_the_lock_keeps_a_second_worker_out(self, db_session, terminated, monkeypatch):
        user = terminated(31)
        user_id = user.id
        monkeypatch.setattr("config.ACCOUNT_DELETION_JOB_MODE", "on")
        with patch("database.SessionLocal", return_value=_SharedSession(db_session)):
            # Another worker holds the job's lock.
            monkeypatch.setattr(cs, "_WORKER_ID", "worker-other")
            with with_scheduler_lock("account_deletion", db_session) as held:
                assert held is True
                monkeypatch.setattr(cs, "_WORKER_ID", "worker-this")
                cs._job_account_deletion()
                assert _exists(db_session, user_id), "the job ran while another worker held the lock"
                monkeypatch.setattr(cs, "_WORKER_ID", "worker-other")
            # Lock released: the next hourly run erases it.
            monkeypatch.setattr(cs, "_WORKER_ID", "worker-this")
            cs._job_account_deletion()
        assert not _exists(db_session, user_id)

    def test_job_runs_under_the_account_deletion_lock_name(self, monkeypatch):
        monkeypatch.setattr("config.ACCOUNT_DELETION_JOB_MODE", "dry_run")
        with patch("cleanup_scheduler._run_cleanup_job") as run_job:
            cs._job_account_deletion()
        run_job.assert_called_once()
        assert run_job.call_args[0][0] == "account_deletion"

    def test_off_never_takes_the_lock(self, monkeypatch):
        monkeypatch.setattr("config.ACCOUNT_DELETION_JOB_MODE", "off")
        with patch("cleanup_scheduler._run_cleanup_job") as run_job:
            cs._job_account_deletion()
        run_job.assert_not_called()

    def test_watchdog_expects_it_hourly(self):
        assert cs._EXPECTED_INTERVALS["account_deletion"] == timedelta(hours=1)

    def test_scheduler_registers_it_hourly(self):
        cs.CLEANUP_SCHEDULER_ENABLED = True
        try:
            cs.init_scheduler()
            job = cs._scheduler.get_job("account_deletion")
            assert job is not None
            assert job.trigger.interval == timedelta(hours=1)
        finally:
            cs.shutdown_scheduler()
            cs.CLEANUP_SCHEDULER_ENABLED = False

    def test_checks_in_to_the_sentry_cron_monitor_when_a_dsn_is_set(self, db_session, monkeypatch):
        monkeypatch.setattr("config.ACCOUNT_DELETION_JOB_MODE", "dry_run")
        monkeypatch.setattr("config.SENTRY_DSN", "https://key@example.ingest.sentry.io/1")
        with (
            patch("database.SessionLocal", return_value=_SharedSession(db_session)),
            patch("sentry_sdk.crons.capture_checkin") as checkin,
        ):
            cs._job_account_deletion()
        checkin.assert_called_once()
        kwargs = checkin.call_args.kwargs
        assert kwargs["monitor_slug"] == "account-deletion-hourly"
        assert kwargs["status"] == "ok"
        assert kwargs["monitor_config"]["schedule"] == {"type": "interval", "value": 1, "unit": "hour"}
        assert kwargs["monitor_config"]["checkin_margin"] >= 120

    def test_no_checkin_without_a_dsn(self, db_session, monkeypatch):
        monkeypatch.setattr("config.ACCOUNT_DELETION_JOB_MODE", "dry_run")
        monkeypatch.setattr("config.SENTRY_DSN", "")
        with (
            patch("database.SessionLocal", return_value=_SharedSession(db_session)),
            patch("sentry_sdk.crons.capture_checkin") as checkin,
        ):
            cs._job_account_deletion()
        checkin.assert_not_called()


class TestSetting:
    def test_defaults_to_dry_run(self):
        from config import DEFAULT_ACCOUNT_DELETION_JOB_MODE, parse_account_deletion_job_mode

        assert DEFAULT_ACCOUNT_DELETION_JOB_MODE == "dry_run"
        assert parse_account_deletion_job_mode(None) == "dry_run"
        assert parse_account_deletion_job_mode("  ") == "dry_run"

    def test_accepts_the_three_modes_and_refuses_anything_else(self):
        from config import parse_account_deletion_job_mode

        assert [parse_account_deletion_job_mode(v) for v in ("off", "DRY_RUN", "On")] == ["off", "dry_run", "on"]
        with pytest.raises(ValueError):
            parse_account_deletion_job_mode("true")

    def test_on_is_set_nowhere(self):
        from pathlib import Path

        repo = Path(__file__).resolve().parents[2]
        candidates = [
            repo / "backend" / ".env.example",
            repo / "render.yaml",
            repo / "backend" / "config.py",
            repo / "docs" / "runbooks" / "account-deletion.md",
        ]
        for path in candidates:
            if path.exists():
                text = path.read_text(encoding="utf-8")
                assert not re.search(r"ACCOUNT_DELETION_JOB_MODE\s*[=:]\s*[\"']?on\b", text), path


class TestCli:
    def test_dry_run_is_the_default(self, db_session, terminated, capsys):
        from scripts.purge_terminated_accounts import main

        user = terminated(29.75)  # due, not yet past the deadline
        email = user.email
        code = main([], session_factory=lambda: _SharedSession(db_session))
        assert code == 0
        assert _exists(db_session, user.id)
        out = capsys.readouterr().out
        assert "Mode: dry_run" in out and "Would erase: 1" in out
        assert email not in out

    def test_an_overdue_account_makes_the_exit_code_non_zero(self, db_session, terminated):
        from scripts.purge_terminated_accounts import main

        terminated(31)
        assert main([], session_factory=lambda: _SharedSession(db_session)) == 3

    def test_apply_with_yes_erases(self, db_session, terminated):
        from scripts.purge_terminated_accounts import main

        user = terminated(31)
        user_id = user.id
        assert main(["--apply", "--yes"], session_factory=lambda: _SharedSession(db_session)) == 0
        assert not _exists(db_session, user_id)

    def test_apply_aborts_without_confirmation(self, db_session, terminated, monkeypatch):
        from scripts.purge_terminated_accounts import main

        user = terminated(31)
        monkeypatch.setattr("builtins.input", lambda _prompt: "n")
        assert main(["--apply"], session_factory=lambda: _SharedSession(db_session)) == 2
        assert _exists(db_session, user.id)
