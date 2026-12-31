"""The link that lets the current address refuse an email change.

When an account asks to change its email, the current address is told. That message carries a link signed
here, so the person who still reads the old address can cancel the change without signing in.

Nothing is stored. The token states the account, a keyed digest of the requested new address and an expiry,
under an HMAC. It works only while that same address is pending: once the change is completed, cancelled or
replaced by another one, the digest no longer matches. It can only cancel; it never signs anyone in.
"""

from __future__ import annotations

import base64
import binascii
import hashlib
import hmac
import json
import time
from dataclasses import dataclass

# A verification link lasts a day but can be sent again, so a change can stay pending longer than that.
EMAIL_CHANGE_CANCEL_DAYS = 7
_CONTEXT = b"paciolus:email-change-cancel:v1"


class EmailChangeTokenError(ValueError):
    """The token is malformed, not signed by this server, or expired."""


@dataclass(frozen=True)
class EmailChangeClaim:
    user_id: int
    email_digest: str

    def is_for(self, pending_email: str | None) -> bool:
        return pending_email is not None and hmac.compare_digest(self.email_digest, _email_digest(pending_email))


def _key() -> bytes:
    from config import JWT_SECRET_KEY

    if not JWT_SECRET_KEY:
        raise RuntimeError("JWT_SECRET_KEY is required to sign email change links")
    return hmac.new(JWT_SECRET_KEY.encode("utf-8"), _CONTEXT, hashlib.sha256).digest()


def _email_digest(email: str) -> str:
    """Keyed, so the link does not let its reader test guesses at the new address."""
    return hmac.new(_key(), b"email:" + email.encode("utf-8"), hashlib.sha256).hexdigest()


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _signature(body: str) -> str:
    return _b64(hmac.new(_key(), body.encode("utf-8"), hashlib.sha256).digest())


def sign_email_change_cancel(user_id: int, pending_email: str, *, now: float | None = None) -> str:
    issued = now if now is not None else time.time()
    payload = {
        "u": user_id,
        "e": _email_digest(pending_email),
        "x": int(issued + EMAIL_CHANGE_CANCEL_DAYS * 86_400),
    }
    body = _b64(json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8"))
    return f"{body}.{_signature(body)}"


def verify_email_change_cancel(token: str, *, now: float | None = None) -> EmailChangeClaim:
    try:
        body, sig = token.split(".")
        if not hmac.compare_digest(sig.encode("utf-8"), _signature(body).encode("utf-8")):
            raise EmailChangeTokenError("invalid link")
        payload = json.loads(base64.urlsafe_b64decode(body + "=" * (-len(body) % 4)))
        claim = EmailChangeClaim(user_id=int(payload["u"]), email_digest=str(payload["e"]))
        expires_at = int(payload["x"])
    except EmailChangeTokenError:
        raise
    except (ValueError, KeyError, TypeError, binascii.Error):
        raise EmailChangeTokenError("invalid link") from None
    if expires_at < (now if now is not None else time.time()):
        raise EmailChangeTokenError("link expired")
    return claim
