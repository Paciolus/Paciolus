# Todo cleanup 2026-12-07 — full text of shortened items

Verbatim from `tasks/todo.md` before the 2026-12-07 cleanup; each item was done or re-stated in one line.

> **CEO — in this order** (detail in `ceo-actions.md`):
> 1. **Connect Stripe (restricted key, test mode) and Neon (read-only role) to Claude Code** — commands in ceo-actions.
> 2. **Step 5 + A1 (~25 min) — decides the launch shape.** Computer: sign in at paciolus.com, reload twice, still signed
>    in, run a TB. iPhone: sign in, run a TB, reload, idle 20 minutes, run again. (Everyone was signed out once by the
>    api switch.) Record the result under A1 below.
> 3. Delete the SendGrid API key in the SendGrid dashboard (already dead — 401; no urgency).
> 4. Business bank account (Mercury recommended) before Stripe live; then Phase 4.1.
> 5. Optional: a `$.status == healthy` assertion on Sentry uptime monitor 11126252 (UI only).
> 6. Every Monday: `docs/runbooks/account-deletion.md` (CO-5). One-time: `python scripts/set_superadmin.py --email <you>`
>    in the Render Shell.
>

> - [x] **Sprint 915 (P0) — replace SendGrid with Resend. LIVE + VERIFIED 2026-12-06 00:55 UTC.** #389 merged
>       (`722fc4c0`, Render live SHA = `main`, healthy). Contact form → Resend → ImprovMX → CEO Gmail inbox (00:49:40);
>       real signup `+signup1205` → verification email in inbox (00:51:57) → verified → TB run 200 (00:55:03). SendGrid
>       removed: `s1`/`s2._domainkey` + `em8369` CNAMEs deleted (Vercel CLI), `SENDGRID_*` env vars deleted on Render
>       (saved without deploy; the next deploy applies it). **Left (CEO): delete the API key in the SendGrid dashboard**
>       (it already answers 401). History: Code done 2026-12-05 in PR #389. **CEO part done
>       2026-12-05:** Resend account (Google sign-in), domain `paciolus.com` (us-east-1) — Resend now publishes a DKIM TXT
>       `resend._domainkey` + CNAMEs `send`/`rsend` → `*.forge.rmta.net` (not the MX + SPF TXT described below), live in
>       Vercel DNS; `RESEND_API_KEY` on Render. Left: merge #389, verify deploy SHA, signup + contact-form test, then
>       remove SendGrid (key + `s1`/`s2._domainkey` and `em8369` CNAMEs + `SENDGRID_*` env vars on Render). Found 2026-12-04: the SendGrid 60-day trial ended and the
>       production `SENDGRID_API_KEY` returns **401** (Render log 19:44 UTC, contact form). **Every outbound email is
>       down** — signup verification, password reset, contact form — so a new user cannot verify. CEO decision
>       2026-12-04: switch to Resend's free tier (3,000/month, 100/day) before launch rather than pay SendGrid
>       Essentials (~$20/month). Engineering (a session): swap the sender in `backend/email_service.py` (keep
>       `EmailResult`, the dev-mode skip and the `safe_background_email` ERROR log), `RESEND_API_KEY` in `config.py`,
>       drop `sendgrid` from requirements, update the ~34 test files that mention SendGrid; name Resend in place of SendGrid
>       on the Privacy page (`frontend/src/app/(marketing)/privacy/page.tsx`, `policies.generated.ts`), the
>       Subprocessor List and the other `docs/04-compliance` docs + runbooks that name it (flag the Privacy change in
>       the counsel package). Production test: one real signup end to end and one contact-form submission
>       arriving in the CEO's Gmail. CEO part: see CEO asks → "A7 — email sending". Cancel nothing at SendGrid
>       until Resend is verified live; then delete the SendGrid API key and the SendGrid DNS records.

