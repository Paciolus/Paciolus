"""
Paciolus — Observability Metrics (Prometheus)

Sprint 435: Dedicated CollectorRegistry for parser metrics.
Sprint F (Phase LIX): Billing checkout counter.
Phase LX: Billing lifecycle counters for post-launch decision metrics.
Sprint 516: HTTP RED metrics (Request rate, Error rate, Duration).
Sprint 850: PDF sandbox abort counter.
Instrumentation helpers for parse_uploaded_file_by_format().

Metrics:
- paciolus_parse_total: Counter by format/stage
- paciolus_parse_errors_total: Counter by format/stage/error_code
- paciolus_parse_duration_seconds: Histogram by format/stage
- paciolus_active_parses: Gauge by format
- paciolus_pdf_parse_aborted_total: Counter by reason (memory/killed/timeout)
- paciolus_pricing_v2_checkouts_total: Counter by tier/interval
- paciolus_billing_events_total: Counter by event_type/tier
- paciolus_active_trials: Gauge (current trial count)
- paciolus_active_subscriptions: Gauge by tier
- paciolus_http_requests_total: Counter by method/path/status_code
- paciolus_http_request_duration_seconds: Histogram by method/path/status_code

Uses a dedicated registry so /metrics only exposes app metrics,
not the default process/GC collectors.
"""

from prometheus_client import CollectorRegistry, Counter, Gauge, Histogram

# Dedicated registry — avoids polluting default registry
PARSER_REGISTRY = CollectorRegistry()

parse_total = Counter(
    "paciolus_parse_total",
    "Total parse operations",
    ["format", "stage"],
    registry=PARSER_REGISTRY,
)

parse_errors_total = Counter(
    "paciolus_parse_errors_total",
    "Total parse errors",
    ["format", "stage", "error_code"],
    registry=PARSER_REGISTRY,
)

parse_duration_seconds = Histogram(
    "paciolus_parse_duration_seconds",
    "Parse duration in seconds",
    ["format", "stage"],
    buckets=[0.01, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0, 30.0],
    registry=PARSER_REGISTRY,
)

active_parses = Gauge(
    "paciolus_active_parses",
    "Currently active parse operations",
    ["format"],
    registry=PARSER_REGISTRY,
)

# Sprint 850: PDF parses the sandbox child gave up on. reason is one of
# "memory" (hit RLIMIT_AS), "killed" (child exited without a result) or
# "timeout" (parent deadline passed and the child was killed).
pdf_parse_aborted_total = Counter(
    "paciolus_pdf_parse_aborted_total",
    "PDF parses aborted by the sandbox (memory cap, child killed, or timeout)",
    ["reason"],
    registry=PARSER_REGISTRY,
)

# ---------------------------------------------------------------------------
# Billing metrics (Phase LIX Sprint F)
# ---------------------------------------------------------------------------

pricing_v2_checkouts_total = Counter(
    "paciolus_pricing_v2_checkouts_total",
    "Total V2 pricing checkout sessions created",
    ["tier", "interval"],
    registry=PARSER_REGISTRY,
)

# ---------------------------------------------------------------------------
# Billing lifecycle metrics (Phase LX — post-launch control)
# ---------------------------------------------------------------------------

billing_events_total = Counter(
    "paciolus_billing_events_total",
    "Total billing lifecycle events",
    ["event_type", "tier"],
    registry=PARSER_REGISTRY,
)

active_trials_gauge = Gauge(
    "paciolus_active_trials",
    "Currently active trial subscriptions",
    registry=PARSER_REGISTRY,
)

active_subscriptions_gauge = Gauge(
    "paciolus_active_subscriptions",
    "Currently active paid subscriptions",
    ["tier"],
    registry=PARSER_REGISTRY,
)

# ---------------------------------------------------------------------------
# Billing security metrics
# ---------------------------------------------------------------------------

billing_redirect_injection_attempt_total = Counter(
    "paciolus_billing_redirect_injection_attempt_total",
    "Checkout requests that included a user-supplied redirect URL (blocked)",
    ["field"],
    registry=PARSER_REGISTRY,
)

# ---------------------------------------------------------------------------
# HTTP RED metrics (Sprint 516: F-008)
# ---------------------------------------------------------------------------

http_requests_total = Counter(
    "paciolus_http_requests_total",
    "Total HTTP requests",
    ["method", "path", "status_code"],
    registry=PARSER_REGISTRY,
)

http_request_duration_seconds = Histogram(
    "paciolus_http_request_duration_seconds",
    "HTTP request duration in seconds",
    ["method", "path", "status_code"],
    buckets=[0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0, 30.0],
    registry=PARSER_REGISTRY,
)

# ---------------------------------------------------------------------------
# Shared-link retention (Sprint 880: DH-08)
# ---------------------------------------------------------------------------

# Seconds since the oldest dead share link (expired or revoked) stopped working
# while its stored file still exists. Set on every purge pass; 0 when every dead
# link's file is gone. The promise is "deleted within one hour", so a value past
# 3600 means deletes are failing.
export_share_oldest_undeleted_seconds = Gauge(
    "paciolus_export_share_oldest_undeleted_seconds",
    "Age of the oldest expired or revoked share whose stored file has not been deleted",
    registry=PARSER_REGISTRY,
)

# Sprint 1062 (pre-launch order 37C): set by every run of the scheduled account
# deletion job. Seconds since the oldest terminated account still present was
# terminated; 0 when none is left. Terms §12.3 promises deletion within 30
# days, so a value past 2592000 means the promise is broken.
terminated_account_oldest_seconds = Gauge(
    "paciolus_terminated_account_oldest_seconds",
    "Age of the oldest terminated account not yet erased, measured from its termination",
    registry=PARSER_REGISTRY,
)

# Accounts whose email was never verified (Sprint 1077): "reminded" at day 23,
# "erased" at day 30, by the same job.
unverified_accounts_total = Counter(
    "paciolus_unverified_accounts_total",
    "Never-verified accounts the deletion job reminded or erased",
    ["action"],
    registry=PARSER_REGISTRY,
)
