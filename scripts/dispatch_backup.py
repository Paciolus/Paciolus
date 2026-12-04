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

DEFAULT_REPO = "Paciolus/Paciolus"
DEFAULT_WORKFLOW = "backup-pg-dump.yml"
DEFAULT_REF = "main"
API = "https://api.github.com"


def build_request(token: str, repo: str, workflow: str, ref: str) -> urllib.request.Request:
    body = json.dumps({"ref": ref, "inputs": {"gate": "true"}}).encode()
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


def dispatch(
    env: dict[str, str] | None = None,
    opener: Callable[..., object] = urllib.request.urlopen,
) -> tuple[int, str]:
    env = dict(os.environ) if env is None else env
    token = (env.get("GITHUB_DISPATCH_TOKEN") or "").strip()
    repo = env.get("GITHUB_REPOSITORY") or DEFAULT_REPO
    workflow = env.get("BACKUP_WORKFLOW") or DEFAULT_WORKFLOW
    ref = env.get("BACKUP_REF") or DEFAULT_REF
    target = f"{repo} {workflow}@{ref}"
    if not token:
        return 2, f"UNVERIFIED — GITHUB_DISPATCH_TOKEN is not set; {target} was not dispatched"
    req = build_request(token, repo, workflow, ref)
    try:
        resp = opener(req, timeout=30)
        status = getattr(resp, "status", None) or resp.getcode()  # type: ignore[attr-defined]
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", "replace")[:300]
        hint = {
            401: "token invalid or expired — create a new one (docs/runbooks/backup-restore.md §2)",
            403: "token lacks Actions: write on this repository",
            404: "repository or workflow not found, or the token cannot see the repository",
            422: "workflow rejected the inputs or the ref (is `gate` defined on main?)",
        }.get(exc.code, "unexpected answer")
        return 1, f"FAIL — GitHub answered {exc.code} for {target}: {hint}. {detail}"
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        return 1, f"FAIL — could not reach GitHub for {target}: {exc}"
    if status not in (200, 204):
        return 1, f"FAIL — GitHub answered {status} for {target}"
    return 0, f"PASS — dispatched {target} with gate=true"


def main() -> int:
    code, message = dispatch()
    print(message)
    return code


if __name__ == "__main__":
    sys.exit(main())
