"""
Sprint 915 — transactional email goes through Resend's HTTP API.

SendGrid's trial ended on 2026-12-04 and the production key returned 401, so
no verification, password-reset or contact-form email left the server. These
tests pin the request ``email_service`` sends to Resend and how it reads the
answer, with ``urllib.request.urlopen`` replaced so nothing leaves the machine.
"""

from __future__ import annotations

import json
import sys
import urllib.error
from email.message import Message
from pathlib import Path
from unittest.mock import MagicMock, patch

sys.path.insert(0, str(Path(__file__).parent.parent))

import email_service  # noqa: E402


def _ok_response(body: bytes = b'{"id": "re_msg_123"}') -> MagicMock:
    resp = MagicMock()
    resp.read.return_value = body
    resp.__enter__.return_value = resp
    resp.__exit__.return_value = False
    return resp


def _sent_request(mock_urlopen: MagicMock):
    req = mock_urlopen.call_args[0][0]
    return req, json.loads(req.data.decode("utf-8"))


class TestResendRequest:
    def test_verification_email_request_shape(self):
        with (
            patch("email_service.RESEND_API_KEY", "re_test_key"),
            patch("email_service.urllib.request.urlopen", return_value=_ok_response()) as mock_urlopen,
        ):
            result = email_service.send_verification_email("user@example.com", "a" * 64, user_name="Pat")

        assert result.success is True
        assert result.message_id == "re_msg_123"

        req, payload = _sent_request(mock_urlopen)
        assert req.full_url == "https://api.resend.com/emails"
        assert req.get_method() == "POST"
        assert req.get_header("Authorization") == "Bearer re_test_key"
        assert req.get_header("Content-type") == "application/json"
        # Cloudflare in front of Resend can refuse urllib's default agent.
        assert not req.get_header("User-agent", "").startswith("Python-urllib")
        assert mock_urlopen.call_args.kwargs["timeout"] == email_service.RESEND_TIMEOUT_SECONDS

        assert payload["from"] == f"{email_service.EMAIL_FROM_NAME} <{email_service.EMAIL_FROM_ADDRESS}>"
        assert payload["to"] == ["user@example.com"]
        assert payload["subject"] == "Verify Your Paciolus Account"
        assert "/verify-email?token=" + "a" * 64 in payload["text"]
        assert "/verify-email?token=" + "a" * 64 in payload["html"]
        assert "reply_to" not in payload

    def test_contact_form_replies_to_the_bare_sender_address(self):
        """The visitor's name never goes into a header; only the address is the reply-to."""
        with (
            patch("email_service.RESEND_API_KEY", "re_test_key"),
            patch("email_service.urllib.request.urlopen", return_value=_ok_response()) as mock_urlopen,
        ):
            result = email_service.send_contact_form_email(
                name='Eve "<attacker@evil.test>"',
                email="visitor@example.com",
                company="Acme",
                inquiry_type="General",
                message="Hello there, this is a test message.",
            )

        assert result.success is True
        _, payload = _sent_request(mock_urlopen)
        assert payload["to"] == [email_service.CONTACT_EMAIL]
        assert payload["reply_to"] == "visitor@example.com"
        assert "html" not in payload
        assert "Acme" in payload["text"]

    def test_dunning_email_sends_html_and_text(self):
        with (
            patch("email_service.RESEND_API_KEY", "re_test_key"),
            patch("email_service.urllib.request.urlopen", return_value=_ok_response()) as mock_urlopen,
        ):
            result = email_service.send_dunning_recovered("payer@example.com", "$100.00")

        assert result.success is True
        _, payload = _sent_request(mock_urlopen)
        assert payload["to"] == ["payer@example.com"]
        assert "$100.00" in payload["text"]
        assert "$100.00" in payload["html"]

    def test_missing_message_id_is_not_an_error(self):
        with (
            patch("email_service.RESEND_API_KEY", "re_test_key"),
            patch("email_service.urllib.request.urlopen", return_value=_ok_response(b"{}")),
        ):
            result = email_service.send_password_reset_email("user@example.com", "b" * 64)
        assert result.success is True
        assert result.message_id is None


class TestResendFailures:
    def _http_error(self, status: int) -> urllib.error.HTTPError:
        return urllib.error.HTTPError("https://api.resend.com/emails", status, "err", Message(), None)

    def test_401_bad_key_is_reported_with_its_status(self):
        """The failure that started Sprint 915, now against Resend."""
        with (
            patch("email_service.RESEND_API_KEY", "re_revoked"),
            patch("email_service.urllib.request.urlopen", side_effect=self._http_error(401)),
        ):
            result = email_service.send_verification_email("user@example.com", "a" * 64)
        assert result.success is False
        assert result.message == "Email delivery failed (Resend 401)."

    def test_dunning_http_error_is_caught(self):
        """Before Sprint 915 a provider HTTP error escaped the dunning helper."""
        with (
            patch("email_service.RESEND_API_KEY", "re_test_key"),
            patch("email_service.urllib.request.urlopen", side_effect=self._http_error(429)),
        ):
            result = email_service.send_dunning_recovered("payer@example.com", "$1.00")
        assert result.success is False
        assert "429" in result.message

    def test_network_failure_is_caught(self):
        with (
            patch("email_service.RESEND_API_KEY", "re_test_key"),
            patch(
                "email_service.urllib.request.urlopen",
                side_effect=urllib.error.URLError("name resolution failed"),
            ),
        ):
            result = email_service.send_password_reset_email("user@example.com", "b" * 64)
        assert result.success is False
        assert result.message == "Email delivery failed. Please try again later."

    def test_no_key_sends_nothing(self):
        with (
            patch("email_service.RESEND_API_KEY", None),
            patch("email_service.urllib.request.urlopen") as mock_urlopen,
        ):
            result = email_service.send_verification_email("user@example.com", "a" * 64)
        assert result.success is True
        mock_urlopen.assert_not_called()
        assert email_service.is_email_service_configured() is False


class TestSenderConfiguration:
    def test_configured_sender_and_key_reach_the_request(self):
        """The From header and the bearer key are the configured ones, not fixed text."""
        with (
            patch("email_service.RESEND_API_KEY", "re_other_key"),
            patch("email_service.EMAIL_FROM_NAME", "Paciolus Test"),
            patch("email_service.EMAIL_FROM_ADDRESS", "sender@example.com"),
            patch("email_service.urllib.request.urlopen", return_value=_ok_response()) as mock_urlopen,
        ):
            assert email_service.is_email_service_configured() is True
            result = email_service.send_password_reset_email("user@example.com", "c" * 64)

        assert result.success is True
        req, payload = _sent_request(mock_urlopen)
        assert req.get_header("Authorization") == "Bearer re_other_key"
        assert payload["from"] == "Paciolus Test <sender@example.com>"
        assert payload["to"] == ["user@example.com"]

    def test_empty_key_is_not_configured_and_sends_nothing(self):
        with (
            patch("email_service.RESEND_API_KEY", ""),
            patch("email_service.urllib.request.urlopen") as mock_urlopen,
        ):
            assert email_service.is_email_service_configured() is False
            email_service.send_password_reset_email("user@example.com", "d" * 64)
        mock_urlopen.assert_not_called()
