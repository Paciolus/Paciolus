STATUS: done

1. **Order 41 · Prompt 40 · Terminations and unverified accounts** (`prompts/41-p40-terminations-and-unverified-accounts.txt`). Run 2026-12-24, unattended.
   - **Branch:** `prelaunch-queue`. **HEAD before:** `621eef0f`. **HEAD after:** the records commit that adds this report (`fix: records — pre-launch order 41 …`).
   - **Working tree at start:** clean.
   - **Origin:** the branch has no upstream (never pushed), so "matches origin" doesn't apply. At the start it was 133 commits ahead of `origin/main` (earlier pre-launch orders and their records, `git log origin/main..621eef0f`).
   - **Gates:** Needs first: "Owner answered order 37's questions 2026-12-24". After 37: its report starts `STATUS: done`.
   - **Commits I made:**
     - `704b7fe4` Sprint 1076: the erasure approval names recorded terminations (pre-launch order 41, 41A)
     - `9b1432ed` Sprint 1077: accounts never verified are reminded at day 23 and erased at day 30 (pre-launch order 41, 41B)
     - `57f480cd` Sprint 1078: a firm owner's termination never cascades, pinned (pre-launch order 41, 41C)
     - `4bc5032d` fix: Sprint 1077 — the failed-send test looks up the error class late (test only)
     - The records commit (this report).

2. **FINISH WITH**

| Item | Outcome | Files changed | Tests added |
| --- | --- | --- | --- |
| 41A the approval names terminations | **done** (wording only; the default is still `dry_run`) | `backend/guards/accounting_policy.toml`, `backend/services/account_erasure.py` (docstrings), `docs/runbooks/account-deletion.md`, `tasks/ceo-actions.md` (6b) | none; no test pinned the old text |
| 41B unverified accounts erased after 30 days | **fixed** (follows the same mode, so it ships in `dry_run`) | `backend/cleanup_scheduler.py`, `backend/email_service.py`, `backend/templates/unverified_reminder_email.html` and `.txt` (new), `backend/services/account_erasure.py`, `backend/models.py`, migration `c1077d2a9b64` (new), `backend/shared/parser_metrics.py`, `backend/config.py` (comment), `backend/.env.example`, `docs/ops/ENVIRONMENT_VARIABLES.md`, `docs/runbooks/account-deletion.md` (§6), `tasks/ceo-actions.md` (6b) | `backend/tests/test_sprint1077_unverified_accounts.py` (33) |
| 41C no cascade, pinned | **done** (no behaviour change) | `backend/services/account_termination.py` (one comment) | 1 in `backend/tests/test_sprint1061_terminate_route.py` |

**Behaviour before the changes**
- 41B: a test showed the job leaving an account alone that had been unverified for 400 days. Only the tokens expired.
- 41C: the 409 was already there, and order 37 had a test for it. The new test adds what that one didn't check: the member is untouched, and once the member is removed only the owner is terminated.

**How 41B works**
- **Day 23:** one reminder: "Your Paciolus account will be deleted in 7 days unless you verify your email". It gives the deletion date and a verification link.
  - The link is always a fresh one. Only a hash of each token is stored, so an earlier link can't be sent again. It comes from the same function as Resend Email, so older links stop working, as they do there.
  - The link lasts 24 hours, because the token rules are unchanged. The email says so, and says to sign in and choose Resend Email after that.
  - If the user has asked to change to another address, the reminder goes to that address, because that is the one the link verifies.
  - `users.unverified_reminder_sent_at` records it, so it's sent once. If the email service refuses the message, the record is cleared and the next hourly run tries again.
- **Day 30:** still unverified, the account is erased through `erase_account`.
- **Never touched:** a verified account, including one changing its email address. Each account is read again and locked just before it is erased, so verifying at the last moment saves it. Terminated accounts keep order 37's clock.
- **Refused accounts** (a superadmin, or an owner whose firm has members) are counted by code. They get no reminder, because they wouldn't be deleted.
- **Modes:** `off` does nothing. `dry_run` counts both groups, sends no email and changes no row. `on` does both.
- **Records:** a log line of counts and codes only, the counter `paciolus_unverified_accounts_total` (`reminded` / `erased`), and a security event with no user ID, email or name. A failure logs at ERROR and turns the existing `account-deletion-hourly` monitor red.
- **Migration:** `c1077d2a9b64` adds one nullable column after `c1061b4f8e30`. There is one head.

