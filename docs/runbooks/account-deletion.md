# Account Deletion Runbook — record terminations, check weekly (CO-5)

**Why this exists.** Terms §12.3 and DPA §6 promise that on termination "stored data is deleted within 30 days",
and the Privacy Policy promises to act on emailed deletion requests within 30 days. Self-service deletion
(Settings → Profile → Your Data) is immediate and needs nothing from us.

**The flow since Sprints 1060–1062.** Record a termination with the terminate route (§4) on the day it is decided
or requested. That sets `terminated_at` (the clock start), deactivates the account and ends every session at
once. The hourly `account_deletion` job erases every account whose `terminated_at` is 29.5 days old or more, so
each is gone before day 30. **The job ships in `dry_run`** (`ACCOUNT_DELETION_JOB_MODE`): until the owner switches
it to `on` on Render (`tasks/ceo-actions.md` 6b), it only checks and counts, and **you erase due accounts by hand**
(§4, step "Erase"). Emailed deletion requests are erased at once with the erase route, not terminated.

Every deletion goes through one function, `services.account_erasure.erase_account` — the same code as
self-service. It removes the account and everything it owns, its shared-link files and firm logos in R2, and
cancels its Stripe subscription. Stripe keeps the payment records the law requires.

**What the approval covers.** Erasure hard-deletes rows in the tamper-evident tables (`activity_logs`,
`diagnostic_summaries`, `tool_runs`, `follow_up_items` and their comments). That is approved for the user's own
request (2026-10-24) and for a recorded termination, including one the user didn't ask for, such as a Terms violation
or nonpayment (owner, 2026-12-23/24). The reason: the Terms promise deletion within 30 days of any termination, and the
HMAC chain is per user, so one user's erasure doesn't break another's.

**Clock and backups.**
- Clock start: `terminated_at`, set when the terminate route records the termination. The job erases at 29.5
  days (plus at most one hourly interval); the deadline is 30 days. Self-service and the admin erase route are
  immediate. A cancelled, lapsed, dunned or disputed subscription, an admin force cancel and removal from a firm
  are **not** terminations: the account stays open on Free with no clock.
- R2 backups: a deleted record survives at most **63 days** after the deletion with one healthy backup a day (30
  daily + 3 monthly copies; proven in `tests/test_backup_scripts.py`). From termination that is about **92.5
  days** (29.5 + 63). Neon history adds its own 7-day window (read 2026-12-24). While backups fail, nothing ages
  out and these figures grow by the length of the outage.

## 1. What counts as a termination

| Source | Where you see it | Deadline |
|---|---|---|
| The customer asks to close or delete the account | Email to support@ or privacy@ (needs the A2 mail forwarder; until it exists, nothing arrives) | 30 days from the email |
| We terminate under Terms §12.2 (violation, abuse, unpaid) | Your own decision — write it down the day you make it | 30 days from the decision |
| A Stripe dispute (`charge.dispute.created`) | **Not** a termination by itself: the webhook pauses the plan and drops the account to Free. It becomes one only if you decide to terminate (row above) | — |
| A cancelled or lapsed subscription | **Not** a termination: the account continues on Free | — |
| The email address was never verified | **Not** a termination: the hourly job handles it (§6). Nothing to record | 30 days from sign-up |

## 2. Keep a register — outside the repository

A private note (e.g. in the books Drive folder), one row per case: date received/decided, how (email / our
decision), the account's **user ID**, due date (+30 days), date erased, row count returned. Keep email addresses
out of the register once erased; the user ID and dates are enough. The admin audit log keeps
`ACCOUNT_ERASED` with the erased user ID and row count, so the register and the log can be reconciled.

## 3. Weekly checklist (Monday)

1. Read support@ and privacy@ for closure/deletion requests since last Monday; add each to the register.
   Confirm the request came from the account's own email address before acting (reply to that address if not).
   - A **deletion** request ("delete my data"): erase it now with the erase route (§4).
   - A request to **close** the account, or our own decision to terminate: record it with the terminate route
     (§4) the same day. A `409` means the erasure would be refused on day 30 too; resolve it by hand (§4) and
     record the termination once it is clear.
2. Check the terminations list (`GET /internal/admin/terminations`): every row with its due date. Nothing should be
   past its due date.
