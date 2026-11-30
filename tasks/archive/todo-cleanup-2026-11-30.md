# Todo cleanup — 2026-11-30

Items removed from `tasks/todo.md` because they were verified done or moot. Each keeps its original text.

- Decide on `57c79d91` (Sprint 886 sample regeneration, committed by another session onto this branch): leave it here, or move it onto `sprint-886-export-fidelity` (still at `61312c4e`) before 886 is pushed.
  **Closed 2026-11-30:** moot — `57c79d91` is on `main` (merged with Sprints 883–887).
- Merge order 883 → 884 → 885 → 886 → 887, then push.
  **Closed 2026-11-30:** done — Sprints 883–887 are all on `main` (e.g. `f5215465`, `7251e22c`, `b5e14997`).
- On deploy: migration `c3e7a1f9d524` (`tool_runs.flag_count`) runs; runs recorded before it show "Results unavailable" — confirm the live deploy SHA and the migration head.
  **Closed 2026-11-30:** verified — Render log 2026-11-25 03:08 UTC: `Running upgrade b9d3f6a2c418 -> c3e7a1f9d524`, then on to head `d881b3c5e7f9`; live deploy SHA = `main` (2026-11-30).
- 14H: three upload E2E tests fail locally because the session does not survive a page load. Cause found by Sprint 874 (#327): `/auth/refresh` needs a CSRF token the page loses on reload — re-run after it deploys.
  **Closed 2026-11-30:** resolved by Sprint 900 (#342): the cause was the 5/minute login limit; the spec signs in once per worker and runs against the real backend. E2E passed on #342 and on `main`.
- 14G PostgreSQL job runs `alembic upgrade head`; enum round-trip; schema parity; upgrade from existing rows.
  **Closed 2026-11-30:** moved to Sprint 901 (PR #356): the PostgreSQL job builds an empty database from the migrations and checks enum labels, tables and columns against the models.
- 14G go-ahead: rebuild the migration chain (squashed baseline from the models) so a fresh PostgreSQL can be built.
  **Closed 2026-11-30:** CEO go-ahead 2026-11-30 (production's labels); built as Sprint 901 (PR #356).
- **After merge:** the public sample `/samples/paciolus-sample-je-testing-memo.pdf` (Sprint 865) still prints "Total Journal Entries Tested" — regenerate it the Sprint 865 way, and check `je-memo-proof-summary.png`.
  **Closed 2026-11-30:** merged into the Sprint 887 item "Regenerate `sample-reports/` and the public JE sample memo" (same file, same fix).

**Sprint 889** has no open items left; its section was removed from `tasks/todo.md` (history: `archive/todo-cleanup-2026-11-25.md`).
- **E2E as a required check (CEO):** Sprint 889 made the Playwright job run; it was red on `main` from 2026-11-20 until Sprint 900 and nobody saw it, because it is not a required status check. Recommendation: add "E2E Smoke Tests (Playwright)" to `main`'s required checks once Sprint 900 is merged and green.
  **Closed 2026-11-30:** done — CEO approved; added to `main`'s required checks after `main` went green on `a673da23` (13 required checks).
- Alarm for GitHub disabling scheduled workflows after 60 idle days (the other half of the PR #312 item).
  **Closed 2026-11-30:** done — PR #358 (`42b50e80`): the daily backup checks in to Sentry cron monitor `backup-pg-dump-daily`; a missed or error check-in raises a Sentry issue (project issue alert notifies). Secret `SENTRY_CRON_DSN` set; first check-in ok.
