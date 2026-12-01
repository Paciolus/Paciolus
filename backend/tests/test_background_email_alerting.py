"""Sprint 905 (A7): a failed background email reaches Sentry.

Sentry's logging integration records ERROR and above as events; a failed
verification or trial-ending email used to be logged at WARNING, so a signup
whose email never left was invisible. The record must not carry the address
in its template (the Sentry scrubber drops parameters, not the template).
"""

import logging
from types import SimpleNamespace

from shared.background_email import safe_background_email


def _failing_send(**_kwargs):
    return SimpleNamespace(success=False, message="Email delivery failed (SendGrid 403).")


def test_failed_send_logs_at_error_without_the_address(caplog):
    with caplog.at_level(logging.WARNING, logger="shared.background_email"):
        safe_background_email(_failing_send, label="register_verification", to_email="someone@example.com")
    records = [r for r in caplog.records if r.name == "shared.background_email"]
    assert records, "no log record"
    record = records[0]
    assert record.levelno == logging.ERROR
    assert "register_verification" in record.msg
    assert "someone@example.com" not in record.getMessage()


def test_successful_send_logs_nothing_at_error(caplog):
    with caplog.at_level(logging.WARNING, logger="shared.background_email"):
        safe_background_email(lambda **_: SimpleNamespace(success=True, message="ok"), label="password_reset")
    assert not [r for r in caplog.records if r.levelno >= logging.ERROR]
