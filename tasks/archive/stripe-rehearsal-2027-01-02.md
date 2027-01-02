# Stripe rehearsal, 2027-01-02

A local copy of the API on a temporary database, Stripe test mode, Stripe's own checkout page in a browser, and Stripe's
events forwarded to the local webhook. All events were accepted.

| Situation | Result |
|---|---|
| Buy Solo monthly and yearly | 7-day trial, then $100 a month or $1,000 a year; the plan switched on at once |
| Three failed payments, then a payment | Access kept while past due; the plan is active again and the failed-payment record closes |
| Paid, but Stripe's message never arrived | The expiry job asked Stripe and kept the plan |
| Three failed payments, no payment for 8 days | Canceled here and at Stripe |
| Cancel, then buy again | The plan ends; the new purchase is charged at once, with no second trial |
| A second checkout while subscribed | Refused |
| Lost dispute | Suspended when it opens; canceled here and at Stripe when lost |
| Delete an account with a plan | Account gone; canceled at Stripe |
| Delete an account with a checkout page open | **Failed (500, nothing deleted); fixed and repeated: deleted, page expired** |

Also fixed: the checkout page offered a bank account through Link although the code asks for cards only.

Not covered: the content of billing emails (sending was off), our own success and billing pages in a browser, the customer
portal, renewal after a real month, and Professional and Enterprise, whose test prices are out of date.
