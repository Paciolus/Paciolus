// Pricing FAQ in two columns (Sprint 953). Questions and answers are
// `faqItems` from `@/domain/pricing`, verbatim. Native <details>/<summary>
// disclosures: keyboard and screen-reader support come with the element.

import { faqItems, TRIAL_DAYS } from '@/domain/pricing'

/** Opened on load, as in the approved mockup: the trial and the Free plan. */
const OPEN_BY_DEFAULT = new Set([`How does the ${TRIAL_DAYS}-day free trial work?`, 'What can Free users access?'])

export default function PricingFaq() {
  const half = Math.ceil(faqItems.length / 2)
  const columns = [faqItems.slice(0, half), faqItems.slice(half)]

  return (
    <div className="ps-pricing-faq">
      {columns.map((items, col) => (
        <div key={col}>
          {items.map(item => (
            <details key={item.question} open={OPEN_BY_DEFAULT.has(item.question) || undefined}>
              <summary>{item.question}</summary>
              <p>{item.answer}</p>
            </details>
          ))}
        </div>
      ))}
    </div>
  )
}
