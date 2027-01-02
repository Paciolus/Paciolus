# CEO Action Items

> Open actions only the CEO can take, most useful first. Finished items and older plans, word for word:
> [`archive/ceo-actions-cleanup-2027-01-01.md`](archive/ceo-actions-cleanup-2027-01-01.md). Engineering work: [`todo.md`](todo.md).

## Now, in this order

1. [ ] **Counsel review of the Terms and Privacy Policy.** The longest wait. Cheapest route, bids and question list:
   [`reports/counsel-options-2026-12-12.md`](../reports/counsel-options-2026-12-12.md). Ask for one flat-fee review against
   `reports/counsel-note-2026-11-14.md`. Counsel also words: the address and registered agent lines, the Delaware clause
   against the company's formation state, US-only eligibility, "prices exclude applicable taxes", California auto-renewal
   consent, backup removal "within 90 days", and the questions L-3, L-4, L-8, L-14, L-15 and L-19 from the council reports.
2. [ ] **Five to ten CPAs outside your network** try the free plan on their own trial balance while you watch and say
   nothing. Ask the price question. Ask one of them whether credits should leave the sampling population value.
3. [ ] **Stripe rehearsal in test mode**, on a local copy (the live site refuses test keys): the steps are under "Stripe live".
   I can run it with you; it needs your Stripe test keys.
4. [ ] **#484 (database migration):** decide on 2027-01-02.
5. [ ] **Stripe live:** the section below. Point payouts at the business account the same day.
6. [ ] **Launch posts and ten personal messages** (SC-4): one page with who, where and the text.

## Small, any time
- [ ] **Domain:** `paciolus.com` is registered until 2027-02-27. Confirm auto-renew and a valid card, or renew it now.
- [ ] Homepage uptime monitor in Sentry (about $1 a month), or a free UptimeRobot one. The GitHub check can run hours late.
- [ ] Confirm the CPA licence behind "CPA" on the About page is active.
- [ ] Every Monday: `docs/runbooks/account-deletion.md`.
- [ ] Free UptimeRobot monitor on `https://api.paciolus.com/health/deletion-job`.
- [ ] Delete the old SendGrid API key in SendGrid. It no longer works, so nothing depends on it.
- [ ] Move the vendor charges (Render, Neon, Vercel, AI services) to the business card.
- [ ] Security Policy §12: an emergency contact number (a VoIP number is fine).
- [ ] Two quick looks, signed in on the live site: move the materiality slider on a trial balance (results update), and
  upload the same file twice (a message and a button).
- [ ] Music verdict on the overview video; your own voice recording if you want one.
- [ ] Payroll suggestion drafts and the wording table: `reports/sprint-887-wording.md`. After launch is fine.

## Stripe live

Done in one sitting. Test mode stays as it is until the end. The live site refuses test keys, so practise in Stripe test
mode on a local copy first: purchase, three failed payments then a payment, cancel and buy again, a lost dispute, account deletion.

- [ ] Failed-payment retries: set at least three retries and "mark as past due" when they end, so Stripe does not cancel before the date our emails give. Record what was chosen here.

- [ ] Stripe Tax registration monitoring on (free). Radar rule that blocks cards from outside the US. Receipts for successful
  payments and renewal reminders on. Terms URL in the public details, then `STRIPE_TERMS_CONSENT_REQUIRED=true` on Render.
- [ ] Write the live Solo product description from today's plan; Checkout shows it.
- [ ] **Customer Portal** (Stripe Dashboard → Settings → Billing → Customer Portal — works in live or test mode, settings carry over): enable payment-method updates, invoice history, cancel-at-period-end. **Turn plan switching off** (only Solo is sold)
- [ ] **Create live-mode products and prices at Pricing v3.** Build fresh — do not mirror test mode. **4 products, 10 prices, 2 coupons:**
  - **Paciolus Solo** — 2 prices: `$100/mo`, `$1,000/yr` (both flat)
  - **Paciolus Professional** *(Stripe currently labels this "Team" — rename when creating live)* — 2 prices: `$500/mo`, `$5,000/yr` (both flat)
  - **Paciolus Enterprise** *(Stripe currently labels this "Organization" — rename when creating live)* — 2 prices: `$1,000/mo`, `$10,000/yr` (both flat)
  - **Paciolus Professional Seat Add-On** — 2 prices: `$65/mo`, `$650/yr` (both flat — **not graduated**)
  - **Paciolus Enterprise Seat Add-On** — 2 prices: `$45/mo`, `$450/yr` (both flat — **not graduated**)
  - **2 coupons** mirroring test mode: `MONTHLY_20_3MO` (20% off first 3 months), `ANNUAL_10_1YR` (10% off first annual invoice)