**Proposed Privacy Policy sentence (41B)**, for the "Deletion" box in §5, to go with order 26's wording:

> If you don't verify your email address within 30 days of signing up, we delete your account and the information in it. We email you a reminder about 7 days before.

It becomes true only once the job is switched `on`, so publish it with or after the switch.

**The exact Render step for switching the job on**
1. Deploy this branch. The migration runs with the deploy.
2. Render → `paciolus-api` → **Logs**, after the first hourly run. Search `unverified_accounts: mode=dry_run`. Check that it says `failed=0` and that `would_erase` is a number you expect.
3. In the same logs, look for `account_deletion: mode=dry_run`. That line is written only when a terminated account is due. If there is none, open **Shell** and run `python scripts/purge_terminated_accounts.py`, which prints the same counts and deletes nothing.
4. Verify any test account you want to keep (see "For the owner to read", 1).
5. Render → `paciolus-api` → **Environment** → add `ACCOUNT_DELETION_JOB_MODE` = `on` → save and let it redeploy.
6. After the next hourly run, check that the Sentry monitor `account-deletion-hourly` is green.

**Anything that needs your decision:** nothing that stops the work. One choice is open (see "For the owner to read", 1).

3. **Tests run**
   - **Baseline** (9 related files): 213 passed.
   - **Related files after 41B** (15 files): 286 passed, 5 skipped. The accounting policy guard, the state-docs check, the OpenAPI drift check and `ruff` pass. `mypy` reports no error in the new code.
   - **PostgreSQL 15** in a local container (removed afterwards): the new tests, order 37's job tests and the migration tests: **74 passed**. This includes the migration downgrade that order 37 reported as unverified until CI.
   - **Full backend suite** (`-n 2`, 31 min, on `57f480cd`): **16,495 passed, 9 skipped, 4 failed.**
     - One was in my own new test: another test file reloads `email_service`, so an error class imported early no longer matched. Fixed in `4bc5032d`, and it passes when run after that file. I didn't repeat the full suite after this test-only fix.
     - The other three are the known ones on this PC (`test_sprint_879_xlsx_no_disk` one, `test_sprint_986_no_sync_db_in_async` two). They read eight invalid Python files left in the git-ignored `backend/_pytest_tmp/`. In a clean checkout of `4bc5032d`, all three pass.
     - In that fresh checkout, two other `test_sprint_879` tests ("writes nothing to disk") failed on the first run and passed on the second. They also passed in the full suite. My explanation is Python writing its bytecode cache on first import; I didn't confirm it.
   - **Frontend** (no frontend change): `npm test -- --maxWorkers=2`: 289 suites, 2,773 tests passed. `npm run build` passed.
   - **Data handling:** one new stored value, the reminder timestamp, which is erased with the account and included in the user's data export. The reminder goes through Resend, like the verification email.

## Needs the owner

Nothing.

## For the owner to read

1. **The first run in `on` can erase accounts that never got a reminder.** Reminders are sent only in `on`, because in `dry_run` the statement "your account will be deleted" would be false. So accounts already past day 30 when you switch it on are erased in that first hour, and accounts between day 23 and day 30 get a reminder stating the days they really have left. The same applies if email fails for the whole week: your rule says erase at 30 days, so the account goes, and the failures show at ERROR each hour before that.
   - There are no customers yet, so I recommend leaving it. If you would rather guarantee seven days' notice every time, the change is small: erase only once a reminder is at least seven days old. An account whose reminder can never be delivered would then stay.
2. **A reinstated account that never verified** goes back on the sign-up clock, so it can be erased within the hour if it signed up more than 30 days ago. Have the user verify first, or mark it verified. It's in the runbook.
3. **Unverified accounts and money:** starting a checkout needs a verified email, so an unverified account shouldn't have a subscription.
4. **The command-line script** `purge_terminated_accounts.py` still covers terminated accounts only.
5. **Not changed:** the User Guide (§1.2, Email Verification) doesn't mention the 30-day rule. It would need the same sentence as the Privacy Policy, at the same time.
6. **`backend/_pytest_tmp/`** still causes three false failures in every full run on this PC. It is an ignored temp folder from 2026-04-23. I didn't create it, so I left it. Deleting it clears them.
7. **Drive C still has about 7 GB free.** The load-test images from orders 39 and 40 are still in Docker.
