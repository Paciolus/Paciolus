# Stripe Live Cutover (Phase 4.1 / Sprint 447)

**Written:** 2026-12-08, after the sandbox checkout rehearsal passed. **Replaces** the steps in `billing-launch.md`
(Pricing v2, superseded). **Who:** the CEO does every step that touches the live Stripe account, live keys or money;
a Claude session can check each step afterwards (read-only) and run the health checks.

**Prerequisite:** the business bank account is open (Stripe pays out to it). Plan about 60–90 minutes.

Values in this guide come from the code: `shared/plans.json` (prices, limits), `backend/billing/webhook_handler.py`
(events), `backend/config.py` (environment variables and production guards).

---

## 0. Before you start

- [ ] Stripe Dashboard → top-left account menu → **Paciolus** (not the sandbox). Turn **Test mode off**. Every step
      below is in **live mode** unless it says otherwise.
- [ ] Activate the account if Stripe asks: business details (Paciolus LLC, EIN, Florida), representative, and the
      **payout bank account** (the new business account). Statement descriptor: `PACIOLUS`.
- [ ] Settings → Public details: support email `support@paciolus.com`, website `https://paciolus.com`,
      **Terms of service URL `https://paciolus.com/terms`**, **Privacy policy URL `https://paciolus.com/privacy`**.

## 1. Product

Product catalog → **+ Add product** (or edit an existing live "Paciolus Solo" if there is one; check first).

- [ ] **Name:** `Paciolus Solo`
- [ ] **Description** (Stripe Checkout shows it to buyers; matches the pricing page and the sandbox):
      `Solo plan for one practitioner: all 18 audit tools, 100 uploads a month, unlimited clients, PDF, Excel and CSV exports.`

## 2. Prices (on that product)

| Price | Amount | Billing period | Lookup key | Render variable |
|---|---|---|---|---|
| Solo monthly | $100.00 USD | Monthly, recurring | `solo_monthly_v3` | `STRIPE_PRICE_SOLO_MONTHLY` |
| Solo annual | $1,000.00 USD | Yearly, recurring | `solo_annual_v3` | `STRIPE_PRICE_SOLO_ANNUAL` |

- [ ] Do **not** add a trial on the price. The app adds the 7-day trial at checkout.
- [ ] Copy each `price_…` ID (live IDs have no `test` marker; they are not secret).
- [ ] Professional and Enterprise are "Contact us" at launch: no live prices needed (only Solo is self-serve).

## 3. Coupons (Product catalog → Coupons)

| Coupon | Type | Duration | Render variable |
|---|---|---|---|
| `MONTHLY20` | 20% off | Repeating, 3 months | `STRIPE_COUPON_MONTHLY_20` |
| `ANNUAL10` | 10% off | Once | `STRIPE_COUPON_ANNUAL_10` |

- [ ] Copy each coupon **ID** (the code Stripe shows on the coupon page). The pricing page names both offers, so
      both must exist.

## 4. Webhook (Developers → Webhooks → + Add endpoint)

- [ ] **URL:** `https://api.paciolus.com/billing/webhook`
- [ ] **Events** (exactly these 11, the ones the app handles):
      `checkout.session.completed`, `customer.subscription.created`, `customer.subscription.updated`,
      `customer.subscription.deleted`, `customer.subscription.trial_will_end`, `invoice.created`, `invoice.paid`,
      `invoice.payment_succeeded`, `invoice.payment_failed`, `charge.dispute.created`, `charge.dispute.closed`
- [ ] Open the endpoint → **Signing secret** → reveal → this is `STRIPE_WEBHOOK_SECRET` (`whsec…`).

## 5. Customer portal (Settings → Billing → Customer portal, live mode)

- [ ] Allow: update payment method, view invoices, cancel subscription (**at end of billing period**).
- [ ] Turn on the portal (Settings → Billing → "Save" activates it in live mode).

## 6. API keys

- [ ] Developers → API keys (live): reveal the **Secret key** (`sk_live…`) and copy the **Publishable key**
      (`pk_live…`). (The sandbox rehearsal used a restricted key; a restricted live key also works if it can
      write Checkout Sessions, Customers, Subscriptions and Billing Portal sessions, but the standard secret key is
      the simpler choice for launch.)
