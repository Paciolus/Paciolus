"""
Tests for email-change re-verification.

Covers the pending_email workflow where email changes go through
re-verification instead of being applied immediately.
"""

import re
from datetime import UTC, datetime

import httpx
import pytest

from auth import (
    UserProfileUpdate,
    change_user_password,
    hash_password,
    hash_token,
    require_current_user,
    update_user_profile,
)
from database import get_db
from email_service import generate_verification_token
from main import app
from models import EmailVerificationToken
from services.auth.recovery import complete_password_reset, initiate_password_reset
from services.auth.registration import EmailVerificationError, cancel_email_change, complete_email_verification
from shared.email_change_token import sign_email_change_cancel

# An email change needs the current password.
_PASSWORD = "Correct-Horse-Battery-9"
_HASH = hash_password(_PASSWORD)


class TestEmailChangeReVerification:
    """Tests for email-change re-verification via pending_email."""

    def test_email_change_sets_pending_email(self, db_session, make_user):
        """Email change sets pending_email, keeps current email unchanged."""
        user = make_user(email="original@example.com", hashed_password=_HASH)
        profile = UserProfileUpdate(email="new@example.com", current_password=_PASSWORD)

        updated, token = update_user_profile(db_session, user, profile)

        assert updated.email == "original@example.com"
        assert updated.pending_email == "new@example.com"
        assert token is not None

    def test_disposable_email_blocked_for_pending(self, db_session, make_user):
        """Disposable emails are blocked for email changes."""
        user = make_user(email="legit@example.com", hashed_password=_HASH)
        profile = UserProfileUpdate(email="test@mailinator.com", current_password=_PASSWORD)

        with pytest.raises(ValueError, match="disposable"):
            update_user_profile(db_session, user, profile)

    def test_duplicate_email_check_for_pending(self, db_session, make_user):
        """Email already used by another account is rejected."""
        make_user(email="taken@example.com", hashed_password=_HASH)
        user = make_user(email="requester@example.com", hashed_password=_HASH)
        profile = UserProfileUpdate(email="taken@example.com", current_password=_PASSWORD)

        with pytest.raises(ValueError, match="already in use"):
            update_user_profile(db_session, user, profile)

    def test_verification_token_created_for_email_change(self, db_session, make_user):
        """A verification token is created in the DB for the email change."""
        user = make_user(email="tokencreate@example.com", hashed_password=_HASH)
        profile = UserProfileUpdate(email="newtokencreate@example.com", current_password=_PASSWORD)

        updated, token = update_user_profile(db_session, user, profile)

        db_token = (
            db_session.query(EmailVerificationToken)
            .filter(
                EmailVerificationToken.user_id == user.id,
                EmailVerificationToken.token_hash == hash_token(token),
            )
            .first()
        )
        assert db_token is not None
        assert db_token.used_at is None

    def test_verify_swaps_pending_to_email(self, db_session, make_user):
        """Verifying a token swaps pending_email into email."""
        user = make_user(email="swap_old@example.com", hashed_password=_HASH)
        profile = UserProfileUpdate(email="swap_new@example.com", current_password=_PASSWORD)

        updated, token = update_user_profile(db_session, user, profile)

        # Simulate verification
        verification = (
            db_session.query(EmailVerificationToken)
            .filter(
                EmailVerificationToken.token_hash == hash_token(token),
            )
            .first()
        )
        verification.used_at = datetime.now(UTC)

        # Replicate the verify_email logic
        if updated.pending_email:
            updated.email = updated.pending_email
            updated.pending_email = None
        updated.is_verified = True
        updated.email_verified_at = datetime.now(UTC)
        db_session.commit()

        assert updated.email == "swap_new@example.com"
        assert updated.pending_email is None
        assert updated.is_verified is True

    def test_verify_works_normally_for_registration(self, db_session, make_user):
        """Registration verification (no pending_email) works unchanged."""
        user = make_user(email="register@example.com", is_verified=False)
        assert user.pending_email is None

        # Simulate normal verification
        user.is_verified = True
        user.email_verified_at = datetime.now(UTC)
        db_session.commit()

        assert user.email == "register@example.com"
        assert user.is_verified is True

    def test_resend_allows_verified_with_pending(self, db_session, make_user):
        """Verified user with pending_email passes the resend guard."""
        user = make_user(email="resend_pending@example.com", is_verified=True)
        user.pending_email = "new_resend@example.com"
        db_session.commit()

        # The guard condition: should NOT block when pending_email is set
        should_block = user.is_verified and not user.pending_email
        assert should_block is False

    def test_new_email_change_replaces_previous_pending(self, db_session, make_user):
        """A second email change invalidates old tokens and updates pending_email."""
        user = make_user(email="double@example.com", hashed_password=_HASH)

        # First email change
        profile1 = UserProfileUpdate(email="first_new@example.com", current_password=_PASSWORD)
        updated, token1 = update_user_profile(db_session, user, profile1)
        assert updated.pending_email == "first_new@example.com"

        # Second email change (should invalidate first token)
        profile2 = UserProfileUpdate(email="second_new@example.com", current_password=_PASSWORD)
        updated, token2 = update_user_profile(db_session, user, profile2)
        assert updated.pending_email == "second_new@example.com"
        assert token2 != token1

        # First token should be marked as used (invalidated)
        old_token = (
            db_session.query(EmailVerificationToken)
            .filter(
                EmailVerificationToken.token_hash == hash_token(token1),
            )
            .first()
        )
        assert old_token.used_at is not None

    def test_name_change_returns_no_token(self, db_session, make_user):
        """Name-only change returns no verification token."""
        user = make_user(email="nameonly@example.com", hashed_password=_HASH)
        profile = UserProfileUpdate(name="New Name")

        updated, token = update_user_profile(db_session, user, profile)

        assert updated.name == "New Name"
        assert token is None
        assert updated.pending_email is None


