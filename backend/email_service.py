"""
Paciolus Email Service

Transactional email through Resend's HTTP API.
Covers verification, password reset, contact form, email-change notices,
dunning and trial-ending notices.

The request is a single JSON POST made with stdlib ``urllib.request`` (the same
pattern as ``loki_handler.py``), so no email SDK is installed.

All emails use Oat & Obsidian branding.
"""

import json
import logging
import secrets
import urllib.error
import urllib.request
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any, Optional

from config import FRONTEND_URL
from secrets_manager import get_secret
from security_utils import log_secure_operation
from shared.email_change_token import EMAIL_CHANGE_CANCEL_DAYS
from shared.log_sanitizer import mask_email, sanitize_exception, token_fingerprint

logger = logging.getLogger(__name__)

# =============================================================================
# CONFIGURATION
# =============================================================================

# Resolved through the same chain config.py validates with (environment, then Docker secrets, then the cloud
# provider). With os.getenv here, a key supplied as a secrets file would pass the production startup check
# in config.py and then send no email at all.
RESEND_API_KEY = get_secret("RESEND_API_KEY")
EMAIL_FROM_ADDRESS: str = get_secret("EMAIL_FROM_ADDRESS") or "noreply@paciolus.com"
EMAIL_FROM_NAME: str = get_secret("EMAIL_FROM_NAME") or "Paciolus"

RESEND_API_URL = "https://api.resend.com/emails"
RESEND_TIMEOUT_SECONDS = 10
# Resend sits behind Cloudflare, which can refuse urllib's default
# "Python-urllib/x.y" agent; send a named one.
_USER_AGENT = "paciolus-backend/1.0"

# Token configuration
VERIFICATION_TOKEN_LENGTH = 64  # Characters (32 bytes hex encoded)
VERIFICATION_TOKEN_EXPIRY_HOURS = 24
RESEND_COOLDOWN_MINUTES = 5
PASSWORD_RESET_TOKEN_EXPIRY_HOURS = 1


# =============================================================================
# DATA CLASSES
# =============================================================================


@dataclass
class EmailResult:
    """Result of an email send operation."""

    success: bool
    message: str
    message_id: Optional[str] = None


@dataclass
class VerificationTokenResult:
    """Result of token generation."""

    token: str
    expires_at: datetime


class EmailProviderError(Exception):
    """Resend answered with an HTTP error (4xx/5xx). Carries the status code only."""

    def __init__(self, status_code: int):
        super().__init__(f"Resend HTTP {status_code}")
        self.status_code = status_code


