'use client'

import { useState, useEffect } from 'react'
import Link from 'next/link'
import { CtaBand, DotGridHero, StageSection } from '@/components/marketing/stage'
import BillingToggle from '@/components/pricing/BillingToggle'
import PricingCard from '@/components/pricing/PricingCard'
import PricingComparison from '@/components/pricing/PricingComparison'
import PricingFaq from '@/components/pricing/PricingFaq'
import { STORAGE_DETAIL_HREF, STORAGE_DETAIL_LABEL, STORAGE_STATEMENT } from '@/content/storage-statement'
import { CANONICAL_TOOL_COUNT } from '@/content/tool-ledger'
import {
  type BillingInterval,
  clientsLimit,
  getPromoCopy,
  SALES_CONTACT_HREF,
  SALES_CONTACT_LABEL,
  SELF_SERVE_TEAM_TIERS_ENABLED,
  tiers,
  TRIAL_DAYS,
  uploadsPerMonth,
} from '@/domain/pricing'
import { trackEvent } from '@/utils/telemetry'
import './pricing.css'

// Sprint 818: tiers, seat pricing, the FAQ and the promo copy all come from
// `@/domain/pricing` (which reads content/plans.generated.ts). This page must
// not type a price, seat count or feature.
//
// Sprint 953 (Product Stage): hero, monthly/annual switch, intro offer, three
// plan cards and the Free line, a compact comparison table, the FAQ in two
// columns. The "Plan your cost" wizard and both seat calculators were cut.

/** The plan highlighted on the page: the one sold online today. */
const FEATURED_PLAN = 'solo'

function IntroOffer({ interval }: { interval: BillingInterval }) {
  const { body } = getPromoCopy(interval)
  const code = body.match(/\b[A-Z]+\d+\b/)?.[0]
  const [before, after] = code ? body.split(code) : [body, '']
  return (
    <p className="ps-pricing-offer" aria-live="polite">
      <span className="ps-pill">
        <span className="ps-tag">Intro offer</span>
        <span>
          {before}
          {code && <code>{code}</code>}
          {after}
        </span>
      </span>
    </p>
  )
}

export default function PricingPage() {
  const [billingInterval, setBillingInterval] = useState<BillingInterval>('monthly')

  useEffect(() => {
    trackEvent('view_pricing_page')
  }, [])

  return (
    <main id="main-content">
      {/* -- Hero: headline, switch, offer, plans, Free line ---------- */}
      <DotGridHero className="ps-pricing-hero" lines={false} glow={{ width: 1200, height: 700, top: 520 }}>
        <div className="ps-wrap">
          <span className="ps-eyebrow ps-plain">Pricing</span>
          <h1 className="ps-display-m ps-grad-text font-serif">
            Every paid plan includes all {CANONICAL_TOOL_COUNT} tools.
          </h1>
          <p className="ps-lead ps-pricing-lead">
            Pick the plan that matches your practice.{' '}
            {/* Sprint 858: only self-serve plans carry a trial. */}
            {SELF_SERVE_TEAM_TIERS_ENABLED ? 'Every paid plan' : 'Solo'} starts with a {TRIAL_DAYS}-day free trial. A card is required; you are not charged until the trial ends.
          </p>

          <BillingToggle
            interval={billingInterval}
            onChange={v => {
              setBillingInterval(v)
              trackEvent('toggle_billing_interval', { interval: v })
            }}
          />
          <IntroOffer interval={billingInterval} />

          <div className="ps-pricing-plans">
            {tiers.map(tier => (
              <PricingCard
                key={tier.name}
                tier={tier}
                interval={billingInterval}
                featured={tier.internalId === FEATURED_PLAN}
              />
            ))}
          </div>

          <div className="ps-card ps-pricing-free">
            <p className="ps-pricing-free-specs">
              <span className="ps-pricing-free-name">Free</span>
              <span className="ps-chip">
                <span className="font-mono">{uploadsPerMonth('free')}</span> uploads a month
              </span>
              <span className="ps-chip">Trial Balance + Flux</span>
              <span className="ps-chip">CSV, Excel, TSV, TXT</span>
              <span className="ps-chip">
                <span className="font-mono">{clientsLimit('free')}</span> clients
              </span>
              <span className="ps-chip">No card</span>
            </p>
            <Link href="/register" className="ps-link">
              Start free
            </Link>
          </div>

          <p className="ps-pricing-dataline">
            {STORAGE_STATEMENT}{' '}
            <Link href={STORAGE_DETAIL_HREF}>{STORAGE_DETAIL_LABEL} →</Link>
          </p>
        </div>
      </DotGridHero>

      {/* -- Comparison ---------------------------------------------- */}
      <StageSection eyebrow="Compare" title="Feature comparison.">
        <PricingComparison highlight={FEATURED_PLAN} />
      </StageSection>

      {/* -- FAQ ------------------------------------------------------ */}
      <StageSection eyebrow="FAQ" title="Frequently asked questions." alt bordered>
        <PricingFaq />
      </StageSection>

      <CtaBand
        title={`All ${CANONICAL_TOOL_COUNT} tools, on every paid plan.`}
        secondary={{ label: SALES_CONTACT_LABEL, href: SALES_CONTACT_HREF }}
      />
    </main>
  )
}
