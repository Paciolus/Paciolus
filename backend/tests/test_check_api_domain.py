"""Sprint 868 (Phase 4.3): scripts/check_api_domain.py — the gate before and after the API domain cutover.

No network: the HTTP and certificate calls are injected.
"""

from __future__ import annotations

import ssl
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import check_api_domain as cad  # noqa: E402

BASE = "https://api.paciolus.com"
ORIGINS = ("https://paciolus.com", "https://www.paciolus.com")
HEALTHY = '{"status":"healthy"}'
RENDER = {"x-render-origin-server": "uvicorn", "strict-transport-security": "max-age=31536000; includeSubDomains"}


def render_api(allowed=ORIGINS, ready_status="healthy"):
    """A fake of the Render service as it answers today."""

    def http(method, url, headers):
        origin = headers.get("Origin")
        cors = {}
        if origin in allowed:
            cors = {"access-control-allow-origin": origin, "access-control-allow-credentials": "true"}
        if method == "OPTIONS":
            return cad.Response(200 if origin in allowed else 400, cors, "OK")
        if url.endswith("/health/ready"):
            return cad.Response(200, {**RENDER, **cors}, f'{{"status":"{ready_status}"}}')
        return cad.Response(200, {**RENDER, **cors}, HEALTHY)

    return http


def vercel_404(method, url, headers):
    """What api.paciolus.com answers before the cutover (seen 2026-12-03)."""
    return cad.Response(
        404,
        {"x-vercel-error": "DEPLOYMENT_NOT_FOUND", "strict-transport-security": "max-age=63072000"},
        "The deployment could not be found on Vercel.\n\nDEPLOYMENT_NOT_FOUND",
    )


def _cert(days):
    return lambda host, port: days


def _by_name(checks):
    out = {}
    for c in checks:
        out.setdefault(c.name, []).append(c.status)
    return out


def test_render_service_passes_every_check():
    checks = cad.run_checks(BASE, ORIGINS, http=render_api(), cert_days=_cert(80))
    assert [c.name for c in checks] == [
        "tls", "live", "render_origin", "ready",
        "cors_preflight", "cors_simple", "cors_preflight", "cors_simple",
        "hsts",
    ]  # fmt: skip
    assert all(c.status == cad.PASS for c in checks), cad.render(BASE, checks)


def test_vercel_404_is_named_and_fails():
    checks = cad.run_checks(BASE, ORIGINS, http=vercel_404, cert_days=_cert(58))
    by = _by_name(checks)
    assert by["tls"] == [cad.PASS]
    assert by["live"] == [cad.FAIL] and by["render_origin"] == [cad.FAIL]
    assert "DEPLOYMENT_NOT_FOUND" in next(c.detail for c in checks if c.name == "render_origin")
    assert set(by["cors_preflight"]) == {cad.FAIL}
    assert "Verdict: FAIL" in cad.render(BASE, checks)


def test_degraded_is_a_fail():
    checks = cad.run_checks(BASE, ORIGINS, http=render_api(ready_status="degraded"), cert_days=_cert(80))
    assert _by_name(checks)["ready"] == [cad.FAIL]


def test_an_origin_missing_from_cors_origins_fails_only_that_origin():
    checks = cad.run_checks(BASE, ORIGINS, http=render_api(allowed=("https://paciolus.com",)), cert_days=_cert(80))
    pre = [c for c in checks if c.name == "cors_preflight"]
    assert [c.status for c in pre] == [cad.PASS, cad.FAIL]
    assert pre[1].detail.startswith("https://www.paciolus.com")


def test_wildcard_or_missing_credentials_is_a_fail():
    """`*` cannot be used with credentials; the browser refuses it."""

    def http(method, url, headers):
        return cad.Response(200, {**RENDER, "access-control-allow-origin": "*"}, HEALTHY)

    checks = cad.run_checks(BASE, ORIGINS[:1], http=http, cert_days=_cert(80))
    assert _by_name(checks)["cors_simple"] == [cad.FAIL]


def test_bad_certificate_stops_early():
    def bad(host, port):
        raise ssl.SSLCertVerificationError("hostname mismatch")

    checks = cad.run_checks(BASE, ORIGINS, http=render_api(), cert_days=bad)
    assert [(c.name, c.status) for c in checks] == [("tls", cad.FAIL)]


@pytest.mark.parametrize(("days", "status"), [(15, cad.PASS), (14, cad.FAIL), (3, cad.FAIL)])
def test_certificate_expiry_margin(days, status):
    checks = cad.run_checks(BASE, ORIGINS, http=render_api(), cert_days=_cert(days))
    assert checks[0].status == status


def test_short_hsts_is_a_fail():
    def http(method, url, headers):
        resp = render_api()(method, url, headers)
        return cad.Response(resp.status, {**resp.headers, "strict-transport-security": "max-age=300"}, resp.body)

    assert _by_name(cad.run_checks(BASE, ORIGINS, http=http, cert_days=_cert(80)))["hsts"] == [cad.FAIL]


def test_plain_http_base_is_refused():
    checks = cad.run_checks("http://api.paciolus.com", ORIGINS, http=render_api(), cert_days=_cert(80))
    assert [(c.name, c.status) for c in checks] == [("tls", cad.FAIL)]


def test_main_exit_codes(monkeypatch, capsys):
    monkeypatch.setattr(cad, "cert_days_left", _cert(80))
    monkeypatch.setattr(cad, "http_request", render_api())
    assert cad.main([BASE]) == 0
    assert "Verdict: PASS" in capsys.readouterr().out
    monkeypatch.setattr(cad, "http_request", vercel_404)
    assert cad.main([BASE]) == 1
    assert "Verdict: FAIL" in capsys.readouterr().out
