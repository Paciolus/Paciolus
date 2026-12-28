STATUS: done

1. **Order 28 · Prompt 26 · Monitoring and build safety** (`prompts/28-p26-monitoring-and-build-safety.txt`). Run 2026-12-24, unattended.
   - **Branch:** `prelaunch-queue`. **HEAD before:** `0a7b5f45`. **HEAD after:** the records commit that adds this report (`fix: records — pre-launch order 28 …`).
   - **Working tree at start:** clean.
   - **Origin:** the branch has no upstream (never pushed), so "matches origin" doesn't apply. At the start it was 94 commits ahead of `origin/main` (earlier pre-launch orders and their records, `git log origin/main..0a7b5f45`). This order adds 5 more.
   - **Gates:** Needs first: empty. After: empty.
   - **Commits I made** (one per item, in this order):
     - `e66a4cc5` Sprint 1050: a failed backend dependency install fails the image build (pre-launch order 28, 26B)
     - `00d7d05c` Sprint 1051: the setup script stops on a failed install and checks versions (pre-launch order 28, 26C)
     - `06298075` Sprint 1052: expired pip audit exception removed; audit exceptions checked (pre-launch order 28, 26D)
     - `f6fb8edc` Sprint 1053: Sentry initialized through the Next.js instrumentation files (pre-launch order 28, 26A)
     - The records commit (this report and `tasks/todo.md`).
   - The sprint numbers follow commit order. 26A was done last because it needed two production builds.

2. **FINISH WITH**

| Item | Outcome | Files changed | Tests added | Needs your decision |
| --- | --- | --- | --- | --- |
| 26A Sentry under Turbopack | **fixed**, and it was worse than reported (below) | `frontend/sentry.client.config.ts` → `frontend/src/instrumentation-client.ts` (moved; one export added); new `frontend/src/instrumentation.ts`; `frontend/next.config.js`; `frontend/sentry.server.config.ts` (comment only); `frontend/jest.setup.js` (browser mocks guarded) | `src/__tests__/sentryClientInstrumentation.test.ts` (4), `src/__tests__/sentryServerInstrumentation.test.ts` (3) | **Yes:** set `NEXT_PUBLIC_SENTRY_DSN` on Vercel. Production has no frontend Sentry today. |
| 26B Docker step hides a failed install | **fixed** | `backend/Dockerfile` | `backend/tests/test_sprint1050_dockerfile_install_fails_loudly.py` (3) | No |
| 26C setup script reports success after failure | **fixed** (versions enforced, not just printed) | `scripts/init.sh` | `backend/tests/test_sprint1051_init_script_failures.py` (4) | No |
| 26D expired audit exception | **fixed** | `.github/workflows/dependency-compliance.yml`; new `scripts/check_audit_exceptions.py` | `backend/tests/test_sprint1052_audit_exceptions.py` (15) | No |

**26A: what I found**
- **The lead was right.** There was no `instrumentation-client.ts` and no `instrumentation.ts`. `@sentry/nextjs` 11.27.0's own source says `sentry.client.config.ts` "will no longer work" under Turbopack, and the build uses Turbopack (`▲ Next.js 16.5.1 (Turbopack)`). Nothing loaded `sentry.server.config.ts` either. `disableServerWebpackPlugin` / `disableClientWebpackPlugin` no longer exist in 11.x's `SentryBuildOptions`.
- **Worse than reported: a build with a DSN failed outright.** `@sentry/nextjs` 11 exports `withSentryConfig` only from `@sentry/nextjs/config`. `next.config.js` imported it from the package root, so with `NEXT_PUBLIC_SENTRY_DSN` set, `next build` stopped with `TypeError: withSentryConfig is not a function` (reproduced on `0a7b5f45`). Builds without a DSN skip the wrapper, so they passed.
- **So production has no frontend Sentry.** I fetched the 18 script chunks of https://paciolus.com/ (read-only). None contains "sentry", so the browser SDK isn't shipped, and Vercel's production builds must run without the DSN. A DSN there would have failed the deploy. The deprecation warning the review mentions comes from the SDK's webpack path, so a Turbopack build never printed it.

**26A: what changed**
- **Browser:**
  - The `Sentry.init` block moved unchanged into `src/instrumentation-client.ts`. That is where Next 16 (`node_modules/next/dist/docs/.../instrumentation-client.md`) and Sentry's current manual-setup guide (read 2026-12-24) put it when the app uses `src/`.
  - The file also exports `onRouterTransitionStart = Sentry.captureRouterTransitionStart`, as the guide shows. Those navigation spans are sampled by the existing `tracesSampleRate`.
