"""Sprint 919: a stale refresh token is not a stolen one.

Found on production 2026-12-07 (A1 iPhone check): a password reset on the
phone revoked every token (correct). A laptop then presented its old cookie;
reuse detection treated it as theft and revoked the phone's new session too.

Only a token that was *rotated* (``replaced_by_hash`` set) and is presented
again signals theft. A token ended by sign-out, a password reset or "sign out
everywhere" gets a plain 401 and leaves the user's other sessions alone.
"""

from datetime import UTC, datetime

import pytest
from fastapi import HTTPException
from sqlalchemy import text

import auth
from auth import _revoke_all_user_tokens, create_refresh_token, hash_token, revoke_refresh_token, rotate_refresh_token
from models import RefreshToken


def _token(db_session, raw: str) -> RefreshToken:
    return db_session.query(RefreshToken).filter(RefreshToken.token_hash == hash_token(raw)).one()


def _active_count(db_session, user_id: int) -> int:
    return (
        db_session.query(RefreshToken)
        .filter(RefreshToken.user_id == user_id, RefreshToken.revoked_at == None)  # noqa: E711
        .count()
    )


class TestStaleTokenIsNotReuse:
    def test_password_reset_then_old_cookie_keeps_new_session(self, db_session, make_user):
        """The production sequence: reset revokes all, sign in again, old device presents its cookie."""
        user = make_user(email="s919_reset@example.com")
        old_laptop, _ = create_refresh_token(db_session, user.id)
        create_refresh_token(db_session, user.id)  # the phone's pre-reset session

        _revoke_all_user_tokens(db_session, user.id)  # password reset
        phone_new, _ = create_refresh_token(db_session, user.id)  # sign in again on the phone

        with pytest.raises(HTTPException) as exc:
            rotate_refresh_token(db_session, old_laptop)
        assert exc.value.status_code == 401
        assert "sign in again" in exc.value.detail.lower()

        assert _token(db_session, phone_new).is_revoked is False
        # The phone's session still rotates normally.
        rotate_refresh_token(db_session, phone_new)

    def test_signed_out_token_does_not_end_other_sessions(self, db_session, make_user):
        user = make_user(email="s919_logout@example.com")
        signed_out, _ = create_refresh_token(db_session, user.id)
        other, _ = create_refresh_token(db_session, user.id)
        revoke_refresh_token(db_session, signed_out)

        with pytest.raises(HTTPException) as exc:
            rotate_refresh_token(db_session, signed_out)
        assert exc.value.status_code == 401
        assert _token(db_session, other).is_revoked is False
        assert _active_count(db_session, user.id) == 1

    def test_stale_token_is_logged_as_its_own_event(self, db_session, make_user, monkeypatch):
        user = make_user(email="s919_event@example.com")
        raw, _ = create_refresh_token(db_session, user.id)
        revoke_refresh_token(db_session, raw)
        events: list[str] = []
        monkeypatch.setattr(auth, "log_secure_operation", lambda op, *a, **k: events.append(op))

        with pytest.raises(HTTPException):
            rotate_refresh_token(db_session, raw)
        assert events == ["refresh_token_revoked_presented"]


class TestRotatedTokenIsStillReuse:
    def test_replayed_rotated_token_revokes_every_session(self, db_session, make_user):
        """Theft response unchanged: a rotated token presented again ends the whole family."""
        user = make_user(email="s919_reuse@example.com")
        raw1, _ = create_refresh_token(db_session, user.id)
        other, _ = create_refresh_token(db_session, user.id)
        _, raw2, _ = rotate_refresh_token(db_session, raw1)

        with pytest.raises(HTTPException) as exc:
            rotate_refresh_token(db_session, raw1)
        assert exc.value.status_code == 401
        assert "all sessions terminated" in exc.value.detail.lower()
        assert _token(db_session, raw2).is_revoked is True
        assert _token(db_session, other).is_revoked is True


class TestCompareAndSwapLoser:
    """The token is revoked between the lookup and the compare-and-swap update."""

    def _revoke_mid_flight(self, db_session, monkeypatch, replaced_by: str | None) -> None:
        original = auth._require_csrf_owner

        def revoke_then_check(db_token, csrf_user_id):
            # Raw SQL so the loaded object still reads as unrevoked, as with a
            # concurrent request on another connection.
            db_session.execute(
                text("UPDATE refresh_tokens SET revoked_at = :now, replaced_by_hash = :rb WHERE id = :id"),
                {"now": datetime.now(UTC), "rb": replaced_by, "id": db_token.id},
            )
            # Committed, as the other request's write would be; the code's own
            # rollback must not undo it.
            db_session.commit()
            original(db_token, csrf_user_id)

        monkeypatch.setattr(auth, "_require_csrf_owner", revoke_then_check)

    def test_lost_to_a_sign_out_is_a_plain_401(self, db_session, make_user, monkeypatch):
        user = make_user(email="s919_cas_logout@example.com")
        raw, _ = create_refresh_token(db_session, user.id)
        other, _ = create_refresh_token(db_session, user.id)
        self._revoke_mid_flight(db_session, monkeypatch, replaced_by=None)

        with pytest.raises(HTTPException) as exc:
            rotate_refresh_token(db_session, raw)
        assert exc.value.status_code == 401
        assert "sign in again" in exc.value.detail.lower()
        assert _token(db_session, raw).is_revoked is True  # the mid-flight revoke held
        assert _token(db_session, other).is_revoked is False

    def test_lost_to_a_rotation_revokes_every_session(self, db_session, make_user, monkeypatch):
        user = make_user(email="s919_cas_rotate@example.com")
        raw, _ = create_refresh_token(db_session, user.id)
        other, _ = create_refresh_token(db_session, user.id)
        self._revoke_mid_flight(db_session, monkeypatch, replaced_by="f" * 64)

        with pytest.raises(HTTPException) as exc:
            rotate_refresh_token(db_session, raw)
        assert "all sessions terminated" in exc.value.detail.lower()
        assert _token(db_session, other).is_revoked is True
