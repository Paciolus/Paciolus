#!/usr/bin/env python3
"""Sprint 913: start the daily backup from outside GitHub's scheduler.

GitHub's cron started the backup workflow 10-21 hours late through late November
2026 and on 2026-12-03 started none of its four slots (Sprint 911). This script
is run by a Render cron job (`paciolus-backup-trigger`) and asks GitHub to run
`backup-pg-dump.yml` now, through the workflow_dispatch API, with `gate=true`:
the run takes a backup only if the newest complete one is 20 h old or more, so
the Render trigger and any GitHub slot that does fire never back up twice.

Standard library only (the Render cron image installs nothing).

Environment:
  GITHUB_DISPATCH_TOKEN   fine-grained token, repository Paciolus/Paciolus only,
                          permission "Actions: Read and write". Never printed.
  GITHUB_REPOSITORY       optional, default Paciolus/Paciolus
  BACKUP_WORKFLOW         optional, default backup-pg-dump.yml
  BACKUP_REF              optional, default main

Sprint 975: on the days the tax-figure check is scheduled (Mondays Oct–Jan,
the 1st of Feb–Sep — the same days as tax-tables-fetch.yml's cron), the same
run also dispatches `tax-tables-fetch.yml` — from the first slot of the day only
(before 06:00 UTC; the job fires four times a day) — so the check no longer depends on
GitHub's late scheduler either. A GitHub slot that does fire runs it again;
the check only reads sources, so a second run is harmless.

Every run also dispatches `uptime-check.yml`, whose own GitHub schedule is just as
unreliable. It is the outside alarm for the hourly account deletion job, so this
keeps the gap between two checks at about six hours at most.

Exit codes: 0 dispatched; 1 GitHub refused or could not be reached;
2 token missing (nothing was dispatched). Render marks a non-zero run failed.
"""

from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.request
from collections.abc import Callable
from datetime import UTC, date, datetime

DEFAULT_REPO = "Paciolus/Paciolus"
DEFAULT_WORKFLOW = "backup-pg-dump.yml"
DEFAULT_REF = "main"
TAX_CHECK_WORKFLOW = "tax-tables-fetch.yml"
UPTIME_CHECK_WORKFLOW = "uptime-check.yml"
API = "https://api.github.com"


def build_request(
    token: str, repo: str, workflow: str, ref: str, inputs: dict[str, str] | None = None
) -> urllib.request.Request:
    body = json.dumps({"ref": ref, "inputs": {"gate": "true"} if inputs is None else inputs}).encode()
    return urllib.request.Request(
        f"{API}/repos/{repo}/actions/workflows/{workflow}/dispatches",
        data=body,
        method="POST",
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "paciolus-backup-trigger",
            "Content-Type": "application/json",
        },
    )


def tax_check_due(today: date) -> bool:
    """The days tax-tables-fetch.yml's cron names: Mondays Oct–Jan, the 1st of Feb–Sep."""
    if today.month in (10, 11, 12, 1):
        return today.weekday() == 0
    return today.day == 1


def dispatch(
    env: dict[str, str] | None = None,
    opener: Callable[..., object] = urllib.request.urlopen,
    workflow: str | None = None,
    inputs: dict[str, str] | None = None,
) -> tuple[int, str]:
    env = dict(os.environ) if env is None else env
    token = (env.get("GITHUB_DISPATCH_TOKEN") or "").strip()
    repo = env.get("GITHUB_REPOSITORY") or DEFAULT_REPO
    workflow = workflow or env.get("BACKUP_WORKFLOW") or DEFAULT_WORKFLOW
    ref = env.get("BACKUP_REF") or DEFAULT_REF
    target = f"{repo} {workflow}@{ref}"
    if not token:
        return 2, f"UNVERIFIED — GITHUB_DISPATCH_TOKEN is not set; {target} was not dispatched"
    req = build_request(token, repo, workflow, ref, inputs)
    try:
        resp = opener(req, timeout=30)
        status = getattr(resp, "status", None) or resp.getcode()  # type: ignore[attr-defined]
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", "replace")[:300]
        hint = {
            401: "token invalid or expired — create a new one (docs/runbooks/backup-restore.md §2)",
            403: "token lacks Actions: write on this repository",
            404: "repository or workflow not found, or the token cannot see the repository",
            422: "workflow rejected the inputs or the ref (is `gate` defined on main?), or the workflow is disabled",
        }.get(exc.code, "unexpected answer")
        return 1, f"FAIL — GitHub answered {exc.code} for {target}: {hint}. {detail}"
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        return 1, f"FAIL — could not reach GitHub for {target}: {exc}"
    if status not in (200, 204):
        return 1, f"FAIL — GitHub answered {status} for {target}"
    return 0, f"PASS — dispatched {target}" + (" with gate=true" if inputs is None else "")


TAX_CHECK_BEFORE_HOUR_UTC = 6  # the 02:17 slot; the job also fires at 08:17, 14:17, 20:17


def main(
    now: datetime | None = None, env: dict[str, str] | None = None, opener: Callable[..., object] | None = None
) -> int:
    now = now or datetime.now(UTC)
    kwargs = {"opener": opener} if opener else {}
    code, message = dispatch(env, **kwargs)
    print(message)
    uptime_code, uptime_message = dispatch(env, workflow=UPTIME_CHECK_WORKFLOW, inputs={}, **kwargs)
    print(uptime_message)
    code = max(code, uptime_code)
    if tax_check_due(now.date()) and now.hour < TAX_CHECK_BEFORE_HOUR_UTC:
        tax_code, tax_message = dispatch(env, workflow=TAX_CHECK_WORKFLOW, inputs={}, **kwargs)
        print(tax_message)
        code = max(code, tax_code)
    return code


if __name__ == "__main__":
    sys.exit(main())
