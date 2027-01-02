# Sprint 1189: Fixes from the council review

**Status:** COMPLETE 2027-01-01. **Source:** the seven-member council, `reports/council-audit-2027-01-01.md`. **Complexity Score:** 7/10.

- [x] Billing: a customer who pays keeps the plan whichever Stripe event arrives first; old failed payments cannot cancel a new subscription; a lost dispute cancels at Stripe; an open dispute keeps the plan suspended; a plan that ended does not return when a dispute is won; deleting an account asks Stripe and closes open checkouts; the cancellation date in the final notice does not move. Test: `test_billing_event_order.py`.
- [x] A signed Stripe event that cannot be applied is logged as an error.
- [x] The trial-ending email states the amount and date of the first charge and no longer offers a plan change.
- [x] Uploads are received before an analysis starts, in memory, with a minimum rate. Test: `test_heavy_admission.py`.
- [x] Session refresh has its own limit, so reloading pages does not look like being signed out.
- [x] Misstatements: one item above overall materiality makes the schedule material even when another offsets it.
- [x] Book-to-tax shows one net deferred tax figure and says so. W-2 says when the Roth catch-up rule was not checked.
- [x] Archiving an engagement asks first and says it is permanent.
- [x] Wording: claims that were not true removed from the home, About, Trust, demo and pricing pages; the sampling screen uses the memo's wording instead of PASS and FAIL; Free plan limits stated on sign-up and `/demo`.
- [x] Search engines may read the 18 tool guides, and the sitemap lists them.
- [x] Data Handling Architecture 3.7.