- **Server:**
  - `src/instrumentation.ts`'s `register()` imports `../sentry.server.config` when `NEXT_RUNTIME === "nodejs"`.
  - It exports `onRequestError = Sentry.captureRequestError`, per the guide.
  - `sentry.server.config.ts` stays where it was, with a comment added.
  - No edge config was added. There wasn't one before, and nothing runs on the edge runtime.
- **next.config.js:**
  - `require('@sentry/nextjs/config')`.
  - The two removed options become `sourcemaps: { upload: Boolean(process.env.SENTRY_AUTH_TOKEN) }`. The intent is the same: upload only when a token is present. The token, org and project come from `SENTRY_AUTH_TOKEN` / `SENTRY_ORG` / `SENTRY_PROJECT`. `silent: true` is kept.
- **Unchanged:** `dataCollection` (every category off), replay rates 0/0, both `beforeSend` hooks (body strip, URL and Referer query strip in the browser), both `beforeBreadcrumb` hooks, and `tracesSampleRate` (env or 0.1). The tests assert these values.

**26A: verification**
- Production build with `NEXT_PUBLIC_SENTRY_DSN` set: passes.
  - I built once more with `silent` switched to `false`, then reverted it, to see the SDK's own output. No deprecation warning.
  - Two lines remain, neither a deprecation: an info note that the Sentry build plugin sends telemetry to Sentry, and "No auth token provided. Will not create release."
  - The DSN is in the browser chunk and in `.next/server/chunks/sentry_server_config_ts_*.js`, and `.next/server/instrumentation.js` exists.
- Production build without a DSN: passes, no Sentry output.
- Mock transport (Jest):
  - The tests use the real SDK and the real config files. `Sentry.init` is wrapped only to swap in an in-memory transport, so each event is read as it would leave.
  - Browser: an `ErrorEvent` dispatched on `window` (the global error path) sends one event. Body stripped, page URL and Referer without their query, fetch breadcrumb URL without its query.
  - Server: `register()` initializes once, and a thrown error passed to `onRequestError` sends one event. Body stripped, breadcrumb query stripped, and no cookie or query token anywhere in the serialized event.
  - Mutation check: with the server body strip disabled, the server test fails.

**26A: how to send a test event after deployment**

Before any of these, set `NEXT_PUBLIC_SENTRY_DSN` in Vercel → Project → Settings → Environment Variables, for Production (and Preview for step 2), then redeploy. It's a `NEXT_PUBLIC_` variable, so it's baked in at build time and only a new build picks it up. Add `SENTRY_AUTH_TOKEN`, `SENTRY_ORG` and `SENTRY_PROJECT` too if you want readable stack traces (source maps) and releases.

1. **Browser (paciolus.com):**
   - Open https://paciolus.com, then DevTools → Console, and run:
     ```js
     window.dispatchEvent(new ErrorEvent('error', { error: new Error('Paciolus Sentry test (browser)'), message: 'Paciolus Sentry test (browser)' }))
     ```
   - This goes through `window.onerror`, which is the path the Jest test checks.
   - Sentry's guide warns that an error *thrown* directly in the console is sandboxed and never reaches Sentry, so don't type `throw new Error(...)`.
   - The issue should appear in Sentry within a minute or so. Its URL should have no query string.
   - I couldn't try this in a real browser, because production has no DSN yet.
2. **Next.js server (Vercel):**
   - No page throws on demand, so this needs a temporary route on a Preview deployment, not production.
   - Add `frontend/src/app/api/sentry-test/route.ts`:
     ```ts
     export const dynamic = 'force-dynamic'
     export function GET() {
       throw new Error('Paciolus Sentry test (Next.js server)')
     }
     ```
   - Open `<preview-url>/api/sentry-test` (it answers 500). `onRequestError` reports it.
   - Then delete the route. Preview builds run with `NODE_ENV=production`, so the event is tagged `production`.
3. **API (FastAPI on Render):**
   - This one was already wired before this order.
   - In the Render dashboard → `paciolus-api` → Shell, run:
     ```sh
     python -c "import main, sentry_sdk; sentry_sdk.capture_exception(RuntimeError('Paciolus Sentry test (API)')); print(sentry_sdk.flush(10))"
     ```
   - Importing `main` runs the app's own `sentry_sdk.init` with its scrubber, and only does so when `SENTRY_DSN` is set.
   - Expect the event to show `RuntimeError` but not the message text: the scrubber removes exception text on purpose (Sprint 840).
   - I didn't run this against production.

