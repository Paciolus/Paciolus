"""Sprint 1077 (pre-launch order 41B): accounts that never verify their email.

Only the tokens expired; the account itself stayed for good. The account
deletion job now reminds an account still unverified 23 days after sign-up,
once, and erases it at 30 days through ``erase_account``, under the same
``ACCOUNT_DELETION_JOB_MODE``. An account that verifies is never touched, and a
terminated account follows the termination clock instead.
"""

from __future__ import annotations

import logging
import re
from datetime import UTC, datetime, timedelta
from unittest.mock import patch

import pytest
from sqlalchemy import create_engine, inspect, select

import cleanup_scheduler as cs
import email_service
from auth import hash_token
from cleanup_scheduler import purge_unverified_accounts
from database import Base
from models import EmailVerificationToken, User
from organization_model import Organization, OrganizationMember, OrgRole
from security_event_model import SecurityEvent
from services.auth.registration import complete_email_verification
from shared.parser_metrics import unverified_accounts_total

NOW = datetime.now(UTC).replace(microsecond=0)


@pytest.fixture
def outbox(monkeypatch):
    """Every message handed to Resend, as its JSON payload."""
    sent: list[dict] = []

    def _post(payload):
        sent.append(payload)
        return {"id": "re_1077"}

    monkeypatch.setattr(email_service, "RESEND_API_KEY", "re_test_key")
    monkeypatch.setattr(email_service, "_post_to_resend", _post)
    return sent


@pytest.fixture
def signed_up(db_session, make_user):
    """Factory: an account created ``days`` before NOW, unverified unless told otherwise."""
    counter = {"n": 0}

    def _make(days: float, *, is_verified: bool = False, email: str | None = None) -> User:
        counter["n"] += 1
        user = make_user(email=email or f"signup_{counter['n']}_1077@example.com", is_verified=is_verified)
        user.created_at = NOW - timedelta(days=days)
        db_session.commit()
        return user

    return _make


def _run(db_session, mode: str = "on", *, days_later: float = 0, **kwargs):
    return purge_unverified_accounts(db_session, now=NOW + timedelta(days=days_later), mode=mode, **kwargs)


def _exists(db_session, user_id: int) -> bool:
    return db_session.query(User.id).filter(User.id == user_id).first() is not None


def _token(payload: dict) -> str:
    match = re.search(r"/verify-email\?token=([0-9a-f]{64})", payload["text"])
    assert match, payload["text"]
    return match.group(1)


def _snapshot(db_session) -> dict[str, list[tuple]]:
    return {
        name: sorted((tuple(row) for row in db_session.execute(select(table))), key=repr)
        for name, table in sorted(Base.metadata.tables.items())
    }


