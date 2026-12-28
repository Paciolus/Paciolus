"""Sprint 1125 (PR #508 review, Codex P1): a reinstated account is never erased from a stale batch.

``purge_terminated_accounts`` reads a batch of accounts terminated 29.5+ days ago, then erases
them one by one. An administrator could reinstate an account in between; the per-account lookup
filtered by ID only, so the job erased the reinstated account. Now the lookup re-applies the
cutoff under a row lock, ``erase_account`` re-checks the termination under a lock held through
the deletion, and ``reinstate_account`` takes the same lock.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import pytest

import cleanup_scheduler as cs
from cleanup_scheduler import purge_terminated_accounts
from models import User
from services.account_erasure import ErasureBlocked, erase_account
from services.account_termination import reinstate_account

NOW = datetime.now(UTC).replace(microsecond=0)


@pytest.fixture
def terminated(db_session, make_user):
    counter = {"n": 0}

    def _make(days: float) -> User:
        counter["n"] += 1
        user = make_user(email=f"race_{counter['n']}_1125@example.com")
        user.terminated_at = NOW - timedelta(days=days)
        user.termination_reason = "terms_violation"
        user.is_active = False
        db_session.commit()
        return user

    return _make


def _exists(db_session, user_id: int) -> bool:
    return db_session.query(User.id).filter(User.id == user_id).first() is not None


class _ClockThatReinstatesOnce:
    """Stands in for ``time`` in cleanup_scheduler. Its second reading comes after the batch
    is read and before the first account is fetched: that is when the reinstatement lands."""

    def __init__(self, db_session, user: User) -> None:
        self.db_session, self.user, self.calls = db_session, user, 0

    def monotonic(self) -> float:
        self.calls += 1
        if self.calls == 2:
            assert reinstate_account(self.db_session, self.user)
            self.db_session.commit()
        return 0.0


class TestTheJobSkipsAReinstatedAccount:
    def test_reinstated_between_batch_and_lookup_is_not_erased(self, db_session, terminated, monkeypatch):
        user = terminated(31)
        user_id = user.id
        monkeypatch.setattr(cs, "time", _ClockThatReinstatesOnce(db_session, user))

        run = purge_terminated_accounts(db_session, now=NOW, mode="on")

        assert _exists(db_session, user_id)
        assert run.erased == 0 and run.due == 0 and run.failed == 0
        kept = db_session.query(User).filter(User.id == user_id).one()
        assert kept.terminated_at is None and kept.is_active

    def test_terminated_again_after_the_batch_is_not_erased_early(self, db_session, terminated, monkeypatch):
        user = terminated(31)
        user_id = user.id

        class _Clock:
            calls = 0

            def monotonic(self) -> float:
                self.calls += 1
                if self.calls == 2:  # reinstated and terminated again today
                    user.terminated_at = NOW - timedelta(days=1)
                    db_session.commit()
                return 0.0

        monkeypatch.setattr(cs, "time", _Clock())
        run = purge_terminated_accounts(db_session, now=NOW, mode="on")
        assert _exists(db_session, user_id)
        assert run.erased == 0

    def test_a_due_account_is_still_erased(self, db_session, terminated):
        user = terminated(31)
        user_id = user.id
        run = purge_terminated_accounts(db_session, now=NOW, mode="on")
        assert run.erased == 1
        assert not _exists(db_session, user_id)


class TestTheErasureRechecksUnderItsLock:
    def test_refuses_an_account_reinstated_after_selection(self, db_session, terminated):
        user = terminated(31)
        user_id, selected_at = user.id, user.terminated_at
        assert reinstate_account(db_session, user)
        db_session.commit()

        with pytest.raises(ErasureBlocked) as exc:
            erase_account(db_session, user, scheduled_termination_at=selected_at)
        assert exc.value.code == "ERASURE_NOT_DUE"
        assert _exists(db_session, user_id)

    def test_refuses_a_termination_recorded_again_with_a_new_date(self, db_session, terminated):
        user = terminated(31)
        user_id, selected_at = user.id, user.terminated_at
        user.terminated_at = NOW - timedelta(days=2)
        db_session.commit()

        with pytest.raises(ErasureBlocked) as exc:
            erase_account(db_session, user, scheduled_termination_at=selected_at)
        assert exc.value.code == "ERASURE_NOT_DUE"
        assert _exists(db_session, user_id)

    def test_erases_when_the_termination_is_unchanged(self, db_session, terminated):
        user = terminated(31)
        user_id, selected_at = user.id, user.terminated_at
        erase_account(db_session, user, scheduled_termination_at=selected_at)
        assert not _exists(db_session, user_id)


class TestReinstatementAfterErasure:
    def test_reinstating_an_erased_account_reports_nothing_changed(self, db_session, terminated):
        user = terminated(31)
        user_id = user.id
        purge_terminated_accounts(db_session, now=NOW, mode="on")
        assert not _exists(db_session, user_id)

        assert reinstate_account(db_session, SimpleNamespace(id=user_id)) is False  # type: ignore[arg-type]
