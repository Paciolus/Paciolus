"""
Identity service.

Extracts the login / refresh / logout business logic from
`routes/auth_routes.py`. Cookie writes (`_set_refresh_cookie`,
`_set_access_cookie`, `_clear_*`) and HTTP plumbing (Request, Response,
HTTPException-with-headers) stay in the route layer per the boundary
established in ADR-015 — those are security-sensitive primitives that
should not be touched without a specific audit finding.

The service produces an `IdentityIssuance` value object with everything
the route needs to write cookies and build the `AuthResponse`. The route
remains responsible for:

  - Cookie writes (a persistent refresh cookie only for a "Remember me"
    sign-in; rotation keeps that choice).
  - `AuthResponse` model assembly.
  - Pre-handler concerns: rate limiting (decorator), `X-Requested-With`
    enforcement on `/auth/refresh`.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Optional

from sqlalchemy.orm import Session

from auth import (
    _burn_password_check,
    authenticate_user,
    create_access_token,
    create_refresh_token,
    get_user_by_email,
    revoke_refresh_token,
    rotate_refresh_token,
)
from config import JWT_EXPIRATION_MINUTES
from models import User
from security_middleware import (
    check_ip_blocked,
    check_lockout_status,
    claim_login_attempt,
    forgive_ip_failures,
    generate_csrf_token,
    record_failed_login,
    record_ip_failure,
    reset_failed_attempts,
)
from security_utils import log_secure_operation
from services.auth.security_responses import raise_invalid_credentials


@dataclass(frozen=True)
class IdentityIssuance:
    """
    Result of `authenticate_login` or `refresh_session`.

    Carries everything the route needs to write cookies and assemble the
    `AuthResponse` payload.
    """

    user: User
    access_token: str
    raw_refresh_token: str
    expires_in: int
    csrf_token: str
    # The sign-in's "Remember me" choice and the refresh token's
    # expiry, so the route can keep a persistent cookie across rotations.
    remember_me: bool = False
    refresh_expires_at: datetime | None = None


def authenticate_login(
    db: Session,
    *,
    email: str,
    password: str,
    client_ip: str,
    user_agent: str | None,
    request_host: str | None,
    remember_me: bool = False,
) -> IdentityIssuance:
    """
    Run the full login pipeline and return tokens for cookie + response.

    Pipeline:
      1. Per-IP brute-force gate (`check_ip_blocked`).
      2. Lockout check on the resolved user (if email exists).
      3. Authenticate via `authenticate_user`.
      4. On any failure: record per-IP + per-user failure counters; raise
         the enumeration-safe 401 (`raise_invalid_credentials`).
      5. On success: reset the account's failure counter, clear its failures
         (only its own) from the per-IP count, mint access + refresh tokens,
         generate CSRF.

    Cookies are NOT written here — the caller does that with the returned
    `raw_refresh_token` and `access_token` (the route owns `remember_me`
    semantics on the refresh cookie).
    """
    if check_ip_blocked(client_ip):
        log_secure_operation("ip_blocked", "Threshold exceeded", db=db, ip_address=client_ip)
        raise_invalid_credentials()

    existing_user = get_user_by_email(db, email)

    if existing_user is not None:
        is_locked, _locked_until, _remaining = check_lockout_status(db, existing_user.id)
        # Take the attempt slot atomically *before* bcrypt, so
        # concurrent guesses cannot all pass the check before any is counted.
        if is_locked or not claim_login_attempt(db, existing_user.id):
            # Same bcrypt cost as a real check, so a locked
            # account is not distinguishable by response time.
            _burn_password_check(password)
            if not is_locked:
                record_failed_login(db, existing_user.id, claimed=True)  # applies the lock at the limit
                # Retries on an account that is already locked are not counted against the address: no
                # password is checked, and one person retrying would block everyone who shares it.
                record_ip_failure(client_ip, existing_user.id)
            raise_invalid_credentials()

    user = authenticate_user(db, email, password)
    if user is None:
        if existing_user is not None:
            record_failed_login(db, existing_user.id, claimed=True)
        record_ip_failure(client_ip, existing_user.id if existing_user is not None else None)
        raise_invalid_credentials()

    reset_failed_attempts(db, user.id)
    forgive_ip_failures(client_ip, user.id)

    access_token, expires = create_access_token(user.id, user.email, user.password_changed_at, tier=user.tier.value)
    expires_in = int((expires - datetime.now(UTC)).total_seconds())

    raw_refresh_token, refresh_row = create_refresh_token(
        db,
        user.id,
        user_agent=user_agent,
        ip_address=request_host,
        remember_me=remember_me,
    )

    csrf_token_value = generate_csrf_token(user_id=str(user.id))

    return IdentityIssuance(
        user=user,
        access_token=access_token,
        raw_refresh_token=raw_refresh_token,
        expires_in=expires_in,
        csrf_token=csrf_token_value,
        remember_me=remember_me,
        refresh_expires_at=refresh_row.expires_at,
    )


def refresh_session(
    db: Session,
    *,
    raw_refresh_token: str,
    csrf_user_id: Optional[str] = None,
) -> IdentityIssuance:
    """
    Rotate the refresh token and mint a fresh access + refresh pair.

    Delegates to `auth.rotate_refresh_token` for the validation +
    revoke-old + issue-new sequence. Generates a new CSRF token tied to
    the user.

    ``csrf_user_id`` is the user the request's CSRF
    token was issued for; a token belonging to anyone else is refused with
    403 before the refresh token is touched.

    Raises:
        HTTPException: as raised by `rotate_refresh_token` for invalid /
            expired / revoked tokens, or a CSRF owner mismatch.
    """
    access_token, new_refresh_token, user = rotate_refresh_token(db, raw_refresh_token, csrf_user_id=csrf_user_id)
    expires_in = JWT_EXPIRATION_MINUTES * 60
    csrf_token_value = generate_csrf_token(user_id=str(user.id))

    from auth import hash_token
    from models import RefreshToken

    new_row = db.query(RefreshToken).filter(RefreshToken.token_hash == hash_token(new_refresh_token)).one()

    return IdentityIssuance(
        user=user,
        access_token=access_token,
        raw_refresh_token=new_refresh_token,
        expires_in=expires_in,
        csrf_token=csrf_token_value,
        remember_me=bool(new_row.remember_me),
        refresh_expires_at=new_row.expires_at,
    )


def refresh_token_owner(db: Session, raw_refresh_token: str) -> Optional[int]:
    """The user a refresh token belongs to (revoked or not), or None if unknown."""
    from auth import hash_token
    from models import RefreshToken

    owner = db.query(RefreshToken.user_id).filter(RefreshToken.token_hash == hash_token(raw_refresh_token)).scalar()
    return int(owner) if owner is not None else None


def revoke_session_token(db: Session, raw_refresh_token: str, csrf_user_id: Optional[str] = None) -> bool:
    """
    Revoke a refresh token (logout).

    Idempotent — returns `False` if the token was unknown or already revoked.
    The caller is responsible for clearing the cookies regardless of the
    result, so logout always succeeds from the client's perspective — except
    when the CSRF token belongs to someone other than the refresh token's
    owner, which raises 403 and leaves the session alone.
    """
    return revoke_refresh_token(db, raw_refresh_token, csrf_user_id=csrf_user_id)
