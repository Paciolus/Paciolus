# Legal review — options and plan (2026-12-12)

**Why:** the Terms of Service and Privacy Policy need a lawyer's review before launch (Sprint 863, counsel package
in `tasks/ceo-actions.md`). The CEO asked for the cheapest workable route, kept in one place to come back to.

**Status:** not started. Launch is now in the new year 2027.

## Recommendation

Get **one flat-fee review of the Terms and Privacy Policy only**, limited to the question list below.
1. **First:** a Florida Bar Lawyer Referral Service consultation (30 minutes for no more than $25) to get a flat-fee
   quote from a Florida-licensed lawyer.
2. **Then:** if that quote is high, get 2–3 bids on a flat-fee marketplace (ContractsCounsel) and pick a
   Florida-licensed lawyer with SaaS experience.
3. **Leave the data processing agreement (DPA) out** until a customer asks for one. It can be a separate small job later.

Expected cost: **about $500–$900**, depending on the bids. Hourly work would cost more.

## Options compared

| Option | Cost | Speed | Fit | Notes |
|---|---|---|---|---|
| Florida Bar Lawyer Referral Service | ≤ $25 for 30 min (some county services charge $50) | Days | Good first step | Matches you with a Florida lawyer; the consult gets you a quote, not a review. 800-342-8011 / floridabar.org/lrs. |
| Flat-fee marketplace (ContractsCounsel) | ~$760–$860 average for a Terms + Privacy review (platform's own figures) | About 1–2 weeks | **Recommended** | Post the job with the question list and get bids. Filter to Florida-licensed lawyers. |
| Hourly technology lawyer | $250–$400/hour | Varies | Fallback | Expect 3–5 hours for this scope, so roughly $750–$2,000. |
| Law school clinics (UF Innovation & Entrepreneurship; FIU Business Innovation & Technology) | Free / $25 intake (FIU) | Slow — semester-based | Uncertain | UF leans IP and technology; FIU serves businesses that cannot afford market rates. May decline. |

## What goes to the lawyer

- Terms of Service and Privacy Policy as live on paciolus.com, plus the redline on branch `counsel-redline-863`
  (checked 2026-12-12: it exists only on the local machine; it was never pushed and has no pull request. A session
  exports it as a document for the lawyer).
- The note `reports/counsel-note-2026-11-14.md`.
- The questions:
  1. **Governing law:** the Terms name Delaware; Paciolus LLC is a Florida LLC. Should they say Florida?
  2. **Business address:** a registered business address is deferred until there is revenue (CEO 2026-12-12). What
     can the Terms, Privacy Policy and Stripe public details show until then?
  3. **Refunds:** launch keeps the live 30-day money-back guarantee. Word the 2026-11-30 policy for a later version
     (monthly — cancel anytime, access to period end, no partial refunds; annual — full refund within 14 days).
  4. **Auto-renewal:** California auto-renewal consent and disclosure requirements.
  5. **Taxes:** add "prices exclude applicable taxes" (Florida does not tax SaaS today; decided 2026-12-12).
  6. **US-only at launch:** an eligibility clause, and remove the Privacy Policy's standard contractual clauses (SCC)
     sentence until provider agreements are confirmed.
  7. **Backups (only if the DPA is in scope):** word it as "removed from backups within 90 days" (backups are 30 daily
     + 3 monthly).
  8. **Terms acceptance:** Stripe Checkout captures consent (Sprint 903). Is that enough?

## After the review

- Apply the lawyer's changes on the `counsel-redline-863` branch; merge only with their sign-off.
- Record the lawyer's name and the effective date in the documents' headers.

## Sources (checked 2026-12-12)

- Florida Bar Lawyer Referral Service: https://www.floridabar.org/public/lrs/
- County bar referral fees: https://www.womenslaw.org/find-help/fl/finding-lawyer/lawyer-referral-services
- ContractsCounsel review costs: https://www.contractscounsel.com/b/website-terms-of-service-and-privacy-policy-review-cost
  and https://www.contractscounsel.com/b/terms-of-service-and-privacy-policy-cost
- UF clinic: https://news.ufl.edu/2026/03/innovation-clinic/ · FIU intake: https://webforms.fiu.edu/view.php?id=5740649
