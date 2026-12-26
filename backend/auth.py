"""
Paciolus Authentication Module
Day 13: Secure Commercial Infrastructure

JWT-based authentication with bcrypt password hashing.

Industry-standard libraries used:
- PyJWT (JWT encoding/decoding) - MIT License
- bcrypt (password hashing) - Apache 2.0 License

All libraries are open-source with permissive licenses.
"""

import hashlib
import re
import secrets
from datetime import UTC, datetime, timedelta
from typing import Annotated, Optional

import bcrypt as _bcrypt
import jwt
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import OAuth2PasswordBearer
from jwt.exceptions import PyJWTError
from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator
from sqlalchemy.orm import Session

from config import (
    ACCESS_COOKIE_NAME,
    JWT_ALGORITHM,
    JWT_EXPIRATION_MINUTES,
    JWT_SECRET_KEY,
    REFRESH_SESSION_MAX_DAYS,
    REFRESH_SESSION_MAX_DAYS_REMEMBER_ME,
    REFRESH_TOKEN_EXPIRATION_DAYS,
)
from database import get_db
from models import EmailVerificationToken, RefreshToken, User
from security_utils import log_secure_operation
from shared.log_sanitizer import mask_email

# Bcrypt cost factor — 12 rounds (2^12 iterations)
BCRYPT_ROUNDS = 12


# =============================================================================
# PASSWORD HASHING
# =============================================================================


def hash_password(password: str) -> str:
    """
    Hash a password using bcrypt.

    SECURITY: Password is NEVER logged or stored in plaintext.
    The bcrypt hash includes a random salt automatically.
    """
    salt = _bcrypt.gensalt(rounds=BCRYPT_ROUNDS)
    return _bcrypt.hashpw(password.encode("utf-8"), salt).decode("utf-8")


_DUMMY_HASH: Optional[bytes] = None


def _burn_password_check(password: str) -> None:
    """Spend one bcrypt check's worth of time on a password with no account.

    Sprint 840: an unknown email returned before any bcrypt work, so a login
    for a registered address took ~250 ms longer than one for an unregistered
    address — an account-enumeration oracle behind a uniform 401.
    """
    global _DUMMY_HASH
    if _DUMMY_HASH is None:
        _DUMMY_HASH = _bcrypt.hashpw(b"paciolus-dummy-password", _bcrypt.gensalt(rounds=BCRYPT_ROUNDS))
    _bcrypt.checkpw(password.encode("utf-8"), _DUMMY_HASH)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """
    Verify a password against its hash.

    Returns True if password matches, False otherwise.
    Uses constant-time comparison to prevent timing attacks.
    """
    return _bcrypt.checkpw(
        plain_password.encode("utf-8"),
        hashed_password.encode("utf-8"),
    )


def verify_reauth_password(db: Session, user: User, password: str) -> bool:
    """Check the current password a signed-in user re-enters, under the sign-in lockout.

    Sprint 914 (Sprint 875 review, Low): the email change, password change and
    account delete re-checks had no attempt limit, so a stolen session could
    guess the password at the route rate limit for as long as it lived. Each
    check now takes a slot from the same per-account counter as sign-in
    (``claim_login_attempt``): five wrong passwords lock the account for
    ``LOCKOUT_DURATION_MINUTES``, and a locked account answers exactly like a
    wrong password (same bcrypt cost), as sign-in does. The right password
    resets the counter, as a successful sign-in does.
    """
    from security_middleware import (
        check_lockout_status,
        claim_login_attempt,
        record_failed_login,
        reset_failed_attempts,
    )

    user_id = user.id
    is_locked, _locked_until, _remaining = check_lockout_status(db, user_id)
    if is_locked or not claim_login_attempt(db, user_id):
        _burn_password_check(password)
        if not is_locked:
            record_failed_login(db, user_id, claimed=True)  # applies the lock at the limit
        log_secure_operation("reauth_refused_locked", "Account locked", db=db, user_id=user_id)
        return False

    if not verify_password(password, user.hashed_password):
        record_failed_login(db, user_id, claimed=True)
        return False

    reset_failed_attempts(db, user_id)
    return True


# =============================================================================
# JWT TOKEN HANDLING
# =============================================================================

# OAuth2 scheme for token extraction from Authorization header
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login", auto_error=False)


