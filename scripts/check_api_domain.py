#!/usr/bin/env python3
"""
Is an API hostname ready to serve the Paciolus frontend? — Sprint 868 (Phase 4.3).

Run it against the custom domain before switching the frontend to it, and
again after:

    python scripts/check_api_domain.py https://api.paciolus.com
    python scripts/check_api_domain.py https://paciolus-api.onrender.com   # baseline: must PASS today

Checks, in order (each PASS / FAIL, with the reason):

    tls            the certificate verifies for this hostname, > 14 days left
    live           GET /health/live -> 200 {"status": "healthy"}
    render_origin  the answer came from the Render service (x-render-origin-server),
                   not Vercel's 404 DEPLOYMENT_NOT_FOUND that api.paciolus.com gives today
    ready          GET /health/ready -> 200, body status "healthy" ("degraded" is a FAIL:
                   a dependency is down; see the uptime check)
    cors_preflight OPTIONS /auth/login from each frontend origin -> 200 with that origin
                   echoed in Access-Control-Allow-Origin and Allow-Credentials: true —
                   without both, the browser refuses every credentialed call
    cors_simple    GET /health/live with Origin -> the same two headers
    hsts           Strict-Transport-Security with max-age >= 1 year

Exit code 0 when every check passes, 1 otherwise. Standard library only, no
secrets, read-only: it never signs in and never posts.

Runbook: docs/runbooks/api-domain-cutover.md
"""

from __future__ import annotations

import argparse
import json
import re
import socket
import ssl
import sys
import urllib.error
import urllib.request
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from datetime import datetime, timezone
from urllib.parse import urlparse

PASS = "PASS"
FAIL = "FAIL"
DEFAULT_ORIGINS = ("https://paciolus.com", "https://www.paciolus.com")
MIN_CERT_DAYS = 14
MIN_HSTS_SECONDS = 31_536_000
TIMEOUT_S = 60  # Render can cold-start


@dataclass(frozen=True)
class Response:
    status: int
    headers: dict[str, str]  # lower-cased names
    body: str


@dataclass(frozen=True)
class Check:
    name: str
    status: str
    detail: str


Http = Callable[[str, str, dict[str, str]], Response]
CertDays = Callable[[str, int], float]


def http_request(method: str, url: str, headers: dict[str, str]) -> Response:
    """One request; an HTTP error status is a Response, not an exception."""
    req = urllib.request.Request(url, method=method, headers={"User-Agent": "paciolus-domain-check", **headers})
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT_S) as resp:  # noqa: S310 — https URL from the operator
            return Response(resp.status, {k.lower(): v for k, v in resp.headers.items()}, resp.read().decode())
    except urllib.error.HTTPError as exc:
        body = exc.read().decode(errors="replace") if exc.fp else ""
        return Response(exc.code, {k.lower(): v for k, v in exc.headers.items()}, body)


def cert_days_left(host: str, port: int = 443) -> float:
    """Days until the certificate expires; raises ssl.SSLError when it does not verify for ``host``."""
    ctx = ssl.create_default_context()
    with (
        socket.create_connection((host, port), timeout=TIMEOUT_S) as sock,
        ctx.wrap_socket(sock, server_hostname=host) as tls,
    ):
        not_after = tls.getpeercert()["notAfter"]
    expires = datetime.fromtimestamp(ssl.cert_time_to_seconds(not_after), tz=timezone.utc)
    return (expires - datetime.now(timezone.utc)).total_seconds() / 86400


def _json_status(body: str) -> str:
    try:
        return str(json.loads(body).get("status", "<missing>"))
    except (ValueError, AttributeError):
        return "<not JSON>"


def _cors_ok(resp: Response, origin: str) -> str | None:
    """None when the browser may read a credentialed response from ``origin``; else why not."""
    allow = resp.headers.get("access-control-allow-origin")
    if allow != origin:
        return f"Access-Control-Allow-Origin is {allow!r}, not {origin!r}"
    if resp.headers.get("access-control-allow-credentials", "").lower() != "true":
        return "Access-Control-Allow-Credentials is not true"
    return None


