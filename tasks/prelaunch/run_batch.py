"""Run pre-launch fix prompts unattended, one fresh Claude Code session per prompt.

Each prompt in MANIFEST.md runs as its own headless session (claude -p), in order.
The batch stops at the first prompt that does not end with a report whose first
line is "STATUS: done", and at any row whose Run cell is not "batch".

    python tasks/prelaunch/run_batch.py --list
    python tasks/prelaunch/run_batch.py --check
    python tasks/prelaunch/run_batch.py --from 1 --to 12
    python tasks/prelaunch/run_batch.py 15 16 18
    python tasks/prelaunch/run_batch.py --from 1 --to 12 --dry-run

Nothing is pushed. Read the reports in tasks/prelaunch/reports, then push yourself.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import shutil
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
MANIFEST = HERE / "MANIFEST.md"
REPORTS = HERE / "reports"
LOGS = HERE / "logs"

# --permission-prompts was added in this Claude Code version.
MIN_VERSION = (2, 1, 259)

EXIT_OK = 0
EXIT_RUN_STOPPED = 1
EXIT_NEEDS_OWNER = 2
EXIT_ENVIRONMENT = 3


@dataclass
class Row:
    order: int
    prompt: str
    file: str
    run: str
    after: list[int] = field(default_factory=list)
    needs: str = ""

    @property
    def report_path(self) -> Path | None:
        if not self.file:
            return None
        return REPORTS / (Path(self.file).stem + ".md")


def parse_after(cell: str) -> list[int]:
    orders: list[int] = []
    for part in cell.split(","):
        part = part.strip()
        if not part:
            continue
        match = re.fullmatch(r"(\d+)\s*-\s*(\d+)", part)
        if match:
            orders.extend(range(int(match.group(1)), int(match.group(2)) + 1))
        elif part.isdigit():
            orders.append(int(part))
        else:
            raise ValueError(f"MANIFEST.md: can't read After value {part!r}")
    return orders


def load_rows() -> list[Row]:
    rows: list[Row] = []
    for line in MANIFEST.read_text(encoding="utf-8").splitlines():
        if not re.match(r"^\|\s*\d+\s*\|", line):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) < 6:
            raise ValueError(f"MANIFEST.md: row has too few cells: {line}")
        rows.append(
            Row(
                order=int(cells[0]),
                prompt=cells[1],
                file=cells[2],
                run=cells[3].lower(),
                after=parse_after(cells[4]),
                needs=cells[5],
            )
        )
    if not rows:
        raise ValueError("MANIFEST.md: no rows found")
    return rows


def report_status(row: Row) -> str | None:
    """Return the report's status word in lower case, or None if there is no report."""
    path = row.report_path
    if path is None or not path.is_file():
        return None
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        if line.strip():
            match = re.match(r"^\s*STATUS:\s*([A-Za-z-]+)", line)
            return match.group(1).lower() if match else "unreadable"
    return "unreadable"


def report_section(row: Row, heading: str) -> str:
    path = row.report_path
    if path is None or not path.is_file():
        return ""
    out: list[str] = []
    inside = False
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        if line.startswith("## "):
            inside = line[3:].strip().lower() == heading.lower()
            continue
        if inside:
            out.append(line)
    return "\n".join(out).strip()


def git(*args: str) -> tuple[int, str]:
    proc = subprocess.run(
        ["git", *args], cwd=REPO, capture_output=True, text=True, encoding="utf-8", errors="replace", check=False
    )
    return proc.returncode, proc.stdout.strip()


def tree_is_clean() -> bool:
    code, out = git("status", "--porcelain")
    return code == 0 and out == ""


def head() -> str:
    return git("rev-parse", "HEAD")[1]


def upstream() -> str | None:
    code, out = git("rev-parse", "--verify", "--quiet", "@{u}")
    return out if code == 0 and out else None


def find_claude() -> str | None:
    return shutil.which("claude")


