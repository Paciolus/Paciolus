# Draft email to counsel — Paciolus LLC launch terms (for the CEO to send)

_Drafted 2026-12-01. Nothing here has been sent. Edit freely; attach the files listed at the end._

---

**Subject:** Paciolus — Terms/Privacy review before a mid-December launch (8 questions)

Hi [name],

Paciolus (a trial-balance and ledger testing tool for audit teams, sold as a self-serve SaaS subscription) is
aiming to launch on or about **December 15, 2026**. Only one plan is sold at launch (Solo, $100/month or $1,000/year),
paid by card through Stripe. I'd like your review of the Terms of Service and Privacy Policy, plus answers to the
questions below. If we can't finish before launch, we will launch under the current published Terms and adopt your
revised version afterwards with 30 days' notice (Terms §13).

**Attached:** the current Terms and Privacy Policy (as published), our proposed redline, and an engineering note
(`counsel-note-2026-11-14`) listing what the software actually stores, so the documents can match it.

**Questions**

1. **Data-handling wording.** The redline corrects storage statements to match the code (summarised in the note). Do
   the corrected Privacy Policy and Terms say it accurately and safely? We are shortening backup retention to 30 daily
   and 3 monthly copies (today: 30 daily + 12 monthly, so deleted data can persist in backups for up to 12 months).
   Please word the DPA as "removed from backups within 90 days" **for use once that change is live** — I will confirm
   the date; until then the documents must keep the 12-month figure.
2. **Terms acceptance and automatic renewal.** Stripe Checkout will show a required "I agree to the Terms of Service"
   checkbox and records the acceptance per payment, and the checkout page states that the subscription renews
   automatically until cancelled. Is that sufficient affirmative consent for California's automatic-renewal law (and
   similar state laws), or do we need anything more (e.g. a renewal reminder email, an online cancellation path — we
   have one in Settings)?
3. **Refund policy.** The live Terms (§8.3) give first-time paid subscribers a 30-day money-back guarantee, and we
   launch with that. For a later version, please word: monthly — cancel anytime, access until the end of the paid
   period, no partial refunds; annual — full refund within 14 days.
4. **Taxes.** Please add "prices exclude applicable taxes". Our accountant is confirming whether our home state taxes
   SaaS; we will register where required.
5. **Governing law.** The Terms choose Delaware law. Paciolus LLC was formed in **[state]**. Should the clause follow
   the formation state, or is Delaware fine?
6. **US-only at launch.** We plan to block non-US cards in Stripe. Please add an eligibility clause (US businesses
   and residents only), and strike the Privacy Policy sentence saying we rely on Standard Contractual Clauses — our
   provider agreements have not been confirmed, so we would rather not state it.
7. **Business address.** We are getting a registered-agent / virtual-mailbox address for the Terms, Privacy Policy and
   contact page. Any requirement on what kind of address that must be?
8. **Professional-use disclaimers.** Paciolus produces diagnostic memos for auditors; it states that it does not
   perform an audit, review or attestation, and its memos avoid conclusions. Please confirm the limitation-of-
   liability and disclaimer sections fit that use.

Timing: answers to 2, 5 and 6 are the most useful before launch; the rest can follow.

Thanks,
[Name]
Paciolus LLC

---

**Attach:** `frontend/src/app/(marketing)/terms/page.tsx` and `privacy/page.tsx` (or PDFs printed from
paciolus.com/terms and /privacy), the `counsel-redline-863` branch diff, `reports/counsel-note-2026-11-14.md`,
`docs/04-compliance/DATA_PROCESSING_ADDENDUM.md`.
