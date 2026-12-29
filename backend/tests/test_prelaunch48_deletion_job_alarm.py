"""Pre-launch order 48: the outside alarm for the account deletion job.

``GET /health/deletion-job`` reads the job's last-run record from the database,
and the uptime check fails when it says the job has stopped or is failing.
"""

from __future__ import annotations

import os
import subprocess
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest.mock import patch

import httpx
import pytest
import yaml
from sqlalchemy.exc import OperationalError

import cleanup_scheduler as cs
from scheduler_lock_model import SchedulerLock
from tests.helpers.shell_support import NEEDS_BASH, bash_support_path, usable_bash

JOB = "account_deletion"
WORKFLOW = Path(__file__).resolve().parents[2] / ".github" / "workflows" / "uptime-check.yml"
BASH = usable_bash()


class _SharedSession:
    """The test session handed out as if it were a new SessionLocal(); close() is a no-op."""

    def __init__(self, db):
        self._db = db

    def __getattr__(self, name):
        return getattr(self._db, name)

    def close(self):
        pass


class TestEndpoint:
    async def _call(self, method="GET", path="/health/deletion-job"):
        from main import app

        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            return await client.request(method, path)

    def _record(self, db_session, *, ok_ago=None, outcome="ok"):
        now = datetime.now(UTC).replace(tzinfo=None)
        db_session.add(
            SchedulerLock(
                job_name=JOB,
                locked_by="worker-1",
                expires_at=now,
                last_finished_at=now - (ok_ago or timedelta(0)),
                last_outcome=outcome,
                last_ok_at=now - ok_ago if ok_ago is not None else None,
            )
        )
        db_session.commit()

    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        ("mode", "ok_ago", "outcome", "code", "status"),
        [
            ("on", timedelta(minutes=20), "ok", 200, "ok"),
            ("dry_run", timedelta(minutes=20), "ok", 200, "ok"),
            ("on", timedelta(hours=4), "ok", 503, "stale"),
            ("on", None, "error", 503, "error"),
            ("off", timedelta(hours=400), "ok", 200, "off"),
        ],
    )
    async def test_status_and_code(self, db_session, monkeypatch, mode, ok_ago, outcome, code, status):
        monkeypatch.setattr("config.ACCOUNT_DELETION_JOB_MODE", mode)
        self._record(db_session, ok_ago=ok_ago, outcome=outcome)
        with patch("database.SessionLocal", side_effect=lambda: _SharedSession(db_session)):
            response = await self._call()
            head = await self._call("HEAD")
        assert (response.status_code, head.status_code) == (code, code)
        body = response.json()
        assert (body["status"], body["mode"], body["window_minutes"]) == (status, mode, 180)

    @pytest.mark.asyncio
    async def test_the_body_carries_no_user_data(self, db_session, make_user, monkeypatch):
        """With accounts due and failing, the body is still five freshness fields."""
        monkeypatch.setattr("config.ACCOUNT_DELETION_JOB_MODE", "dry_run")
        user = make_user(email="secret_48@example.com")
        user.terminated_at = datetime.now(UTC) - timedelta(days=31)
        user.is_active = False
        db_session.commit()
        with patch("database.SessionLocal", side_effect=lambda: _SharedSession(db_session)):
            cs._job_account_deletion()
            response = await self._call()
        body = response.json()
        assert set(body) == {"status", "mode", "age_minutes", "window_minutes", "timestamp"}
        assert body["status"] == "error"  # one account is past day 30
        assert "secret_48" not in response.text

    @pytest.mark.asyncio
    async def test_an_unreadable_database_is_unknown(self, monkeypatch):
        monkeypatch.setattr("config.ACCOUNT_DELETION_JOB_MODE", "on")
        with patch("database.SessionLocal", side_effect=OperationalError("x", {}, Exception("secret-dsn"))):
            response = await self._call()
        assert response.status_code == 503
        assert response.json()["status"] == "unknown"
        assert "secret-dsn" not in response.text

    @pytest.mark.asyncio
    async def test_a_stale_job_does_not_touch_readiness(self, db_session, monkeypatch):
        monkeypatch.setattr("config.ACCOUNT_DELETION_JOB_MODE", "on")
        self._record(db_session, ok_ago=timedelta(days=3))
        with patch("database.SessionLocal", side_effect=lambda: _SharedSession(db_session)):
            assert (await self._call()).status_code == 503
            ready = await self._call(path="/health/ready")
        assert ready.status_code == 200
        assert "deletion" not in ready.text