def resolve_access_token(
    request: "Request",
    header_token: Annotated[Optional[str], Depends(oauth2_scheme)] = None,
) -> Optional[str]:
    """Resolve access token from Bearer header (API clients) or HttpOnly cookie (browser).

    Priority: Bearer header > paciolus_access cookie.
    Browser clients send the access token via HttpOnly cookie (no JS exposure).
    Non-browser API clients can still use the Authorization: Bearer header.
    """
    if header_token:
        return header_token
    return request.cookies.get(ACCESS_COOKIE_NAME)


class TokenData(BaseModel):
    """Data extracted from JWT token."""

    user_id: Optional[int] = None
    email: Optional[str] = None
    password_changed_at: Optional[datetime] = None  # Sprint 199: pwd_at claim
    impersonation: bool = False  # Sprint 840: `imp` claim
    jti: Optional[str] = None
    issued_at: Optional[datetime] = None  # Sprint 847: `iat` claim, checked against sessions_revoked_at


def create_access_token(
    user_id: int,
    email: str,
    password_changed_at: Optional[datetime] = None,
    tier: str = "free",
) -> tuple[str, datetime]:
    """
    Create a JWT access token for a user.

    Args:
        user_id: Database ID of the user
        email: User's email address
        password_changed_at: Timestamp of last password change (embedded as pwd_at claim)
        tier: User subscription tier (embedded for rate-limit resolution, Sprint 306)

    Returns:
        Tuple of (token_string, expiration_datetime)
    """
    expire = datetime.now(UTC) + timedelta(minutes=JWT_EXPIRATION_MINUTES)

    payload = {
        "sub": str(user_id),  # Subject (user ID)
        "email": email,
        "tier": tier,  # Sprint 306: user tier for rate-limit middleware
        "jti": secrets.token_hex(16),  # JWT ID for future token-level revocation
        "iat": datetime.now(UTC),  # Issued at
        "exp": expire,  # Expiration
    }

    # Sprint 199: Embed password change timestamp for token invalidation
    if password_changed_at is not None:
        # Handle timezone-naive datetimes from SQLite (treat as UTC)
        if password_changed_at.tzinfo is None:
            from datetime import timezone

            password_changed_at = password_changed_at.replace(tzinfo=timezone.utc)
        payload["pwd_at"] = int(password_changed_at.timestamp())

    token = jwt.encode(payload, JWT_SECRET_KEY or "", algorithm=JWT_ALGORITHM)

    log_secure_operation("token_created", f"JWT issued for user_id={user_id}")

    return token, expire


def create_impersonation_token(
    target_user_id: int,
    target_email: str,
    admin_user_id: int,
    tier: str = "free",
    ttl_minutes: int = 15,
    password_changed_at: Optional[datetime] = None,
    *,
    db: Optional[Session] = None,
    ip_address: Optional[str] = None,
) -> tuple[str, datetime]:
    """Create a time-boxed read-only impersonation JWT.

    Sprint 590: The token includes `imp: true` and `imp_by` claims so
    middleware can enforce read-only mode and audit trail.

    Args:
        target_user_id: The user being impersonated.
        target_email: Target user's email.
        admin_user_id: The superadmin performing impersonation.
        tier: Target user's subscription tier.
        ttl_minutes: Token lifetime (default 15 minutes).
        db: Session used to persist the ``impersonation_token_created`` security
            event to ``security_events`` (it is in PERSISTED_EVENTS; without a
            session the event is only logged).
        ip_address: Client IP of the admin; stored only as a hash.

    Returns:
        Tuple of (token_string, expiration_datetime).
    """
    expire = datetime.now(UTC) + timedelta(minutes=ttl_minutes)

    payload = {
        "sub": str(target_user_id),
        "email": target_email,
        "tier": tier,
        "jti": secrets.token_hex(16),
        "iat": datetime.now(UTC),
        "exp": expire,
        "imp": True,  # Impersonation flag
        "imp_by": admin_user_id,  # Admin who initiated
    }

    # Sprint 847 (security review L14): without pwd_at, require_current_user
    # rejected the token for any target who had ever changed their password.
    if password_changed_at is not None:
        if password_changed_at.tzinfo is None:
            password_changed_at = password_changed_at.replace(tzinfo=UTC)
        payload["pwd_at"] = int(password_changed_at.timestamp())

    token = jwt.encode(payload, JWT_SECRET_KEY or "", algorithm=JWT_ALGORITHM)

    log_secure_operation(
        "impersonation_token_created",
        f"Admin user_id={admin_user_id} impersonating user_id={target_user_id}",
        db=db,
        user_id=admin_user_id,
        ip_address=ip_address,
    )

    return token, expire


