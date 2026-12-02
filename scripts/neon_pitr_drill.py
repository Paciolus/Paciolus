#!/usr/bin/env python3
"""Neon point-in-time restore drill — Sprint 909 (Sprint 778 remainder).

The monthly DR test proves the R2 pg_dump restores and that Neon's PITR window
is long enough, but it never restored from that window. This drill does:

  1. pick an R2 backup between ``--min-age-hours`` and ``--max-age-hours`` old
     (default 24–120 h — well inside the 7-day window, never at its edge);
  2. ask Neon for a branch of the production branch **as of that backup's
     snapshot time** (a PITR restore — Neon's restore and "branch from a past
     point" are the same mechanism);
  3. connect to the branch with the read-only ``backup_ro`` role (roles and
     passwords are copied into a branch; only the host changes);
  4. compare tables, row counts, schema fingerprint and alembic revision with
     that backup's manifest — the same comparison the R2 restore drill uses;
  5. delete the branch, always (also when a step fails).

Two independent recovery mechanisms that agree on the same instant is the
evidence. Verdict rules are the DR test's: PASS / FAIL / UNVERIFIED (a missing
secret), exit status is the verdict, nothing skipped counts as a pass.

Nothing here writes to production: the branch is a copy-on-write child, the
connection is read-only, and the branch is removed at the end.

Secrets: NEON_API_KEY, NEON_PROJECT_ID, NEON_BACKUP_DATABASE_URL,
         R2_BACKUPS_ENDPOINT, R2_BACKUPS_BUCKET, R2_BACKUPS_ACCESS_KEY_ID,
         R2_BACKUPS_SECRET_ACCESS_KEY
Runbook: docs/runbooks/backup-restore.md §PITR drill
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from collections.abc import Callable, Mapping
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse, urlunparse
from urllib.request import Request, urlopen

sys.path.insert(0, str(Path(__file__).resolve().parent))

from pg_backup import (
    DEFAULT_PREFIX,
    EXIT_CODES,
    FAIL,
    PASS,
    R2_ENV,
    UNVERIFIED,
    Check,
    collect_catalog,
    compare_restore,
    group_backups,
    list_objects,
    make_r2_client,
    missing_env,
    overall_verdict,
    read_manifest,
    render_report,
    unverified_message,
    utf8_stdio,
    write_github_output,
)

NEON_API_BASE = "https://console.neon.tech/api/v2"
NEON_ENV = ("NEON_API_KEY", "NEON_PROJECT_ID", "NEON_BACKUP_DATABASE_URL")
REQUIRED_ENV = (*NEON_ENV, *R2_ENV)
# The manifest's created_at is taken just before pg_export_snapshot(); the
# snapshot itself is a moment later. Restoring a little after created_at lands
# on (or just past) the snapshot instant.
SNAPSHOT_OFFSET_SECONDS = 15
BRANCH_PREFIX = "pitr-drill-"

HttpCall = Callable[[str, str, Mapping[str, str], Any], tuple[int, Any]]


# ---------------------------------------------------------------------------
# Neon API
# ---------------------------------------------------------------------------


def neon_http(
    method: str, url: str, headers: Mapping[str, str], body: Any = None
) -> tuple[int, Any]:
    data = json.dumps(body).encode("utf-8") if body is not None else None
    req = Request(
        url,
        data=data,
        method=method,
        headers={**headers, "Content-Type": "application/json"},
    )
    try:
        with urlopen(req, timeout=30) as resp:
            raw = resp.read()
            return resp.status, (json.loads(raw) if raw else None)
    except HTTPError as e:
        try:
            payload = json.loads(e.read() or b"null")
        except ValueError:
            payload = None
        return e.code, payload
    except URLError as e:
        raise ConnectionError(f"Neon API unreachable: {e.reason}") from e


class Neon:
    def __init__(
        self,
        api_key: str,
        project_id: str,
        http: HttpCall = neon_http,
        sleep=time.sleep,
    ):
        self._headers = {
            "Authorization": f"Bearer {api_key}",
            "Accept": "application/json",
        }
        self._pid = project_id
        self._http = http
        self._sleep = sleep

    def call(self, method: str, path: str, body: Any = None) -> Any:
        code, data = self._http(
            method, f"{NEON_API_BASE}/projects/{self._pid}{path}", self._headers, body
        )
        if code >= 300:
            msg = (data or {}).get("message") if isinstance(data, dict) else None
            raise RuntimeError(
                f"Neon API {method} {path or '/'} → HTTP {code}{': ' + msg if msg else ''}"
            )
        return data

    def default_branch(self) -> dict:
        branches = self.call("GET", "/branches").get("branches", [])
        default = [b for b in branches if b.get("default")]
        if not default:
            raise RuntimeError("no default branch on the Neon project")
        return default[0]

    def stale_drill_branches(self) -> list[dict]:
        return [
            b
            for b in self.call("GET", "/branches").get("branches", [])
            if str(b.get("name", "")).startswith(BRANCH_PREFIX)
        ]

    def create_pitr_branch(
        self, parent_id: str, at: datetime, name: str
    ) -> tuple[dict, dict]:
        body = {
            "branch": {
                "parent_id": parent_id,
                "parent_timestamp": at.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
                "name": name,
            },
            "endpoints": [{"type": "read_write"}],
        }
        data = self.call("POST", "/branches", body)
        endpoints = data.get("endpoints") or []
        if not endpoints:
            raise RuntimeError("Neon created the branch without a compute endpoint")
        return data["branch"], endpoints[0]

    def wait_ready(
        self, branch_id: str, endpoint_id: str, timeout: float = 300, poll: float = 5
    ) -> None:
        deadline = time.monotonic() + timeout
        while True:
            b = self.call("GET", f"/branches/{branch_id}").get("branch", {})
            e = self.call("GET", f"/endpoints/{endpoint_id}").get("endpoint", {})
            if b.get("current_state") == "ready" and e.get("current_state") in (
                "idle",
                "active",
            ):
                return
            if time.monotonic() > deadline:
                raise TimeoutError(
                    f"branch state {b.get('current_state')!r}, endpoint state {e.get('current_state')!r} after {timeout}s"
                )
            self._sleep(poll)

    def delete_branch(self, branch_id: str) -> None:
        self.call("DELETE", f"/branches/{branch_id}")


# ---------------------------------------------------------------------------
# Pieces with no I/O (unit-tested)
# ---------------------------------------------------------------------------


def pick_backup(
    stems_with_ts: list[tuple[str, datetime]],
    now: datetime,
    min_age_h: float,
    max_age_h: float,
):
    """Newest complete backup whose age is within [min_age_h, max_age_h]."""
    in_band = backups_in_band(stems_with_ts, now, min_age_h, max_age_h)
    return in_band[0] if in_band else None


def backups_in_band(
    stems_with_ts: list[tuple[str, datetime]],
    now: datetime,
    min_age_h: float,
    max_age_h: float,
) -> list[tuple[str, datetime]]:
    """Every backup in the age band, newest first."""
    out = []
    for stem, ts in stems_with_ts:  # newest first
        age = (now - ts).total_seconds() / 3600
        if min_age_h <= age <= max_age_h:
            out.append((stem, ts))
    return out


def _aware(value: Any) -> datetime:
    dt = datetime.fromisoformat(str(value))
    return dt if dt.tzinfo else dt.replace(tzinfo=UTC)


def restore_point(manifest: Mapping[str, Any]) -> tuple[datetime, bool]:
    """(instant to restore to, whether it is the recorded snapshot instant).

    Manifests written since Sprint 909 carry ``snapshot_at``: the server clock
    read inside the snapshot's transaction right after it was exported. The
    restore goes to the next whole second (the Neon API takes seconds), so a
    commit could only slip in during that sub-second gap. Older manifests only
    have ``created_at``, taken *before* connecting; their restore point is a
    guess, so a row-count difference on them is not evidence of a bad restore.
    """
    snap = manifest.get("snapshot_at")
    if snap:
        at = _aware(snap)
        if at.microsecond:
            at = at.replace(microsecond=0) + timedelta(seconds=1)
        return at, True
    return _aware(manifest["created_at"]) + timedelta(
        seconds=SNAPSHOT_OFFSET_SECONDS
    ), False


def branch_url(source_url: str, host: str) -> str:
    """The backup role's URL with the host swapped for the branch endpoint's."""
    p = urlparse(source_url)
    userinfo, _, hostport = p.netloc.rpartition("@")
    port = ""
    if ":" in hostport:
        port = ":" + hostport.rsplit(":", 1)[1]
    netloc = f"{userinfo}@{host}{port}" if userinfo else f"{host}{port}"
    return urlunparse(p._replace(netloc=netloc))


def branch_name(now: datetime) -> str:
    return f"{BRANCH_PREFIX}{now:%Y%m%dT%H%M%SZ}"


# ---------------------------------------------------------------------------
# Orchestration
# ---------------------------------------------------------------------------


def _connect_and_catalog(url: str, attempts: int = 6, wait: float = 10) -> dict:
    import psycopg2  # type: ignore[import-untyped]

    last: Exception | None = None
    for _ in range(attempts):
        try:
            conn = psycopg2.connect(
                url, connect_timeout=20, application_name="paciolus-pitr-drill"
            )
        except psycopg2.OperationalError as exc:  # compute still waking up
            last = exc
            time.sleep(wait)
            continue
        try:
            conn.set_session(readonly=True)
            return collect_catalog(conn.cursor())
        finally:
            conn.rollback()
            conn.close()
    raise ConnectionError(
        f"could not connect to the PITR branch: {type(last).__name__}"
    )


def run_drill(
    env: Mapping[str, str],
    args: argparse.Namespace,
    *,
    neon: Neon | None = None,
    r2_factory: Callable[[Mapping[str, str]], Any] = make_r2_client,
    catalog_fn: Callable[[str], dict] = _connect_and_catalog,
    now: datetime | None = None,
) -> tuple[list[Check], dict]:
    """Never raises: a crash at any step is a FAIL check, and the checks and
    context gathered so far (including a failed branch deletion) are kept."""
    now = now or datetime.now(UTC)
    context: dict[str, Any] = {}
    checks: list[Check] = []
    try:
        _drill(env, args, neon, r2_factory, catalog_fn, now, checks, context)
    except Exception as exc:  # noqa: BLE001 — a crash is a FAIL, never a pass
        checks.append(Check("drill", FAIL, f"{type(exc).__name__}: {exc}"))
    return checks, context


def _choose(client: Any, bucket: str, args: argparse.Namespace, now: datetime):
    """Newest in-band backup that records its snapshot instant; else the newest in band."""
    backups = [
        b
        for b in group_backups(list_objects(client, bucket, args.prefix))
        if b.complete
    ]
    in_band = backups_in_band(
        [(b.stem, b.ts) for b in backups], now, args.min_age_hours, args.max_age_hours
    )
    first = None
    for stem, _ in in_band:
        manifest = read_manifest(client, bucket, stem)
        if manifest.get("snapshot_at"):
            return stem, manifest
        first = first or (stem, manifest)
    return first


def _drill(
    env, args, neon, r2_factory, catalog_fn, now, checks: list[Check], context: dict
) -> None:
    client = r2_factory(env)
    bucket = env["R2_BACKUPS_BUCKET"].strip()
    chosen = _choose(client, bucket, args, now)
    if chosen is None:
        checks.append(
            Check(
                "backup_selected",
                FAIL,
                f"no complete R2 backup {args.min_age_hours}–{args.max_age_hours}h old",
            )
        )
        return
    stem, manifest = chosen
    at, exact = restore_point(manifest)
    context.update(
        {
            "Backup compared": stem,
            "Restore point (UTC)": at.strftime("%Y-%m-%d %H:%M:%S")
            + (
                " — recorded snapshot instant"
                if exact
                else " — estimated (manifest predates snapshot_at)"
            ),
            "Restore point age": f"{(now - at).total_seconds() / 3600:.1f} h",
        }
    )
    checks.append(
        Check("backup_selected", PASS, f"{stem} ({manifest.get('table_count')} tables)")
    )

    neon = neon or Neon(env["NEON_API_KEY"].strip(), env["NEON_PROJECT_ID"].strip())
    # A drill that crashed last month must not leave a billable branch behind.
    for stale in neon.stale_drill_branches():
        neon.delete_branch(stale["id"])
        context.setdefault("Stale drill branches removed", []).append(stale.get("name"))

    parent = neon.default_branch()
    started = time.monotonic()
    branch, endpoint = neon.create_pitr_branch(parent["id"], at, branch_name(now))
    context["Branch"] = f"{branch.get('name')} (from '{parent.get('name')}')"
    try:
        neon.wait_ready(branch["id"], endpoint["id"])
        checks.append(
            Check(
                "pitr_branch_ready", PASS, f"ready in {time.monotonic() - started:.0f}s"
            )
        )
        observed = catalog_fn(
            branch_url(env["NEON_BACKUP_DATABASE_URL"].strip(), endpoint["host"])
        )
        compared = compare_restore(manifest, observed)
        if not exact:
            # Without the recorded instant a write in the guessed gap shows up
            # as a count difference on a healthy restore: say so, never PASS
            # or FAIL on it. Tables, schema and revision stay strict.
            compared = [
                Check(
                    c.name,
                    UNVERIFIED,
                    c.detail
                    + " — restore point estimated; re-run once a backup records snapshot_at",
                )
                if c.name == "row_counts" and c.status == FAIL
                else c
                for c in compared
            ]
        checks.extend(compared)
        context["Rows on restored branch"] = f"{sum(observed['tables'].values()):,}"
    finally:
        try:
            neon.delete_branch(branch["id"])
            checks.append(Check("branch_deleted", PASS, str(branch.get("name"))))
        except Exception as exc:  # noqa: BLE001 — reported, and next run removes it
            checks.append(
                Check(
                    "branch_deleted",
                    FAIL,
                    f"{branch.get('name')}: {exc} — delete it in the Neon console",
                )
            )


def main(argv: list[str] | None = None) -> int:
    utf8_stdio()
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--prefix", default=DEFAULT_PREFIX)
    ap.add_argument("--min-age-hours", type=float, default=24.0)
    ap.add_argument("--max-age-hours", type=float, default=120.0)
    ap.add_argument("--report", help="write a markdown report here")
    args = ap.parse_args(argv)

    title = "Neon point-in-time restore drill"
    missing = missing_env(REQUIRED_ENV)
    if missing:
        msg = unverified_message(missing)
        print(f"::error::{msg}")
        checks = [Check("secrets", UNVERIFIED, msg)]
        context: dict = {}
    else:
        checks, context = run_drill(os.environ, args)

    verdict = overall_verdict(c.status for c in checks)
    report = render_report(title, checks, context)
    print(report)
    if args.report:
        Path(args.report).write_text(report, encoding="utf-8")
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as fh:
            fh.write(report + "\n")
    write_github_output({"verdict": verdict, "missing": ",".join(missing)})
    return EXIT_CODES[verdict]


if __name__ == "__main__":
    sys.exit(main())