class TestReminder:
    def test_nothing_at_22_days(self, db_session, signed_up, outbox):
        user = signed_up(22)
        run = _run(db_session)
        assert (run.reminders_due, run.reminded, run.due, run.erased) == (0, 0, 0, 0)
        assert outbox == []
        assert user.unverified_reminder_sent_at is None

    def test_one_reminder_at_23_days_and_none_on_the_next_run(self, db_session, signed_up, outbox):
        user = signed_up(23)
        first = _run(db_session)
        assert first.reminded == 1 and first.erased == 0 and first.errors == {}
        db_session.refresh(user)
        assert user.unverified_reminder_sent_at is not None
        for later in (1 / 24, 1, 6.9):
            assert _run(db_session, days_later=later).reminded == 0
        assert len(outbox) == 1

    def test_content_and_working_link(self, db_session, signed_up, outbox):
        user = signed_up(23, email="content_1077@example.com")
        _run(db_session)
        (message,) = outbox
        deletion_day = NOW + timedelta(days=7)
        date_text = f"{deletion_day.day} {deletion_day:%B %Y}"
        assert message["to"] == ["content_1077@example.com"]
        assert message["subject"] == "Your Paciolus account will be deleted in 7 days unless you verify your email"
        token = _token(message)
        for body in (message["text"], message["html"]):
            assert "will be deleted in 7 days" in body and date_text in body
            assert "unless you verify" in body
            assert f"{email_service.FRONTEND_URL}/verify-email?token={token}" in body
            assert "24 hours" in body
            assert "{" not in body  # no unfilled placeholder

        stored = db_session.query(EmailVerificationToken).filter_by(token_hash=hash_token(token)).one()
        assert not stored.is_expired and not stored.is_used
        complete_email_verification(db_session, token)
        db_session.refresh(user)
        assert user.is_verified is True

    def test_the_name_is_escaped_in_html(self, db_session, signed_up, outbox):
        user = signed_up(23)
        user.name = "<b>Eve</b> {x}"
        db_session.commit()
        _run(db_session)
        assert "&lt;b&gt;Eve&lt;/b&gt;" in outbox[0]["html"] and "<b>Eve" not in outbox[0]["html"]

    def test_first_seen_late_states_the_days_really_left(self, db_session, signed_up, outbox):
        signed_up(29.5)
        _run(db_session)
        assert "will be deleted in 1 day " in outbox[0]["subject"]

    def test_goes_to_the_address_being_verified(self, db_session, signed_up, outbox):
        """The token verifies ``pending_email``, so it may only be sent there (Sprint 203)."""
        user = signed_up(23)
        user.pending_email = "corrected_1077@example.com"
        db_session.commit()
        _run(db_session)
        assert outbox[0]["to"] == ["corrected_1077@example.com"]

    def test_a_failed_send_is_counted_and_retried(self, db_session, signed_up, outbox, monkeypatch):
        user = signed_up(23)

        def _refuse(_payload):
            raise email_service.EmailProviderError(503)  # looked up late: other tests reload the module

        with monkeypatch.context() as m:
            m.setattr(email_service, "_post_to_resend", _refuse)
            failed = _run(db_session)
        assert failed.reminded == 0 and failed.errors == {"REMINDER_SEND_FAILED": 1}
        db_session.refresh(user)
        assert user.unverified_reminder_sent_at is None
        user.email_verification_sent_at = None  # the 5-minute resend cooldown has passed
        db_session.commit()
        assert _run(db_session).reminded == 1
        assert len(outbox) == 1

    def test_no_email_service_records_no_reminder(self, db_session, signed_up, monkeypatch):
        monkeypatch.setattr(email_service, "RESEND_API_KEY", None)
        user = signed_up(23)
        run = _run(db_session)
        assert run.reminded == 0 and run.errors == {"REMINDER_EMAIL_NOT_CONFIGURED": 1}
        db_session.refresh(user)
        assert user.unverified_reminder_sent_at is None

    def test_a_link_requested_minutes_ago_is_not_replaced(self, db_session, signed_up, outbox):
        user = signed_up(23)
        user.email_verification_sent_at = datetime.now(UTC)
        db_session.commit()
        run = _run(db_session)
        assert run.reminded == 0 and run.errors == {} and outbox == []
        db_session.refresh(user)
        assert user.unverified_reminder_sent_at is None