3. Check the overdue alarm: Sentry issues from `account_deletion: … overdue=N` or `failed=N` (logged at ERROR),
   the open GitHub issue "Production uptime check FAILING" if there is one (§5, "The outside alarm"), and the gauge
   `paciolus_terminated_account_oldest_seconds` (above 2592000 = past 30 days).
4. While the job is in `dry_run`: erase each listed account by hand before its due date (§4), or run the CLI with
   `--apply` (§4).
5. Record the date and row count; reply to the customer: "Your Paciolus account and its stored data have been
   deleted."

## 4. How to erase one account

You need a **superadmin** account on production. Grant it once, from a shell with production `DATABASE_URL`
(Render → `paciolus-api` → **Shell**): `python scripts/set_superadmin.py --email <your login email>`.

Then, from any terminal (bash; on Windows use Git Bash). The cookie jar holds your session; nothing is printed.

```bash
API=https://paciolus-api.onrender.com          # https://api.paciolus.com after Sprint 868
J=$(mktemp)
read -r -p "Admin email: " EMAIL; read -r -s -p "Password: " PW; echo
# JSON-encode the credentials: a quote or backslash in the password would break hand-built JSON.
EMAIL="$EMAIL" PW="$PW" python -c "import json,os;print(json.dumps({'email':os.environ['EMAIL'],'password':os.environ['PW']}))" \
  | curl -s -c "$J" -X POST "$API/auth/login" -H 'Content-Type: application/json' --data-binary @- \
    -o /dev/null -w 'login %{http_code}\n'
unset PW
CSRF=$(curl -s -b "$J" -c "$J" "$API/auth/csrf" | python -c "import sys,json;print(json.load(sys.stdin)['csrf_token'])")

# Find the user ID (search matches the email):
curl -s -b "$J" "$API/internal/admin/customers/?search=customer@example.com" | python -m json.tool

# Record a termination (reason: customer_request, terms_violation, nonpayment or other).
# Answers {"changed": true, "terminated_at": …, "due_at": …}; a second call changes nothing.
curl -s -b "$J" -X POST "$API/internal/admin/users/<USER_ID>/terminate" -H "X-CSRF-Token: $CSRF" \
  -H 'Content-Type: application/json' -d '{"reason": "customer_request"}'

# Terminations awaiting erasure, with due dates:
curl -s -b "$J" "$API/internal/admin/terminations" | python -m json.tool

# Undo a termination before erasure (reactivates the account):
curl -s -b "$J" -X POST "$API/internal/admin/users/<USER_ID>/reinstate" -H "X-CSRF-Token: $CSRF"

# Erase (answers {"erased": true, "rows": N}):
curl -s -b "$J" -X POST "$API/internal/admin/users/<USER_ID>/erase" -H "X-CSRF-Token: $CSRF"
rm -f "$J"
```

Answers: `404` no such user (already erased?); `409` the account cannot be erased as it stands — the message says
why: it owns an organization that still has other members (transfer or remove them first), it has entries in
an engagement someone else owns (agree with that owner what happens to the entries, then retry), or it is a
superadmin (revoke with `set_superadmin.py --revoke` first); `503` R2 or Stripe
failed. The account itself was not deleted, but read the message: if it says shared links, firm logos or
shared-link files "were removed", those **are already gone** (they are not restored) while the account and the rest
of its data remain. Save the full response in the register and retry later; the retry carries on from where it
stopped. The CSRF token lasts 30 minutes; fetch a new one after that.

Terminate answers `409` before recording anything, with a code: the same refusals as erase
(`ERASURE_ORG_HAS_MEMBERS`, `ERASURE_FOREIGN_ENTRIES`, `ERASURE_FOREIGN_ENGAGEMENTS`, `ERASURE_SUPERADMIN`), or
`TERMINATION_LIVE_SUBSCRIPTION` — cancel the subscription in Stripe first (as with force cancel; Paciolus makes no
Stripe call), then record the termination.

**The CLI** runs the job's function once, from a shell with production settings (Render → `paciolus-api` →
**Shell**, from `backend/`). It prints counts and error codes only; use the terminations list for user IDs.

