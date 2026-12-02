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
    def __init__(self, stale=(), delete_fails=False):
        self.created: list[tuple[str, datetime, str]] = []
        self.deleted: list[str] = []
        self.stale = list(stale)
        self.delete_fails = delete_fails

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
        if self.delete_fails and branch_id == "br-drill":
            raise RuntimeError("Neon API DELETE → HTTP 500")
        self.deleted.append(branch_id)


def _s3_with(ts: datetime, snapshot: bool = True) -> FakeS3:
    s3 = FakeS3()
    over = {"created_at": ts.isoformat()}
    if snapshot:
        over["snapshot_at"] = (ts + timedelta(seconds=4, microseconds=250_000)).isoformat()
    _put_backup(s3, ts, **over)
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


def test_restore_point_is_the_recorded_snapshot_rounded_up_to_a_second():
    at, exact = drill.restore_point(
        {"created_at": "2026-11-29T07:15:00+00:00", "snapshot_at": "2026-11-29T07:15:04.250000+00:00"}
    )
    assert exact and at == datetime(2026, 11, 29, 7, 15, 5, tzinfo=timezone.utc)


def test_restore_point_without_snapshot_at_is_an_estimate():
    at, exact = drill.restore_point({"created_at": "2026-11-29T07:15:00+00:00"})
    assert not exact
    assert at == datetime(2026, 11, 29, 7, 15, drill.SNAPSHOT_OFFSET_SECONDS, tzinfo=timezone.utc)


def test_build_manifest_records_snapshot_at():
    snap = datetime(2026, 12, 2, 7, 15, 4, tzinfo=timezone.utc)
    m = pb.build_manifest(
        created_at=snap - timedelta(seconds=3),
        stem="s",
        dump_bytes=1,
        dump_sha256="x",
        version_text="17.5",
        version_num=170005,
        catalog={"tables": {"users": 1}, "schema_sha256": "abc", "alembic_version": "rev1"},
        source_host="h/db",
        snapshot_id="00000003-1",
        snapshot_at=snap,
    )
    assert m["snapshot_at"] == snap.isoformat()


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
    assert at == ts + timedelta(seconds=5)  # snapshot_at 4.25 s after, rounded up
    assert neon.deleted == ["br-drill"]


def test_row_count_difference_fails():
    checks, _ = _run(_s3_with(NOW - timedelta(hours=30)), FakeNeon(), _catalog(tables={**TABLES, "users": 4}))
    assert _statuses(checks)["row_counts"] == pb.FAIL


def _boom(url):
    raise ConnectionError("could not connect")


def test_branch_is_deleted_when_the_comparison_crashes():
    neon = FakeNeon()
    checks, ctx = _run(_s3_with(NOW - timedelta(hours=30)), neon, _boom)
    assert neon.deleted == ["br-drill"]
    st = _statuses(checks)
    assert st["drill"] == pb.FAIL and st["branch_deleted"] == pb.PASS
    assert "Branch" in ctx


def test_failed_cleanup_after_a_crash_is_still_reported():
    neon = FakeNeon(delete_fails=True)
    checks, ctx = _run(_s3_with(NOW - timedelta(hours=30)), neon, _boom)
    st = _statuses(checks)
    assert st["drill"] == pb.FAIL and st["branch_deleted"] == pb.FAIL
    assert "delete it in the Neon console" in next(c.detail for c in checks if c.name == "branch_deleted")
    assert "Branch" in ctx


def test_row_count_difference_on_an_estimated_restore_point_is_unverified():
    checks, _ = _run(
        _s3_with(NOW - timedelta(hours=30), snapshot=False), FakeNeon(), _catalog(tables={**TABLES, "users": 4})
    )
    st = _statuses(checks)
    assert st["row_counts"] == pb.UNVERIFIED
    assert pb.overall_verdict(c.status for c in checks) == pb.UNVERIFIED


def test_estimated_restore_point_still_fails_on_schema_difference():
    checks, _ = _run(_s3_with(NOW - timedelta(hours=30), snapshot=False), FakeNeon(), _catalog(sha="other"))
    assert _statuses(checks)["schema_fingerprint"] == pb.FAIL


def test_prefers_a_backup_that_records_its_snapshot_instant():
    s3 = FakeS3()
    _put_backup(s3, NOW - timedelta(hours=26), created_at=(NOW - timedelta(hours=26)).isoformat())
    older = NOW - timedelta(hours=50)
    _put_backup(s3, older, created_at=older.isoformat(), snapshot_at=older.isoformat())
    neon = FakeNeon()
    _, ctx = _run(s3, neon, _catalog())
    assert ctx["Backup compared"] == pb.backup_stem(older)
    assert "recorded snapshot instant" in ctx["Restore point (UTC)"]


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
