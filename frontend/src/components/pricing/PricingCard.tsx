// Individual plan card for the pricing grid.
// Sprint 818: the page renders this component; every price, seat count and
// feature comes from `@/domain/pricing` (which reads content/plans.generated.ts).
// Sprint 953 (Product Stage): restyled on the stage. The CTA keeps its label,
// href and click handler exactly as before.
'use client'

import Link from 'next/link'
import { type Tier, type BillingInterval, formatPrice, TRIAL_DAYS } from '@/domain/pricing'
import { trackEvent } from '@/utils/telemetry'

export default function PricingCard({
  tier,
  interval,
  featured = false,
}: {
  tier: Tier
  interval: BillingInterval
  /** The highlighted plan (sage glow, filled button). */
  featured?: boolean
}) {
  const priceStr = formatPrice(tier, interval)
  const hasDollar = priceStr.startsWith('$') && priceStr !== '$0'
  // The badge repeats the plan's own trial line, so it appears only on plans that list one.
  const trialLine = `${TRIAL_DAYS}-day free trial`
  const hasTrial = tier.features.some(f => f.text === trialLine)

  return (
    <div className={`ps-card ps-pricing-plan${featured ? ' ps-pricing-feat' : ''}`}>
      <div className="ps-pricing-plan-name">
        <h3 className="font-serif">{tier.name}</h3>
        {hasTrial && <span className="ps-pricing-badge">{trialLine}</span>}
      </div>

      <div className="ps-pricing-price">
        <span className="ps-num font-mono">{priceStr}</span>
        {interval === 'annual' && hasDollar && (
          <span className="ps-pricing-was">${(tier.monthlyPrice * 12).toLocaleString()}/yr</span>
        )}
      </div>
      <p className="ps-pricing-per">{tier.priceSubtitle(interval)}</p>

      <Link
        href={tier.ctaHref(interval)}
        onClick={() => trackEvent('click_plan_cta', { plan: tier.name, interval: interval })}
        className={`ps-btn ${featured ? 'ps-btn-primary' : 'ps-btn-ghost'}`}
      >
        {tier.cta}
      </Link>

      <div className="ps-hr" />

      <ul className="ps-ticks">
        {tier.features.map(feature => (
          <li key={feature.text}>{feature.text}</li>
        ))}
      </ul>
    </div>
  )
}