def _post_to_resend(payload: dict[str, Any]) -> dict[str, Any]:
    """POST one message to Resend and return the parsed JSON body.

    Raises ``EmailProviderError`` on an HTTP error status, ``OSError``
    (``urllib.error.URLError``) on a network failure and ``ValueError`` on a
    body that is not JSON. The response body of an error is never logged: it
    can echo the recipient address.
    """
    req = urllib.request.Request(
        RESEND_API_URL,
        data=json.dumps(payload).encode("utf-8"),
        method="POST",
        headers={
            "Authorization": f"Bearer {RESEND_API_KEY}",
            "Content-Type": "application/json",
            "User-Agent": _USER_AGENT,
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=RESEND_TIMEOUT_SECONDS) as resp:  # nosec B310 — fixed https URL
            body = resp.read()
    except urllib.error.HTTPError as e:
        raise EmailProviderError(e.code) from None
    parsed: dict[str, Any] = json.loads(body) if body else {}
    return parsed


def _send_email(
    to_email: str,
    subject: str,
    text: str,
    html: Optional[str] = None,
    reply_to: Optional[str] = None,
) -> Optional[str]:
    """Send one message; return Resend's message id. Raises as ``_post_to_resend``."""
    payload: dict[str, Any] = {
        "from": f"{EMAIL_FROM_NAME} <{EMAIL_FROM_ADDRESS}>",
        "to": [to_email],
        "subject": subject,
        "text": text,
    }
    if html is not None:
        payload["html"] = html
    if reply_to:
        payload["reply_to"] = reply_to
    result = _post_to_resend(payload)
    message_id = result.get("id")
    return str(message_id) if message_id else None


# =============================================================================
# TOKEN GENERATION
# =============================================================================


def generate_verification_token() -> VerificationTokenResult:
    """
    Generate a secure verification token.

    Returns:
        VerificationTokenResult with token and expiration time
    """
    # Generate 32 random bytes, hex encode to 64 characters
    token = secrets.token_hex(VERIFICATION_TOKEN_LENGTH // 2)
    expires_at = datetime.now(UTC) + timedelta(hours=VERIFICATION_TOKEN_EXPIRY_HOURS)

    return VerificationTokenResult(token=token, expires_at=expires_at)


def can_resend_verification(last_sent_at: Optional[datetime]) -> tuple[bool, int]:
    """
    Check if a verification email can be resent (cooldown check).

    Args:
        last_sent_at: Timestamp of the last verification email

    Returns:
        Tuple of (can_resend, seconds_remaining)
    """
    if last_sent_at is None:
        return True, 0

    # Postgres `DateTime` columns hydrate as naive even when written tz-aware;
    # normalize to UTC so the comparison against `datetime.now(UTC)` below
    # doesn't raise TypeError("can't compare offset-naive and offset-aware").
    if last_sent_at.tzinfo is None:
        last_sent_at = last_sent_at.replace(tzinfo=UTC)

    cooldown_end = last_sent_at + timedelta(minutes=RESEND_COOLDOWN_MINUTES)
    now = datetime.now(UTC)

    if now >= cooldown_end:
        return True, 0

    remaining = (cooldown_end - now).total_seconds()
    return False, int(remaining)


# =============================================================================
# EMAIL TEMPLATES
# =============================================================================

_TEMPLATES_DIR = Path(__file__).parent / "templates"


def _load_template(name: str) -> str:
    """Load an email template from the templates directory."""
    return (_TEMPLATES_DIR / name).read_text(encoding="utf-8")


def _get_verification_email_html(verification_url: str, user_name: Optional[str] = None) -> str:
    """
    Generate HTML content for verification email.

    Uses Oat & Obsidian branding:
    - Obsidian (#212121) for dark elements
    - Oatmeal (#EBE9E4) for backgrounds
    - Sage (#4A7C59) for success/action elements
    """
    import html as html_mod

    # SECURITY: HTML-escape user name to prevent injection in email body
    safe_name = html_mod.escape(user_name) if user_name else None
    greeting = f"Hello {safe_name}," if safe_name else "Hello,"
    template = _load_template("verification_email.html")
    # Use safe substitution: escape any stray braces in greeting to prevent format-string errors
    return template.format(greeting=greeting, verification_url=verification_url)


def _get_verification_email_text(verification_url: str, user_name: Optional[str] = None) -> str:
    """Generate plain text version of verification email."""
    greeting = f"Hello {user_name}," if user_name else "Hello,"
    template = _load_template("verification_email.txt")
    return template.format(greeting=greeting, verification_url=verification_url)


# =============================================================================
# EMAIL SENDING
# =============================================================================


def send_verification_email(to_email: str, token: str, user_name: Optional[str] = None) -> EmailResult:
    """
    Send an email verification message.

    Args:
        to_email: Recipient email address
        token: Verification token to include in the link
        user_name: Optional user name for personalization

    Returns:
        EmailResult indicating success/failure
    """
    if not RESEND_API_KEY:
        log_secure_operation("email_skipped", "Resend API key not configured")
        log_secure_operation(
            "verification_token", f"DEV MODE: token={token_fingerprint(token)} for {mask_email(to_email)}"
        )
        return EmailResult(success=True, message="Email sending skipped (no API key).")

    try:
        verification_url = f"{FRONTEND_URL}/verify-email?token={token}"
        message_id = _send_email(
            to_email,
            "Verify Your Paciolus Account",
            _get_verification_email_text(verification_url, user_name),
            html=_get_verification_email_html(verification_url, user_name),
        )
        log_secure_operation("email_sent", f"Verification email sent to {mask_email(to_email)}")
        return EmailResult(success=True, message="Verification email sent", message_id=message_id)

    except EmailProviderError as e:
        # Provider 4xx/5xx (bad key, unverified sending domain,
        # rate limit). Surface as success=False; safe_background_email logs it
        # at ERROR (a signup whose verification email never
        # leaves must reach Sentry).
        log_secure_operation("email_error", f"Resend HTTP error status={e.status_code}")
        return EmailResult(success=False, message=f"Email delivery failed (Resend {e.status_code}).")
    except (OSError, ValueError, RuntimeError) as e:
        logger.exception("Verification email send failed")
        log_secure_operation("email_error", sanitize_exception(e, context="email delivery"))
        return EmailResult(success=False, message="Email delivery failed. Please try again later.")


# =============================================================================
# UNVERIFIED ACCOUNT REMINDER
# =============================================================================


def send_unverified_account_reminder_email(
    to_email: str, token: str, *, days_left: int, deletion_date: date, user_name: Optional[str] = None
) -> EmailResult:
    """Tell a never-verified account it will be deleted in ``days_left`` days unless it verifies."""
    import html as html_mod

    if not RESEND_API_KEY:
        log_secure_operation("email_skipped", "Resend API key not configured")
        return EmailResult(success=False, message="Email service is not configured.")

    values = {
        "verification_url": f"{FRONTEND_URL}/verify-email?token={token}",
        "days_left": f"{days_left} day" if days_left == 1 else f"{days_left} days",
        "deletion_date": f"{deletion_date.day} {deletion_date:%B %Y}",
        "frontend_url": FRONTEND_URL.rstrip("/"),
        "year": datetime.now(UTC).year,
    }
    text = _load_template("unverified_reminder_email.txt").format(
        greeting=f"Hello {user_name}," if user_name else "Hello,", **values
    )
    html = _load_template("unverified_reminder_email.html").format(
        greeting=f"Hello {html_mod.escape(user_name)}," if user_name else "Hello,", **values
    )
    subject = f"Your Paciolus account will be deleted in {values['days_left']} unless you verify your email"

    try:
        message_id = _send_email(to_email, subject, text, html=html)
        log_secure_operation("email_sent", "Unverified account reminder sent")
        return EmailResult(success=True, message="Unverified account reminder sent", message_id=message_id)
    except EmailProviderError as e:
        log_secure_operation("email_error", f"Resend HTTP error (unverified reminder) status={e.status_code}")
        return EmailResult(success=False, message=f"Email delivery failed (Resend {e.status_code}).")
    except (OSError, ValueError, RuntimeError) as e:
        logger.exception("Unverified account reminder send failed")
        log_secure_operation("email_error", sanitize_exception(e, context="unverified account reminder"))
        return EmailResult(success=False, message="Email delivery failed. Please try again later.")


# =============================================================================
# PASSWORD RESET
# =============================================================================


def generate_password_reset_token() -> VerificationTokenResult:
    """Generate a secure password reset token (1-hour expiry)."""
    token = secrets.token_hex(VERIFICATION_TOKEN_LENGTH // 2)
    expires_at = datetime.now(UTC) + timedelta(hours=PASSWORD_RESET_TOKEN_EXPIRY_HOURS)
    return VerificationTokenResult(token=token, expires_at=expires_at)


def _get_password_reset_email_html(reset_url: str, user_name: Optional[str] = None) -> str:
    """Generate HTML content for password reset email (Oat & Obsidian branding)."""
    import html as html_mod

    safe_name = html_mod.escape(user_name) if user_name else None
    greeting = f"Hello {safe_name}," if safe_name else "Hello,"
    template = _load_template("password_reset_email.html")
    return template.format(greeting=greeting, reset_url=reset_url)


def _get_password_reset_email_text(reset_url: str, user_name: Optional[str] = None) -> str:
    """Generate plain text version of password reset email."""
    greeting = f"Hello {user_name}," if user_name else "Hello,"
    template = _load_template("password_reset_email.txt")
    return template.format(greeting=greeting, reset_url=reset_url)


def send_password_reset_email(to_email: str, token: str, user_name: Optional[str] = None) -> EmailResult:
    """Send a password reset email with a one-time reset link."""
    if not RESEND_API_KEY:
        log_secure_operation("email_skipped", "Resend API key not configured")
        log_secure_operation(
            "password_reset_token", f"DEV MODE: token={token_fingerprint(token)} for {mask_email(to_email)}"
        )
        return EmailResult(success=True, message="Email sending skipped (no API key).")

    try:
        reset_url = f"{FRONTEND_URL}/reset-password?token={token}"
        message_id = _send_email(
            to_email,
            "Reset Your Paciolus Password",
            _get_password_reset_email_text(reset_url, user_name),
            html=_get_password_reset_email_html(reset_url, user_name),
        )
        log_secure_operation("email_sent", f"Password reset email sent to {mask_email(to_email)}")
        return EmailResult(success=True, message="Password reset email sent", message_id=message_id)

    except EmailProviderError as e:
        # See send_verification_email for rationale.
        log_secure_operation("email_error", f"Resend HTTP error (password reset) status={e.status_code}")
        return EmailResult(success=False, message=f"Email delivery failed (Resend {e.status_code}).")
    except (OSError, ValueError, RuntimeError) as e:
        logger.exception("Password reset email send failed")
        log_secure_operation("email_error", sanitize_exception(e, context="password reset email"))
        return EmailResult(success=False, message="Email delivery failed. Please try again later.")


# =============================================================================
# CONTACT FORM
# =============================================================================

CONTACT_EMAIL: str = get_secret("CONTACT_EMAIL") or "contact@paciolus.com"


def send_contact_form_email(
    name: str,
    email: str,
    company: str,
    inquiry_type: str,
    message: str,
) -> EmailResult:
    """
    Send a contact form submission to the team inbox.

    Args:
        name: Sender's name
        email: Sender's email address
        company: Sender's company (optional)
        inquiry_type: Category of inquiry
        message: Message body

    Returns:
        EmailResult indicating success/failure
    """
    subject = f"[Paciolus Contact] {inquiry_type} — {name}"
    company_line = f"Company: {company}\n" if company else ""
    body_text = (
        f"New contact form submission\n"
        f"{'=' * 40}\n\n"
        f"Name: {name}\n"
        f"Email: {email}\n"
        f"{company_line}"
        f"Inquiry Type: {inquiry_type}\n\n"
        f"Message:\n{message}\n"
    )

    if not RESEND_API_KEY:
        log_secure_operation("contact_email_skipped", "Resend API key not configured")
        log_secure_operation("contact_form", f"DEV MODE — inquiry_type={inquiry_type}, message_length={len(message)}")
        return EmailResult(success=True, message="Contact form logged (no API key).")

    try:
        # Reply-to the sender so the team can respond directly. The bare
        # address only: the visitor-supplied name never goes into a header.
        message_id = _send_email(CONTACT_EMAIL, subject, body_text, reply_to=email)
        log_secure_operation("contact_email_sent", f"Contact form from {mask_email(email)}")
        return EmailResult(success=True, message="Contact form email sent", message_id=message_id)

    except EmailProviderError as e:
        # See send_verification_email for rationale.
        log_secure_operation("contact_email_error", f"Resend HTTP error (contact) status={e.status_code}")
        return EmailResult(success=False, message=f"Email delivery failed (Resend {e.status_code}).")
    except (OSError, ValueError, RuntimeError) as e:
        logger.exception("Contact email send failed")
        log_secure_operation("contact_email_error", sanitize_exception(e, context="contact email delivery"))
        return EmailResult(success=False, message="Email delivery failed. Please try again later.")


# The only inquiry types the acknowledgment will name. The route's
# Literal already restricts them; this keeps the email from ever echoing
# visitor-typed text if a caller passes something else.
_ACK_INQUIRY_TYPES = frozenset({"General", "Walkthrough Request", "Support", "Enterprise"})
CONTACT_ACK_SUBJECT = "We received your message"


def send_contact_acknowledgment_email(to_email: str, inquiry_type: str) -> EmailResult:
    """Tell a contact-form visitor their message arrived.

    Fixed wording only: anyone can type any address into the public form, so
    nothing the visitor typed (name, company, message) is echoed back. That
    keeps the form from being used to send chosen text from our domain to a
    stranger. Replies go to the team inbox.
    """
    shown_type = inquiry_type if inquiry_type in _ACK_INQUIRY_TYPES else "General"
    values = {
        "inquiry_type": shown_type,
        "frontend_url": FRONTEND_URL.rstrip("/"),
        "year": datetime.now(UTC).year,
    }
    html = _load_template("contact_ack_email.html").format(**values)
    text = _load_template("contact_ack_email.txt").format(**values)

    if not RESEND_API_KEY:
        log_secure_operation("contact_ack_skipped", "Resend API key not configured")
        return EmailResult(success=True, message="Contact acknowledgment skipped (no API key).")

    try:
        message_id = _send_email(to_email, CONTACT_ACK_SUBJECT, text, html=html, reply_to=CONTACT_EMAIL)
        log_secure_operation("contact_ack_sent", f"Contact acknowledgment to {mask_email(to_email)}")
        return EmailResult(success=True, message="Contact acknowledgment sent", message_id=message_id)
    except EmailProviderError as e:
        log_secure_operation("contact_ack_error", f"Resend HTTP error (contact ack) status={e.status_code}")
        return EmailResult(success=False, message=f"Email delivery failed (Resend {e.status_code}).")
    except (OSError, ValueError, RuntimeError) as e:
        logger.exception("Contact acknowledgment send failed")
        log_secure_operation("contact_ack_error", sanitize_exception(e, context="contact acknowledgment delivery"))
        return EmailResult(success=False, message="Email delivery failed. Please try again later.")


def send_contact_form_and_acknowledgment(
    name: str,
    email: str,
    company: str,
    inquiry_type: str,
    message: str,
) -> EmailResult:
    """Send the submission to the team, then acknowledge it to the visitor.

    The acknowledgment goes only once the team copy was sent, so a visitor is
    never told "we received your message" when we did not. Returns the team
    send's result; an acknowledgment failure is logged on its own.
    """
    result = send_contact_form_email(
        name=name, email=email, company=company, inquiry_type=inquiry_type, message=message
    )
    if result.success:
        ack = send_contact_acknowledgment_email(email, inquiry_type)
        if not ack.success:
            logger.error("Contact acknowledgment send failed (%s)", ack.message)
    return result


# =============================================================================
# EMAIL CHANGE NOTIFICATION
# =============================================================================


def send_email_change_notification(
    to_email: str,
    new_email: str,
    user_name: Optional[str] = None,
    *,
    cancel_token: str,
) -> EmailResult:
    """
    Send a security notification to the OLD email address when an email change
    is requested.

    Args:
        to_email: The user's current (old) email address
        new_email: The new email address (masked in the notification)
        user_name: Optional user name for personalization
        cancel_token: Signed token for the link that cancels this change (shared.email_change_token)

    Returns:
        EmailResult indicating success/failure
    """
    # Mask the new email for security (show first 3 chars + domain)
    parts = new_email.split("@")
    if len(parts) == 2 and len(parts[0]) > 3:
        masked = parts[0][:3] + "***@" + parts[1]
    else:
        masked = "***@***"

    greeting = f"Hello {user_name}," if user_name else "Hello,"
    body_text = (
        f"{greeting}\n\n"
        f"An email address change was requested for your Paciolus account.\n\n"
        f"New email: {masked}\n\n"
        f"A verification email has been sent to the new address. "
        f"Your current email will remain active until the new one is verified.\n\n"
        f"If you did not request this change, cancel it here:\n"
        f"{FRONTEND_URL}/cancel-email-change?token={cancel_token}\n\n"
        f"Then change your password immediately.\n\n"
        f"The cancel link works for {EMAIL_CHANGE_CANCEL_DAYS} days, while the change is waiting to be verified.\n\n"
        f"— The Paciolus Team\n"
    )

    if not RESEND_API_KEY:
        log_secure_operation("email_change_notification_skipped", "Resend API key not configured")
        log_secure_operation(
            "email_change_notification", f"DEV MODE: notifying {mask_email(to_email)} about change to {masked}"
        )
        return EmailResult(success=True, message="Email change notification logged (no API key). Check server logs.")

    try:
        message_id = _send_email(to_email, "Paciolus — Email Address Change Requested", body_text)
        log_secure_operation("email_change_notification_sent", f"Notification sent to {mask_email(to_email)}")
        return EmailResult(success=True, message="Email change notification sent", message_id=message_id)

    except EmailProviderError as e:
        # See send_verification_email for rationale.
        log_secure_operation("email_change_notification_error", f"Resend HTTP error status={e.status_code}")
        return EmailResult(
            success=False,
            message=f"Email delivery failed (Resend {e.status_code}).",
        )
    except (OSError, ValueError, RuntimeError) as e:
        logger.exception("Email change notification send failed")
        log_secure_operation(
            "email_change_notification_error", sanitize_exception(e, context="email change notification")
        )
        return EmailResult(
            success=False,
            message="Email delivery failed. Please try again later.",
        )


# =============================================================================
# SERVICE STATUS
# =============================================================================


def is_email_service_configured() -> bool:
    """Check if email service is properly configured."""
    return bool(RESEND_API_KEY)


# =============================================================================
# DUNNING EMAILS
# =============================================================================


def _send_dunning_email(
    to_email: str,
    subject: str,
    html_body: str,
    plain_body: str,
) -> EmailResult:
    """Internal helper for dunning emails — fire-and-forget with error logging."""
    if not RESEND_API_KEY:
        log_secure_operation("dunning_email_skipped", f"to={mask_email(to_email)} subj={subject[:40]}")
        return EmailResult(success=True, message="Email sending skipped (not configured).")

    try:
        message_id = _send_email(to_email, subject, plain_body, html=html_body)
        log_secure_operation("dunning_email_sent", f"to={mask_email(to_email)} subj={subject[:40]}")
        return EmailResult(success=True, message="Dunning email sent", message_id=message_id)

    except EmailProviderError as e:
        log_secure_operation("dunning_email_failed", f"Resend {e.status_code}")
        return EmailResult(success=False, message=f"Failed (status {e.status_code})")
    except (OSError, ValueError, RuntimeError) as e:
        log_secure_operation("dunning_email_error", sanitize_exception(e, context="dunning email"))
        return EmailResult(success=False, message="Email send error")


def _dunning_html(title: str, body: str, cta_url: str, cta_text: str) -> str:
    """Generate Oat & Obsidian branded dunning email HTML."""
    return f"""<!DOCTYPE html>
<html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width"></head>
<body style="margin:0;padding:0;background-color:#EBE9E4;font-family:Lato,Arial,sans-serif">
<table width="100%" cellpadding="0" cellspacing="0" style="background-color:#EBE9E4;padding:40px 20px">
<tr><td align="center">
<table width="560" cellpadding="0" cellspacing="0" style="background-color:#fff;border-radius:8px;overflow:hidden">
<tr><td style="background-color:#212121;padding:24px 32px">
<h1 style="margin:0;color:#EBE9E4;font-family:Merriweather,Georgia,serif;font-size:20px">{title}</h1>
</td></tr>
<tr><td style="padding:32px">
{body}
<table width="100%" cellpadding="0" cellspacing="0" style="margin-top:24px">
<tr><td align="center">
<a href="{cta_url}" style="display:inline-block;padding:12px 28px;background-color:#4A7C59;color:#fff;text-decoration:none;border-radius:6px;font-weight:600;font-size:14px">{cta_text}</a>
</td></tr>
</table>
</td></tr>
<tr><td style="padding:16px 32px;background-color:#f5f4f1;border-top:1px solid #e0ddd8;text-align:center;color:#888;font-size:12px">
Paciolus — trial balance and ledger testing for audit teams
</td></tr>
</table>
</td></tr></table>
</body></html>"""


_P = '<p style="color:#212121;font-size:15px;line-height:1.6">'
_RECORDS_READABLE = "Your client list, analysis summaries and engagement entries remain readable."


def send_dunning_first_failure(to_email: str, amount: str | None, plan_name: str, portal_url: str) -> EmailResult:
    """First payment failure. Paid features stay on while the card is retried.

    ``amount`` is the failed invoice's amount; None leaves it out.
    """
    amount_html = f" of <strong>{amount}</strong>" if amount else ""
    amount_plain = f" of {amount}" if amount else ""
    body = (
        f"{_P}Your payment{amount_html} for <strong>{plan_name}</strong> didn't go through. "
        f"Your paid features stay on while we retry the card. {_RECORDS_READABLE}</p>"
        f"{_P}We'll try the card again in a few days. To update your payment method now, click below:</p>"
    )
    plain = (
        f"Your payment{amount_plain} for {plan_name} didn't go through. Your paid features stay on while we "
        f"retry the card. {_RECORDS_READABLE} We'll try the card again in a few days. "
        f"Update your payment method: {portal_url}"
    )
    return _send_dunning_email(
        to_email,
        "We couldn't process your Paciolus payment",
        _dunning_html("Payment Issue", body, portal_url, "Update Payment Method"),
        plain,
    )


def send_dunning_second_failure(to_email: str, amount: str | None, portal_url: str) -> EmailResult:
    """Second failure. Paid features stay on (QP-1). ``amount`` None leaves it out."""
    amount_html = f"<strong>{amount}</strong> " if amount else ""
    amount_plain = f"{amount} " if amount else ""
    body = (
        f"{_P}We've tried twice to process your {amount_html}payment. Your paid features are "
        f"still on while we retry. {_RECORDS_READABLE}</p>"
        f"{_P}Update your payment method to keep them:</p>"
    )
    plain = (
        f"We've tried twice to process your {amount_plain}payment. Your paid features are still on while we "
        f"retry. {_RECORDS_READABLE} Update your payment method: {portal_url}"
    )
    return _send_dunning_email(
        to_email,
        "Action needed: Update your Paciolus payment method",
        _dunning_html("Payment Action Needed", body, portal_url, "Update Payment Method"),
        plain,
    )


def send_dunning_final_notice(to_email: str, suspension_date: str, portal_url: str) -> EmailResult:
    """Third failure. Cancellation follows 7 days later (``process_grace_period_expirations``)."""
    body = (
        f"{_P}We haven't been able to collect your payment after three attempts. Your paid features stay on "
        f"until the date below. {_RECORDS_READABLE}</p>"
        '<p style="color:#BC4749;font-size:15px;line-height:1.6;font-weight:600">'
        f"Your subscription will be canceled on {suspension_date} unless payment is received.</p>"
    )
    plain = (
        f"We haven't been able to collect your Paciolus payment after three attempts. Your paid features "
        f"stay on until {suspension_date}. {_RECORDS_READABLE} Your subscription will be canceled on "
        f"{suspension_date} unless payment "
        f"is received. Update your payment method: {portal_url}"
    )
    return _send_dunning_email(
        to_email,
        "Final notice: your Paciolus subscription will be canceled in 7 days",
        _dunning_html("Final Payment Notice", body, portal_url, "Update Payment Method"),
        plain,
    )


def send_dunning_suspended(to_email: str, reactivation_url: str) -> EmailResult:
    """Subscription canceled for non-payment. The account continues on Free; nothing is deleted."""
    body = (
        f"{_P}Your subscription has been canceled because the payment could not be collected. "
        f"Your account continues on the Free plan. {_RECORDS_READABLE}</p>"
        f"{_P}To subscribe again, click below:</p>"
    )
    plain = (
        "Your Paciolus subscription has been canceled because the payment could not be collected. "
        f"Your account continues on the Free plan. {_RECORDS_READABLE} Subscribe again: {reactivation_url}"
    )
    return _send_dunning_email(
        to_email,
        "Your Paciolus subscription has been canceled",
        _dunning_html("Subscription Canceled", body, reactivation_url, "Choose a Plan"),
        plain,
    )


def send_dunning_recovered(to_email: str, amount: str | None) -> EmailResult:
    """Payment recovered. ``amount`` is the paid invoice's amount; None leaves it out."""
    amount_html = f" of <strong>{amount}</strong>" if amount else ""
    amount_plain = f" of {amount}" if amount else ""
    body = (
        f"{_P}Your payment{amount_html} has been processed successfully. "
        "Your subscription is up to date.</p>"
        '<p style="color:#4A7C59;font-size:15px;line-height:1.6;font-weight:600">No action needed.</p>'
    )
    plain = f"Your payment{amount_plain} has been processed. Your subscription is up to date. No action needed."
    return _send_dunning_email(
        to_email,
        "Payment received — you're all set!",
        _dunning_html("Payment Received", body, f"{FRONTEND_URL}/dashboard", "Go to Dashboard"),
        plain,
    )


def send_trial_ending_email(
    to_email: str,
    days_remaining: int,
    plan_name: str,
    portal_url: str,
    price: str | None = None,
    interval_word: str | None = None,
    charge_date: str | None = None,
    discounted: bool = False,
) -> EmailResult:
    """3-day trial-ending notice, with the amount and date of the first charge when Stripe's event gives them.

    Fired by the ``customer.subscription.trial_will_end`` Stripe webhook
    (which delivers 3 days before the trial converts). Reuses the dunning
    email infrastructure (Oat & Obsidian branded, same deliverability path)
    because the shape — single CTA, friendly tone, informational — matches.

    ``days_remaining`` is accepted from the webhook's trial_end timestamp
    so the copy adapts if Stripe's notice window shifts.
    """
    day_word = "day" if days_remaining == 1 else "days"
    charge = ""
    if price and interval_word and charge_date:
        less_promo = " less your promo discount" if discounted else ""
        charge = (
            f"The first charge is {price}{less_promo} on {charge_date}, then every {interval_word} until you cancel. "
        )
    body = (
        f'<p style="color:#212121;font-size:15px;line-height:1.6">Heads up — your Paciolus free trial '
        f"ends in <strong>{days_remaining} {day_word}</strong>.</p>"
        f'<p style="color:#212121;font-size:15px;line-height:1.6">After the trial, your <strong>{plan_name}</strong> '
        f"subscription will activate automatically using the payment method on file. {charge}You don't need to do "
        "anything to continue.</p>"
        '<p style="color:#212121;font-size:15px;line-height:1.6">You can update your payment method or '
        "cancel before the trial converts in the billing portal.</p>"
    )
    plain = (
        f"Your Paciolus free trial ends in {days_remaining} {day_word}. "
        f"Your {plan_name} subscription will activate automatically. {charge}"
        f"Update your payment method or cancel at: {portal_url}"
    )
    return _send_dunning_email(
        to_email,
        f"Your Paciolus trial ends in {days_remaining} {day_word}",
        _dunning_html("Trial Ending Soon", body, portal_url, "Manage Subscription"),
        plain,
    )


# Wording taken from the Terms (§8.2, §8.3) and the checkout page's trial,
# renewal and refund disclosure; it adds no promise those pages do not make.
SUBSCRIPTION_REFUND_LINE = (
    "First-time paid subscribers are covered by a 30-day money-back guarantee — email support@paciolus.com."
)


def send_subscription_confirmation_email(
    to_email: str,
    plan_name: str,
    price: str,
    interval_word: str,
    discounted: bool,
    trial_end: str | None,
    renewal_date: str | None,
    billing_url: str,
    terms_url: str,
) -> EmailResult:
    """Confirmation after checkout — plan, price, trial end and first charge,
    renewal, how to cancel and the 30-day money-back guarantee as the Terms state it.

    Sent once per subscription from the ``checkout.session.completed`` webhook, after the
    webhook's transaction commits (``billing.webhook_handler``). ``price`` is the plan price
    per ``interval_word`` ("month" / "year"); ``discounted`` adds "less your promo discount" to
    the first charge, as the checkout page does, and "while it applies" to the next charge. ``trial_end`` is set while the subscription is
    trialing (first charge on that date); otherwise ``renewal_date`` is the next charge.
    """
    less_promo = " less your promo discount" if discounted else ""
    rows: list[tuple[str, str]] = [
        ("Plan", f"{plan_name}, billed {'annually' if interval_word == 'year' else 'monthly'}")
    ]
    rows.append(("Price", f"{price} per {interval_word}"))
    if trial_end:
        rows.append(("Free trial", f"ends {trial_end} — you won't be charged before then"))
        rows.append(("First charge", f"{price}{less_promo} on {trial_end}"))
    else:
        rows.append(("First charge", f"{price}{less_promo}, at checkout"))
        if renewal_date:
            # A promo can last past the first charge (MONTHLY20 is three months),
            # so the next charge is qualified rather than shown as the list price.
            promo_note = " less your promo discount while it applies," if discounted else ""
            rows.append(("Next charge", f"{price}{promo_note} on {renewal_date}"))
    rows.append(("Renewal", f"renews automatically every {interval_word} until you cancel"))

    cancel_line = "You can cancel at any time in Settings → Billing."
    if trial_end:
        cancel_line += f" Cancel before {trial_end} and you won't be charged."

    table = "".join(
        f'<tr><td style="padding:6px 12px 6px 0;color:#666;font-size:14px;vertical-align:top;white-space:nowrap">{label}</td>'
        f'<td style="padding:6px 0;color:#212121;font-size:14px">{value}</td></tr>'
        for label, value in rows
    )
    body = (
        f"{_P}Thank you for subscribing. Here are the details of your plan.</p>"
        f'<table cellpadding="0" cellspacing="0" style="margin:8px 0 16px">{table}</table>'
        f"{_P}{cancel_line}</p>"
        f"{_P}{SUBSCRIPTION_REFUND_LINE} "
        f'<a href="{terms_url}" style="color:#4A7C59">Terms of Service</a></p>'
    )
    plain = (
        "Thank you for subscribing. Here are the details of your plan.\n\n"
        + "\n".join(f"{label}: {value}" for label, value in rows)
        + f"\n\n{cancel_line}\n{SUBSCRIPTION_REFUND_LINE}\nTerms of Service: {terms_url}\n"
        + f"Manage your subscription: {billing_url}\n"
    )
    return _send_dunning_email(
        to_email,
        f"Your {plan_name} subscription is confirmed",
        _dunning_html("Subscription Confirmed", body, billing_url, "Manage Subscription"),
        plain,
    )