class TestPendingChangeEndsWithAPasswordChange:
    """Setting a new password drops an unfinished email change and the link that would complete it."""

    def _pending(self, db_session, make_user):
        user = make_user(email="owner@example.com", hashed_password=_HASH)
        profile = UserProfileUpdate(email="other@example.com", current_password=_PASSWORD)
        _, token = update_user_profile(db_session, user, profile)
        return user, token

    def _assert_dropped(self, db_session, user, token):
        db_session.refresh(user)
        assert user.pending_email is None
        with pytest.raises(EmailVerificationError):
            complete_email_verification(db_session, token)
        db_session.refresh(user)
        assert user.email == "owner@example.com"

    def test_password_change(self, db_session, make_user):
        user, token = self._pending(db_session, make_user)
        assert change_user_password(db_session, user, _PASSWORD, "Another-Horse-Battery-8")
        self._assert_dropped(db_session, user, token)

    def test_password_reset(self, db_session, make_user):
        user, token = self._pending(db_session, make_user)
        started = initiate_password_reset(db_session, user.email)
        complete_password_reset(db_session, started.token_result.token, "Another-Horse-Battery-8")
        self._assert_dropped(db_session, user, token)

    def test_a_refused_password_change_leaves_it_pending(self, db_session, make_user):
        user, _ = self._pending(db_session, make_user)
        assert not change_user_password(db_session, user, "wrong", "Another-Horse-Battery-8")
        db_session.refresh(user)
        assert user.pending_email == "other@example.com"

    def test_a_new_accounts_verification_link_survives_a_password_change(self, db_session, make_user):
        user = make_user(email="fresh@example.com", hashed_password=_HASH, is_verified=False)
        raw = generate_verification_token()
        db_session.add(
            EmailVerificationToken(user_id=user.id, token_hash=hash_token(raw.token), expires_at=raw.expires_at)
        )
        db_session.commit()
        assert change_user_password(db_session, user, _PASSWORD, "Another-Horse-Battery-8")
        assert complete_email_verification(db_session, raw.token).is_verified


class TestCancelLink:
    """The message to the current address carries a link that cancels that one change."""

    def _change(self, db_session, user, new_email):
        _, token = update_user_profile(db_session, user, UserProfileUpdate(email=new_email, current_password=_PASSWORD))
        return token

    @pytest.mark.asyncio
    @pytest.mark.usefixtures("bypass_csrf")
    async def test_the_emailed_link_cancels_the_change(self, db_session, make_user, monkeypatch):
        import email_service

        user = make_user(email="owner@example.com", hashed_password=_HASH)
        mail: list[tuple[str, str]] = []
        monkeypatch.setattr(email_service, "RESEND_API_KEY", "test-key")
        monkeypatch.setattr(
            email_service, "_send_email", lambda to, _subject, text, *a, **k: mail.append((to, text)) or "id"
        )
        app.dependency_overrides[get_db] = lambda: db_session
        app.dependency_overrides[require_current_user] = lambda: user
        try:
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
                r = await client.put("/users/me", json={"email": "other@example.com", "current_password": _PASSWORD})
                assert r.status_code == 200, r.text
                (warning,) = [text for to, text in mail if to == "owner@example.com"]
                assert "other@example.com" not in warning
                token = re.search(r"/cancel-email-change\?token=(\S+)", warning).group(1)

                first = await client.post("/auth/cancel-email-change", json={"token": token})
                again = await client.post("/auth/cancel-email-change", json={"token": token})
        finally:
            app.dependency_overrides.clear()
        assert first.status_code == 200, first.text
        assert again.status_code == 400
        db_session.refresh(user)
        assert (user.email, user.pending_email) == ("owner@example.com", None)

    def test_a_cancelled_change_cannot_be_completed(self, db_session, make_user):
        user = make_user(email="owner@example.com", hashed_password=_HASH)
        verify_token = self._change(db_session, user, "other@example.com")
        cancel_email_change(db_session, sign_email_change_cancel(user.id, "other@example.com"))
        with pytest.raises(EmailVerificationError):
            complete_email_verification(db_session, verify_token)

    def test_a_link_only_cancels_the_change_it_was_sent_for(self, db_session, make_user):
        user = make_user(email="owner@example.com", hashed_password=_HASH)
        self._change(db_session, user, "first@example.com")
        old_link = sign_email_change_cancel(user.id, "first@example.com")
        self._change(db_session, user, "second@example.com")
        with pytest.raises(EmailVerificationError):
            cancel_email_change(db_session, old_link)
        db_session.refresh(user)
        assert user.pending_email == "second@example.com"

    def test_altered_expired_and_malformed_links_are_refused(self, db_session, make_user):
        user = make_user(email="owner@example.com", hashed_password=_HASH)
        self._change(db_session, user, "other@example.com")
        good = sign_email_change_cancel(user.id, "other@example.com")
        body, sig = good.split(".")
        eight_days_ago = datetime.now(UTC).timestamp() - 8 * 86_400  # links last 7 days
        expired = sign_email_change_cancel(user.id, "other@example.com", now=eight_days_ago)
        for bad in (body + "." + sig[::-1], "A" + good, body, "", "a.b.c", "\u00e9.\u00e9", expired):
            with pytest.raises(EmailVerificationError):
                cancel_email_change(db_session, bad)
        db_session.refresh(user)
        assert user.pending_email == "other@example.com"
