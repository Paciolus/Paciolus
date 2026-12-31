"""Sentry event scrubbing.

What Sentry may receive is part of what we tell customers, so it lives in one
importable place with tests against the real functions.

By default the SDK attaches **stack-frame local variables** (strings up to
100,000 characters), **exception messages** and **breadcrumbs** built from log
lines. An unhandled exception in an upload route could therefore ship
``file_bytes``, a DataFrame repr, or a parser error quoting cell values. All
three are removed, both at SDK level (``SENTRY_INIT_OPTIONS``) and again per
event here, so a future SDK default cannot silently re-enable them.

Kept: exception *type*, module, function, file and line number — enough to
find the bug, nothing from the customer's file.

sentry-sdk 3.x: left at its defaults, ``data_collection`` collects user identity
and IP, request bodies, headers and cookies, query strings, frame locals and
source lines, so every category is set explicitly below. The 2.x options
(``send_default_pii``, ``include_local_variables``, ``include_source_context``,
``before_send_transaction``) are a ``TypeError`` at ``init``. The SDK sends
spans, not transactions, so ``before_send_span`` is the hook. The logging
integration is not enabled by default; ``sentry_integrations()`` adds it for
error *events* only (no Sentry Logs, no breadcrumbs).
"""

from __future__ import annotations

import logging
from typing import Any

SAFE_EXTRA_KEYS = frozenset({"sentry_logger", "sys.argv", "celery-job"})
SAFE_CONTEXT_KEYS = frozenset({"runtime", "os", "device", "browser", "trace", "threadpool"})
SAFE_HEADER_KEYS = frozenset({"user-agent", "content-type", "content-length", "accept", "host"})

REDACTED = "[redacted]"

# The ``data_collection`` option (sentry-sdk 3.x), every category set explicitly (the SDK's defaults collect
# personal data).
SENTRY_DATA_COLLECTION: dict[str, Any] = {
    "user_info": False,  # no user id/email/username, no client IP (REMOTE_ADDR / client.address)
    "cookies": {"mode": "off"},
    # Values of headers outside this list arrive as "[Filtered]"; before_send /
    # before_send_span then drop those keys entirely (exact match).
    "http_headers": {"request": {"mode": "allowlist", "terms": sorted(SAFE_HEADER_KEYS)}},
    "http_bodies": [],  # no request or response bodies, incoming or outgoing
    "url_query_params": {"mode": "off"},
    "graphql": {"document": False, "variables": False},
    "gen_ai": {"inputs": False, "outputs": False},
    "mcp": {"inputs": False, "outputs": False},
    "database_query_data": False,  # no SQL parameter values
    "queues": False,
    "stack_frame_variables": False,  # was include_local_variables=False
    "frame_context_lines": 0,  # was include_source_context=False
}


def before_send_log(log: dict[str, Any], hint: dict[str, Any]) -> None:
    """Sentry Logs are not used: drop every log record (belt and braces)."""
    return None


# Passed to sentry_sdk.init alongside dsn/environment/sample rate.
SENTRY_INIT_OPTIONS: dict[str, Any] = {
    "data_collection": SENTRY_DATA_COLLECTION,
    "attach_stacktrace": False,  # 3.x default is True; 2.x was False
    "max_request_body_size": "never",
    "max_value_length": 1024,
    "max_breadcrumbs": 0,
    "before_send_log": before_send_log,
}


def sentry_integrations() -> list[Any]:
    """Integrations passed explicitly to ``sentry_sdk.init``.

    The SDK (3.x) does not enable the logging integration by default. Several
    call sites log at ERROR precisely so Sentry records an event; this turns
    that on, and nothing more: no Sentry Logs
    (``level=None``) and no breadcrumbs (``breadcrumb_level=None``).
    """
    from sentry_sdk.integrations.logging import LoggingIntegration

    return [LoggingIntegration(level=None, event_level=logging.ERROR, breadcrumb_level=None)]


def _scrub_frames(container: dict[str, Any] | None) -> None:
    if not container:
        return
    stacktrace = container.get("stacktrace")
    if not stacktrace:
        return
    for frame in stacktrace.get("frames") or []:
        frame.pop("vars", None)
        frame.pop("pre_context", None)
        frame.pop("context_line", None)
        frame.pop("post_context", None)


def before_send(event: dict[str, Any], hint: dict[str, Any]) -> dict[str, Any]:
    """Strip everything that could carry customer data from an error event."""
    req = event.get("request")
    if req:
        req.pop("data", None)
        req.pop("query_string", None)
        req.pop("cookies", None)
        req.pop("env", None)  # REMOTE_ADDR, if a future default ever sets it
        headers = req.get("headers")
        if isinstance(headers, dict):
            req["headers"] = {k: v for k, v in headers.items() if k.lower() in SAFE_HEADER_KEYS}

    extra = event.get("extra")
    if extra:
        event["extra"] = {k: v for k, v in extra.items() if k in SAFE_EXTRA_KEYS}

    contexts = event.get("contexts")
    if contexts:
        event["contexts"] = {k: v for k, v in contexts.items() if k in SAFE_CONTEXT_KEYS}

    # Exception messages routinely quote the input ("could not convert
    # 'Acme Holdings 4,210.55' to float"). Keep the type; drop the text.
    exception = event.get("exception")
    if exception:
        for value in exception.get("values") or []:
            if value.get("value"):
                value["value"] = REDACTED
            _scrub_frames(value)

    threads = event.get("threads")
    if threads:
        for thread in threads.get("values") or []:
            _scrub_frames(thread)

    # A logged error becomes an event whose message is the *formatted* log
    # line. Keep the template ("Upload failed for %s"), drop the arguments.
    logentry = event.get("logentry")
    if logentry:
        logentry.pop("params", None)
        if "message" in logentry:
            logentry.pop("formatted", None)
        elif logentry.get("formatted"):
            logentry["formatted"] = REDACTED
    if isinstance(event.get("message"), str) and event["message"]:
        template = logentry.get("message") if logentry else None
        event["message"] = template or REDACTED

    event.pop("breadcrumbs", None)
    # No user identity or IP address (nothing sets a user today).
    event.pop("user", None)
    return event


_SPAN_DROP_ATTRIBUTES = frozenset(
    {"http.query", "client.address", "http.request.body", "http.request.cookies", "http.response.body"}
)
_HEADER_ATTRIBUTE_PREFIX = "http.request.header."


def _strip_query(value: str) -> str:
    qidx = value.find("?")
    return value[:qidx] if qidx != -1 else value


def before_send_span(span: dict[str, Any], hint: dict[str, Any]) -> dict[str, Any]:
    """Strip query strings, client address, user fields and unsafe headers from a span.

    sentry-sdk 3.x sends spans, not transaction events. ``data_collection`` already withholds these; this is
    the second line, so a future SDK default cannot silently re-enable them.
    """
    if isinstance(span.get("name"), str):
        span["name"] = _strip_query(span["name"])
    attributes = span.get("attributes")
    if isinstance(attributes, dict):
        for key in list(attributes):
            lowered = key.lower()
            if lowered.startswith(_HEADER_ATTRIBUTE_PREFIX):
                if lowered[len(_HEADER_ATTRIBUTE_PREFIX) :] not in SAFE_HEADER_KEYS:
                    del attributes[key]
            elif lowered in _SPAN_DROP_ATTRIBUTES or lowered.startswith("user.") or "cookie" in lowered:
                del attributes[key]
            elif lowered == "url.full" and isinstance(attributes[key], str):
                attributes[key] = _strip_query(attributes[key])
    return span
