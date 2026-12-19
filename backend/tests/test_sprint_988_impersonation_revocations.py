"""Sprint 988 (council 2026-11-25 O-5): impersonation revocations live in PostgreSQL.

Render Key Value is free, non-persistent and ``allkeys_lru``: an eviction or a
restart could drop a revocation and revive an impersonation session a
superadmin had ended. Revocations are now rows in ``impersonation_revocations``.

Covered here: revoke → rejected (store, dependency, endpoint); fail-closed on a
database error, no weaker than the Key Value store (Sprints 877/914); expired
rows are cleaned up and only those; and an ordinary (non-impersonation) request
makes no revocation query at all.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from unittest.mock import MagicMock, patch

import httpx
import jwt
import pytest
from fastapi import HTTPException
from sqlalchemy import event
from sqlalchemy.exc import OperationalError
from starlette.requests import Request

from auth import create_access_token, create_impersonation_token, require_current_user
from config import JWT_ALGORITHM, JWT_SECRET_KEY
from database import get_db
from impersonation_revocation_model import ImpersonationRevocation
from main import app
from shared import impersonation_revocation as rev


def _naive_now() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)


def _request(method: str = "GET") -> Request:
    return Request({"type": "http", "method": method, "headers": [], "path": "/", "query_string": b""})


def _jti(token: str) -> str:
    return jwt.decode(token, JWT_SECRET_KEY, algorithms=[JWT_ALGORITHM])["jti"]


@pytest.fixture
def target(make_user):
    return make_user(email="imp988_target@example.com")


@pytest.fixture
def admin(db_session, make_user):
    user = make_user(email="imp988_admin@example.com")
    user.is_superadmin = True
    db_session.commit()
    return user


# ---------------------------------------------------------------------------
# The store
# ---------------------------------------------------------------------------


class TestStore:
    def test_revoked_jti_is_revoked_and_others_are_not(self, db_session):
        assert rev.is_revoked(db_session, "jti-988-a") is False
        rev.revoke(db_session, "jti-988-a", datetime.now(UTC) + timedelta(minutes=15), revoked_by_user_id=7)
        db_session.commit()
        assert rev.is_revoked(db_session, "jti-988-a") is True
        assert rev.is_revoked(db_session, "jti-988-b") is False
        assert rev.is_revoked(db_session, None) is False
        assert rev.is_revoked(db_session, "") is False

    def test_row_records_who_and_until_when(self, db_session):
        exp = datetime.now(UTC) + timedelta(minutes=15)
        rev.revoke(db_session, "jti-988-row", exp, revoked_by_user_id=42)
        db_session.commit()
        row = db_session.get(ImpersonationRevocation, "jti-988-row")
        assert row.revoked_by_user_id == 42
        assert row.expires_at == exp.replace(tzinfo=None) + rev.EXPIRY_MARGIN
        assert abs((row.revoked_at - _naive_now()).total_seconds()) < 60

    def test_an_already_expired_token_is_kept_a_minute_from_now(self, db_session):
        rev.revoke(db_session, "jti-988-old", datetime.now(UTC) - timedelta(hours=3))
        db_session.commit()
        row = db_session.get(ImpersonationRevocation, "jti-988-old")
        assert row.expires_at > _naive_now()

    def test_revoking_twice_is_one_row_and_no_error(self, db_session):
        exp = datetime.now(UTC) + timedelta(minutes=15)
        rev.revoke(db_session, "jti-988-twice", exp)
        rev.revoke(db_session, "jti-988-twice", exp)
        db_session.commit()
        assert db_session.query(ImpersonationRevocation).filter_by(jti="jti-988-twice").count() == 1

    def test_a_row_past_expires_at_still_answers_revoked_until_cleaned(self, db_session):
        db_session.add(ImpersonationRevocation(jti="jti-988-lapsed", expires_at=_naive_now() - timedelta(minutes=5)))
        db_session.commit()
        assert rev.is_revoked(db_session, "jti-988-lapsed") is True


class TestFailClosed:
    def test_a_check_that_cannot_read_the_database_answers_revoked(self):
        db = MagicMock()
        db.execute.side_effect = OperationalError("SELECT", {}, Exception("connection lost"))
        assert rev.is_revoked(db, "jti-any") is True
        db.rollback.assert_called_once()

    def test_a_revocation_that_cannot_be_written_raises(self):
        db = MagicMock()
        db.get_bind.return_value.dialect.name = "postgresql"
        db.execute.side_effect = OperationalError("INSERT", {}, Exception("connection lost"))
        with pytest.raises(rev.RevocationUnavailable):
            rev.revoke(db, "jti-any", datetime.now(UTC) + timedelta(minutes=15))
        db.rollback.assert_called_once()


class TestCleanup:
    def test_only_expired_rows_are_deleted(self, db_session):
        now = _naive_now()
        db_session.add_all(
            [
                ImpersonationRevocation(jti="jti-988-gone-1", expires_at=now - timedelta(minutes=1)),
                ImpersonationRevocation(jti="jti-988-gone-2", expires_at=now - timedelta(days=2)),
                ImpersonationRevocation(jti="jti-988-kept", expires_at=now + timedelta(minutes=10)),
            ]
        )
        db_session.commit()
        assert rev.cleanup_expired_impersonation_revocations(db_session) == 2
        remaining = {
            r.jti
            for r in db_session.query(ImpersonationRevocation).filter(ImpersonationRevocation.jti.like("jti-988-%"))
        }
        assert remaining == {"jti-988-kept"}
        assert rev.cleanup_expired_impersonation_revocations(db_session) == 0

    def test_the_scheduler_runs_it_hourly(self):
        import cleanup_scheduler

        fake = MagicMock()
        with (
            patch.object(cleanup_scheduler, "CLEANUP_SCHEDULER_ENABLED", True),
            patch("apscheduler.schedulers.background.BackgroundScheduler", return_value=fake),
        ):
            cleanup_scheduler.init_scheduler()
        cleanup_scheduler._scheduler = None
        jobs = {c.kwargs["id"]: c for c in fake.add_job.call_args_list}
        job = jobs["cleanup_impersonation_revocations"]
        assert job.args[0] is cleanup_scheduler._job_impersonation_revocations
        assert job.kwargs["hours"] == 1

    def test_the_job_runs_the_cleanup(self):
        import cleanup_scheduler

        with patch.object(cleanup_scheduler, "_run_cleanup_job") as run:
            cleanup_scheduler._job_impersonation_revocations()
        name, fn = run.call_args.args
        assert name == "impersonation_revocations"
        assert fn is rev.cleanup_expired_impersonation_revocations


# ---------------------------------------------------------------------------
# The auth dependency: one query for impersonation tokens, none otherwise
# ---------------------------------------------------------------------------


def _revocation_queries(db_session):
    seen: list[str] = []

    def _record(conn, cursor, statement, *args):
        if "impersonation_revocations" in statement:
            seen.append(statement)

    engine = db_session.get_bind().engine
    event.listen(engine, "before_cursor_execute", _record)
    return seen, lambda: event.remove(engine, "before_cursor_execute", _record)


class TestDependency:
    def test_revoked_impersonation_token_is_rejected(self, db_session, target, admin):
        token, exp = create_impersonation_token(target.id, target.email, admin.id)
        assert require_current_user(_request(), token, db_session).id == target.id
        rev.revoke(db_session, _jti(token), exp, revoked_by_user_id=admin.id)
        db_session.commit()
        with pytest.raises(HTTPException) as exc:
            require_current_user(_request(), token, db_session)
        assert exc.value.status_code == 401

    def test_an_ordinary_request_makes_no_revocation_query(self, db_session, target):
        token, _ = create_access_token(target.id, target.email)
        seen, stop = _revocation_queries(db_session)
        try:
            require_current_user(_request("GET"), token, db_session)
            require_current_user(_request("POST"), token, db_session)
        finally:
            stop()
        assert seen == []

    def test_an_impersonated_request_makes_exactly_one(self, db_session, target, admin):
        token, _ = create_impersonation_token(target.id, target.email, admin.id)
        seen, stop = _revocation_queries(db_session)
        try:
            require_current_user(_request("GET"), token, db_session)
        finally:
            stop()
        assert len(seen) == 1

    def test_a_database_error_rejects_the_impersonation_token(self, db_session, target, admin):
        token, _ = create_impersonation_token(target.id, target.email, admin.id)
        with patch.object(rev, "is_revoked", return_value=True) as check:
            with pytest.raises(HTTPException) as exc:
                require_current_user(_request(), token, db_session)
        assert exc.value.status_code == 401
        check.assert_called_once_with(db_session, _jti(token))


# ---------------------------------------------------------------------------
# The stop endpoint
# ---------------------------------------------------------------------------


@pytest.mark.usefixtures("bypass_csrf")
class TestStopEndpoint:
    @pytest.fixture(autouse=True)
    def _db(self, db_session):
        app.dependency_overrides[get_db] = lambda: db_session
        yield
        app.dependency_overrides.clear()

    @pytest.mark.asyncio
    async def test_stop_writes_the_row_and_the_token_stops_working(self, db_session, target, admin):
        imp, exp = create_impersonation_token(target.id, target.email, admin.id)
        admin_token, _ = create_access_token(admin.id, admin.email)
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as c:
            assert (await c.get("/auth/me", headers={"Authorization": f"Bearer {imp}"})).status_code == 200
            r = await c.post(
                "/internal/admin/impersonate/stop",
                json={"token": imp},
                headers={"Authorization": f"Bearer {admin_token}"},
            )
            assert r.status_code == 200, r.text
            assert (await c.get("/auth/me", headers={"Authorization": f"Bearer {imp}"})).status_code == 401

        row = db_session.get(ImpersonationRevocation, _jti(imp))
        assert row is not None
        assert row.revoked_by_user_id == admin.id
        assert row.expires_at == exp.replace(tzinfo=None, microsecond=0) + rev.EXPIRY_MARGIN

    @pytest.mark.asyncio
    async def test_a_commit_failure_answers_503(self, db_session, target, admin):
        imp, _ = create_impersonation_token(target.id, target.email, admin.id)
        admin_token, _ = create_access_token(admin.id, admin.email)
        real_commit = db_session.commit
        calls = {"n": 0}

        def _commit():
            calls["n"] += 1
            raise OperationalError("COMMIT", {}, Exception("connection lost"))

        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as c:
            with patch.object(db_session, "commit", side_effect=_commit):
                r = await c.post(
                    "/internal/admin/impersonate/stop",
                    json={"token": imp},
                    headers={"Authorization": f"Bearer {admin_token}"},
                )
        assert r.status_code == 503
        assert calls["n"] == 1
        real_commit()
        assert db_session.get(ImpersonationRevocation, _jti(imp)) is None


# ---------------------------------------------------------------------------
# The migration: up, down, up (SQLite always; PostgreSQL in its CI job)
# ---------------------------------------------------------------------------

_REVISION = "c988e5a7f3b1"
_PREVIOUS = "a920c7e1d5b3"


def _alembic(url: str, *args: str) -> None:
    import os
    import subprocess
    import sys
    from pathlib import Path

    env = {**os.environ, "DATABASE_URL": url}
    result = subprocess.run(
        [sys.executable, "-m", "alembic", *args],
        cwd=Path(__file__).resolve().parents[1],
        env=env,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr[-3000:]


def _table_and_indexes(url: str) -> tuple[bool, set[str]]:
    from sqlalchemy import create_engine, inspect

    engine = create_engine(url)
    try:
        insp = inspect(engine)
        if "impersonation_revocations" not in insp.get_table_names():
            return False, set()
        return True, {i["name"] for i in insp.get_indexes("impersonation_revocations")}
    finally:
        engine.dispose()


def _round_trip(url: str) -> None:
    _alembic(url, "upgrade", _PREVIOUS)
    assert _table_and_indexes(url) == (False, set())
    _alembic(url, "upgrade", _REVISION)
    assert _table_and_indexes(url) == (True, {"ix_impersonation_revocations_expires_at"})
    _alembic(url, "downgrade", _PREVIOUS)
    assert _table_and_indexes(url) == (False, set())
    _alembic(url, "upgrade", "head")
    assert _table_and_indexes(url)[0] is True


def test_migration_round_trip_on_sqlite(tmp_path):
    _round_trip(f"sqlite:///{(tmp_path / 'rt988.db').as_posix()}")


def _pg_url() -> str:
    import os

    from db_url import normalize_database_url

    return normalize_database_url(os.environ.get("TEST_DATABASE_URL", ""))


@pytest.mark.skipif(not _pg_url().startswith("postgresql"), reason="needs TEST_DATABASE_URL on PostgreSQL")
def test_migration_round_trip_on_postgresql():
    import uuid

    from sqlalchemy import create_engine, text

    admin_engine = create_engine(_pg_url(), isolation_level="AUTOCOMMIT")
    name = f"mig988_{uuid.uuid4().hex[:12]}"
    with admin_engine.connect() as conn:
        conn.execute(text(f'CREATE DATABASE "{name}"'))
    try:
        _round_trip(admin_engine.url.set(database=name).render_as_string(hide_password=False))
    finally:
        with admin_engine.connect() as conn:
            conn.execute(text(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)'))
        admin_engine.dispose()