# ---------------------------------------------------------------------------
# The uptime check's probe step, run for real under bash with curl stubbed
# ---------------------------------------------------------------------------


def _steps() -> dict:
    workflow = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
    return {s.get("id") or s.get("name"): s for s in workflow["jobs"]["uptime"]["steps"]}


def _run_probe(tmp_path: Path, body: str, code: str) -> tuple[str, str]:
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    (tmp_path / "body.json").write_text(body, encoding="utf-8")
    curl = f'cat "{(tmp_path / "body.json").as_posix()}"\nprintf "\\n{code}"\n'
    stubs = {"curl": curl, "python3": f'exec "{Path(sys.executable).as_posix()}" "$@"\n'}
    for name, content in stubs.items():
        (bin_dir / name).write_text("#!/usr/bin/env bash\n" + content, encoding="utf-8")
        (bin_dir / name).chmod(0o755)
    script = tmp_path / "probe.sh"
    script.write_text(_steps()["deletion"]["run"], encoding="utf-8")
    output = tmp_path / "github_output"
    output.write_text("", encoding="utf-8")
    env = dict(os.environ)
    env["PATH"] = os.pathsep.join([str(bin_dir), *bash_support_path(), env.get("PATH", "")])
    env["API_BASE"] = "https://api.invalid"
    env["GITHUB_OUTPUT"] = str(output)
    result = subprocess.run([BASH, str(script)], capture_output=True, text=True, env=env, cwd=tmp_path, timeout=60)
    assert result.returncode == 0, result.stdout + result.stderr
    return output.read_text(encoding="utf-8").strip(), (tmp_path / "report.md").read_text(encoding="utf-8")


def _body(status: str, mode: str = "on", age: str = "42") -> str:
    return f'{{"status": "{status}", "mode": "{mode}", "age_minutes": {age}, "window_minutes": 180}}'


@pytest.mark.skipif(not BASH, reason=NEEDS_BASH)
@pytest.mark.parametrize(
    ("body", "code", "verdict", "says"),
    [
        (_body("ok"), "200", "PASS", "last successful run: 42"),
        (_body("ok", "dry_run"), "200", "PASS", "dry_run"),
        (_body("off", "off", "null"), "200", "PASS", "`off`"),
        (_body("waiting", age="null"), "200", "PASS", "last successful run: none"),
        (_body("stale", age="400"), "503", "FAIL", "STALE: no successful run in the last 180 minutes"),
        (_body("error"), "503", "FAIL", "ended in ERROR"),
        (_body("unknown", age="null"), "503", "FAIL", "could not be read"),
        ('{"detail": "Not Found"}', "404", "FAIL", "could not be read"),
        ("not json", "200", "FAIL", "could not be read"),
        ("", "000", "FAIL", "could not be read"),
    ],
)
def test_probe_verdict_and_message(tmp_path, body, code, verdict, says):
    result, report = _run_probe(tmp_path, body, code)
    assert result == f"result={verdict}"
    assert says in report
    if verdict == "FAIL":
        assert "Render logs" in report


def test_a_failed_probe_fails_the_run_and_the_log_names_exist():
    steps = _steps()
    assert '[ "$DELETION" = "FAIL" ]' in steps["final"]["run"]
    assert "steps.deletion.outputs.result" in steps["final"]["run"]
    source = Path(cs.__file__).read_text(encoding="utf-8")
    for line in (
        "account_deletion: mode=",
        "unverified_accounts: mode=",
        "Cleanup job failed",
        "Cleanup scheduler started",
    ):
        assert line in source
