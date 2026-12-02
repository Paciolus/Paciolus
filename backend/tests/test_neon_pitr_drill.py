"""Sprint 909: Neon point-in-time restore drill (``scripts/neon_pitr_drill.py``).

In-memory fakes for R2 and the Neon API — no network, no database. Pins: the
restore point is the chosen backup's snapshot time, the branch is always
deleted (also when the comparison crashes), leftovers from a crashed run are
removed first, a missing secret is UNVERIFIED, and the workflow is SHA-pinned
and reads only secrets the runbook lists.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import neon_pitr_drill as drill  # noqa: E402
import pg_backup as pb  # noqa: E402
from test_backup_scripts import RUNBOOK_SECRETS, FakeS3, _pg_url, _put_backup  # noqa: E402

NOW = datetime(2026, 12, 1, 12, 0, tzinfo=timezone.utc)
ENV = {
    "NEON_API_KEY": "k",
    "NEON_PROJECT_ID": "p",
    "NEON_BACKUP_DATABASE_URL": _pg_url("backup_ro", "pw", "ep-prod.us-east-1.aws.neon.tech/neondb?sslmode=require"),
    "R2_BACKUPS_ENDPOINT": "https://acct.r2.cloudflarestorage.com",
    "R2_BACKUPS_BUCKET": "paciolus-backups",
    "R2_BACKUPS_ACCESS_KEY_ID": "id",
    "R2_BACKUPS_SECRET_ACCESS_KEY": "secret",
}
TABLES = {"users": 3, "clients": 5, "alembic_version": 1}


def _args(**over):
    ns = argparse.Namespace(prefix=pb.DEFAULT_PREFIX, min_age_hours=24.0, max_age_hours=120.0)
    for k, v in over.items():
        setattr(ns, k, v)
    return ns


class FakeNeon:
    def __init__(self, stale=()):
        self.created: list[tuple[str, datetime, str]] = []
        self.deleted: list[str] = []
        self.stale = list(stale)

    def stale_drill_branches(self):
        return [{"id": s, "name": f"{drill.BRANCH_PREFIX}{s}"} for s in self.stale]

    def default_branch(self):
        return {"id": "br-main", "name": "main"}

    def create_pitr_branch(self, parent_id, at, name):
        self.created.append((parent_id, at, name))
        return {"id": "br-drill", "name": name}, {"id": "ep-drill", "host": "ep-drill.us-east-1.aws.neon.tech"}

    def wait_ready(self, branch_id, endpoint_id):
        return None

    def delete_branch(self, branch_id):
        self.deleted.append(branch_id)


def _s3_with(ts: datetime, created_at: datetime | None = None) -> FakeS3:
    s3 = FakeS3()
    _put_backup(s3, ts, created_at=(created_at or ts).isoformat())
    return s3


def _catalog(tables=TABLES, sha="abc", rev="rev1"):
    return lambda url: {"tables": dict(tables), "schema_sha256": sha, "alembic_version": rev}


def _run(s3, neon, catalog_fn, **args):
    return drill.run_drill(ENV, _args(**args), neon=neon, r2_factory=lambda env: s3, catalog_fn=catalog_fn, now=NOW)


def _statuses(checks):
    return {c.name: c.status for c in checks}


# --- pure pieces -----------------------------------------------------------


def test_pick_backup_takes_newest_inside_the_age_band():
    stems = [("a", NOW - timedelta(hours=5)), ("b", NOW - timedelta(hours=30)), ("c", NOW - timedelta(hours=54))]
    assert drill.pick_backup(stems, NOW, 24, 120) == stems[1]
    assert drill.pick_backup(stems, NOW, 200, 300) is None


def test_restore_point_is_just_after_the_manifest_snapshot():
    at = drill.restore_point({"created_at": "2026-11-29T07:15:00+00:00"})
    assert at == datetime(2026, 11, 29, 7, 15, drill.SNAPSHOT_OFFSET_SECONDS, tzinfo=timezone.utc)


def test_branch_url_swaps_only_the_host():
    url = drill.branch_url(ENV["NEON_BACKUP_DATABASE_URL"], "ep-drill.example")
    assert url == _pg_url("backup_ro", "pw", "ep-drill.example/neondb?sslmode=require")
    with_port = drill.branch_url(_pg_url("u", "p", "old.host:5432/db"), "new.host")
    assert with_port == _pg_url("u", "p", "new.host:5432/db")


# --- orchestration -----------------------------------------------------------


def test_matching_restore_passes_and_restores_at_the_backup_time():
    ts = NOW - timedelta(hours=53)
    neon = FakeNeon()
    checks, ctx = _run(_s3_with(ts), neon, _catalog())
    assert pb.overall_verdict(c.status for c in checks) == pb.PASS, checks
    ((parent, at, name),) = neon.created
    assert parent == "br-main" and name.startswith(drill.BRANCH_PREFIX)
    assert at == ts + timedelta(seconds=drill.SNAPSHOT_OFFSET_SECONDS)
    assert neon.deleted == ["br-drill"]


def test_row_count_difference_fails():
    checks, _ = _run(_s3_with(NOW - timedelta(hours=30)), FakeNeon(), _catalog(tables={**TABLES, "users": 4}))
    assert _statuses(checks)["row_counts"] == pb.FAIL


def test_branch_is_deleted_when_the_comparison_crashes():
    neon = FakeNeon()

    def boom(url):
        raise ConnectionError("could not connect")

    with pytest.raises(ConnectionError):
        _run(_s3_with(NOW - timedelta(hours=30)), neon, boom)
    assert neon.deleted == ["br-drill"]


def test_leftover_drill_branches_are_removed_first():
    neon = FakeNeon(stale=["br-old"])
    _run(_s3_with(NOW - timedelta(hours=30)), neon, _catalog())
    assert neon.deleted == ["br-old", "br-drill"]


def test_no_backup_in_the_band_fails_without_touching_neon():
    neon = FakeNeon()
    checks, _ = _run(_s3_with(NOW - timedelta(hours=2)), neon, _catalog())
    assert _statuses(checks) == {"backup_selected": pb.FAIL}
    assert neon.created == []


def test_missing_secret_is_unverified(monkeypatch, tmp_path):
    for k in ENV:
        monkeypatch.delenv(k, raising=False)
    monkeypatch.delenv("GITHUB_STEP_SUMMARY", raising=False)
    out = tmp_path / "out"
    monkeypatch.setenv("GITHUB_OUTPUT", str(out))
    assert drill.main([]) == pb.EXIT_CODES[pb.UNVERIFIED]
    assert "verdict=UNVERIFIED" in out.read_text()


# --- workflow ---------------------------------------------------------------


def test_workflow_is_pinned_and_reads_only_runbook_secrets():
    import re

    import yaml

    path = REPO_ROOT / ".github" / "workflows" / "neon-pitr-drill.yml"
    text = path.read_text(encoding="utf-8")
    wf = yaml.safe_load(text)
    secrets = set(re.findall(r"secrets\.([A-Z0-9_]+)", text))
    assert secrets == set(drill.REQUIRED_ENV)
    assert secrets <= RUNBOOK_SECRETS
    for step in wf["jobs"]["pitr-drill"]["steps"]:
        assert "set -x" not in step.get("run", "")
        uses = step.get("uses", "")
        if uses:
            assert re.fullmatch(r"[\w./-]+@[0-9a-f]{40}", uses), uses


def test_manifest_round_trip_uses_created_at():
    # The drill reads created_at from the manifest the backup job writes.
    s3 = _s3_with(NOW - timedelta(hours=30))
    (key,) = [k for k in s3.objects if k.endswith(".manifest.json")]
    assert "created_at" in json.loads(s3.objects[key])