def decode_access_token(token: str) -> Optional[TokenData]:
    """
    Decode and validate a JWT access token.

    Returns TokenData if valid, None if invalid or expired.
    """
    try:
        payload = jwt.decode(token, JWT_SECRET_KEY or "", algorithms=[JWT_ALGORITHM])
        user_id = payload.get("sub")
        email = payload.get("email")

        if user_id is None:
            return None

        # Sprint 199: Extract password_changed_at from pwd_at claim
        pwd_at_epoch = payload.get("pwd_at")
        pwd_at = datetime.fromtimestamp(pwd_at_epoch, tz=UTC) if pwd_at_epoch is not None else None

        iat_epoch = payload.get("iat")
        issued_at = datetime.fromtimestamp(iat_epoch, tz=UTC) if iat_epoch is not None else None

        return TokenData(
            user_id=int(user_id),
            email=email,
            password_changed_at=pwd_at,
            impersonation=bool(payload.get("imp")),
            jti=payload.get("jti"),
            issued_at=issued_at,
        )

    except PyJWTError as e:
        log_secure_operation("token_decode_failed", f"{type(e).__name__}: token validation failed")
        return None


# =============================================================================
# AUTHENTICATION DEPENDENCIES
# =============================================================================


# Sprint 817: an optional-auth `get_current_user` lived here, unreferenced. It
# did not check the token's pwd_at claim against password_changed_at, so any
# route adopting it would have accepted tokens revoked by a password change.
# Removed rather than left as a trap; write optional auth on top of
# `require_current_user`'s checks if a route ever needs it.


_MUTATING_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})


def require_current_user(
    request: Request,
    token: Annotated[Optional[str], Depends(resolve_access_token)],
    db: Session = Depends(get_db),
) -> User:
    """
    FastAPI dependency that REQUIRES authentication.

    Raises HTTPException 401 if user is not authenticated.
    Use this for protected routes.
    Token resolved from Bearer header (API clients) or HttpOnly cookie (browser).

    Sprint 199: Also validates pwd_at claim against DB password_changed_at.
    Tokens issued before a password change are rejected.
    """
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Not authenticated",
        headers={"WWW-Authenticate": "Bearer"},
    )

    if token is None:
        raise credentials_exception

    token_data = decode_access_token(token)
    if token_data is None or token_data.user_id is None:
        raise credentials_exception

    # Sprint 840 (S3): impersonation tokens are read-only, and a revoked one is
    # dead. Enforced here — on the token this dependency actually resolved —
    # rather than only in ImpersonationMiddleware, so no header spelling or
    # cookie path can reach a write as the impersonated user.
    # Sprint 848 (security review M9): recorded for reject_impersonation, which
    # guards the read routes that hand out account-changing capabilities.
    request.state.impersonation = token_data.impersonation is True

    if token_data.impersonation is True:
        from shared.impersonation_revocation import is_revoked

        # Sprint 988: one indexed lookup in PostgreSQL, made only for impersonation
        # tokens — ordinary requests never reach this branch.
        if not token_data.jti or is_revoked(db, token_data.jti):
            raise credentials_exception
        if request.method.upper() in _MUTATING_METHODS:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail={
                    "code": "IMPERSONATION_READ_ONLY",
                    "message": "Impersonation sessions are read-only.",
                },
            )

    user = db.query(User).filter(User.id == token_data.user_id).first()

    if user is None:
        raise credentials_exception

    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="User account is deactivated")

    # Sprint 199: Reject tokens issued before the last password change
    if user.password_changed_at is not None:
        if token_data.password_changed_at is None:
            # Token was issued before password_changed_at was tracked — stale
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Token invalidated by password change",
                headers={"WWW-Authenticate": "Bearer"},
            )
        # Compare epoch seconds (truncate to int to avoid sub-second drift)
        db_pwd_at = user.password_changed_at
        if db_pwd_at.tzinfo is None:
            from datetime import timezone

            db_pwd_at = db_pwd_at.replace(tzinfo=timezone.utc)
        if int(token_data.password_changed_at.timestamp()) < int(db_pwd_at.timestamp()):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Token invalidated by password change",
                headers={"WWW-Authenticate": "Bearer"},
            )

    # Sprint 847 (security review L3/M4): "revoke all sessions" and an email
    # change also end live access tokens, not only refresh tokens.
    if user.sessions_revoked_at is not None:
        revoked_at = user.sessions_revoked_at
        if revoked_at.tzinfo is None:
            revoked_at = revoked_at.replace(tzinfo=UTC)
        if token_data.issued_at is None or int(token_data.issued_at.timestamp()) < int(revoked_at.timestamp()):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Session has been signed out",
                headers={"WWW-Authenticate": "Bearer"},
            )

    # Sprint 880 (OUT-03): the export-provenance step in SecurityHeadersMiddleware
    # signs export tokens for this user; request.state is shared with it.
    request.state.user_id = user.id
    return user


