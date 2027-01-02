STATUS: done

1. **Order 1 · Two security patches** (`prompts/01-p01-two-security-patches.txt`). Run 2026-12-21/22 in a session with the owner present, before this queue existed, so it lives on its own branch rather than `prelaunch-queue`.
   - Branch: `fix/dep-security-multipart-next` → **PR #501**. HEAD before: `b56433df`. HEAD after: `e5d743b1`.
   - `b76cd6ba` fix: bump python-multipart 0.0.34 -> 0.0.37 (security)
   - `e5d743b1` fix: bump next 16.5.1 -> 16.5.3 (security)

2. **FINISH WITH**

| Item | Outcome | Before → after | Tests | Lockfile |
| --- | --- | --- | --- | --- |
| 1A python-multipart | Done (0.0.37 confirmed on PyPI first) | 0.0.34 → 0.0.37 | `pip show` 0.0.37, `pip check` clean; upload/form/multi-file suites 549 passed + 330 passed; direct parser probe (odd filenames, optional fields, missing file → 422) clean; full suite 13,327 passed, 12 local-environment failures (venv sentry-sdk 2.75 vs pinned 3.1.0; stale ignored `backend/_pytest_tmp/`), none upload-related | n/a. Docker not available locally; CI "Backend Docker Image Boots" builds the image |
| 1B Next.js | Done; chose 16.5.3 (newest 16.5.x) | 16.5.1 → 16.5.3 | `npm ci`, `npm ls` (react/react-dom 19.3.1), `tsc --noEmit`, lint 0 warnings, Jest 2,620/2,620, build (`▲ Next.js 16.5.3 (Turbopack)`); `/`, `/login`, `/tools/bank-rec` render with Merriweather/Lato, all fonts 200, nonce on every SSR script, nonce rotates, 0 CSP violations. Playwright smoke not run (needs SMOKE_USER/SMOKE_PASS + backend) | Only `next`, `@next/env`, `@next/swc-*` moved. Nothing unexpected |

Neither fix counts until it is deployed and the running versions are confirmed.

3. **Tests:** as in the table.

## Needs the owner

Nothing to continue the queue. To finish this item: merge PR #501, then confirm Render's live SHA and python-multipart 0.0.37 in the running image, and Vercel production on Next 16.5.3.

## For the owner to read

- Local environment drift noticed and left alone: the backend venv has sentry-sdk 2.75.0 (requirements pin 3.1.0), and a stale ignored `backend/_pytest_tmp/` breaks two source-scan tests locally.