```bash
python scripts/purge_terminated_accounts.py                 # dry run (default): checks each due account, deletes nothing
python scripts/purge_terminated_accounts.py --apply         # erase the due accounts (asks first)
```

Exit code `3` means an account was refused or failed, or one is past its deadline; the counts say which.

Verified 2026-12-04 against a local backend (scratch database): login → `/auth/csrf` → customer search →
`POST /internal/admin/users/{id}/erase` → `{"erased":true,…}`, user row gone.

## 5. The scheduled job

`cleanup_scheduler.purge_terminated_accounts`, hourly as `account_deletion` (Sprints 1060–1062). It reads
terminated accounts oldest first, in small batches inside the scheduler lock, and erases each through
`erase_account`. A refused or failed account is counted under its code and the rest carry on; a `503`-style
partial cleanup is retried on the next run from where it stopped. It logs counts and codes only. Modes
(`ACCOUNT_DELETION_JOB_MODE`): `off` (nothing), `dry_run` (default: checks and counts, deletes nothing, calls
neither R2 nor Stripe), `on` (erases). The owner approved switching it on (2026-12-24), once the release that carries
it is deployed and one dry run has been checked in the logs (`tasks/ceo-actions.md` 6b). Until then
§3 step 4 is the control; keep this runbook on the Monday list either way.

**One run an hour.** Every worker has its own scheduler. The job's row in `scheduler_locks` stays after a run and
blocks another start until 80% of the interval has passed, so the workers together run it once. The same rule covers
every other interval job.

**The outside alarm.** `GET /health/deletion-job` (public, no counts and no account data) reads that row:

| `status` | HTTP | Means |
|---|---|---|
| `ok` | 200 | A run succeeded in the last 3 hours (`mode` says `on` or `dry_run`) |
| `waiting` | 200 | Switched on less than 3 hours ago; the first run comes an hour after startup |
| `off` | 200 | `ACCOUNT_DELETION_JOB_MODE=off` |
| `stale` | 503 | No successful run in 3 hours: the scheduler is off or dead, or every run crashes |
| `error` | 503 | The last run raised, an erasure was refused or failed, or an account is past day 30 |
| `unknown` | 503 | The database could not be read |

`uptime-check.yml` fails on every 503 and opens or comments on the issue "Production uptime check FAILING". GitHub
schedules it every 15 minutes but often starts it late; the Render cron job `paciolus-backup-trigger` also starts it at
02:17, 08:17, 14:17 and 20:17 UTC. `/health/ready` does not include this, so a stopped job never restarts the API. The
Sentry cron monitor `account-deletion-hourly` is disabled (the free plan allows one monitor); don't rely on it.

What to do, in Render → `paciolus-api` → **Logs**:
- `stale`: search `Cleanup scheduler started` (missing: `CLEANUP_SCHEDULER_ENABLED` is `false`, or startup failed) and
  `Cleanup job failed` with `account_deletion`. Restarting the service starts the scheduler; the first run is an hour later.
- `error`: search `account_deletion:` and `unverified_accounts:` and read `errors=`. A refused account needs the steps
  in §4; the alarm stays on until a run ends without a failure.

## 6. Accounts that never verify their email

The same hourly job and the same mode setting (`cleanup_scheduler.purge_unverified_accounts`, Sprint 1077; owner
decision 2026-12-24):

- **Day 23 after sign-up:** one reminder email, with a fresh verification link and the deletion date. Sent once
  (`users.unverified_reminder_sent_at`); a refused send is retried each hour.
- **Day 30:** still unverified, the account is erased through `erase_account`, whether or not a reminder went out.
- An account that verifies is never touched. A terminated account follows the 29.5-day clock above instead. A
  reinstated account that never verified is back on this clock, counted from sign-up.
- `dry_run` counts both groups, sends nothing and erases nothing. So on the first run after switching to `on`,
  accounts already past day 30 are erased without a reminder, and accounts past day 23 get one that states the days
  they really have left.

It logs `unverified_accounts: mode=… reminders_due=… reminded=… due=… erased=… would_erase=… failed=… errors=…`:
counts and codes only, at ERROR when something failed, and on every run in `dry_run`. Counter:
`paciolus_unverified_accounts_total{action="reminded"|"erased"}`. The CLI in §4 covers terminated accounts only.
