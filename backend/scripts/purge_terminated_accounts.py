"""Run the scheduled deletion of terminated accounts once (Sprint 1062).

The hourly scheduler job (``cleanup_scheduler._job_account_deletion``) erases
every account terminated at least 29.5 days ago through
``services.account_erasure.erase_account``. This script runs the same function
once, for the account-deletion runbook (docs/runbooks/account-deletion.md).

Usage (from backend/):
    # Dry run (default): checks each due account, deletes nothing, calls
    # neither R2 nor Stripe, prints counts.
    python scripts/purge_terminated_accounts.py

    # Erase the due accounts (asks for confirmation unless --yes):
    python scripts/purge_terminated_accounts.py --apply

Prints counts and error codes only, never an email, name or user ID. Use
``GET /internal/admin/terminations`` to see which accounts are due.

Environment:
    Reads ``DATABASE_URL`` (and R2/S3/Stripe settings for --apply) from the
    same .env as the app.

Exit codes:
    0 — the run finished and no erasure failed
    1 — precondition failure (database module could not be imported)
    2 — aborted at the confirmation prompt
    3 — the run finished but at least one account was refused or failed,
        or an account is past its 30-day deadline
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

_BACKEND = Path(__file__).resolve().parent.parent
if str(_BACKEND) not in sys.path:
    sys.path.insert(0, str(_BACKEND))


def _parse(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Erase terminated accounts that are due (dry run by default).")
    parser.add_argument("--apply", action="store_true", help="Erase the due accounts. Without it, a dry run.")
    parser.add_argument("--yes", action="store_true", help="Skip the confirmation prompt with --apply.")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None, *, session_factory=None) -> int:
    args = _parse(argv)
    mode = "on" if args.apply else "dry_run"
    if args.apply and not args.yes:
        answer = input("Erase every terminated account that is due? This cannot be undone. [y/N] ")
        if answer.strip().lower() != "y":
            print("Aborted.")
            return 2

    if session_factory is None:
        try:
            from database import SessionLocal
        except Exception as exc:  # noqa: BLE001 — report and exit
            print(f"ERROR: could not import database module: {type(exc).__name__}", file=sys.stderr)
            return 1
        session_factory = SessionLocal

    from cleanup_scheduler import purge_terminated_accounts

    db = session_factory()
    try:
        run = purge_terminated_accounts(db, mode=mode)
    finally:
        db.close()

    codes = ", ".join(f"{code}: {n}" for code, n in sorted(run.errors.items())) or "none"
    print(f"Mode: {run.mode}")
    print(f"Due (terminated 29.5+ days ago): {run.due}")
    if mode == "dry_run":
        print(f"Would erase: {run.would_erase}")
    else:
        print(f"Erased: {run.erased}")
    print(f"Refused or failed: {run.failed} ({codes})")
    print(f"Past the 30-day deadline: {run.overdue}")
    print(f"Oldest terminated account still present: {run.oldest_seconds / 86400:.1f} days")
    if run.budget_exhausted:
        print("Stopped at the time budget; run again for the rest.")
    return 3 if run.failed or run.overdue else 0


if __name__ == "__main__":
    sys.exit(main())
