STATUS: done

1. **Order 11 · Prompt 22 · Admin billing actions** (`prompts/11-p22-admin-billing-actions.txt`). Run 2026-12-23, unattended.
   - Branch: `prelaunch-queue`. HEAD before: `c3bd6957`. The working tree was clean at the start. The branch has no upstream on origin (it has never been pushed), so "matches origin" doesn't apply. It was 21 commits ahead of `origin/main` (`6d100316`), all from earlier pre-launch orders (`e3ef639c` … `c3bd6957` fix: records — pre-launch order 10 done).
   - Needs first: blank. After: blank. No stop condition applied.
   - Commits I made:
     - `3ec32a99` Sprint 1001: admin billing actions report what they did (refunds and credits need Stripe's confirmation, cancellation and plan override say they change Paciolus only)
     - The next commit adds this report and ticks the queue row in `tasks/todo.md` (a `fix:` records commit). HEAD after is that commit (see `git log -1`).

   **How I confirmed each problem before changing anything** (I found each by function name and snippet; the line numbers had moved a little):
   - 22A: `admin_issue_refund` and `admin_issue_credit` (`backend/billing/admin_customers.py`) had exactly the reported shape: `if is_stripe_enabled(): stripe.Refund.create(...)` / `stripe.Customer.modify(...)`, then `_create_audit_entry(...)` and `{"success": True, "message": "Refund of $X issued"}` either way. With Stripe off, the new tests got 200 plus an audit entry (refund and credit). The refund response was also never checked: a refund that Stripe returned as `failed` still reported success. Provider exceptions already gave 502 with no audit entry, because the exception was raised before the entry was written. Those 2 tests passed before the fix.
   - 22B: `admin_force_cancel` returned "Subscription canceled immediately" / "Subscription canceled at period end" and made no Stripe call (the Sprint 849 comment says the immediate path is local only). The page had "Cancel Subscription" and "Cancel immediately (instead of at period end)".
   - 22C: the only use of `effective_immediately` was `"immediate": effective_immediately` in the audit details. The docstring said "Stripe sync deferred to webhook", and nothing calls Stripe. The page always sent `true`.
   - Before the fix, 13 of the 15 new backend tests failed and the 3 new page tests failed against the old page.

2. **FINISH WITH**

| Item | Outcome | Files changed | Tests added |
| --- | --- | --- | --- |
| **22A · Refunds and credits** | **Fixed.** When Stripe isn't configured, both raise `PaymentProviderUnavailable`, which the route turns into **503**. A Stripe exception, or a refund that Stripe returns as `failed`/`canceled` or without an id (`PaymentProviderRejected`), is a **502**. A credit where Stripe's returned customer id doesn't match also counts as rejected. The audit entry is written only after Stripe answers, and it now records `stripe_refund_id` + `stripe_refund_status`, or `stripe_customer_id` + `stripe_balance_after_cents`. Every failure branch calls `db.rollback()` and writes no audit entry. No local demo or existing test relied on the silent success: the only existing refund/credit tests are the 409/422 target-mismatch tests, which fail before the service runs. | `backend/billing/admin_customers.py`, `backend/routes/internal_admin.py` | `TestRefundNeedsTheProvider` (5: disabled → 503 with no Stripe call and no entry; exception → 502 with no entry; `failed` and `canceled` → 502 with no entry; success → 200, Stripe called with the exact arguments, entry holds the refund id and status). `TestCreditNeedsTheProvider` (3: disabled, exception, success). `TestServiceRefusesWithoutProvider` (1). |
| **22B · Cancellation** | **Fixed.** The operation stays local. Responses: "Access revoked in Paciolus. Billing continues until the subscription is cancelled in Stripe." and "End-of-period cancellation recorded in Paciolus. Billing continues until the subscription is cancelled in Stripe." The audit details now include `action` ("Revoke access in Paciolus" / "Record end-of-period cancellation in Paciolus") and `note` (the billing sentence), next to the existing reason, immediate flag and old status. The page shows the notice next to the action. The success toast on the admin page now shows the server's message as its description; before, it said only "Action completed". | `backend/billing/admin_customers.py`, `backend/routes/internal_admin.py` (docstring), `frontend/src/app/internal/admin/customers/[orgId]/page.tsx`, `frontend/src/hooks/useInternalAdmin.ts` (error fallback) | `TestCancellationSaysItIsPaciolusOnly` (3: both modes check the exact message and audit wording, assert `get_stripe` is never called and the fake records no calls, and check the local state change; plus a source check that "Subscription canceled" is gone). `AdminCustomerDetailPage.test.tsx` (2: labels and notice; submit sends `immediate: true` and the toast shows the server message). `test_internal_admin.py` `TestForceCancel` now asserts the exact new messages. |
| **22C · Plan override timing option** | **Fixed.** `effective_immediately` is removed from `PlanOverrideRequest`, `admin_plan_override`, the route, the page, the hook type, `test_internal_admin.py`, `test_authorization_gaps.py`, `useInternalAdmin.test.ts` and `scripts/openapi-snapshot.json` (regenerated; drift check clean). Docstring: "Immediately change the plan in Paciolus and record the administrator's reason. This does not change what Stripe bills." The audit details drop `immediate` and add `note`. The response and the page both state the last sentence. | `backend/schemas/admin_customer_schemas.py`, `backend/billing/admin_customers.py`, `backend/routes/internal_admin.py`, page, hook, tests, `scripts/openapi-snapshot.json` | `TestPlanOverrideHasNoTimingOption` (3: field and parameter gone; exact docstring; the response ends with the Stripe sentence, no provider call, no `immediate` in the audit entry, tier changed). `AdminCustomerDetailPage.test.tsx` (1: the sentence is shown and the request body has no `effective_immediately`). |

**Every admin-facing label that changed (old → new)**

| Where | Old | New |
| --- | --- | --- |
| Page, action button | Cancel Subscription | Cancel in Paciolus |
| Page, cancel modal heading | Cancel Subscription | Cancel in Paciolus |
| Page, cancel modal notice | (none) | This changes access in Paciolus only. Billing continues until the subscription is cancelled in Stripe. |
| Page, cancel checkbox | Cancel immediately (instead of at period end) | Revoke access in Paciolus now (instead of recording an end-of-period cancellation) |
| Page, cancel submit (checkbox off / on) | Cancel Subscription | Record end-of-period cancellation in Paciolus / Revoke access in Paciolus |
| Page, plan override modal | (none) | Immediately changes the plan in Paciolus. This does not change what Stripe bills. |
| Page, success toast | "Action completed" | "Action completed" plus the server's message underneath |
| Hook, cancel error fallback | Failed to cancel subscription | Failed to cancel in Paciolus |
| API, cancel response (immediate) | Subscription canceled immediately | Access revoked in Paciolus. Billing continues until the subscription is cancelled in Stripe. |
| API, cancel response (period end) | Subscription canceled at period end | End-of-period cancellation recorded in Paciolus. Billing continues until the subscription is cancelled in Stripe. |
| API, plan override response | Plan changed from X to Y | Plan changed in Paciolus from X to Y. This does not change what Stripe bills. |
| API, refund response | Refund of $X issued | Refund of $X issued in Stripe (refund re_…, status …) |
| API, credit response | Credit of $X issued | Credit of $X applied in Stripe (customer cus_…, balance now N cents) |
| API, refund/credit error with Stripe off | (silent success, 200) | 503: Stripe is not configured on this server. No refund/credit was issued and nothing was recorded. |
| API, refund/credit error from Stripe | 502: Payment provider error. | 502: Stripe did not confirm the refund/credit. No refund/credit was recorded; check Stripe before retrying. |
| Audit entry, cancel | reason, immediate, old_status | + action ("Revoke access in Paciolus" / "Record end-of-period cancellation in Paciolus"), + note ("Billing continues until the subscription is cancelled in Stripe.") |
| Audit entry, plan override | old_plan, new_plan, reason, immediate | old_plan, new_plan, reason, note ("This does not change what Stripe bills.") |
| OpenAPI descriptions | "Force cancel a customer's subscription." / "Override a customer's plan." | "Revoke access, or record an end-of-period cancellation, in Paciolus only. No Stripe call is made: billing continues until the subscription is cancelled in Stripe." / "Immediately change the plan in Paciolus. This does not change what Stripe bills." |

Unchanged on purpose: the route path `/internal/admin/customers/{id}/cancel`, the function names (`admin_force_cancel`, `force_cancel`) and the audit action type `force_cancel`. That value is a database enum, so renaming it would need a migration. The audit-log page's filter still lists `force_cancel`. The toolbar button "Override Plan" is unchanged; the modal now carries the Stripe sentence.

**Needs your decision:** nothing blocks. Two related problems are listed below that I'd fix before Stripe goes live (items 1 and 2).

3. **Tests**
- New `backend/tests/test_sprint1001_admin_billing_actions.py`: **15 passed**. Before the fix: 13 failed, 2 passed. The 2 were the refund and credit provider-exception tests: an exception was already a 502 with no audit entry.
- Targeted: the new file plus `test_internal_admin.py` and `test_authorization_gaps.py`: **76 passed**.
- Full backend suite (`pytest -n 6`, final code): **14,035 passed, 3 failed, 9 skipped**. That is order 10's 14,019 plus these 15, plus order 10's fourth failure (`test_shell_support`, which ran out of memory there), which passed this time. The 3 failures are the known local-environment ones that orders 1–10 recorded: `test_sprint_879_xlsx_no_disk::test_no_production_code_saves_a_workbook_another_way` and `test_sprint_986_no_sync_db_in_async` ×2. They come from the SyntaxError that the local, git-ignored `backend/_pytest_tmp/` causes.
- `check_openapi_drift.py`: one intended difference (`PlanOverrideRequest.effective_immediately` removed). I regenerated the snapshot, and the check now passes (224 paths). `ruff check` and `ruff format`: clean (the pre-commit hook also runs both). `mypy` on `billing/admin_customers.py` and `routes/internal_admin.py`: no errors in either file. The errors it reports are in other modules it follows.
- Frontend: new `AdminCustomerDetailPage.test.tsx` **3 / 3** (all 3 fail against the old page); `useInternalAdmin.test.ts` 10 / 10; `tsc --noEmit` clean; `eslint` clean on the four changed files; full `npm test` **2,649 / 2,649** (275 suites), run by me and again by the pre-commit hook; `npm run build` passed.
- `check_state_docs.py`: passed.
- Data handling: no new data flow. The refund and credit audit entries now also store Stripe's refund id and status, or the Stripe customer id and resulting balance. These are identifiers and amounts, not customer financial data, and they live in the same admin audit table.

## Needs the owner

Nothing stopped the work.

## For the owner to read

Related problems I noticed and left alone, as the prompt asked. They're in order of importance, and none blocks the next prompt:

1. **The credit overwrites the Stripe balance instead of adding to it.** `stripe.Customer.modify(customer_id, balance=-amount_cents)` sets the customer's balance to minus the credit. Any existing balance is replaced: an earlier credit, or an amount the customer owes. Two $10 credits leave a $10 credit, not $20. The new response and audit entry show the balance Stripe returns, so the result is now visible, but the operation is still wrong. **Recommendation:** use `stripe.Customer.create_balance_transaction(customer_id, amount=-amount_cents, currency="usd", description=reason)` and record the transaction id. That is a small sprint, and it should land before Stripe live mode.
2. **A refund isn't tied to the customer on the page.** The payment-intent id is free text, and Stripe will refund any payment intent in the account. A mistyped id refunds someone else, and the audit entry records it under the wrong customer. **Recommendation:** retrieve the PaymentIntent first and refuse if its `customer` isn't this subscription's `stripe_customer_id`. This should also land before live mode.
3. A refund that Stripe returns as `pending` (or `requires_action`) counts as accepted. The response and audit entry say which status it was. Stripe may still fail it later, and nothing listens for `charge.refund.updated`. That's acceptable for an internal tool, but it means the audit trail shows a refund was submitted, not that it settled.
4. The other local-only admin actions: **Extend Trial** also changes only Paciolus (it moves `current_period_end` and sets `TRIALING`) and makes no Stripe call, so Stripe bills on its own schedule. The prompt didn't cover it. It needs the same "This does not change what Stripe bills." treatment.
5. **Webhooks may undo the local changes (unverified lead).** `handle_subscription_updated` ignores updates once the local status is `CANCELED`, so an immediate revoke should hold. I didn't check whether the next `customer.subscription.updated` resets the tier from the Stripe price after a plan override, or clears `cancel_at_period_end` after an end-of-period record. Both would silently revert the admin's change. Worth a look when the admin screen gets real Stripe actions (the decision's "later work").
6. `PlanOverrideRequest` ignores unknown fields (Pydantic's default), so an old client that still sends `effective_immediately` gets 200 and the field is dropped. Nothing else sends it.
7. The route path `/cancel`, the function names and the audit enum value `force_cancel` still say "cancel". The labels people see are corrected. Renaming the enum needs a migration, which isn't worth doing for an internal value.
