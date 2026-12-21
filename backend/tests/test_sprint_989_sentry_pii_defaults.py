"""Sprint 989: sentry-sdk 3.x keeps PII off (CEO standing rule: no new PII collection).

3.x replaced ``send_default_pii`` with ``data_collection``, whose defaults collect more than
2.x did with PII off. These tests pin the resolved options, then send a real request through a
FastAPI app instrumented with the production options and inspect every byte the SDK would send.
"""

import logging

import pytest

from shared.sentry_scrubber import (
    SENTRY_DATA_COLLECTION,
    SENTRY_INIT_OPTIONS,
    before_send,
    before_send_span,
    sentry_integrations,
)


def _resolved_options() -> dict:
    import sentry_sdk

    return sentry_sdk.Client(dsn=None, integrations=sentry_integrations(), **SENTRY_INIT_OPTIONS).options


def test_resolved_data_collection_keeps_pii_off():
    dc = _resolved_options()["data_collection"]
    assert dc["user_info"] is False
    assert dc["cookies"]["mode"] == "off"
    assert dc["url_query_params"]["mode"] == "off"
    assert dc["http_bodies"] == []
    assert dc["database_query_data"] is False
    assert dc["queues"] is False
    assert dc["stack_frame_variables"] is False
    assert dc["frame_context_lines"] == 0
    assert dc["graphql"] == {"document": False, "variables": False}
    assert dc["gen_ai"] == {"inputs": False, "outputs": False}
    assert dc["mcp"] == {"inputs": False, "outputs": False}
    headers = dc["http_headers"]["request"]
    assert headers["mode"] == "allowlist"
    assert set(headers["terms"]) == {"user-agent", "content-type", "content-length", "accept", "host"}


def test_every_data_collection_category_is_set_explicitly():
    """A category left out falls back to the SDK default, which collects. Name them all."""
    from sentry_sdk.data_collection import _resolve  # the SDK's full category list, with defaults

    assert set(SENTRY_DATA_COLLECTION) == set(_resolve({}))


def test_other_options_match_2x_behaviour():
    options = _resolved_options()
    assert options["attach_stacktrace"] is False
    assert options["max_breadcrumbs"] == 0
    assert options["max_value_length"] <= 1024
    assert options["max_request_body_size"] == "never"
    assert options["before_send_log"]({"body": "anything"}, {}) is None


def test_logging_integration_sends_error_events_only():
    (integration,) = sentry_integrations()
    assert integration._event_handler is not None and integration._event_handler.level == logging.ERROR
    assert integration._logs_handler is None  # no Sentry Logs
    assert integration._breadcrumb_handler is None


@pytest.fixture
def instrumented_app():
    """A FastAPI app + the production Sentry options, with every envelope captured."""
    import sentry_sdk
    from fastapi import FastAPI, Request
    from sentry_sdk.transport import Transport

    sent: list[str] = []

    class _Capture(Transport):
        def capture_envelope(self, envelope) -> None:  # noqa: ANN001
            for item in envelope.items:
                sent.append(item.get_bytes().decode("utf-8", "replace"))

    sentry_sdk.init(
        dsn="https://public@sentry.invalid/1",
        transport=_Capture,
        traces_sample_rate=1.0,
        before_send=before_send,
        before_send_span=before_send_span,
        integrations=sentry_integrations(),
        **SENTRY_INIT_OPTIONS,
    )
    app = FastAPI()

    @app.post("/boom")
    async def boom(request: Request) -> None:
        await request.json()  # 3.x attaches a body only when the handler parsed it
        logging.getLogger("paciolus.test989").error("Upload failed for %s", "acme_secret_tb.xlsx")
        raise ValueError("could not convert 'Acme Secret Holdings 4,210.55' to float")

    try:
        yield app, sent
    finally:
        sentry_sdk.flush()
        sentry_sdk.init(dsn=None)


@pytest.mark.asyncio
async def test_a_failing_request_sends_no_pii(instrumented_app):
    import httpx
    import sentry_sdk

    app, sent = instrumented_app
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app, raise_app_exceptions=False, client=("203.0.113.77", 5555)),
        base_url="http://test",
    ) as client:
        response = await client.post(
            "/boom?client=acme_query_secret",
            json={"rows": "acme_body_secret"},
            headers={
                "Cookie": "paciolus_access=cookie_secret_jwt",
                "Authorization": "Bearer auth_secret",
                "X-Forwarded-For": "198.51.100.23",
                "Referer": "https://paciolus.test/referer_secret",
                "User-Agent": "test-agent-989",
            },
        )
    assert response.status_code == 500
    sentry_sdk.flush()

    payload = "\n".join(sent)
    assert '"type":"ValueError"' in payload.replace(" ", ""), "no error event was captured"
    assert "Upload failed for %s" in payload, "the ERROR log line did not become an event"
    assert "test-agent-989" in payload  # an allow-listed header still arrives
    for secret in (
        "acme_query_secret",
        "acme_body_secret",
        "cookie_secret_jwt",
        "auth_secret",
        "203.0.113.77",
        "198.51.100.23",
        "referer_secret",
        "acme_secret_tb",
        "Acme Secret Holdings",
    ):
        assert secret not in payload, f"{secret!r} reached Sentry"