def require_verified_user(
    request: Request,
    token: Annotated[Optional[str], Depends(resolve_access_token)],
    db: Session = Depends(get_db),
) -> User:
    """
    FastAPI dependency that REQUIRES authentication AND email verification.

    Sprint 57: Verified-Account-Only Model

    Raises:
        HTTPException 401 if user is not authenticated
        HTTPException 403 with code EMAIL_NOT_VERIFIED if email not verified

    Use this for protected routes that require verified accounts.
    """
    # First, require basic authentication
    user = require_current_user(request, token, db)

    # Then check email verification
    if not user.is_verified:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={
                "code": "EMAIL_NOT_VERIFIED",
                "message": "Email verification required. Please check your inbox for the verification email.",
            },
        )

    return user


def reject_impersonation(
    request: Request,
    user: Annotated[User, Depends(require_current_user)],
) -> User:
    """
    FastAPI dependency that refuses impersonation sessions, even on GET.

    Sprint 848 (security review M9): the read-only guard in
    ``require_current_user`` blocks mutating methods only. Some GET routes
    return a capability that changes the account elsewhere — the Stripe
    billing portal URL lets its holder cancel, change plan or change the
    payment method — so those routes add this dependency.
    """
    if getattr(request.state, "impersonation", False):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={
                "code": "IMPERSONATION_READ_ONLY",
                "message": "Impersonation sessions are read-only.",
            },
        )
    return user


def require_superadmin(
    request: Request,
    token: Annotated[Optional[str], Depends(resolve_access_token)],
    db: Session = Depends(get_db),
) -> User:
    """FastAPI dependency that REQUIRES superadmin platform-level access.

    Sprint 590: Separate from org-level RBAC — this is platform-level.
    Raises HTTPException 403 if user is not a superadmin.
    """
    user = require_verified_user(request, token, db)

    if not getattr(user, "is_superadmin", False):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Superadmin access required.",
        )

    return user


# =============================================================================
# PYDANTIC SCHEMAS FOR AUTH ENDPOINTS
# =============================================================================

_SPECIAL_CHARS = "!@#$%^&*()_+-=[]{}|;':\",./<>?"


def _check_password_complexity(password: str) -> str:
    """Validate password has uppercase, lowercase, digit, and special character."""
    issues = []
    if not any(c.isupper() for c in password):
        issues.append("Must contain at least one uppercase letter")
    if not any(c.islower() for c in password):
        issues.append("Must contain at least one lowercase letter")
    if not any(c.isdigit() for c in password):
        issues.append("Must contain at least one number")
    if not any(c in _SPECIAL_CHARS for c in password):
        issues.append("Must contain at least one special character")
    if issues:
        raise ValueError(f"Password requirements: {'; '.join(issues)}")
    return password


class UserCreate(BaseModel):
    """Schema for user registration."""

    model_config = ConfigDict(
        extra="forbid",
        json_schema_extra={"example": {"email": "cfo@example.com", "password": "SecurePassword123!"}},  # nosec B106 — schema example, not a real password
    )

    email: EmailStr
    password: str = Field(..., min_length=8, max_length=128)

    @field_validator("password")
    @classmethod
    def validate_password(cls, v: str) -> str:
        return _check_password_complexity(v)


class UserLogin(BaseModel):
    """Schema for user login."""

    email: EmailStr
    password: str = Field(..., min_length=1, max_length=128)
    remember_me: bool = False


