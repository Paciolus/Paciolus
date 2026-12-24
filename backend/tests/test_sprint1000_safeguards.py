"""Sprint 1000 (pre-launch prompt 21): safeguards the code actually provides.

21A  RETENTION_DAYS is validated when configuration loads. Zero or a negative
     value used to put every eligible record past the cutoff and archive it
     (the example file said zero disabled cleanup). Now config refuses to start.
21B  Every customer report export requires a verified email, as
     ACCESS_CONTROL_POLICY.md says. The convergence CSV export accepted an
     unverified account; a route walk now fails if a new export omits the
     verified-user dependency.
21C  The no-op ``enforce_zero_storage`` decorator and ``ZeroStorageViolation``
     are gone.

Config is evaluated at import time and the secrets manager caches env reads,
so the startup checks run ``import config`` in a subprocess.
"""

from __future__ import annotations

import os
import subprocess
import sys
from collections.abc import Iterator
from pathlib import Path

import httpx
import pytest
from sqlalchemy.orm import Session

from auth import create_access_token
from database import get_db
from main import app
from models import Client, Industry, User
from tests.helpers.route_inventory import api_routes

_BACKEND_ROOT = Path(__file__).resolve().parent.parent


# =============================================================================
# 21A: RETENTION_DAYS
# =============================================================================


def _import_config(retention: str | None) -> subprocess.CompletedProcess[str]:
    env = {k: v for k, v in os.environ.items() if k not in ("RETENTION_DAYS", "RENDER")}
    env.update(
        {
            "API_HOST": "127.0.0.1",
            "API_PORT": "8000",
            "CORS_ORIGINS": "http://localhost:3000",
            "JWT_SECRET_KEY": "x" * 64,
            "CSRF_SECRET_KEY": "y" * 64,
            "DATABASE_URL": "sqlite:///./retention_days_test.db",
            "DB_TLS_REQUIRED": "false",
            "ENV_MODE": "development",
            "PYTHONPATH": str(_BACKEND_ROOT),
        }
    )
    if retention is not None:
        env["RETENTION_DAYS"] = retention
    return subprocess.run(
        [
            sys.executable,
            "-c",
            "import config, retention_cleanup; "
            "print('RETENTION_DAYS=%d,%d' % (config.RETENTION_DAYS, retention_cleanup.RETENTION_DAYS))",
        ],
        cwd=_BACKEND_ROOT,
        env=env,
        capture_output=True,
        text=True,
        timeout=120,
    )


class TestRetentionDaysAtStartup:
    @pytest.mark.parametrize("value", ["0", "-1", "-365"])
    def test_zero_and_negative_refuse_to_start(self, value):
        proc = _import_config(value)
        assert proc.returncode != 0, f"config loaded with RETENTION_DAYS={value}: {proc.stdout!r}"
        assert "RETENTION_DAYS" in proc.stderr
        assert "archive" in proc.stderr

    def test_non_integer_refuses_to_start(self):
        proc = _import_config("one year")
        assert proc.returncode != 0
        assert "RETENTION_DAYS" in proc.stderr

    def test_default_is_365(self):
        proc = _import_config(None)
        assert proc.returncode == 0, proc.stderr
        assert proc.stdout.strip().splitlines()[-1] == "RETENTION_DAYS=365,365"

    def test_positive_value_is_used(self):
        proc = _import_config("30")
        assert proc.returncode == 0, proc.stderr
        assert proc.stdout.strip().splitlines()[-1] == "RETENTION_DAYS=30,30"


class TestParseRetentionDays:
    def test_parser(self):
        from config import parse_retention_days

        assert parse_retention_days(None) == 365
        assert parse_retention_days("") == 365
        assert parse_retention_days(" 90 ") == 90
        for bad in ("0", "-1", "abc", "1.5"):
            with pytest.raises(ValueError):
                parse_retention_days(bad)

    def test_cleanup_reads_the_validated_value(self):
        import config
        import retention_cleanup

        assert retention_cleanup.RETENTION_DAYS == config.RETENTION_DAYS

    def test_env_example_wording(self):
        text = (_BACKEND_ROOT / ".env.example").read_text(encoding="utf-8")
        assert "Set to 0 to disable cleanup" not in text
        assert "deleted at startup" not in text
        assert "Records older than RETENTION_DAYS are archived." in text
        assert "Default 365. Zero and negative values are rejected." in text


# =============================================================================
# 21B: verified email on every export
# =============================================================================


@pytest.fixture
def api(db_session: Session) -> Iterator[httpx.AsyncClient]:
    app.dependency_overrides[get_db] = lambda: db_session
    try:
        yield httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test")
    finally:
        app.dependency_overrides.clear()


def _auth(user: User) -> dict[str, str]:
    token, _ = create_access_token(user.id, user.email, user.password_changed_at)
    return {"Authorization": f"Bearer {token}"}


def _engagement_for(db_session: Session, user: User, make_engagement):
    client = Client(user_id=user.id, name="Convergence Client", industry=Industry.TECHNOLOGY, fiscal_year_end="12-31")
    db_session.add(client)
    db_session.flush()
    return make_engagement(client=client, user=user)