**26B**
- **Confirmed:** the builder step ended in `&& cp /install/bin/alembic /install/bin/alembic 2>/dev/null || true`. I added an unresolvable requirement in a temporary copy of the build context (the repo file was untouched). On the old Dockerfile, pip printed `No matching distribution found` and the builder stage still exited 0.
- **Changed:** the step is now `RUN pip install --no-cache-dir --prefix=/install -r requirements.txt`, with a comment.
- **Verified:**
  - The same broken requirement now fails the build: `did not complete successfully: exit code: 1`.
  - The full image builds, and inside it `alembic 1.20.1` and `gunicorn 27.0.1` run from `/usr/local/bin`.
  - The guard test fails on the old Dockerfile (2 of 3) and passes on the new one.
  - The test images were removed afterwards.

**26C**
- **Confirmed:** `set -e` without `pipefail`, and both installs piped into `tail -1`. Python and Node versions were printed with `pass` and never compared.
- **Changed:**
  - `set -eo pipefail`.
  - The interpreter is picked once (`python3`, else `python`) and then used for the install.
  - Python below 3.12 and Node below 22 now count as errors. Those are the documented minimums in README.md, `.python-version` and `.nvmrc`. The check runs in `--check-only` too.
- **Verified:** the test runs the script in a temporary tree with stub `python3`/`node`/`npm`/`curl` (nothing real is installed or started). The old script fails 3 of its 4 cases: it printed "Backend dependencies installed" after a failed pip, and passed Python 3.10 and Node 20. The new script passes all 4.

**26D**
- **Advisory status, checked today** on OSV and the GitHub advisory database:
  - GHSA-58qw-9mgm-455v = CVE-2026-3219 = PYSEC-2026-2875.
  - pip: affected `<= 26.0.1`, fixed in 26.1. Published 2026-04-20; OSV modified 2026-09-10. Moderate, CVSS 4.6.
  - So the review's claim is right, and the exception's own review date (2026-05-22) had passed seven months ago.
- **Changed:**
  - The exception and its comment are removed.
  - The audit job now runs `python -m pip install --upgrade "pip>=26.1"` and prints `python -m pip --version` before installing.
  - New `scripts/check_audit_exceptions.py` scans every workflow. Each `--ignore-vuln <ID>` needs, in the comments of the same step: the ID in CVE/GHSA/PYSEC form, a reason, `Owner: <name>`, and `Revisit: YYYY-MM-DD` on or after today (UTC).
  - The check runs as its own step in the `dependency-compliance` Python job. That job runs on PRs, on pushes to main and every Monday, so an expired date turns red within a week.
  - Before the removal, the check flagged the pip exception as expired. The two pillow exceptions (CVE-2026-137940, `Revisit: 2027-01-05`, in `ci.yml` and `dependency-compliance.yml`) pass.
- **The prompt's verify commands:**
  - `python -m pip --version` → `pip 26.2.2` (backend venv). A fresh venv built as CI builds it got `pip 26.3.1`.
  - `python -m pytest backend/tests/test_pip_audit_gate.py -q` → passes (in the run with the npm gate tests and the new tests: 75 passed).
  - `bash scripts/pip_audit_gate.sh --mode blocking`:
    - **Against my local backend venv:** VULNERABLE, 43 advisories in 8 packages: anyio, certifi, dnspython, filelock, idna, mako, pillow, urllib3. pip isn't one of them. The venv is stale: CI does a fresh install, and floors and unpinned transitives resolve to current versions.
    - **Against a fresh temporary venv built the CI way** (`pip>=26.1`, `-r backend/requirements.txt`, pip-audit): with CI's pillow exception, **CLEAN, no known vulnerabilities across 94 packages**. Without any exception, only pillow 13.0.0 (CVE-2026-137940), which keeps its in-date exception.
  - `git grep -n -- '--ignore-vuln'` → only CVE-2026-137940, in `ci.yml:780` and `dependency-compliance.yml:49`. The other hits are comments, the gate script's usage text, the gate's existing passthrough test, the archived hotfix log and the prompt itself.