> - [ ] **Sprint 860** — PR #336: 2025 and 2026 figures signed off by the CEO 2026-12-05 (with user-visible
>       sources); awaits merge before 2026-12-15. The "Tax year 2025 only" fallback (#379) is no longer needed.

> - [ ] **Sprint 868 / Phase 4.3** — `api.paciolus.com` on Render, by 2026-12-08 (re-scoped 2026-12-01, see the sprint).
>       Runbook ready 2026-12-03: `docs/runbooks/api-domain-cutover.md`. **Steps 1–3 done 2026-12-05:** custom domain
>       added on Render (CEO), `CNAME api → paciolus-api.onrender.com` in Vercel DNS (session, CLI), certificate issued,
>       `check_api_domain.py https://api.paciolus.com` → PASS on every line. **Step 4 done 2026-12-06 ~01:40 UTC:** Vercel
>       `NEXT_PUBLIC_API_URL` = `https://api.paciolus.com` (Production only; Preview/Development keep `onrender`),
>       production redeployed without build cache; live bundle and CSP `connect-src` both show `api.paciolus.com`; the
>       browser's `/auth/refresh` goes to `api.paciolus.com` with no CORS/CSP errors. Sentry uptime monitor 11126252
>       repointed to `https://api.paciolus.com/health/ready`. **Left (CEO): step 5 signed-in checks** (sign in, reload
>       twice, still signed in, run a TB) **and A1 on the iPhone.** Everyone was signed out once by the switch.
>       Vercel CLI note: `vercel env rm NAME production` removes the variable from *every* environment; re-add each
>       (`vercel env add NAME preview "" --value … --yes` for all Preview branches).
>       `api.paciolus.com` is also the Stripe webhook target.

> - [ ] **Phase 4.1 / Sprint 447** — Stripe live at Pricing v3, Solo only; one real-money checkout verified, then refunded.
>       Blocked on 4.3 (Sprint 871 is merged). If A1 passes and 4.3 misses 2026-12-08, register the live webhook on
>       `paciolus-api.onrender.com` instead and add the `api.` endpoint later (report T-1). Cutover checklist additions:

> - [ ] **FIRST (CEO 2026-12-05) — connect Stripe (restricted key, test mode first) and Neon (read-only role) to Claude
>       Code** via `claude mcp add` (commands in `ceo-actions.md`), then restart. Optional: Vercel MCP; later Cloudflare.

> - [x] **Uptime monitor (O-3) — exists (found 2026-12-05):** Sentry uptime monitor 11126252 on `/health/ready`, every
>       5 min, 2 failures → email via alert rule "Outage or missed backup" (fired 2026-12-02). Optional: a `$.status ==
>       healthy` assertion in the Sentry UI (the MCP cannot set it); repoint to `api.paciolus.com` after cutover step 4.
>       Original ask, superseded: sign up for a free keyword monitor on `https://paciolus-api.onrender.com/health/ready`
>       that alerts unless the body contains `"status":"healthy"` (a degraded service still answers 200). Better Stack's
>       free tier also gives a public status page (QA-5). Launch review A7 promotes this and the Render health check to P0.

> - [x] **A7 — email sending (P0) → Resend (Sprint 915) — done 2026-12-06** (CEO set up Resend; tests passed). Original: SendGrid trial ended; its key returns 401 (2026-12-04). CEO,
>       ~15 minutes: (1) sign up at resend.com (free); (2) **Domains → Add Domain** → `paciolus.com` → add the DNS
>       records it shows (DKIM TXT, plus MX + SPF TXT on the `send` subdomain) in Vercel DNS — leave the root MX/SPF
>       (ImprovMX) and `_dmarc` untouched — and wait for **Verified**; (3) **API Keys → Create** → *Sending access*,
>       domain `paciolus.com` → paste into Render → `paciolus-api` → Environment → `RESEND_API_KEY`. Order: **the key goes on
>       Render before #389 merges** — the new code refuses to start in production without it. Then one real
>       signup end to end on production (email arrives, verify, run a TB).

> - [ ] **Business bank account (before Stripe live, Phase 4.1) — CEO 2026-12-03: an online bank.** Open a Paciolus LLC
>       account at Mercury, Relay or Bluevine (no monthly fee, ACH for Stripe payouts, a business debit/credit card, CSV
>       export). Bring the EIN (IRS.gov, free, ~10 min, if not yet issued), the Florida Articles of Organization, a
>       one-page single-member operating agreement and ID. Then point Stripe payouts at it, move the recurring vendor
>       charges (Render, Neon, Vercel, Anthropic, OpenAI) to the business card, and tell Claude so the private books
>       (Drive) record the new account.