@pytest.mark.usefixtures("bypass_csrf")
class TestConvergenceExportRequiresVerifiedEmail:
    @pytest.mark.asyncio
    async def test_unverified_account_is_refused(self, api, db_session, make_user, make_engagement):
        user = make_user(email="unverified-1000@example.com", is_verified=False)
        engagement = _engagement_for(db_session, user, make_engagement)
        r = await api.post(f"/engagements/{engagement.id}/export/convergence-csv", headers=_auth(user))
        assert r.status_code == 403, r.text
        assert r.json()["detail"]["code"] == "EMAIL_NOT_VERIFIED"

    @pytest.mark.asyncio
    async def test_verified_account_gets_the_csv(self, api, db_session, make_user, make_engagement):
        user = make_user(email="verified-1000@example.com", is_verified=True)
        engagement = _engagement_for(db_session, user, make_engagement)
        r = await api.post(f"/engagements/{engagement.id}/export/convergence-csv", headers=_auth(user))
        assert r.status_code == 200, r.text
        assert "Convergence Count" in r.text


@pytest.mark.usefixtures("bypass_csrf")
class TestAccountExportOpenToUnverified:
    @pytest.mark.asyncio
    async def test_unverified_account_can_download_its_own_data(self, api, db_session, make_user):
        """Owner decision, 2026-12-23 (pre-launch order 34, 34B): GET /auth/account/export
        deliberately depends on require_current_user, not require_verified_user.
        Data-subject access (GDPR Art. 15/20) must work for an account that never
        verified its email. If this test fails because the route now refuses an
        unverified account, the dependency was tightened against that decision."""
        user = make_user(email="unverified-export-1034@example.com", is_verified=False)
        other = make_user(email="bystander-export-1034@example.com", is_verified=True)
        db_session.add_all(
            [
                Client(user_id=user.id, name="Own Client 1034", industry=Industry.TECHNOLOGY, fiscal_year_end="12-31"),
                Client(
                    user_id=other.id, name="Other Client 1034", industry=Industry.TECHNOLOGY, fiscal_year_end="12-31"
                ),
            ]
        )
        db_session.flush()

        r = await api.get("/auth/account/export", headers=_auth(user))

        assert r.status_code == 200, r.text
        assert r.headers["content-type"].startswith("application/json")
        assert r.headers["content-disposition"] == 'attachment; filename="paciolus-account-export.json"'
        data = r.json()
        assert [row["email"] for row in data["account"]] == [user.email]
        assert [row["name"] for row in data["clients"]] == ["Own Client 1034"]
        assert other.email not in r.text
        assert "Other Client 1034" not in r.text


def _dependency_names(dependant) -> set[str]:
    names: set[str] = set()
    for dep in dependant.dependencies:
        if dep.call is not None:
            names.add(getattr(dep.call, "__name__", repr(dep.call)))
        names |= _dependency_names(dep)
    return names


def _is_export_route(path: str, names: set[str]) -> bool:
    lowered = path.lower()
    return (
        "export" in lowered
        or "download" in lowered
        or lowered.endswith((".csv", ".xlsx", ".pdf", ".zip"))
        or "check_export_access" in names
    )


# Export and download routes that deliberately do not require a verified
# email, each with the reason. Anything else that exports must.
_EXEMPT: dict[tuple[str, str], str] = {
    ("GET", "/auth/account/export"): (
        "data-subject access: an account may download its own data before verifying "
        "(owner decision 2026-12-23; pinned by test_unverified_account_can_download_its_own_data)"
    ),
    ("GET", "/templates/{tool}.xlsx"): "blank public input template, no account data",
    ("GET", "/templates/{tool}.csv"): "blank public input template, no account data",
    ("GET", "/export-sharing/{token}"): "shared-link download: the share token (and passcode) is the credential",
    ("POST", "/export-sharing/{token}/download"): "shared-link download with passcode: the token is the credential",
}


def _export_routes() -> list[tuple[str, str, set[str]]]:
    out = []
    for route in api_routes(app):
        names = _dependency_names(route.dependant)
        if not _is_export_route(route.path, names):
            continue
        for method in sorted(route.methods or ()):
            out.append((method, route.path, names))
    return out


class TestEveryExportRequiresVerifiedEmail:
    def test_walk_finds_the_exports(self):
        # Guards against the walk silently checking nothing.
        assert len(_export_routes()) >= 50

    def test_every_export_route_requires_a_verified_user(self):
        missing = [
            f"{method} {path}"
            for method, path, names in _export_routes()
            if (method, path) not in _EXEMPT and "require_verified_user" not in names
        ]
        assert not missing, (
            "Export/download routes that accept an unverified account (add "
            "Depends(require_verified_user), or an exemption with a reason): " + ", ".join(missing)
        )

    def test_exemptions_still_exist(self):
        present = {(method, path) for method, path, _ in _export_routes()}
        stale = sorted(set(_EXEMPT) - present)
        assert not stale, f"Exempted routes no longer exist: {stale}"


# =============================================================================
# 21C: the no-op decorator is gone
# =============================================================================


def test_no_op_zero_storage_decorator_removed():
    import security_utils

    assert not hasattr(security_utils, "enforce_zero_storage")
    assert not hasattr(security_utils, "ZeroStorageViolation")