3. **Tests run**
   - **Backend, full suite** (`pytest tests -n 2`, own `--basetemp`), on `f6fb8edc`: **16,108 passed, 9 skipped, 4 failed** (31 min). None of the four is from this order, which changed no backend application code.
     - **Three are the machine-only failures order 39 reported:** `test_sprint_879_xlsx_no_disk::test_no_production_code_saves_a_workbook_another_way` and two in `test_sprint_986_no_sync_db_in_async`. The stale, git-ignored `backend/_pytest_tmp/` from April 2026 holds unparseable copies of `shared/entitlements.py` (`SyntaxError` at `share_ttl_hours = 24`), and the repo-wide AST scans trip on them. I didn't delete it, because I didn't create it.
     - **The fourth is order 39's timing test**, `test_sprint1045_tb_prebuilt_response::test_building_a_large_tb_response_leaves_the_loop_free`. It failed under the full parallel run: loop stall 0.56 s, against a limit of half the old path's 1.06 s. It passed alone 3 times out of 3, and with `test_sprint1044` + `test_sprint1009` at `-n 2` (46 passed). It is still sensitive to load on this machine (see "For the owner to read").
   - **Backend, targeted:**
     - New 26B test: 3 passed on the new Dockerfile, 2 failed on the old.
     - New 26C test: 4 passed on the new script, 3 failed on the old.
     - New 26D test with `test_pip_audit_gate.py` and `test_npm_audit_gate.py`: 75 passed.
   - **Frontend, full Jest** (`--maxWorkers=2`): 289 suites, **2,768 passed**, 0 failed. The commit hook's Jest gate ran again on commit and passed.
   - **Frontend, new tests:** 7 passed. ESLint is clean on every changed frontend file. `tsc -p tsconfig.test.json` reports no errors in the new files.
   - **Frontend builds:** `npm run build` without a DSN passes. With a DSN it passes, and with `silent: false` it shows no deprecation warning.
   - **Docker:** the full backend image builds. A deliberately broken requirement fails the build (and passed it on the old Dockerfile).
   - **Docs guard:** `scripts/check_state_docs.py` passed.

## Needs the owner

Nothing stopped the work. One action is needed before frontend Sentry does anything (also in the table):

- **Set `NEXT_PUBLIC_SENTRY_DSN` on Vercel and redeploy.** Production ships no Sentry SDK today. Before this order, setting it would have failed the deploy. Then send the test events above. Optionally also set `SENTRY_AUTH_TOKEN` / `SENTRY_ORG` / `SENTRY_PROJECT` for source maps and releases.

## For the owner to read

**Noticed and left alone:**
- Order 39's TB ticker test (`test_sprint1045_tb_prebuilt_response`) still fails now and then under a full `-n 2` run on this PC: a 0.56 s stall against a 0.53 s limit this time. It passes alone and in smaller parallel runs. A looser ratio or a retry would make it reliable. I left it, because it's outside this prompt.
- `backend/_pytest_tmp/` (stale, git-ignored, April 2026) still breaks three repo-wide scan tests locally. Deleting it would clear them.
- `frontend/src/app/global-error.tsx` doesn't call `Sentry.captureException`. Sentry's guide recommends it: React render errors caught by the global error boundary in the browser are otherwise not reported. Server render errors now are, through `onRequestError`.
- **Build telemetry:** the Sentry build plugin sends build telemetry to Sentry by default ("Sending telemetry data on issues and performance to Sentry"). This was never visible before, because DSN builds failed. Setting `telemetry: false` in `withSentryConfig` turns it off. Your call, given the data-handling stance. I didn't change it, because the prompt froze the privacy settings.
- Without `SENTRY_AUTH_TOKEN`, every DSN build warns "No auth token provided. Will not create release." It's harmless, and hidden by `silent: true`.
- No edge-runtime Sentry config exists, before or after. If anything moves to the edge runtime, its errors won't be reported.
- `ci.yml`'s backend audit job doesn't upgrade pip. It audits `-r requirements.txt`, which doesn't include pip, so CVE-2026-3219 doesn't apply there.
- My local backend venv has stale transitive packages with advisories (listed under 26D). It's a dev machine only, and CI and the Docker build install fresh.
- `npx tsc -p tsconfig.test.json --noEmit` reports 184 pre-existing type errors in other test files (for example `AccrualCompletenessSection.test.tsx`, `apiClient.test.ts`). Jest strips types, so none of these fail a run.
- `ruff check scripts/check_license_policy.py` reports one pre-existing fixable finding. `scripts/` isn't in the pre-commit lint glob.

**Out of scope, as the prompt says, listed only:**
- **No pinned constraints file for the backend build.** `requirements.txt` mixes `==` pins and `>=` floors, and transitives are unpinned. The Docker build and CI therefore resolve to whatever is current, which is also why the fresh venv audits clean and the stale local one doesn't.
- **Imported-but-transitive dependencies:** not audited in this order.
- **No version upgrades made**, apart from the pip floor in the audit job, which the prompt asked for.
