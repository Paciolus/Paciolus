STATUS: done

1. **Order 51 · Prompt 50 · Stripe 17** (`prompts/51-p50-stripe-17.txt`). Run 2026-12-28/29, unattended.
   - **Branch:** `prelaunch-queue-3`, nothing pushed. **HEAD before:** `5d790235`. **HEAD after:** `d1ddd582`, plus the records commit that holds this report.
   - **Working tree:** clean at the start and after the records commit. The branch was already 23 commits ahead of `origin/main` (orders 46 to 50, the 2027 sign-off and the queue updates).
   - **Commit:** `d1ddd582` Sprint 1137: stripe 16.0.1 to 17.2.0, API version pinned in code

2. **FINISH WITH**

### Result

stripe is now 17.2.0 and billing does the same as before. No billing logic had to change. #496 failed in CI only because two of our own tests state the expected stripe version, so that each major upgrade gets a review.

### Breaking changes

| Change | Version | Does our code meet it? | What I changed |
|---|---|---|---|
| Saved (pickled) Stripe objects no longer keep the API key. The only change Stripe marks as breaking | 17.0.0 | No. We never pickle Stripe objects | Nothing |
| Stripe API 2026-10-28, 2026-11-18 and 2026-12-16 | 16.1 to 17.2 | No. Stripe lists every change in all three as non-breaking | API version, see below |

Other changes that alter behaviour without being marked as breaking:

| Change | Does our code meet it? |
|---|---|
| Error text is now `[req_x] message` instead of `Request req_x: message` | No. We read the error's type and `code`, never its text |
| A webhook secret made only of spaces is refused | Only if misconfigured. The webhook then answers 400, as for any bad signature |
| Signature errors can now name the last four characters of the signing secret | No. We log neither that text nor the secret |
| true/false, dates and decimals inside lists are sent in a different form | No. We send only text and whole numbers in lists |
| Copying objects, map-type fields, proxy and timeout fixes, async client moves to `httpx2` | No. We don't use these |
| New dispute statuses for appeals | Already safe: a closed dispute that is neither won nor lost leaves access suspended |

### API version

| | Before | After |
|---|---|---|
| Version sent with every request | `2026-09-30.endive` | `2026-12-16.endive` |
| Set by | the library's default | `STRIPE_API_VERSION` in `backend/billing/stripe_client.py` |

The explicit setting is your decision of 2026-12-13, recorded in `tasks/todo.md`. The price check script uses it too. A test fails if a later library update no longer matches it.

**Webhooks:** the handler expects no particular version. It reads both the current layout and the older one for billing periods, and the fields it uses did not change between the two versions.

### What to do in the Stripe Dashboard

**Sandbox, now: probably nothing.** I did not look, because the prompt limits calls to Stripe.

1. Open Developers → Webhooks in the sandbox and select the Paciolus endpoint. Read its API version.
2. If it ends in `.endive`, stop. Stripe says any version within the same major release is safe.
3. If it is older, it should still work, but I recommend replacing it, because an endpoint's version cannot be changed:
   1. Add an endpoint with the same URL and events, payload format **Snapshot** and the latest version.
   2. Put its signing secret in `STRIPE_WEBHOOK_SECRET` on Render.
   3. Delete the old endpoint.

**Live, at cutover:** create the endpoint with payload format **Snapshot** and version `2026-12-16.endive`. The Dashboard offers only the latest version, so take a newer one if it still ends in `.endive`. If it doesn't, stop and have the Stripe changelog read first. This is now in `docs/runbooks/billing-launch.md`, Step 4, and in the cutover list in `ceo-actions.md`.

### Is #496 superseded?

Yes. Close it after the merge.

3. **Tests**

| Check | Result |
|---|---|
| New `test_sprint1137_stripe_wire_contract.py` | 28 passed on 16.0.1 and the same 28 on 17.2.0 |
| `test_stripe_sdk_contract.py` (updated) | 19 passed |
| `test_stripe_price_parity_preflight.py` | 39 passed |
| All 76 test files that mention Stripe or billing | 1,826 passed, 2 skipped |
| Full backend suite, without slow tests | 17,186 passed, 9 skipped, 0 failed |
| ruff | All checks pass |
| mypy | 222 errors, unchanged; the CI limit is 1,011 |
| pip-audit, CI's gate | Clean, with the existing pillow exception |

- **What the new tests cover:** the real billing functions run through the real Stripe library with only the network replaced. They check checkout with trial, coupon and seats; plan change with proration; cancel and reactivate; adding and removing seats; refund and credit amounts; dunning cancellation; all 11 webhook event types; and all 8 subscription statuses. Billing sends no tax settings.
- **First full run:** 11 failures, all in my new webhook tests, which signed their events too early for a long run. I fixed that and ran the whole suite again; the table shows the second run. After it I changed only a placeholder value in that test file and re-ran both contract files (47 passed).
- **Not run:** a real sandbox checkout, the slow tests, PostgreSQL, the Docker image, and the frontend build and tests (no frontend file changed).

## Needs the owner

Nothing stopped the work.

## For the owner to read

- **A sandbox checkout after the deploy is still open.** You asked for one with this upgrade on 2026-12-13. It is CEO action 6e, and Sprint 947 stays open until it is done.
- **The launch runbook lists 6 webhook events, but the code handles 11.** An endpoint set up from that list would miss `charge.dispute.created`, `charge.dispute.closed`, `customer.subscription.created`, `invoice.payment_succeeded` and `invoice.created`. Without the dispute events, a customer who disputes a charge keeps access. I recommend adding all five before cutover. I left the list alone because it is outside this order.
- **An admin credit replaces the customer's Stripe balance instead of adding to it.** Order 11 reported this already and it is unchanged. Two $10 credits leave $10, not $20. I recommend fixing it before live keys.
- **The new customer portal option to pause subscriptions** comes from Stripe's October version. Leave it off in the portal settings unless you want to offer pausing.