- [ ] **Render env vars** → set the live secret key plus all 10 price IDs (see Appendix A Stripe table for full list):
  - `STRIPE_SECRET_KEY`, `STRIPE_PUBLISHABLE_KEY`, `STRIPE_WEBHOOK_SECRET` (live values)
  - 6 base plan price IDs: `STRIPE_PRICE_{SOLO,PROFESSIONAL,ENTERPRISE}_{MONTHLY,ANNUAL}`
  - 4 seat add-on price IDs: `STRIPE_SEAT_PRICE_{PRO,ENT}_{MONTHLY,ANNUAL}`
  - 2 coupon IDs: `STRIPE_COUPON_MONTHLY_20`, `STRIPE_COUPON_ANNUAL_10`
- [ ] **Vercel env vars** → set any `NEXT_PUBLIC_STRIPE_*` IDs the frontend reads directly (publishable key, etc.)
- [ ] Stripe Dashboard → Developers → Webhooks → configure endpoint (all 11 events listed in `docs/runbooks/billing-launch.md` Step 4, including both dispute events; Snapshot payload, API version `2026-12-16.endive` or a later `endive`) → copy the signing secret into `STRIPE_WEBHOOK_SECRET`. Use `https://api.paciolus.com/billing/webhook`.
- [ ] **Run the Sprint 780 price-parity preflight FIRST**, as soon as the live price IDs are set on Render and before any real card is used.

  It reads the ten `STRIPE_PRICE_*` / `STRIPE_SEAT_PRICE_*` env vars, so it has to run **where those variables exist**. Setting them on Render does not put them in your local shell — run it locally with only the secret key exported and it will report every price ID as unset, and `--require-all` will then fail for the wrong reason.

  **Either** run it on the instance, where the live env is already present:
  ```
  ssh srv-d6ie9l56ubrc73c7eq2g@ssh.virginia.render.com
  cd /app && python ../scripts/stripe_price_parity_preflight.py --require-all
  ```
  **or** export the same ten values locally first (copy them from Render → paciolus-api → Environment), then:
  ```
  STRIPE_SECRET_KEY=sk_live_... python scripts/stripe_price_parity_preflight.py --require-all
  ```
  It retrieves every one of the ten Price objects and asserts the amount Stripe will charge equals the amount `billing/price_config.py` intends and the pricing page displays — plus currency, billing cadence, active state, and that no test-mode price is wired into live. **Exit 0 or do not continue.** Capture the output as launch-dossier evidence. This is the check that did not exist when test mode drifted to v2 prices while the page said v3.
- [ ] **Run the Sprint 719 preflight runner** second, before flipping live env vars, against the same endpoint: `scripts/stripe_live_preflight.sh https://api.paciolus.com/billing/webhook`. The runner bails on the first non-200. Fires every event type the webhook handler supports; bails on the first non-200. **Do NOT proceed if any event fails.** Capture the script output as evidence in the launch dossier.
- [ ] **Verify the production-mode Stripe-secret format guard**: after setting live env vars on Render, confirm Render boot logs do NOT contain `STRIPE_SECRET_KEY is a TEST-mode key` or any `_test_` rejection. Sprint 719 added a startup hard-fail for this misconfiguration; if the boot succeeds, the format check passed.
- [ ] Sign `tasks/archive/pricing-launch-readiness.md` Section 7 (Code Owner + CEO lines) → mark **GO**
- [ ] Manual test: click "Manage Billing" from `/settings/billing` → confirm it opens the Stripe Customer Portal
- [ ] Real-money smoke test: subscribe to **Solo monthly** (lowest tier — now $100) with a real card → confirm the subscription appears in Stripe Dashboard and in the admin dashboard → cancel → confirm webhook delivery → refund the charge
- [ ] Monitor Stripe Dashboard → Developers → Webhooks for 24 hours → confirm delivery ≥99%
- [ ] **Post-cutover cleanup** (after live mode is verified): bulk-archive all test-mode prices in Stripe Dashboard. Test mode is now decoupled from production.
- [ ] `/health/ready` shows `billing: healthy`, and the confirmation email arrives once with the right date and price.

