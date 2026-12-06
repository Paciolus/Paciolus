"""Sprint 914: the three Low findings left over from the Sprint 875 auth review.

1. Re-entering the current password (email change, password change, account
   delete) had no attempt limit: a stolen session could guess the password at
   the route rate limit for as long as it lived. The re-auth check now takes a
   slot from the same per-account counter as sign-in, so five wrong guesses
   lock the account for 15 minutes everywhere.
2. Revoking an impersonation token in production when Redis could not record
   it fell back to the worker's private memory and answered "revoked": every
   other worker kept accepting the token. The stop endpoint now answers 503.
3. A refresh-token chain could be rotated forever (each rotation granted a new
   7 days), and the refresh route always re-issued a session cookie, so
   "Remember me" ended at the first rotation. A chain now carries its start
   time and the remember-me choice; it ends 30 days after sign-in with
   "Remember me", 7 days without.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from unittest.mock import MagicMock, patch

import httpx
import pytest
from fastapi import HTTPException

from auth import (
    UserProfileUpdate,
    change_user_password,
    create_access_token,
    create_refresh_token,
    hash_password,
    hash_token,
    rotate_refresh_token,
    update_user_profile,
)
from database import get_db
from main import app
from models import RefreshToken
from security_middleware import MAX_FAILED_ATTEMPTS, reset_ip_failures
from services.auth.identity import authenticate_login
from shared import impersonation_revocation as rev

PASSWORD = "Correct-Horse-9-Battery"
NEW_PASSWORD = "Another-Horse-8-Battery"
IP = "198.51.100.91"


def _aware(dt: datetime) -> datetime:
    return dt if dt.tzinfo else dt.replace(tzinfo=UTC)


@pytest.fixture
def user(make_user, db_session):
    u = make_user(email="sprint914@example.com", hashed_password=hash_password(PASSWORD))
    u.failed_login_attempts = 0
    u.locked_until = None
    db_session.commit()
    reset_ip_failures(IP)
    yield u
    reset_ip_failures(IP)


# =============================================================================
# 1. Re-authentication shares the sign-in lockout
# =============================================================================


class TestReauthLockout:
    def test_wrong_current_passwords_on_password_change_lock_the_account(self, db_session, user):
        for _ in range(MAX_FAILED_ATTEMPTS):
            assert change_user_password(db_session, user, "wrong-password", NEW_PASSWORD) is False
        db_session.refresh(user)
        assert user.failed_login_attempts == MAX_FAILED_ATTEMPTS
        assert user.locked_until is not None
        # Locked: even the right password is refused, and nothing changes.
        assert change_user_password(db_session, user, PASSWORD, NEW_PASSWORD) is False
        db_session.refresh(user)
        assert user.password_changed_at is None

    def test_wrong_current_passwords_on_email_change_lock_the_account(self, db_session, user):
        update = UserProfileUpdate(email="new-address-914@example.com", current_password="wrong-password")
        for _ in range(MAX_FAILED_ATTEMPTS):
            with pytest.raises(ValueError, match="Current password is incorrect"):
                update_user_profile(db_session, user, update)
        db_session.refresh(user)
        assert user.locked_until is not None
        right = UserProfileUpdate(email="new-address-914@example.com", current_password=PASSWORD)
        with pytest.raises(ValueError, match="Current password is incorrect"):
            update_user_profile(db_session, user, right)
        db_session.refresh(user)
        assert user.pending_email is None

    def test_a_reauth_lock_also_blocks_sign_in(self, db_session, user):
        for _ in range(MAX_FAILED_ATTEMPTS):
            change_user_password(db_session, user, "wrong-password", NEW_PASSWORD)
        with pytest.raises(HTTPException) as exc:
            authenticate_login(
                db_session, email=user.email, password=PASSWORD, client_ip=IP, user_agent=None, request_host=None
            )
        assert exc.value.status_code == 401

    def test_the_right_password_succeeds_and_resets_the_counter(self, db_session, user):
        change_user_password(db_session, user, "wrong-password", NEW_PASSWORD)
        db_session.refresh(user)
        assert user.failed_login_attempts == 1
        assert change_user_password(db_session, user, PASSWORD, NEW_PASSWORD) is True
        db_session.refresh(user)
        assert user.failed_login_attempts == 0
        assert user.password_changed_at is not None

    def test_name_only_update_needs_no_password_and_counts_nothing(self, db_session, user):
        update_user_profile(db_session, user, UserProfileUpdate(name="New Name"))
        db_session.refresh(user)
        assert user.failed_login_attempts == 0


@pytest.mark.usefixtures("bypass_csrf")
class TestAccountDeleteRoute:
    @pytest.fixture(autouse=True)
    def _db(self, db_session):
        app.dependency_overrides[get_db] = lambda: db_session
        yield
        app.dependency_overrides.clear()

    @pytest.mark.asyncio
    async def test_wrong_passwords_lock_and_then_the_right_one_is_refused(self, db_session, user):
        token, _ = create_access_token(user.id, user.email)
        headers = {"Authorization": f"Bearer {token}"}
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as c:
            for _ in range(MAX_FAILED_ATTEMPTS):
                r = await c.post(
                    "/auth/account/delete", json={"password": "wrong", "confirm": "DELETE"}, headers=headers
                )
                assert r.status_code == 400
            r = await c.post("/auth/account/delete", json={"password": PASSWORD, "confirm": "DELETE"}, headers=headers)
        assert r.status_code == 400  # answered like a wrong password; the account is not erased
        db_session.refresh(user)
        assert user.locked_until is not None


# =============================================================================
# 2. Impersonation revocation cannot silently land in one worker's memory
# =============================================================================


def _prod():
    return patch.multiple("config", ENV_MODE="production", REDIS_URL="redis://example:6379/0")


class TestRevocationIsShared:
    @pytest.fixture(autouse=True)
    def _clean(self):
        rev._reset_for_tests()
        yield
        rev._reset_for_tests()

    def test_production_revoke_without_redis_refuses(self):
        with _prod(), patch("redis.Redis.from_url", side_effect=ConnectionError("down")):
            with pytest.raises(rev.RevocationUnavailable):
                rev.revoke("jti-1", 900)

    def test_production_revoke_set_error_refuses(self):
        client = MagicMock()
        client.set.side_effect = ConnectionError("blip")
        with _prod(), patch("redis.Redis.from_url", return_value=client):
            with pytest.raises(rev.RevocationUnavailable):
                rev.revoke("jti-2", 900)

    def test_production_revoke_with_redis_records_it(self):
        client = MagicMock()
        with _prod(), patch("redis.Redis.from_url", return_value=client):
            rev.revoke("jti-3", 900)
        client.set.assert_called_once_with(rev._KEY_PREFIX + "jti-3", "1", ex=900)

    def test_development_without_redis_keeps_the_memory_store(self):
        with patch.multiple("config", ENV_MODE="development", REDIS_URL=""):
            rev.revoke("jti-4", 900)
            assert rev.is_revoked("jti-4") is True


@pytest.mark.usefixtures("bypass_csrf")
class TestStopEndpoint:
    @pytest.fixture(autouse=True)
    def _db(self, db_session):
        rev._reset_for_tests()
        app.dependency_overrides[get_db] = lambda: db_session
        yield
        app.dependency_overrides.clear()
        rev._reset_for_tests()

    @pytest.mark.asyncio
    async def test_stop_answers_503_and_writes_no_audit_entry_when_revocation_cannot_be_recorded(
        self, db_session, make_user
    ):
        from admin_audit_model import AdminAuditLog
        from auth import create_impersonation_token

        target = make_user(email="imp914_target@example.com")
        admin = make_user(email="imp914_admin@example.com")
        admin.is_superadmin = True
        db_session.commit()
        imp, _ = create_impersonation_token(target.id, target.email, admin.id)
        admin_token, _ = create_access_token(admin.id, admin.email)
        before = db_session.query(AdminAuditLog).count()

        with patch.object(rev, "revoke", side_effect=rev.RevocationUnavailable("down")):
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as c:
                r = await c.post(
                    "/internal/admin/impersonate/stop",
                    json={"token": imp},
                    headers={"Authorization": f"Bearer {admin_token}"},
                )
        assert r.status_code == 503
        assert db_session.query(AdminAuditLog).count() == before


# =============================================================================
# 3. Refresh-token chains have an absolute end and keep "Remember me"
# =============================================================================


def _row(db_session, raw: str) -> RefreshToken:
    return db_session.query(RefreshToken).filter(RefreshToken.token_hash == hash_token(raw)).one()


def _age_chain(db_session, raw: str, days: float) -> None:
    row = _row(db_session, raw)
    row.session_started_at = datetime.now(UTC) - timedelta(days=days)
    row.created_at = datetime.now(UTC) - timedelta(days=days)
    db_session.commit()


class TestRefreshChain:
    def test_remember_me_and_start_time_survive_rotation(self, db_session, user):
        raw, first = create_refresh_token(db_session, user.id, remember_me=True)
        _, new_raw, _ = rotate_refresh_token(db_session, raw)
        second = _row(db_session, new_raw)
        assert second.remember_me is True
        assert _aware(second.session_started_at) == _aware(first.session_started_at)

    def test_without_remember_me_the_chain_ends_after_seven_days(self, db_session, user):
        raw, _ = create_refresh_token(db_session, user.id)
        _age_chain(db_session, raw, 7.1)
        with pytest.raises(HTTPException) as exc:
            rotate_refresh_token(db_session, raw)
        assert exc.value.status_code == 401

    def test_with_remember_me_the_chain_ends_after_thirty_days(self, db_session, user):
        raw, _ = create_refresh_token(db_session, user.id, remember_me=True)
        _age_chain(db_session, raw, 20)
        _, raw, _ = rotate_refresh_token(db_session, raw)  # day 20: still inside
        _age_chain(db_session, raw, 30.1)
        with pytest.raises(HTTPException) as exc:
            rotate_refresh_token(db_session, raw)
        assert exc.value.status_code == 401

    def test_a_rotated_token_never_outlives_the_chain(self, db_session, user):
        raw, _ = create_refresh_token(db_session, user.id, remember_me=True)
        _age_chain(db_session, raw, 28)
        _, new_raw, _ = rotate_refresh_token(db_session, raw)
        second = _row(db_session, new_raw)
        deadline = _aware(second.session_started_at) + timedelta(days=30)
        assert _aware(second.expires_at) <= deadline + timedelta(seconds=1)
        assert _aware(second.expires_at) < datetime.now(UTC) + timedelta(days=3)

    def test_a_chain_from_before_this_sprint_starts_at_its_current_token(self, db_session, user):
        raw, _ = create_refresh_token(db_session, user.id)
        row = _row(db_session, raw)
        row.session_started_at = None  # rows written before the column existed
        db_session.commit()
        _, new_raw, _ = rotate_refresh_token(db_session, raw)
        assert _row(db_session, new_raw).session_started_at is not None


@pytest.mark.usefixtures("bypass_csrf")
class TestRefreshCookie:
    @pytest.fixture(autouse=True)
    def _db(self, db_session):
        app.dependency_overrides[get_db] = lambda: db_session
        yield
        app.dependency_overrides.clear()

    async def _refresh_cookie_after_login(self, remember_me: bool) -> str:
        from config import REFRESH_COOKIE_NAME

        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as c:
            r = await c.post(
                "/auth/login",
                json={"email": "sprint914@example.com", "password": PASSWORD, "remember_me": remember_me},
            )
            assert r.status_code == 200, r.text
            r = await c.post("/auth/refresh", headers={"X-Requested-With": "XMLHttpRequest"})
            assert r.status_code == 200, r.text
            cookies = [v for k, v in r.headers.multi_items() if k == "set-cookie" and v.startswith(REFRESH_COOKIE_NAME)]
        assert len(cookies) == 1
        return cookies[0].lower()

    @pytest.mark.asyncio
    async def test_remember_me_survives_a_refresh(self, user):
        assert "max-age" in await self._refresh_cookie_after_login(remember_me=True)

    @pytest.mark.asyncio
    async def test_without_remember_me_the_refreshed_cookie_stays_a_session_cookie(self, user):
        assert "max-age" not in await self._refresh_cookie_after_login(remember_me=False)
