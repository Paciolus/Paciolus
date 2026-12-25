"""
Paciolus API — Prometheus Metrics Endpoint

Sprint 435: Exposes parser metrics at /metrics for Prometheus scraping.
Excluded from OpenAPI schema.

Security: Production metrics are available only to a loopback peer
(127.0.0.1, ::1). Any other peer, including other hosts on an internal
network, gets 404.
"""

import logging

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import PlainTextResponse
from prometheus_client import generate_latest

from shared.parser_metrics import PARSER_REGISTRY
from shared.rate_limits import RATE_LIMIT_METRICS, limiter

logger = logging.getLogger(__name__)

router = APIRouter(tags=["metrics"])

# Loopback peers: the only addresses allowed to read metrics in production
_METRICS_ALLOWED_PEERS = frozenset({"127.0.0.1", "::1", "localhost"})


@router.get(
    "/metrics",
    response_class=PlainTextResponse,
    include_in_schema=False,
)
@limiter.limit(RATE_LIMIT_METRICS)
def get_metrics(request: Request) -> PlainTextResponse:
    """Prometheus metrics endpoint. Returns text/plain with parser metrics.

    Production metrics are available only to a loopback peer; every other
    peer gets 404.
    """
    from config import ENV_MODE

    if ENV_MODE == "production":
        # Sprint 851: this gate trusts request.client.host. Never set
        # FORWARDED_ALLOW_IPS='*' (or gunicorn --forwarded-allow-ips='*'):
        # uvicorn would then rewrite client.host from the leftmost
        # X-Forwarded-For entry, and "X-Forwarded-For: 127.0.0.1" from anyone
        # on the internet would pass this check.
        peer_ip = request.client.host if request.client else ""
        if peer_ip not in _METRICS_ALLOWED_PEERS:
            raise HTTPException(status_code=404, detail="Not found")

    return PlainTextResponse(
        content=generate_latest(PARSER_REGISTRY).decode("utf-8"),
        media_type="text/plain; version=0.0.4; charset=utf-8",
    )