class TestErasure:
    def test_unverified_at_30_days_is_erased(self, db_session, signed_up, outbox):
        old_id, young_id = signed_up(30).id, signed_up(29.9).id
        run = _run(db_session)
        assert run.due == 1 and run.erased == 1 and run.errors == {}
        assert not _exists(db_session, old_id)
        assert _exists(db_session, young_id)

    def test_reminded_then_erased_seven_days_later(self, db_session, signed_up, outbox):
        user_id = signed_up(23).id
        _run(db_session)
        _run(db_session, days_later=6.9)
        assert _exists(db_session, user_id)
        assert _run(db_session, days_later=7).erased == 1
        assert not _exists(db_session, user_id)
        assert db_session.query(EmailVerificationToken).filter_by(user_id=user_id).count() == 0

    def test_verified_on_day_25_is_never_erased(self, db_session, signed_up, outbox):
        user_id = signed_up(23).id
        _run(db_session)
        complete_email_verification(db_session, _token(outbox[0]))  # day 25
        for later in (2, 7, 8, 400):
            run = _run(db_session, days_later=later)
            assert run.due == 0 and run.reminders_due == 0
        assert _exists(db_session, user_id)
        assert len(outbox) == 1

    def test_a_verified_account_changing_its_email_is_never_touched(self, db_session, signed_up, outbox):
        user = signed_up(400, is_verified=True)
        user.pending_email = "new_1077@example.com"
        db_session.commit()
        run = _run(db_session)
        assert run.due == 0 and run.reminders_due == 0
        assert _exists(db_session, user.id)

    def test_verifying_after_the_batch_was_read_saves_the_account(self, db_session, signed_up, outbox, monkeypatch):
        first, second = signed_up(32), signed_up(31)
        first_id, second_id = first.id, second.id
        from services import account_erasure

        real = account_erasure.erase_account

        def _erase_while_the_other_verifies(db, user, **kwargs):
            db.query(User).filter(User.id == second_id).update({"is_verified": True})
            return real(db, user, **kwargs)

        monkeypatch.setattr(account_erasure, "erase_account", _erase_while_the_other_verifies)
        assert _run(db_session).erased == 1
        assert not _exists(db_session, first_id)
        assert _exists(db_session, second_id)

    def test_a_terminated_account_follows_the_termination_clock(self, db_session, signed_up, outbox):
        for days in (23, 60):
            user = signed_up(days)
            user.terminated_at = NOW - timedelta(days=1)
            user.is_active = False
        db_session.commit()
        run = _run(db_session)
        assert run.due == 0 and run.reminders_due == 0 and outbox == []

    def test_a_refused_account_is_counted_and_the_rest_are_erased(self, db_session, signed_up, make_user, outbox):
        owner, other = signed_up(40), signed_up(31)
        member = make_user(email="member_1077@example.com")
        org = Organization(name="Firm 1077", slug="firm-1077", owner_user_id=owner.id)
        db_session.add(org)
        db_session.flush()
        db_session.add(OrganizationMember(organization_id=org.id, user_id=member.id, role=OrgRole.MEMBER))
        db_session.commit()
        owner_id, other_id = owner.id, other.id
        run = _run(db_session)
        assert run.erased == 1 and run.errors == {"ERASURE_ORG_HAS_MEMBERS": 1}
        assert _exists(db_session, owner_id) and not _exists(db_session, other_id)

    def test_an_account_erasure_would_refuse_gets_no_reminder(self, db_session, signed_up, outbox):
        user = signed_up(23)
        user.is_superadmin = True
        db_session.commit()
        assert _run(db_session).errors == {"ERASURE_SUPERADMIN": 1}
        assert outbox == []

    def test_small_batches_reach_every_account(self, db_session, signed_up, outbox):
        for days in (30, 31, 31, 23, 24, 24):
            signed_up(days)
        run = _run(db_session, batch_size=1)
        assert run.erased == 3 and run.reminded == 3

    def test_a_run_stops_at_its_time_budget(self, db_session, signed_up, outbox):
        user = signed_up(31)
        run = _run(db_session, time_budget_seconds=-1)
        assert run.budget_exhausted is True and run.erased == 0
        assert _exists(db_session, user.id)


class TestModes:
    def test_dry_run_counts_and_changes_nothing(self, db_session, signed_up, outbox):
        signed_up(23)
        signed_up(30)
        before = _snapshot(db_session)
        run = _run(db_session, "dry_run")
        assert (run.reminders_due, run.due, run.would_erase) == (1, 1, 1)
        assert run.reminded == 0 and run.erased == 0
        assert outbox == [] and _snapshot(db_session) == before

    def test_off_does_nothing(self, db_session, signed_up, outbox):
        signed_up(23)
        signed_up(30)
        before = _snapshot(db_session)
        run = _run(db_session, "off")
        assert run.due == 0 and run.reminders_due == 0
        assert outbox == [] and _snapshot(db_session) == before

    def test_unknown_mode_is_refused(self, db_session):
        with pytest.raises(ValueError):
            _run(db_session, "yes")


