# Todo cleanup 2026-12-09

Sections removed from `tasks/todo.md` by the 2026-12-09 records PR, verbatim. Reason for each:

- **Sprint 868** — done: `api.paciolus.com` live 2026-12-06 (all five runbook steps); computer checks 2026-12-07; A1
  iPhone check passed 2026-12-07 23:15–23:33 UTC (after Sprint 919). The START HERE P0 list already records it as done.
- **Sprint 875** — its leftover Low items were all done by Sprint 914 (#385, merged and live 2026-12-06): re-entered
  passwords go through `auth.verify_reauth_password` under the sign-in lockout; impersonation revocation is shared and
  refuses when it cannot be recorded; refresh-token chains have a 7/30-day maximum and keep remember-me across
  rotation. Tests: `backend/tests/test_sprint_914_auth_leftovers.py`. Re-checked 2026-12-09 for Sprint 925.

---

### Sprint 868: Sessions die every 15 minutes when the refresh cookie is not sent
**Status:** PENDING. **Priority:** P0 (before launch). **Owner:** C + CEO (DNS).
Seen 2026-11-15: in a browser that does not send the `paciolus-api.onrender.com` refresh cookie from
`paciolus.com` (third-party cookie), every reload signs the user out, and the session ends when the 15-minute access
token expires — mid-analysis ("Please sign in to run diagnostics"). The API on a separate site is the cause; Phase 4.3
(`api.paciolus.com`, first-party) is the fix. Re-test reload and 20-minute idle after the move. The spinner half of
this was fixed in PR #313.
**Re-scoped 2026-12-01 (launch review CR-1):** both auth cookies are set by `paciolus-api.onrender.com` with
`SameSite=None` (`routes/auth_routes.py:130-138`), the login body omits the token (`:247`) and the frontend sends no
bearer (`utils/authMiddleware.ts:64-69`). A browser that *blocks* third-party cookies (Safari, every iPhone browser)
may therefore lose the session on the first data call, not after 15 minutes. The A1 iPhone check settles it.
- [x] **Prepared 2026-12-03 (merged #378, `e9645ff4`):** runbook [`docs/runbooks/api-domain-cutover.md`](../docs/runbooks/api-domain-cutover.md)
      (CEO steps 1–2, gate, switch, browser checks, monitors, rollback) and the read-only gate
      `scripts/check_api_domain.py` (TLS, `/health/live` + `/health/ready`, Render origin, CORS preflight and simple
      request with credentials for both frontend origins, HSTS; `tests/test_check_api_domain.py`, 12). Baseline
      2026-12-03: `paciolus-api.onrender.com` PASS on all 9 checks; `api.paciolus.com` resolves to Vercel and FAILs
      `render_origin` (404 `DEPLOYMENT_NOT_FOUND`). Review: no backend change is needed — the browser origin stays
      `https://paciolus.com`, so `CORS_ORIGINS` and the CSRF Origin check are unchanged; cookies are host-only and
      become first-party; CSP `connect-src` follows `NEXT_PUBLIC_API_URL`. Every signed-in user is signed out once.
- [ ] CEO (runbook steps 1–2, ~15 min): Render → paciolus-api → Custom Domains → add `api.paciolus.com`; Vercel → remove
      `api.paciolus.com` from any Vercel project, then DNS `api` CNAME → `paciolus-api.onrender.com`; Render → Verify
      until the certificate is issued. **By 2026-12-08.**
- [ ] Engineering (runbook steps 3–7): gate PASS → Vercel `NEXT_PUBLIC_API_URL` → `https://api.paciolus.com` + redeploy →
      browser checks → repoint uptime-check.yml, the Sentry uptime monitor and the Stripe webhook (at 4.1). Rejected: a Vercel `/api` rewrite (100 MB uploads through the proxy; per-IP limits see Vercel).
      Stopgap only if the domain slips: a bearer token held in memory.
- [ ] Acceptance on iPhone (and a Mac if one is available): sign in, reload twice, idle 20 minutes, run a tool, complete
      a test-mode checkout. Note: Safari caps this cookie at 7 days.


---

### Sprint 875: Concurrent wrong passwords bypassed the 5-attempt lockout
**Open items only** (2026-11-25 cleanup; full history in [`archive/todo-cleanup-2026-11-25.md`](archive/todo-cleanup-2026-11-25.md)).

- [ ] Not in this PR (same review, Low): re-entering the current password on email change / password change / account
      delete has no attempt limit (`auth.py:667,727`, `auth_routes.py:570`); a revoked impersonation token can stay
      valid if a worker's first Redis probe fails (`shared/impersonation_revocation.py`); refresh-token chains have no
      absolute maximum and remember-me is lost after the first rotation (`auth.py:886`).

