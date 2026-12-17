"""
Sprint 939: contact-form acknowledgment email.

The visitor gets a fixed-wording "we received your message" email, sent only
after the team copy went out, and never containing anything the visitor typed.
"""

import json
import sys
from unittest.mock import MagicMock, patch

import httpx
import pytest

sys.path.insert(0, "..")

import email_service
from email_service import EmailResult
from main import app


def _ok_response() -> MagicMock:
    resp = MagicMock()
    resp.read.return_value = b'{"id": "msg_123"}'
    resp.__enter__.return_value = resp
    resp.__exit__.return_value = False
    return resp


def _payloads(mock_urlopen: MagicMock) -> list[dict]:
    return [json.loads(c.args[0].data.decode("utf-8")) for c in mock_urlopen.call_args_list]


class TestAcknowledgmentContent:
    def test_sends_branded_html_and_text_with_team_reply_to(self):
        with (
            patch("email_service.RESEND_API_KEY", "re_test_key"),
            patch("email_service.FRONTEND_URL", "https://paciolus.com"),
            patch("email_service.urllib.request.urlopen", return_value=_ok_response()) as mock_urlopen,
        ):
            result = email_service.send_contact_acknowledgment_email("visitor@example.com", "Walkthrough Request")

        assert result.success is True
        (payload,) = _payloads(mock_urlopen)
        assert payload["to"] == ["visitor@example.com"]
        assert payload["subject"] == "We received your message"
        assert payload["reply_to"] == email_service.CONTACT_EMAIL
        assert "Walkthrough Request" in payload["html"]
        assert "Walkthrough Request" in payload["text"]
        assert "https://paciolus.com/PaciolusLogo_DarkBG.png" in payload["html"]
        assert "https://paciolus.com/privacy" in payload["html"]
        assert "We aim to reply to this email address within two business days." in payload["text"]
        assert "it will reach us." in payload["text"]
        # Every placeholder was filled
        assert "{" not in payload["html"] and "{" not in payload["text"]

    def test_unknown_inquiry_type_is_never_echoed(self):
        with (
            patch("email_service.RESEND_API_KEY", "re_test_key"),
            patch("email_service.urllib.request.urlopen", return_value=_ok_response()) as mock_urlopen,
        ):
            email_service.send_contact_acknowledgment_email("visitor@example.com", "<b>Buy now at evil.test</b>")

        (payload,) = _payloads(mock_urlopen)
        assert "evil.test" not in payload["html"]
        assert "evil.test" not in payload["text"]
        assert "General" in payload["text"]

    @patch("email_service.RESEND_API_KEY", None)
    def test_no_api_key_skips_without_logging_the_address(self):
        with patch("email_service.log_secure_operation") as mock_log:
            result = email_service.send_contact_acknowledgment_email("private.person@example.com", "General")
        assert result.success is True
        for call in mock_log.call_args_list:
            assert "private.person@example.com" not in " ".join(str(a) for a in call.args)


class TestSendOrder:
    _FORM = dict(
        name='Eve "Spammer"',
        email="visitor@example.com",
        company="Spam Co",
        inquiry_type="Support",
        message="Click http://evil.test now to claim your prize!!!",
    )

    def test_team_copy_first_then_acknowledgment_without_visitor_text(self):
        with (
            patch("email_service.RESEND_API_KEY", "re_test_key"),
            patch("email_service.urllib.request.urlopen", return_value=_ok_response()) as mock_urlopen,
        ):
            result = email_service.send_contact_form_and_acknowledgment(**self._FORM)

        assert result.success is True
        team, ack = _payloads(mock_urlopen)
        assert team["to"] == [email_service.CONTACT_EMAIL]
        assert ack["to"] == ["visitor@example.com"]
        for typed in ("Eve", "Spammer", "Spam Co", "evil.test", "prize"):
            assert typed not in ack["html"]
            assert typed not in ack["text"]

    def test_no_acknowledgment_when_team_copy_failed(self):
        with (
            patch(
                "email_service.send_contact_form_email",
                return_value=EmailResult(success=False, message="Email delivery failed (Resend 500)."),
            ),
            patch("email_service.send_contact_acknowledgment_email") as mock_ack,
        ):
            result = email_service.send_contact_form_and_acknowledgment(**self._FORM)

        assert result.success is False
        mock_ack.assert_not_called()

    def test_acknowledgment_failure_does_not_change_team_result(self):
        with (
            patch(
                "email_service.send_contact_form_email",
                return_value=EmailResult(success=True, message="Contact form email sent"),
            ),
            patch(
                "email_service.send_contact_acknowledgment_email",
                return_value=EmailResult(success=False, message="Email delivery failed (Resend 422)."),
            ),
        ):
            result = email_service.send_contact_form_and_acknowledgment(**self._FORM)

        assert result.success is True


@pytest.mark.usefixtures("bypass_csrf")
class TestRouteWiring:
    @pytest.mark.asyncio
    async def test_submit_dispatches_team_copy_and_acknowledgment(self):
        with patch("email_service.send_contact_form_and_acknowledgment") as mock_send:
            mock_send.return_value = EmailResult(success=True, message="ok")
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
                response = await client.post(
                    "/contact/submit",
                    json={
                        "name": "Test User",
                        "email": "visitor@example.com",
                        "inquiry_type": "Enterprise",
                        "message": "We would like to learn about enterprise pricing.",
                    },
                )
        assert response.status_code == 200
        mock_send.assert_called_once()
        assert mock_send.call_args.kwargs["email"] == "visitor@example.com"
        assert mock_send.call_args.kwargs["inquiry_type"] == "Enterprise"

    @pytest.mark.asyncio
    async def test_honeypot_sends_nothing(self):
        with patch("email_service.send_contact_form_and_acknowledgment") as mock_send:
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
                response = await client.post(
                    "/contact/submit",
                    json={
                        "name": "Bot",
                        "email": "victim@example.com",
                        "inquiry_type": "General",
                        "message": "This should be silently rejected by the honeypot.",
                        "honeypot": "filled",
                    },
                )
        assert response.status_code == 200
        mock_send.assert_not_called()