class UserResponse(BaseModel):
    """Schema for user data in responses (excludes password)."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    name: Optional[str] = None
    pending_email: Optional[str] = None  # Sprint 203
    is_active: bool
    is_verified: bool
    tier: str = "free"  # Sprint 57: User subscription tier
    created_at: datetime


class UserProfileUpdate(BaseModel):
    """Schema for updating user profile (name and/or email)."""

    model_config = ConfigDict(
        extra="forbid",
        json_schema_extra={"example": {"name": "John Smith", "email": "john.smith@example.com"}},
    )

    name: Optional[str] = Field(None, max_length=200)
    email: Optional[EmailStr] = Field(None, max_length=254)
    # Sprint 847 (security review M4): required to change the email address,
    # so a stolen session cannot redirect password recovery to the attacker.
    current_password: Optional[str] = Field(None, max_length=128)

    @field_validator("name")
    @classmethod
    def sanitize_name(cls, v: Optional[str]) -> Optional[str]:
        """Strip HTML tags to prevent stored XSS (pentest finding)."""
        if v is None:
            return v
        return re.sub(r"<[^>]+>", "", v).strip() or None


class PasswordChange(BaseModel):
    """Schema for changing password."""

    model_config = ConfigDict(
        json_schema_extra={"example": {"current_password": "OldPassword123!", "new_password": "NewSecurePassword456!"}}  # nosec B106 — schema example, not a real password
    )

    current_password: str = Field(..., min_length=1, max_length=128)
    new_password: str = Field(..., min_length=8, max_length=128)

    @field_validator("new_password")
    @classmethod
    def validate_new_password(cls, v: str) -> str:
        return _check_password_complexity(v)


class AuthResponse(BaseModel):
    """Schema for successful authentication response.

    Browser clients receive the access token via HttpOnly ``paciolus_access``
    cookie only — ``access_token`` is omitted from the JSON body to eliminate
    the JS-readable copy. Non-browser API clients can opt in to a bearer
    token in the body by sending header ``X-Token-Response: bearer`` on
    /auth/login, /auth/register, or /auth/refresh.
    """

    access_token: Optional[str] = None
    # refresh_token removed — now an HttpOnly cookie set server-side
    token_type: str = "bearer"  # nosec B105 — OAuth2 token type, not a password
    expires_in: int
    user: UserResponse
    csrf_token: Optional[str] = None  # Security Sprint: user-bound CSRF token


# =============================================================================
# USER CRUD OPERATIONS
# =============================================================================


def normalize_email(email: str) -> str:
    """
    Canonicalize an email for storage and lookup.

    Email local-parts are formally case-sensitive per RFC 5321, but every
    mail provider we care about treats them case-insensitively in practice.
    We lowercase + strip so that register/login/reset/change-email all agree
    on a single canonical form, preventing "account exists but I can't log in"
    lockouts when the user types a different case than at registration.
    """
    return email.strip().lower()


def get_user_by_email(db: Session, email: str) -> Optional[User]:
    """Get a user by email address (case-insensitive lookup)."""
    return db.query(User).filter(User.email == normalize_email(email)).first()


def create_user(db: Session, user_data: UserCreate) -> User:
    """
    Create a new user with hashed password.

    SECURITY: Password is hashed before storage.
    Plaintext password is NEVER stored or logged.
    Email is normalized (lowercased + stripped) for consistent lookup.
    """
    hashed = hash_password(user_data.password)

    db_user = User(email=normalize_email(user_data.email), hashed_password=hashed)

    db.add(db_user)
    db.commit()
    db.refresh(db_user)

    log_secure_operation("user_created", f"New user registered: {mask_email(db_user.email)}")

    return db_user


def authenticate_user(db: Session, email: str, password: str) -> Optional[User]:
    """
    Authenticate a user by email and password.

    Returns User if credentials are valid, None otherwise.
    Updates last_login timestamp on success.
    """
    user = get_user_by_email(db, email)

    if user is None:
        _burn_password_check(password)
        log_secure_operation("auth_failed", f"Unknown email: {mask_email(email)}", db=db)
        return None

    if not verify_password(password, user.hashed_password):
        log_secure_operation("auth_failed", "Invalid password", db=db, user_id=user.id)
        return None

    # Update last login timestamp
    user.last_login = datetime.now(UTC)
    db.commit()

    log_secure_operation("auth_success", f"User authenticated: {mask_email(email)}")

    return user


def update_user_profile(db: Session, user: User, profile_data: UserProfileUpdate) -> tuple[User, Optional[str]]:
    """
    Update user profile (name and/or email).

    Sprint 203: Email changes go through pending_email + re-verification.

    Returns:
        Tuple of (updated_user, verification_token_or_None).
        verification_token is set only when an email change is requested.

    Raises ValueError if email already exists or is disposable.
    """
    from disposable_email import is_disposable_email
    from email_service import generate_verification_token

    verification_token = None

    if profile_data.email and normalize_email(profile_data.email) != user.email:
        new_email = normalize_email(profile_data.email)

        # Sprint 847 (security review M4): the email is the account's recovery
        # address, so changing it needs the current password, like a password change.
        if not profile_data.current_password:
            raise ValueError("Enter your current password to change your email address.")
        if not verify_reauth_password(db, user, profile_data.current_password):
            log_secure_operation("email_change_failed", f"Invalid current password for user {user.id}")
            raise ValueError("Current password is incorrect.")

        # Check if new email is already taken (case-insensitive)
        existing = db.query(User).filter(User.email == new_email, User.id != user.id).first()
        if existing:
            raise ValueError("Email already in use by another account")

        # Block disposable emails
        if is_disposable_email(new_email):
            raise ValueError(
                "Temporary or disposable email addresses are not allowed. Please use a permanent email address."
            )

        # Invalidate any previous unused verification tokens
        db.query(EmailVerificationToken).filter(
            EmailVerificationToken.user_id == user.id,
            EmailVerificationToken.used_at == None,  # noqa: E711
        ).update({"used_at": datetime.now(UTC)})

        # Set pending email (NOT user.email — current email stays active)
        user.pending_email = new_email

        # Generate verification token
        token_result = generate_verification_token()
        vt = EmailVerificationToken(
            user_id=user.id,
            token_hash=hash_token(token_result.token),
            expires_at=token_result.expires_at,
        )
        db.add(vt)

        user.email_verification_sent_at = datetime.now(UTC)
        verification_token = token_result.token

        log_secure_operation(
            "profile_update",
            f"Email change requested for user {user.id} → pending verification",
        )

    if profile_data.name is not None:
        user.name = profile_data.name if profile_data.name.strip() else None
        log_secure_operation("profile_update", f"Name updated for user {user.id}")

    db.commit()
    db.refresh(user)
    return user, verification_token


def change_user_password(db: Session, user: User, current_password: str, new_password: str) -> bool:
    """
    Change user password after verifying current password.

    Sprint 199: Also sets password_changed_at and revokes all refresh tokens,
    forcing all existing sessions to re-authenticate.

    Returns True if successful, False if current password is incorrect.
    """
    # Verify current password (Sprint 914: counts against the sign-in lockout)
    if not verify_reauth_password(db, user, current_password):
        log_secure_operation("password_change_failed", f"Invalid current password for user {user.id}")
        return False

    # Update password and timestamp
    user.hashed_password = hash_password(new_password)
    user.password_changed_at = datetime.now(UTC)

    # Revoke all refresh tokens — forces re-login on all devices
    _revoke_all_user_tokens(db, user.id)

    db.commit()

    log_secure_operation("password_changed", "All tokens revoked", db=db, user_id=user.id)
    return True


# =============================================================================
# REFRESH TOKEN OPERATIONS (Sprint 197)
# =============================================================================


def hash_token(raw_token: str) -> str:
    """Compute SHA-256 hex digest of a raw token (refresh or verification)."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def _as_utc(value: datetime) -> datetime:
    """SQLite (and ``DateTime`` without timezone) hands back naive UTC values."""
    return value if value.tzinfo is not None else value.replace(tzinfo=UTC)