def claude_version(exe: str) -> tuple[int, int, int] | None:
    try:
        proc = subprocess.run(
            [exe, "--version"], capture_output=True, text=True, timeout=60, stdin=subprocess.DEVNULL, check=False
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    match = re.search(r"(\d+)\.(\d+)\.(\d+)", proc.stdout or "")
    if not match:
        return None
    return int(match.group(1)), int(match.group(2)), int(match.group(3))


def build_command(exe: str, row: Row, args: argparse.Namespace) -> list[str]:
    prompt = (
        f"Read tasks/prelaunch/RUNNER.md and follow it exactly for order {row.order}. "
        "This is an unattended batch run and nobody can answer questions. "
        "Where the prompt says to stop or ask, write the report as RUNNER.md describes and end."
    )
    cmd = [
        exe,
        "-p",
        prompt,
        "--permission-mode",
        args.permission_mode,
        "--permission-prompts",
        "none",
        "--disallowedTools",
        "Bash(git push *)",
        "--output-format",
        "json",
    ]
    if args.model:
        cmd += ["--model", args.model]
    for extra in args.claude_arg or []:
        cmd.append(extra)
    return cmd


def show_list(rows: list[Row]) -> None:
    print(f"{'Order':>5}  {'Run':<8} {'Status':<12} Prompt")
    for row in rows:
        status = report_status(row) or ("-" if row.file else "not written")
        print(f"{row.order:>5}  {row.run:<8} {status:<12} {row.prompt}")


def check(rows: list[Row]) -> int:
    problems = 0
    code, top = git("rev-parse", "--show-toplevel")
    if code != 0:
        print("PROBLEM: this folder is not inside a Git repository.")
        problems += 1
    elif Path(top).resolve() != REPO.resolve():
        print(f"PROBLEM: expected the repository root at {REPO}, Git reports {top}.")
        problems += 1
    for row in rows:
        if row.run not in ("batch", "you", "waiting"):
            print(f"PROBLEM: order {row.order} has Run value {row.run!r}.")
            problems += 1
        if row.run != "waiting" and not (HERE / row.file).is_file():
            print(f"PROBLEM: order {row.order} names a missing file: {row.file!r}.")
            problems += 1
    orders = [row.order for row in rows]
    if len(set(orders)) != len(orders):
        print("PROBLEM: MANIFEST.md has a duplicate order number.")
        problems += 1
    exe = find_claude()
    if not exe:
        print("PROBLEM: the claude command was not found on PATH.")
        problems += 1
    else:
        version = claude_version(exe)
        if version is None:
            print(f"Note: found {exe} but could not read its version.")
        elif version < MIN_VERSION:
            wanted = ".".join(str(n) for n in MIN_VERSION)
            found = ".".join(str(n) for n in version)
            print(f"PROBLEM: Claude Code {found} is older than {wanted}, which batch runs need. Run: claude update")
            problems += 1
        else:
            print(f"Claude Code {'.'.join(str(n) for n in version)} at {exe}")
    written = sum(1 for row in rows if row.file)
    print(f"{len(rows)} rows, {written} with a prompt file, {problems} problem(s).")
    return EXIT_OK if problems == 0 else EXIT_ENVIRONMENT


def select(rows: list[Row], args: argparse.Namespace) -> list[Row]:
    by_order = {row.order: row for row in rows}
    if args.orders:
        missing = [o for o in args.orders if o not in by_order]
        if missing:
            raise ValueError(f"no such order in MANIFEST.md: {missing}")
        return [by_order[o] for o in args.orders]
    first = args.from_order if args.from_order is not None else min(by_order)
    last = args.to_order if args.to_order is not None else max(by_order)
    return [row for row in rows if first <= row.order <= last]


def run_one(exe: str, row: Row, args: argparse.Namespace) -> int:
    """Run one prompt. Return an exit code; EXIT_OK means it ended with STATUS: done."""
    if not tree_is_clean():
        print("STOP: the working tree has uncommitted changes. Commit or remove them, then run again.")
        return EXIT_RUN_STOPPED

    cmd = build_command(exe, row, args)
    head_before = head()
    upstream_before = upstream()
    started = dt.datetime.now().astimezone()
    stamp = started.strftime("%Y%m%d-%H%M%S")
    log_path = LOGS / f"{row.order:02d}-{stamp}.json"
    print(f"\n=== Order {row.order}: {row.prompt}")
    print(f"    started {started:%Y-%m-%d %H:%M}; this can run for a long time with no output")

    try:
        proc = subprocess.run(
            cmd,
            cwd=REPO,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=args.timeout_minutes * 60 if args.timeout_minutes else None,
            check=False,
        )
    except subprocess.TimeoutExpired:
        print(f"STOP: order {row.order} passed the {args.timeout_minutes}-minute limit and was ended.")
        return EXIT_RUN_STOPPED
    except OSError as exc:
        print(f"STOP: could not start Claude Code: {exc}")
        return EXIT_ENVIRONMENT

    LOGS.mkdir(exist_ok=True)
    log_path.write_text(proc.stdout or "", encoding="utf-8")
    minutes = (dt.datetime.now().astimezone() - started).total_seconds() / 60

    session_id = ""
    is_error = False
    cost = None
    result_text = ""
    try:
        payload = json.loads(proc.stdout or "")
        if isinstance(payload, dict):
            session_id = str(payload.get("session_id") or "")
            is_error = bool(payload.get("is_error"))
            cost = payload.get("total_cost_usd")
            result_text = str(payload.get("result") or "")
    except json.JSONDecodeError:
        is_error = True
        result_text = (proc.stdout or "").strip()

    summary = f"    finished in {minutes:.0f} min, exit code {proc.returncode}"
    if isinstance(cost, (int, float)):
        summary += f", estimated cost ${cost:.2f}"
    print(summary)
    print(f"    session log: {log_path}")

    resume = f"claude --resume {session_id}" if session_id else "claude --continue"

    upstream_after = upstream()
    if upstream_before != upstream_after:
        if upstream_after and git("merge-base", "--is-ancestor", upstream_after, "HEAD")[0] == 0:
            print("STOP: commits from this machine reached the remote during this run. Something was pushed.")
        else:
            print("STOP: the remote branch changed during this run and has commits this branch lacks.")
        print("      Check the remote before you do anything else.")
        return EXIT_RUN_STOPPED

    if proc.returncode != 0 or is_error:
        print(f"STOP: Claude Code reported an error for order {row.order}.")
        if result_text:
            print("      " + result_text[-600:].replace("\n", "\n      "))
        print(f"      To pick the session up yourself: {resume}")
        return EXIT_RUN_STOPPED

    status = report_status(row)
    if status == "done":
        if not tree_is_clean():
            print(f"STOP: order {row.order} reported done but left uncommitted changes.")
            print(f"      To pick the session up yourself: {resume}")
            return EXIT_RUN_STOPPED
        commits = git("rev-list", "--count", f"{head_before}..HEAD")[1] or "0"
        print(f"    STATUS: done, {commits} commit(s). Report: {row.report_path}")
        return EXIT_OK

    if status is None:
        print(f"STOP: order {row.order} ended without writing a report.")
    else:
        print(f"STOP: order {row.order} ended with STATUS: {status}. Report: {row.report_path}")
        needs = report_section(row, "Needs the owner")
        if needs:
            print("      Needs the owner:")
            print("      " + needs.replace("\n", "\n      "))
    print(f"      To answer in the same session: {resume}")
    return EXIT_NEEDS_OWNER if status == "needs-owner" else EXIT_RUN_STOPPED


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Run pre-launch prompts unattended, one fresh Claude Code session each."
    )
    parser.add_argument("orders", nargs="*", type=int, help="run exactly these orders, in the sequence given")
    parser.add_argument("--from", dest="from_order", type=int, help="first order of a range")
    parser.add_argument("--to", dest="to_order", type=int, help="last order of a range")
    parser.add_argument("--list", action="store_true", help="show every row and its status, then exit")
    parser.add_argument("--check", action="store_true", help="check the folder and the claude command, then exit")
    parser.add_argument("--dry-run", action="store_true", help="show what would run without running it")
    parser.add_argument("--ignore-order", action="store_true", help="don't enforce the After column")
    parser.add_argument("--permission-mode", default="auto", help="Claude Code permission mode (default: auto)")
    parser.add_argument("--model", help="model alias or name to pass to Claude Code")
    parser.add_argument("--timeout-minutes", type=int, help="end a single prompt after this many minutes")
    parser.add_argument(
        "--claude-arg",
        action="append",
        help="extra argument for claude, written as --claude-arg=--flag; repeat for more",
    )
    args = parser.parse_args(argv)

    try:
        rows = load_rows()
    except (OSError, ValueError) as exc:
        print(f"PROBLEM: {exc}")
        return EXIT_ENVIRONMENT

    if args.list:
        show_list(rows)
        return EXIT_OK
    if args.check:
        return check(rows)
    if args.orders and (args.from_order is not None or args.to_order is not None):
        print("PROBLEM: give either a list of orders or --from/--to, not both.")
        return EXIT_ENVIRONMENT

    try:
        chosen = select(rows, args)
    except ValueError as exc:
        print(f"PROBLEM: {exc}")
        return EXIT_ENVIRONMENT

    exe = find_claude()
    if not exe and not args.dry_run:
        print("PROBLEM: the claude command was not found on PATH.")
        return EXIT_ENVIRONMENT

    by_order = {row.order: row for row in rows}
    ran = 0
    would_be_done = set()  # dry run only: orders an earlier step of this run would finish
    for row in chosen:
        status = report_status(row)
        if status == "done":
            print(f"Order {row.order}: already done, skipped.")
            continue
        if row.run == "waiting":
            print(f"Order {row.order}: not written yet, skipped. ({row.needs})")
            continue
        if row.run != "batch":
            print(f"\nSTOP before order {row.order}: {row.prompt}")
            print(f"      It needs you first: {row.needs}")
            print(f"      Run it yourself with /prelaunch-next {row.order}, or set its Run cell to batch.")
            return EXIT_NEEDS_OWNER
        if status is not None:
            print(f"\nSTOP before order {row.order}: its last run ended with STATUS: {status}.")
            print(f"      Read {row.report_path}, settle it in Claude Code, then run again.")
            return EXIT_NEEDS_OWNER
        if not args.ignore_order:
            unmet = [
                o
                for o in row.after
                if o in by_order and o not in would_be_done and report_status(by_order[o]) != "done"
            ]
            if unmet:
                print(f"\nSTOP before order {row.order}: {row.prompt}")
                print(f"      These orders must be done first: {', '.join(str(o) for o in unmet)}")
                return EXIT_NEEDS_OWNER
        if args.dry_run:
            cmd = build_command(exe or "claude", row, args)
            print(f"Order {row.order}: would run\n    " + " ".join(json.dumps(part) for part in cmd))
            would_be_done.add(row.order)
            continue
        code = run_one(exe or "claude", row, args)
        if code != EXIT_OK:
            return code
        ran += 1

    if args.dry_run:
        print("\nDry run only. Nothing was started.")
    else:
        print(f"\nBatch finished: {ran} prompt(s) run and done. Nothing was pushed.")
        print(f"Read the reports in {REPORTS}, then push when you are satisfied.")
    return EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