def run_checks(
    base: str, origins: Iterable[str], http: Http | None = None, cert_days: CertDays | None = None
) -> list[Check]:
    http = http or http_request
    cert_days = cert_days or cert_days_left
    base = base.rstrip("/")
    host = urlparse(base).hostname or ""
    checks: list[Check] = []

    def add(name: str, ok: bool, detail: str) -> None:
        checks.append(Check(name, PASS if ok else FAIL, detail))

    if urlparse(base).scheme != "https" or not host:
        add("tls", False, f"{base!r} is not an https:// URL")
        return checks
    try:
        days = cert_days(host, 443)
        add("tls", days > MIN_CERT_DAYS, f"certificate valid for {host}, {days:.0f} days left")
    except (OSError, ssl.SSLError, KeyError) as exc:
        add("tls", False, f"{type(exc).__name__}: {exc}")
        return checks  # nothing below can be trusted without TLS

    try:
        live = http("GET", f"{base}/health/live", {})
    except OSError as exc:
        add("live", False, f"{type(exc).__name__}: {exc}")
        return checks
    add(
        "live",
        live.status == 200 and _json_status(live.body) == "healthy",
        f"HTTP {live.status}, status {_json_status(live.body)!r}",
    )

    origin_server = live.headers.get("x-render-origin-server")
    vercel = live.headers.get("x-vercel-error") or (
        "DEPLOYMENT_NOT_FOUND" if "DEPLOYMENT_NOT_FOUND" in live.body else None
    )
    if origin_server:
        add("render_origin", True, f"x-render-origin-server: {origin_server}")
    else:
        add(
            "render_origin",
            False,
            f"not answered by Render (Vercel: {vercel})" if vercel else "no x-render-origin-server header",
        )

    ready = http("GET", f"{base}/health/ready", {})
    add(
        "ready",
        ready.status == 200 and _json_status(ready.body) == "healthy",
        f"HTTP {ready.status}, status {_json_status(ready.body)!r}",
    )

    for origin in origins:
        pre = http(
            "OPTIONS",
            f"{base}/auth/login",
            {
                "Origin": origin,
                "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "content-type,x-csrf-token",
            },
        )
        why = _cors_ok(pre, origin) if pre.status == 200 else f"HTTP {pre.status}"
        add("cors_preflight", why is None, f"{origin}: " + (why or "allowed with credentials"))

        simple = http("GET", f"{base}/health/live", {"Origin": origin})
        why = _cors_ok(simple, origin)
        add("cors_simple", why is None, f"{origin}: " + (why or "readable with credentials"))

    hsts = live.headers.get("strict-transport-security", "")
    m = re.search(r"max-age=(\d+)", hsts)
    add("hsts", bool(m) and int(m.group(1)) >= MIN_HSTS_SECONDS, hsts or "header missing")
    return checks


def render(base: str, checks: list[Check]) -> str:
    width = max(len(c.name) for c in checks)
    lines = [f"API domain check — {base}"]
    lines += [f"  {c.status:<4}  {c.name:<{width}}  {c.detail}" for c in checks]
    verdict = PASS if checks and all(c.status == PASS for c in checks) else FAIL
    lines.append(f"Verdict: {verdict}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):  # a cp1252 console must not mangle or crash on the em dash
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[union-attr]
        except Exception:  # noqa: BLE001, S110 — best effort; redirected streams may refuse
            pass
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("base", help="API base URL, e.g. https://api.paciolus.com")
    p.add_argument("--origin", action="append", help=f"frontend origin to test (default: {', '.join(DEFAULT_ORIGINS)})")
    args = p.parse_args(argv)
    checks = run_checks(args.base, args.origin or DEFAULT_ORIGINS)
    print(render(args.base, checks))
    return 0 if checks and all(c.status == PASS for c in checks) else 1


if __name__ == "__main__":
    sys.exit(main())
