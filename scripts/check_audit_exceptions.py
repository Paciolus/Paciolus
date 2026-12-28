#!/usr/bin/env python3
"""Every dependency-audit exception must say what it is, why, who owns it and when it is reviewed.

Sprint 1052 (pre-launch order 28, item 26D). An exception for CVE-2026-3219 in pip stayed in
dependency-compliance.yml seven months past its own review date (2026-05-22), after pip 26.1 had
fixed it. Nothing failed, so nobody looked.

For each ``--ignore-vuln <ID>`` in a workflow ``run:`` line, the comments of the same step must hold an
entry for that ID: the comment lines from the first one naming the ID through the next one containing
``Revisit:``. The entry must have

- an advisory identifier: the ignored ID itself, in CVE, GHSA or PYSEC form;
- a reason: some explanation besides the identifier, owner and date;
- ``Owner: <name>``;
- ``Revisit: YYYY-MM-DD`` on or after today (UTC).

Usage: check_audit_exceptions.py [--workflows DIR] [--today YYYY-MM-DD]
Exit 0 when every exception passes, 1 when any fails (each problem is printed), 2 on bad usage.
"""

from __future__ import annotations

import argparse
import datetime as dt
import re
import sys
from pathlib import Path

ADVISORY_ID = re.compile(r"^(CVE-\d{4}-\d{4,}|GHSA(-[23456789cfghjmpqrvwx]{4}){3}|PYSEC-\d{4}-\d+)$")
IGNORE_FLAG = re.compile(r"--ignore-vuln(?:=|\s+)(\S+)")
STEP_START = re.compile(r"^\s*-\s+(name|uses|run|id):")
OWNER = re.compile(r"Owner:\s*([A-Za-z0-9][\w .@-]*?)\s*(?:\.|$)")
REVISIT = re.compile(r"Revisit:\s*(\d{4}-\d{2}-\d{2})")
MIN_REASON_CHARS = 40

REPO_ROOT = Path(__file__).resolve().parent.parent


def _step_comments(lines: list[str], run_index: int) -> list[str]:
    """Comment text of the step that contains line ``run_index``, in order."""
    start = run_index
    while start > 0 and not STEP_START.match(lines[start]):
        start -= 1
    comments = []
    for line in lines[start : run_index + 1]:
        stripped = line.strip()
        if stripped.startswith("#"):
            comments.append(stripped.lstrip("#").strip())
    return comments


def _entry_for(advisory: str, comments: list[str]) -> list[str] | None:
    for i, text in enumerate(comments):
        if advisory in text:
            for j in range(i, len(comments)):
                if "Revisit:" in comments[j]:
                    return comments[i : j + 1]
            return comments[i:]
    return None


def check_text(text: str, source: str, today: dt.date) -> list[str]:
    problems: list[str] = []
    lines = text.splitlines()
    for index, line in enumerate(lines):
        if line.strip().startswith("#"):
            continue
        for advisory in IGNORE_FLAG.findall(line):
            where = f"{source}:{index + 1}: --ignore-vuln {advisory}"
            if not ADVISORY_ID.match(advisory):
                problems.append(f"{where}: not a CVE, GHSA or PYSEC advisory identifier")
            entry = _entry_for(advisory, _step_comments(lines, index))
            if entry is None:
                problems.append(f"{where}: no comment in this step names the advisory")
                continue
            joined = " ".join(entry)
            owner = OWNER.search(joined)
            revisit = REVISIT.search(joined)
            if not owner:
                problems.append(f"{where}: no 'Owner: <name>'")
            if not revisit:
                problems.append(f"{where}: no 'Revisit: YYYY-MM-DD'")
            else:
                try:
                    due = dt.date.fromisoformat(revisit.group(1))
                except ValueError:
                    problems.append(f"{where}: review date {revisit.group(1)} is not a real date")
                else:
                    if due < today:
                        problems.append(f"{where}: review date {due} has passed (today {today})")
            reason = joined.replace(advisory, " ")
            reason = re.sub(r"(CVE-\d{4}-\d+|GHSA(-\w{4}){3}|PYSEC-\d{4}-\d+)", " ", reason)
            reason = OWNER.sub(" ", reason)
            reason = REVISIT.sub(" ", reason)
            if len(re.sub(r"[\W_]+", "", reason)) < MIN_REASON_CHARS:
                problems.append(f"{where}: no reason given")
    return problems


def check_workflows(workflows: Path, today: dt.date) -> tuple[int, list[str]]:
    count = 0
    problems: list[str] = []
    for path in sorted(list(workflows.glob("*.yml")) + list(workflows.glob("*.yaml"))):
        text = path.read_text(encoding="utf-8")
        count += sum(len(IGNORE_FLAG.findall(line)) for line in text.splitlines() if not line.strip().startswith("#"))
        try:
            source = str(path.relative_to(REPO_ROOT))
        except ValueError:
            source = str(path)
        problems.extend(check_text(text, source, today))
    return count, problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--workflows", type=Path, default=REPO_ROOT / ".github" / "workflows")
    parser.add_argument("--today", type=dt.date.fromisoformat, default=dt.datetime.now(dt.timezone.utc).date())
    args = parser.parse_args(argv)
    if not args.workflows.is_dir():
        print(f"check_audit_exceptions: no workflow directory at {args.workflows}", file=sys.stderr)
        return 2
    count, problems = check_workflows(args.workflows, args.today)
    for problem in problems:
        print(problem)
    if problems:
        print(f"{len(problems)} problem(s) in {count} audit exception(s).")
        return 1
    print(f"{count} audit exception(s), each with an advisory, a reason, an owner and a future review date.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
