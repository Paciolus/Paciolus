STATUS: done

1. **Order 48 · Prompt 47 · Deletion job alarm without Sentry, one run per hour** (`prompts/48-p47-deletion-job-alarm-without-sentry.txt`). Run 2026-12-28, unattended.
   - **Branch:** `prelaunch-queue-3`, nothing pushed. **HEAD before:** `f5b032ed`. **HEAD after:** `c884e4f8`, plus the records commit that holds this report.
   - **Working tree:** clean at the start and after the records commit. The branch was already 17 commits ahead of `origin/main` before this order (`d3ee8520` to `f5b032ed`: orders 46 and 47, the 2027 sign-off and the queue updates).
   - **Commits:**
     - `8d8d2343` Sprint 1135: each interval job runs once per interval across all workers, and its last run is recorded (48B)
     - `c884e4f8` Sprint 1136: outside alarm for the account deletion job (48A)

2. **FINISH WITH**

### How the alarm works

1. **The job records each run in the database.** Its row in `scheduler_locks` now stays after a run and holds when it last finished, `ok` or `error`, and when it last succeeded. That is four new nullable columns, no new table; migration `c1135e6b7d40` runs on deploy.
2. **`GET /health/deletion-job` reads that row.** It returns five fields: status, mode, age in minutes, window in minutes, and the time of the check. No counts, IDs or emails.

   | Status | HTTP | Means |
   |---|---|---|
   | `ok` | 200 | A run succeeded in the last 3 hours, in `on` or `dry_run` (the mode is shown) |
   | `waiting` | 200 | Switched on or first deployed less than 3 hours ago, no success yet |
   | `off` | 200 | The mode is `off` |
   | `stale` | 503 | No successful run in 3 hours |
   | `error` | 503 | The last run raised, an erasure was refused or failed, or an account is past day 30 |
   | `unknown` | 503 | The database could not be read |

3. **The uptime check calls it.** On a 503 it fails and opens or comments on "Production uptime check FAILING". The message says whether the job is stale or its last run failed, and which Render log lines to search.
4. **`/health/ready` does not include it,** so a stopped job cannot make Render restart the API. The Sentry check-in code is still there and is not relied on.

### How quickly it notices

| Trigger for the uptime check | A stopped job | A failed run |
|---|---|---|
| GitHub's 15-minute schedule, when it runs on time | About 3 hours 15 minutes after the last success | About 15 minutes |
| Render cron only (GitHub starts nothing) | Up to about 9 hours | Up to about 6 hours |

GitHub's schedule alone is not dependable: it runs late or not at all, and GitHub switches it off after about 60 days without repository activity. So the Render cron job `paciolus-backup-trigger` now also starts the uptime check at 02:17, 08:17, 14:17 and 20:17 UTC. It uses the token it already has. The backup is still sent first, and a failed uptime start does not stop it.

Accounts are erased at 29.5 days against a 30-day promise, which leaves 12 hours. In the 9-hour worst case about 3 hours are left to act, and a restarted service first runs the job an hour after it starts. The free step below shortens the worst case to about 3 hours.

**Both triggers still depend on GitHub Actions running the check.** If GitHub Actions is down, or the workflow is switched off, neither one alarms. The step below does not depend on GitHub.

### What you need to do

**After the deploy, check once:**

1. Open `https://api.paciolus.com/health/deletion-job`. Expect `waiting` at first and `ok` within about an hour.
2. After the next slot, open Render → `paciolus-backup-trigger` → **Logs**. Expect `PASS — dispatched Paciolus/Paciolus uptime-check.yml@main`. If the line is missing, that job is still running an older commit: use **Manual Deploy → Deploy latest commit** on it.

**Recommended, free, no new account:** add the address to UptimeRobot, which the records say you set up on 2026-12-16 for the homepage and the API. I could not see that account from here.

1. UptimeRobot → **New monitor** → type **HTTP(s)**.
2. URL `https://api.paciolus.com/health/deletion-job`, name `Account deletion job`, your usual interval and alert contact.
3. Save it after the deploy. Before that the address answers 404.

The endpoint answers the `HEAD` requests the free plan sends, and its status code alone carries the alarm.

### Jobs that ran twice and now run once

The Render logs show it for the deletion job. The others had the same fault in the code: one timer per worker, and a lock that was deleted when each run ended.

| Job | Interval |
|---|---|
| `account_deletion` | 1 hour |
| `refresh_tokens`, `verification_tokens` | 60 minutes |
| `tool_sessions` | 30 minutes |
| `expired_export_shares` | 10 minutes |
| `reconcile_export_share_objects`, `reset_upload_quotas`, `expired_upload_dedup`, `dunning_grace_period` | 1 hour |
| `retention_cleanup`, `team_activity_cleanup` | 24 hours |
| `verify_database_tls` | 24 hours; it had no lock at all |
| `cleanup_watchdog` | 5 minutes |

- **The rule:** a job may start again once 80% of its interval has passed since its last start, whichever worker runs it. The 80% leaves room for the random delay on each timer.
- **Kept:** two runs do not overlap while the lock is held, and a crashed run's lock still expires after 10 minutes. For the 10-minute share cleanup it is now 8 minutes, so a crash cannot block the next run.
- **Longer gaps are possible.** If one worker is replaced just after a run, the next run can come up to about 1.8 intervals later. The 3-hour window allows for that.
- **The watchdog** kept last-run times in each worker's memory, so with one run per interval it would have warned about jobs the other worker ran. It now reads the database.
- **A new job must be added to the interval list,** or a test fails.

### Decisions for you

None. The UptimeRobot monitor is a recommendation.

3. **Tests**
   - **Full backend suite** (`-n 2`): 17,169 passed, 9 skipped, 0 failed, in 30 minutes. It ran on the final code. Afterwards I only split the new test file in two.
   - **After the split:** the two new files and the migration tests: 60 passed, 5 skipped.
   - **Frontend build:** passed, and all 86 page routes are dynamic. No frontend file changed, so I did not run the frontend tests.
   - **Guards:** API snapshot, destructive migration, state document and route wiring checks pass. Mypy shows one error in the changed files, on a line that was already there.
   - **Not run:** PostgreSQL. Docker was not running on this PC, so the new SQL has only run on SQLite here. CI's PostgreSQL job covers it when you push.
   - **Not run:** the changed workflow and the Render dispatch on GitHub itself. The probe step's own script was run under bash with canned answers, and the dispatch against a stand-in for GitHub.

## Needs the owner

Nothing.

## For the owner to read

- **A refused account keeps the alarm on.** If an erasure is refused (for example, the account owns a firm with other members), every hourly run ends in error until it is resolved by hand. Each uptime check then adds a comment to the issue. The Sentry check-in counted this as an error too.
- **Frequent deploys can trip it.** Each deploy restarts the one-hour wait. Several deploys less than an hour apart, for more than 3 hours, read as `stale`. That is true: the job has not run.
- **Noticed and left alone: 24-hour jobs also wait a full interval after each start.** With a deploy every day, `team_activity_cleanup` and `verify_database_tls` may not run at all. `retention_cleanup` is covered because it also runs at startup. Now that last runs are recorded, a short first delay after startup would fix it.