- [ ] Keep the secret key only in Render. Never paste it into chat, a file, or the repo.

## 7. Render environment (service `paciolus-api`, Environment tab)

Set all of these, then **Save, rebuild and deploy** once:

| Variable | Value |
|---|---|
| `STRIPE_SECRET_KEY` | `sk_live…` (step 6) |
| `STRIPE_PUBLISHABLE_KEY` | `pk_live…` (step 6) |
| `STRIPE_WEBHOOK_SECRET` | `whsec…` (step 4) |
| `STRIPE_PRICE_SOLO_MONTHLY` | live monthly `price_…` (step 2) |
| `STRIPE_PRICE_SOLO_ANNUAL` | live annual `price_…` (step 2) |
| `STRIPE_COUPON_MONTHLY_20` | live `MONTHLY20` coupon ID (step 3) |
| `STRIPE_COUPON_ANNUAL_10` | live `ANNUAL10` coupon ID (step 3) |
| `STRIPE_TERMS_CONSENT_REQUIRED` | `true` (only after the Terms URL in step 0 is saved in **live** mode; otherwise every checkout fails with 400) |

Production refuses to start with a test key, test publishable key or test webhook secret (`config.py`), and Render
then keeps the old image. That is why step 8 checks the deploy SHA.

## 8. Checks after the deploy (a Claude session can do these)

- [ ] Render live deploy is the new one (status `live`, finished after the env change).
- [ ] `https://api.paciolus.com/health/ready` → `billing` is `healthy` (key mode and Solo price mode agree).
- [ ] Startup log shows Stripe billing enabled and no billing-config warnings.
- [ ] `FRONTEND_URL` on Render is `https://paciolus.com` (Checkout's success and cancel pages are built from it).
- [ ] paciolus.com/pricing → Solo → "Start" reaches the plan confirmation page ($100/month, 7-day trial).

## 9. One real-money test (CEO's own card)

The 7-day trial means a new checkout charges nothing on day 0. To see a real charge:

1. [ ] Sign in to paciolus.com with your own account → Pricing → Solo monthly → Stripe Checkout (shows
       `Paciolus Solo`, the description above, "7 days free, then $100.00 per month", and the Terms checkbox).
2. [ ] Pay with your own card. Back on paciolus.com, Settings → Billing shows **Solo, trial**.
3. [ ] Stripe → Developers → Webhooks → endpoint: deliveries are **200**.
4. [ ] Stripe → Customers → you → the subscription → **Update subscription** → end the trial now (Stripe charges
       $100.00).
5. [ ] Confirm the payment succeeded and Settings → Billing shows **Solo, active**.
6. [ ] **Cancel first, then refund** (a refund alone does not cancel): Subscription → Cancel → **Immediately**;
       then Payments → the $100 charge → **Refund** in full.
7. [ ] Settings → Billing shows **Free**; webhook deliveries all 200.

Stripe keeps its processing fee on a refunded charge (about $3.20 at the standard 2.9% + 30¢). Record it in the
books as a merchant-fee expense.

## 10. Afterwards

- [ ] Tell a session "Stripe live done". It records the cutover in `tasks/todo.md` (Phase 4.1), confirms
      `/health/ready`, and watches the first customer checkout's webhooks.
- [ ] Optional, any time: Dependabot #350 (stripe 17) is held until after this cutover.

## If something goes wrong

| Symptom | Cause | Fix |
|---|---|---|
| Deploy fails, old image keeps running | A test key or secret in production | Re-copy from **live** mode; redeploy |
| `/health/ready` billing unhealthy: "key mode and Solo price mode differ" | Test price IDs with a live key | Copy the price IDs again in live mode |
| Checkout 400 mentioning terms | `STRIPE_TERMS_CONSENT_REQUIRED=true` but no live Terms URL | Set the Terms URL (step 0) or set the variable to `false` |
| Paid but still Free in the app | Webhook not reaching the API or wrong secret | Check the endpoint's deliveries; re-copy the signing secret |
| Need to stop selling fast | — | Remove `STRIPE_SECRET_KEY` on Render and redeploy: checkout returns "Billing is not currently available"; existing Stripe subscriptions are untouched |