def refresh_session_deadline(session_started_at: datetime, remember_me: bool) -> datetime:
    """When a sign-in's refresh chain ends, however often it is rotated (Sprint 914)."""
    days = REFRESH_SESSION_MAX_DAYS_REMEMBER_ME if remember_me else REFRESH_SESSION_MAX_DAYS
    return _as_utc(session_started_at) + timedelta(days=days)


def create_refresh_token(
    db: Session,
    user_id: int,
    user_agent: Optional[str] = None,
    ip_address: Optional[str] = None,
    *,
    remember_me: bool = False,
) -> tuple[str, RefreshToken]:
    """
    Generate a new refresh token and store its hash in the database.

    Args:
        db: Database session
        user_id: ID of the owning user
        user_agent: Optional User-Agent string from the request
        ip_address: Optional client IP address
        remember_me: The sign-in's "Remember me" choice; rotation keeps it and
            it sets the chain's maximum length (Sprint 914)

    Returns:
        Tuple of (raw_token_string, RefreshToken_db_record)
    """
    raw_token = secrets.token_urlsafe(48)
    token_hash = hash_token(raw_token)
    now = datetime.now(UTC)
    expires_at = min(
        now + timedelta(days=REFRESH_TOKEN_EXPIRATION_DAYS),
        refresh_session_deadline(now, remember_me),
    )

    db_token = RefreshToken(
        user_id=user_id,
        token_hash=token_hash,
        expires_at=expires_at,
        user_agent=user_agent[:512] if user_agent else None,
        ip_address=ip_address[:45] if ip_address else None,
        session_started_at=now,
        remember_me=remember_me,
    )
    db.add(db_token)
    db.commit()
    db.refresh(db_token)

    log_secure_operation("refresh_token_created", f"Refresh token issued for user_id={user_id}")

    return raw_token, db_token


