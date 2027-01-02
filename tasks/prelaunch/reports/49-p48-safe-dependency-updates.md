STATUS: done

1. **Order 49 · Prompt 48 · Safe dependency updates** (`prompts/49-p48-safe-dependency-updates.txt`). Run 2026-12-28, unattended.
   - **Branch:** `prelaunch-queue-3`, nothing pushed. **HEAD before:** `8ede8174`. **HEAD after:** `bab92f93`, plus the records commit that holds this report.
   - **Working tree:** clean at the start and after the records commit. The branch was already 20 commits ahead of `origin/main` before this order (orders 46 to 48, the 2027 sign-off and the queue updates).
   - **Commit:** `bab92f93` fix: dependency updates — uvicorn 0.58, reportlab 5.2, FastAPI 0.168.5, Sentry 11.29 and minor bumps

2. **FINISH WITH**

### Updates

All of them are applied and none is left out. No application code changed, so this is a hotfix, not a sprint.

| Package | Old | New | Pin | Pull request |
|---|---|---|---|---|
| uvicorn | 0.56.0 | 0.58.0 | exact | #507 |
| reportlab | 5.1.3 | 5.2.0 | exact | #507 |
| APScheduler | 3.11.3 | 3.11.4 | exact | #507 |
| fastapi | 0.168.0 | 0.168.5 | exact | #506 |
| prometheus_client | 0.26.0 | 0.27.0 | range | #491 |
| cryptography | 51.0.0 | 51.0.1 | range | #448 |
| ruff (dev) | 0.17.6 | 0.17.8 | range | #490 |
| httpx (dev) | 0.28.0 | 0.29.0 | range | #450 |
| @sentry/nextjs | 11.27.0 | 11.29.0 | caret | #505 |
| framer-motion | 15.0.2 | 15.0.3 | caret | #505 |
| @playwright/test | 1.66.0 | 1.66.1 | caret | #505 |
| @types/react | 19.3.3 | 19.3.4 | caret | #505 |
| @typescript-eslint/eslint-plugin and parser | 8.75.0 | 8.77.0 | caret | #505 |
| lint-staged | 17.7.0 | 17.7.1 | caret | #505 |

The pinning rule is the comment block at the top of `backend/requirements.txt`; every pin kept its style. For ranges, "old" is the previous minimum: the local install already had cryptography 51.0.1 and httpx 0.28.1. npm wrote the lockfile. It also moved a few packages underneath these: the Sentry family, `motion-dom`, `playwright-core`, `ts-api-utils`, and nested `minimatch`, `brace-expansion`, `lru-cache` and `@isaacs/nonrecursive-glob-match`.

### What the changelogs required

Nothing had to change in the code. I read the release notes between the old and new versions. ReportLab's pull request had no notes, so I compared its source.

| Package | What could matter here | Result |
|---|---|---|
| uvicorn | New lame-duck shutdown phase, in the same shutdown code our production worker extends | Off by default. Our worker's own steps are unchanged and its test file is in the suite that passed |
| uvicorn | Prefers `zttp` and `zuvloop` when installed | Neither is in our requirements |
| fastapi | Faster routing, and route handlers built on demand | Full suite passes; the API snapshot shows no drift |
| APScheduler | Interval and daylight-saving fixes; job IDs in log messages | We silence its info logs and nothing in the code or docs searches for them |
| prometheus_client | Rejects duplicate labels and repeated histogram buckets | Our metrics pass its new checks |
| reportlab | Stricter checks on expressions evaluated inside the library (`%` formatting, f-strings) | The PDF tests pass |
| cryptography | Fixes two Fernet regressions from 51.0.0 | Nothing to do |
| httpx | Drops Python 3.9 | We run 3.12 |
| ruff | Renamed rules and changed defaults, mostly preview | Our checks still pass |
| @sentry/nextjs | A Vercel cron that redirects now counts as a failed check-in | We have no Vercel crons |
| @sentry/nextjs | `bundleSizeOptimizations` can drop tracing from one side only | We don't use it. Tracing stays on |
| framer-motion, Playwright, typescript-eslint, lint-staged | Bug fixes, browser versions, new optional rules | Nothing to do. `@types/react` has no release notes; the type check passes |

### Why #506 and #450 failed

**Neither failure came from the update.** Both jobs stopped while downloading an image from AWS's public registry, before any of our code ran:

- **#506, "Backend Docker Image Boots":** `429 Too Many Requests … toomanyrequests: Data limit exceeded` on the Python base image.
- **#450, PostgreSQL tests:** `Data limit exceeded` on the PostgreSQL image, three tries in a row.

**Do they still fail?** Not from anything found here, but I could not run either job: Docker is not running on this PC. What I did instead:

- **For #506:** installed `requirements.txt` into a new, empty environment, as the Dockerfile does, and started the API with uvicorn. `/health/live` and `/health/ready` answered 200. That is Windows without Gunicorn, not the Linux image. A separate dry run found Linux builds for every requirement except `odfpy`, which I left out because it has no prebuilt package.
- **For #450:** the full backend suite passes on SQLite with httpx 0.29.0.

The download limit can hit your push too. If a job fails with `Data limit exceeded`, re-run it.

### Pull requests to close after the merge

#448, #450, #490, #491, #505, #506 and #507. #494 (ESLint 10) stays open for order 50.

3. **Tests**

| Check | Result |
|---|---|
| Full backend suite, without slow tests | 17,158 passed, 9 skipped, 0 failed |
| Frontend tests | 2,820 passed in 292 suites |
| Frontend build | Passes, also with a dummy Sentry address set, which loads the Sentry build plugin |
| TypeScript, ESLint | 0 errors; 0 errors and 0 warnings |
| ruff | All checks pass |
| mypy | 222 errors, the same count as in an earlier report; the CI limit is 1,011 |
| npm audit, CI's gate (production packages, high and above) | Clean |
| npm audit, everything including dev tools | 25 (1 critical, 5 high, 19 moderate), identical before and after |
| pip-audit, CI's gate | Clean with the existing pillow exception |
| API snapshot | No drift |

- **How the suites ran:** each as two halves at the same time with one worker each, so never more than two workers.
- **Not run:** the slow tests, PostgreSQL, the Docker image and the Playwright browser tests. CI covers the last three when you push.

## Needs the owner

Nothing.

## For the owner to read

- **The 25 npm findings are all in development tools** (Jest, jsdom, cross-spawn and similar); none ships to users and CI does not block on them. On a scratch copy, a plain `npm audit fix` cleared the critical one (`cross-spawn` 7.0.6 to 7.1.2) and left 22. I recommend doing that with order 50, which already changes the lint tools.
- **The `opentelemetry-api <1.46` cap can probably go.** The file says to remove it once FastAPI is fixed. FastAPI 0.168.5 served requests with version 1.46.2 in a throwaway environment. I left the cap because it is not in this order.
- **Newer versions are already out:** FastAPI 0.170.1 and typescript-eslint 8.79.0. Expect new Dependabot pull requests for them.
- **Starlette now warns that its test client should move from `httpx` to `httpx2`.** Tests only, no action yet.
- **33 backend files differ from ruff's formatter,** with the old version as well as the new. CI does not check formatting.