### Stripe settings on Render

Code reference: `backend/billing/price_config.py` (Pricing v3, Phase LXIX). 13 vars total.

| Variable | Maps to Stripe price | Notes |
|---|---|---|
| `STRIPE_SECRET_KEY` | n/a | Live secret key from Stripe Dashboard |
| `STRIPE_PUBLISHABLE_KEY` | n/a | Live publishable key |
| `STRIPE_WEBHOOK_SECRET` | n/a | From the webhook endpoint you configure in Stripe |
| `STRIPE_PRICE_SOLO_MONTHLY` | Solo $100/mo | flat |
| `STRIPE_PRICE_SOLO_ANNUAL` | Solo $1,000/yr | flat |
| `STRIPE_PRICE_PROFESSIONAL_MONTHLY` | Professional $500/mo | flat |
| `STRIPE_PRICE_PROFESSIONAL_ANNUAL` | Professional $5,000/yr | flat |
| `STRIPE_PRICE_ENTERPRISE_MONTHLY` | Enterprise $1,000/mo | flat |
| `STRIPE_PRICE_ENTERPRISE_ANNUAL` | Enterprise $10,000/yr | flat |
| `STRIPE_SEAT_PRICE_PRO_MONTHLY` | Professional Seat Add-On $65/mo | flat (was graduated in Sprint 439 — replaced in Phase LXIX) |
| `STRIPE_SEAT_PRICE_PRO_ANNUAL` | Professional Seat Add-On $650/yr | flat |
| `STRIPE_SEAT_PRICE_ENT_MONTHLY` | Enterprise Seat Add-On $45/mo | flat |
| `STRIPE_SEAT_PRICE_ENT_ANNUAL` | Enterprise Seat Add-On $450/yr | flat |
| `STRIPE_COUPON_MONTHLY_20` | n/a | 20%-off-first-3-months coupon ID |
| `STRIPE_COUPON_ANNUAL_10` | n/a | 10%-off-first-annual-invoice coupon ID |

## Go-live check

- [ ] In a private browser window: register, confirm the email, buy Solo with a real card, upload a trial balance, download a PDF,
  cancel, refund.
- [ ] Watch Sentry, the Render logs and the Stripe webhooks for 24 hours.
- [ ] About two weeks after the first real payment: nothing to change on DMARC (already `p=quarantine`); check the reports.

## Later

### Once Paciolus is profitable
- [ ] **AICPA Audit Sampling Guide, 2025 edition** (about $120; owner 2026-12-28: not before profit). Buy it, compare its confidence-factor tables with the sampling tool's, and if they match change the edition in `backend/standards_registry.py`, then run `python scripts/generate_standards_ts.py` and rebuild the samples. Until then the tool cites the 2019 edition.

- Business address and registered agent service (CO-7): once there is revenue.
- EU representative and data protection officer: deferred, US-only launch.

## Deferred — SOC 2 (revisit when enterprise demand materializes)

Deferred per CEO directive 2026-03-23. Not required for launch. The engineering scaffolding (docs, templates, CI gates) remains in the codebase and can be activated without rewriting.

**Decisions already made:** Grafana Loki (SIEM), pgBackRest→S3 (cross-region DR, ~$5/mo), AWS Secrets Manager (secrets vault backup, ~$5/mo).

**Pending when SOC 2 is reactivated:**
- Penetration test vendor ($5K–30K) — Sprint 467
- Bug bounty program (existing VDP sufficient for now) — Sprint 468
- SOC 2 auditor + observation window ($15K–50K) — Sprint 469
- Evidence collection: Q1 access review, Q1 risk register review, DPA acceptance outreach, GPG commit signing, backup integrity check, data-deletion end-to-end test, encryption verification screenshots, security training (5 modules), weekly security review cadence, backup restore test, PagerDuty/on-call rotation