def _require_csrf_owner(db_token: RefreshToken, csrf_user_id: Optional[str]) -> None:
    """Sprint 872 (AZ-10): the CSRF token must belong to the refresh token's owner.

    ``csrf_user_id`` is the user the request's (already signature-checked)
    CSRF token was issued for, or None when no CSRF identity was presented
    (dev/test X-Requested-With fallback; production requires the token).
    Checked before any rotation, revocation or reuse-detection side effect.
    """
    if csrf_user_id is not None and csrf_user_id != str(db_token.user_id):
        log_secure_operation("csrf_blocked", "CSRF token user does not own the refresh token")
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="CSRF validation failed")


def rotate_refresh_token(db: Session, raw_token: str, csrf_user_id: Optional[str] = None) -> tuple[str, str, User]:
    """
    Validate a refresh token, revoke it, and issue a new pair.

    Uses a conditional UPDATE (compare-and-swap) to atomically claim the token,
    preventing concurrent rotation from issuing duplicate successor tokens.

    A revoked token without a successor is rejected as stale. Reuse of an
    already rotated token triggers revocation of active refresh sessions
    (all of that user's active refresh tokens).

    Returns:
        Tuple of (new_access_token, new_raw_refresh_token, user)

    Raises:
        HTTPException 401 if token is invalid, expired, revoked, or user is inactive
    """
    token_hash = hash_token(raw_token)

    # First, look up the token to distinguish "not found" from "already revoked"
    db_token = db.query(RefreshToken).filter(RefreshToken.token_hash == token_hash).first()

    if db_token is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid refresh token",
        )

    _require_csrf_owner(db_token, csrf_user_id)

    # Sprint 919: a token ended by sign-out, a password reset or "sign out
    # everywhere" (revoked, never replaced) is only stale — typically another
    # device's leftover cookie. It gets a plain 401 and must not sign the user
    # out of the sessions they started since.
    if db_token.is_revoked and db_token.replaced_by_hash is None:
        log_secure_operation("refresh_token_revoked_presented", "Stale refresh token", db=db, user_id=db_token.user_id)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token has been revoked. Sign in again.",
        )

    # Reuse detection: a token that was already rotated (replaced by a
    # successor) was presented again → compromise detected
    if db_token.is_revoked:
        count = _revoke_all_user_tokens(db, db_token.user_id)
        log_secure_operation(
            "refresh_token_reuse_detected",
            f"Revoked token reused. All {count} active tokens revoked.",
            db=db,
            user_id=db_token.user_id,
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token has been revoked. All sessions terminated for security.",
        )

    if db_token.is_expired:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token has expired",
        )

    # Sprint 914: one sign-in's chain has an absolute end. Rows written before
    # the column existed start their chain at the token being presented.
    session_started_at = _as_utc(db_token.session_started_at or db_token.created_at)
    remember_me = bool(db_token.remember_me)
    session_deadline = refresh_session_deadline(session_started_at, remember_me)
    if datetime.now(UTC) >= session_deadline:
        log_secure_operation("refresh_session_max_reached", "Sign-in again required", db=db, user_id=db_token.user_id)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session has reached its maximum length. Sign in again.",
        )

    # Atomic compare-and-swap: only revoke if still unrevoked.
    # This prevents two concurrent requests from both passing the is_revoked check
    # and minting duplicate successor tokens.
    now = datetime.now(UTC)
    new_raw_token = secrets.token_urlsafe(48)
    new_hash = hash_token(new_raw_token)

    rows_updated = (
        db.query(RefreshToken)
        .filter(
            RefreshToken.id == db_token.id,
            RefreshToken.revoked_at.is_(None),  # CAS guard
        )
        .update(
            {
                RefreshToken.revoked_at: now,
                RefreshToken.replaced_by_hash: new_hash,
            },
            synchronize_session="fetch",
        )
    )

    if rows_updated == 0:
        db.rollback()
        # Sprint 919: revoked meanwhile by sign-out / password reset, not by a
        # competing rotation → stale, not reuse.
        db.refresh(db_token)
        if db_token.replaced_by_hash is None:
            log_secure_operation(
                "refresh_token_revoked_presented", "Stale refresh token", db=db, user_id=db_token.user_id
            )
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Refresh token has been revoked. Sign in again.",
            )
        # Another concurrent request already rotated this token — treat as reuse
        count = _revoke_all_user_tokens(db, db_token.user_id)
        log_secure_operation(
            "refresh_token_race_detected",
            f"Concurrent rotation detected. All {count} active tokens revoked.",
            db=db,
            user_id=db_token.user_id,
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token has been revoked. All sessions terminated for security.",
        )

    # Load user and verify active status
    user = db.query(User).filter(User.id == db_token.user_id).first()
    if user is None or not user.is_active:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account is inactive",
        )

    # Create successor token — carry session metadata forward from predecessor
    new_expires = min(datetime.now(UTC) + timedelta(days=REFRESH_TOKEN_EXPIRATION_DAYS), session_deadline)
    new_db_token = RefreshToken(
        user_id=user.id,
        token_hash=new_hash,
        expires_at=new_expires,
        user_agent=db_token.user_agent,
        ip_address=db_token.ip_address,
        last_used_at=now,
        session_started_at=session_started_at,
        remember_me=remember_me,
    )
    db.add(new_db_token)

    # Create new access token (with pwd_at claim if password was changed)
    access_token, _ = create_access_token(user.id, user.email, user.password_changed_at, tier=user.tier.value)

    db.commit()

    log_secure_operation("refresh_token_rotated", f"Token rotated for user_id={user.id}")

    return access_token, new_raw_token, user