class TestRecords:
    def test_log_line_is_counts_only(self, db_session, signed_up, outbox, caplog):
        signed_up(23)
        signed_up(30)
        with caplog.at_level(logging.DEBUG, logger="cleanup_scheduler"):
            _run(db_session)
        (line,) = [r for r in caplog.records if r.name == "cleanup_scheduler"]
        assert line.levelno == logging.INFO
        assert line.getMessage() == (
            "unverified_accounts: mode=on reminders_due=1 reminded=1 due=1 erased=1 would_erase=0 "
            "failed=0 errors=- budget_exhausted=0"
        )

    def test_dry_run_logs_at_info_even_with_nothing_due(self, db_session, caplog):
        """The owner checks one dry run in the production logs, which start at INFO."""
        with caplog.at_level(logging.INFO, logger="cleanup_scheduler"):
            _run(db_session, "dry_run")
        assert "unverified_accounts: mode=dry_run" in caplog.text

    def test_a_failure_logs_at_error(self, db_session, signed_up, caplog):
        signed_up(31).is_superadmin = True
        db_session.commit()
        with caplog.at_level(logging.INFO, logger="cleanup_scheduler"):
            _run(db_session)
        assert [r.levelno for r in caplog.records if r.name == "cleanup_scheduler"] == [logging.ERROR]

    def test_the_erasure_event_holds_no_personal_data(self, db_session, signed_up, outbox):
        signed_up(30)
        _run(db_session)
        (event,) = db_session.query(SecurityEvent).filter(SecurityEvent.event_type == "account_erased").all()
        assert event.user_id is None
        assert re.fullmatch(r"Account erased; source=unverified 30 days after sign-up; \d+ rows removed", event.details)

    def test_metrics_count_reminders_and_erasures(self, db_session, signed_up, outbox):
        def _value(action):
            return unverified_accounts_total.labels(action=action)._value.get()

        before = {a: _value(a) for a in ("reminded", "erased")}
        signed_up(23)
        signed_up(30)
        _run(db_session)
        assert {a: _value(a) - before[a] for a in before} == {"reminded": 1, "erased": 1}


class _SharedSession:
    def __init__(self, db):
        self._db = db

    def __getattr__(self, name):
        return getattr(self._db, name)

    def close(self):
        pass


class TestSchedulerJob:
    """The same hourly job and the same setting as terminated accounts."""

    @pytest.mark.parametrize(("mode", "survives"), [("on", False), ("dry_run", True), ("off", True)])
    def test_the_account_deletion_job_follows_the_mode(
        self, db_session, signed_up, outbox, monkeypatch, mode, survives
    ):
        user_id = signed_up(31).id
        monkeypatch.setattr("config.ACCOUNT_DELETION_JOB_MODE", mode)
        with patch("database.SessionLocal", return_value=_SharedSession(db_session)):
            cs._job_account_deletion()
        assert _exists(db_session, user_id) is survives

    def test_a_failure_reaches_the_cron_monitor(self, db_session, signed_up, monkeypatch):
        signed_up(31).is_superadmin = True
        db_session.commit()
        monkeypatch.setattr("config.ACCOUNT_DELETION_JOB_MODE", "on")
        with (
            patch("database.SessionLocal", return_value=_SharedSession(db_session)),
            patch("cleanup_scheduler._account_deletion_checkin") as checkin,
        ):
            cs._job_account_deletion()
        checkin.assert_called_once_with("error")

    def test_both_passes_share_one_time_budget(self, db_session, monkeypatch):
        monkeypatch.setattr("config.ACCOUNT_DELETION_JOB_MODE", "dry_run")
        with (
            patch("database.SessionLocal", return_value=_SharedSession(db_session)),
            patch("cleanup_scheduler.purge_unverified_accounts", wraps=purge_unverified_accounts) as unverified,
        ):
            cs._job_account_deletion()
        assert unverified.call_args.kwargs["time_budget_seconds"] <= cs.ACCOUNT_DELETION_TIME_BUDGET_SECONDS


class TestMigration:
    def test_the_column_exists_after_migration_and_there_is_one_head(self, tmp_path):
        from alembic.script import ScriptDirectory

        from tests.test_alembic_models_parity import _alembic_upgrade_head

        url = f"sqlite:///{(tmp_path / 'chain.db').as_posix()}"
        _alembic_upgrade_head(url)
        engine = create_engine(url)
        try:
            cols = {c["name"]: c for c in inspect(engine).get_columns("users")}
        finally:
            engine.dispose()
        assert cols["unverified_reminder_sent_at"]["nullable"] is True
        from pathlib import Path

        script = ScriptDirectory(str(Path(__file__).resolve().parent.parent / "migrations" / "alembic"))
        assert len(script.get_heads()) == 1
