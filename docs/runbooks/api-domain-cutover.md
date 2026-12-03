# Runbook: move the API to `api.paciolus.com` (Phase 4.3 / Sprint 868)

**Why.** The API answers at `paciolus-api.onrender.com`, a different *site* from `paciolus.com`. Its sign-in
cookies are therefore third-party cookies, and Safari and every iPhone browser block those. `api.paciolus.com` is
the same site as `paciolus.com`, so the same cookies become first-party. No backend code changes.

**Deadline:** 2026-12-08 (the hard checkpoint in `tasks/todo.md`; no two production cutovers in the final week).

**Who:** steps 1–2 are the CEO's, in the Render and Vercel dashboards (about 15 minutes plus certificate time).
Steps 3–7 can be done by any session.

**Gate:** `scripts/check_api_domain.py`, a read-only check that never signs in. It must PASS before step 4 and again after.

```
python scripts/check_api_domain.py https://paciolus-api.onrender.com   # baseline — PASS (2026-12-03)
python scripts/check_api_domain.py https://api.paciolus.com            # FAIL until steps 1–2 are done
```

On 2026-12-03, `api.paciolus.com` resolved to Vercel (`64.29.17.1`, `216.198.79.65`; DNS is Vercel's,
`ns1/ns2.vercel-dns.com`). It answered `404 DEPLOYMENT_NOT_FOUND`, which the check reports as `render_origin: FAIL`.

---

## What changes and what does not

| | Changes? |
|---|---|
| Render service, its env vars, `CORS_ORIGINS` | **No.** The browser's origin is still `https://paciolus.com`; CORS and the CSRF Origin check read that. |
| Cookies (`SameSite=None; Secure`, host-only, refresh cookie `path=/auth`) | **No code change.** They are now set by `api.paciolus.com`, so they are first-party. |
| `paciolus-api.onrender.com` | **Keeps working.** Render serves both names. Never remove it: it is the rollback path. |
| Vercel `NEXT_PUBLIC_API_URL` | **Yes** → `https://api.paciolus.com`, then a redeploy (the value is built into the bundle; CSP `connect-src` follows it in `src/proxy.ts`). |
| Signed-in users | **Signed out once.** Cookies set by the old host are not sent to the new one. Do it at a quiet hour. |
| Stripe webhook | Only once billing is live (Phase 4.1). Register the endpoint at `https://api.paciolus.com/billing/webhook`; the signing secret is per endpoint. |

---

## Steps

### 1. Render: add the custom domain (CEO)
Render Dashboard → service **paciolus-api** (`srv-d6ie9l56ubrc73c7eq2g`) → **Settings → Custom Domains → Add**
`api.paciolus.com`. Render shows the DNS target, normally a **CNAME to `paciolus-api.onrender.com`**. Use the value
Render shows if it differs.

### 2. Vercel DNS: point `api` at Render (CEO)
1. Vercel → **Project → Settings → Domains**. If `api.paciolus.com` is listed on any Vercel project, **remove it
   there first**. Otherwise Vercel keeps answering for it.
2. Vercel → **Domains → paciolus.com → DNS Records**. Delete any existing `api` record (A, ALIAS or CNAME). Add
   **CNAME `api` → `paciolus-api.onrender.com`** (the target from step 1), TTL 60.
3. Back in Render, click **Verify** next to the domain and wait until the certificate shows **Issued**. This is
   usually minutes, sometimes up to an hour.

### 3. Gate (session)
```
nslookup -type=CNAME api.paciolus.com 8.8.8.8     # canonical name = paciolus-api.onrender.com
python scripts/check_api_domain.py https://api.paciolus.com
```
Every line must be PASS:
- `tls`: Render's certificate, not Vercel's.
- `render_origin`: the `x-render-origin-server` header.
- `ready`: `healthy`.
- `cors_preflight` / `cors_simple`: both origins allowed with credentials.
- `hsts`.

Do not continue on any FAIL.

### 4. Switch the frontend (session or CEO)
Vercel → Project → **Settings → Environment Variables** → `NEXT_PUBLIC_API_URL` (Production) =
`https://api.paciolus.com` → **Deployments → Redeploy** the current production deployment. Leave the "use existing
build cache" box unchecked: the variable must be rebuilt into the bundle.

### 5. Verify in a browser (session, then the CEO on iPhone)
On `https://paciolus.com` with DevTools open:
1. The response headers' `Content-Security-Policy` `connect-src` includes `https://api.paciolus.com`.
2. Sign in. In the Network tab, `/auth/login` goes to `api.paciolus.com` and sets two cookies on that host. In
   Application → Cookies, `api.paciolus.com` shows the access cookie (path `/`) and the refresh cookie (path `/auth`).
3. Reload twice. You are still signed in, and `/auth/refresh` returns 200.
4. Run a trial balance end to end and download the PDF.
5. **A1 on iPhone (CEO):** sign in, run a TB, reload, idle 20 minutes, run again. This is the acceptance test for
   Sprint 868. Note: Safari caps cookies from a CNAME'd subdomain at 7 days, so "remember me" lasts at most a week there.

### 6. Repoint the monitors (session)
- `.github/workflows/uptime-check.yml` → `API_BASE: https://api.paciolus.com` (one-line PR).
- Sentry uptime monitor **"paciolus-api /health/ready"** → URL `https://api.paciolus.com/health/ready`. Use the
  Sentry MCP `update_uptime_monitor`, or Sentry → Alerts → Uptime.
- Any external keyword monitor (O-3, if set up) → the same URL.
- `scripts/smoke_test_render.sh` default `BASE_URL`, and the URLs in `docs/runbooks/backup-restore.md` §5 smoke test.

### 7. Record it
- `tasks/todo.md`: tick Sprint 868 and Phase 4.3 with the date and the step 3/5 results. Re-scope or close the A1
  interim "browser is blocking our sign-in cookie" message (`src/lib/sessionEndNotice.ts`). It stays harmless as
  a fallback.
- `docs/02-technical/DEPLOYMENT_ARCHITECTURE.md`: API URL.

---

## Rollback

The old hostname never stopped serving, so rollback is one variable:

Vercel `NEXT_PUBLIC_API_URL` → `https://paciolus-api.onrender.com` → Redeploy. Users are signed out once more. Leave
the Render custom domain and DNS record in place; they do no harm, and the next attempt starts at step 3.

Roll back when:
- step 5 fails in a way you cannot fix in minutes (sign-in loops, CORS errors in the console), or
- `/health/ready` on the new name is not `healthy` while the old name is.

## Afterwards (not part of the cutover)
- Once only `api.paciolus.com` is used by the frontend, the cookies could move from `SameSite=None` to `Lax`. That
  is a stronger CSRF default, because same-site requests still carry them. It is an auth-cookie change, so it needs
  its own sprint and a read of `docs/04-compliance/` first.
- The Stripe webhook endpoint belongs on `api.paciolus.com` from the first live registration (Phase 4.1).