def revoke_refresh_token(db: Session, raw_token: str, csrf_user_id: Optional[str] = None) -> bool:
    """
    Revoke a single refresh token (logout).

    Returns:
        True if token was found and revoked, False if not found.
    """
    token_hash = hash_token(raw_token)
    db_token = db.query(RefreshToken).filter(RefreshToken.token_hash == token_hash).first()

    if db_token is None:
        return False

    _require_csrf_owner(db_token, csrf_user_id)

    if db_token.is_revoked:
        return False

    db_token.revoked_at = datetime.now(UTC)
    db.commit()

    log_secure_operation("refresh_token_revoked", f"Token revoked for user_id={db_token.user_id}")

    return True


def _revoke_all_user_tokens(db: Session, user_id: int) -> int:
    """
    Revoke ALL active refresh tokens for a user (reuse detection response).

    Returns:
        Count of tokens revoked.
    """
    now = datetime.now(UTC)
    active_tokens = (
        db.query(RefreshToken)
        .filter(
            RefreshToken.user_id == user_id,
            RefreshToken.revoked_at == None,  # noqa: E711
        )
        .all()
    )

    count = 0
    for token in active_tokens:
        token.revoked_at = now
        count += 1

    if count > 0:
        db.commit()
        log_secure_operation(
            "all_tokens_revoked",
            f"Revoked {count} active tokens for user_id={user_id}",
        )

    return count


def cleanup_expired_refresh_tokens(db: Session) -> int:
    """
    Delete refresh tokens that have expired.

    Sprint 201: Called on startup to prevent table bloat.

    Sprint 847 (security review M3): revoked tokens are kept until they
    expire. Reuse detection in ``rotate_refresh_token`` needs the revoked row
    to still exist — deleting it (as this job did hourly) turned a replayed,
    stolen token into a plain "invalid token" and the thief's rotated chain
    was never revoked. Expiry bounds the extra rows to the refresh lifetime.

    Returns:
        Count of tokens deleted.
    """
    now = datetime.now(UTC)
    stale_tokens = db.query(RefreshToken).filter(RefreshToken.expires_at < now).all()

    count = len(stale_tokens)
    for token in stale_tokens:
        db.delete(token)

    if count > 0:
        db.commit()
        log_secure_operation(
            "refresh_tokens_cleaned",
            f"Deleted {count} expired/revoked refresh tokens",
        )

    return count


def cleanup_expired_verification_tokens(db: Session) -> int:
    """
    Delete verification tokens that are used or expired.

    Sprint 202: Called on startup to prevent table bloat.

    Returns:
        Count of tokens deleted.
    """
    now = datetime.now(UTC)
    stale_tokens = (
        db.query(EmailVerificationToken)
        .filter(
            (EmailVerificationToken.used_at != None) | (EmailVerificationToken.expires_at < now)  # noqa: E711
        )
        .all()
    )

    count = len(stale_tokens)
    for token in stale_tokens:
        db.delete(token)

    if count > 0:
        db.commit()
        log_secure_operation(
            "verification_tokens_cleaned",
            f"Deleted {count} used/expired verification tokens",
        )

    return count
