// Monthly / annual switch for the pricing page (Sprint 953, moved out of the page).
// A radiogroup of two real buttons: click or Space/Enter selects, the arrow
// keys move between the two (WAI-ARIA radio group pattern).
'use client'

import { useRef, type KeyboardEvent } from 'react'
import { type BillingInterval, tiers } from '@/domain/pricing'

const OPTIONS: { value: BillingInterval; label: string }[] = [
  { value: 'monthly', label: 'Monthly' },
  { value: 'annual', label: 'Annual' },
]

// "Save ~16.7%": the annual discount, from the plan file (Solo annual vs 12 × monthly).
const solo = tiers[0]!
const ANNUAL_SAVING = `Save ~${(100 * (1 - solo.annualPrice / (solo.monthlyPrice * 12))).toFixed(1)}%`

export default function BillingToggle({
  interval,
  onChange,
}: {
  interval: BillingInterval
  onChange: (v: BillingInterval) => void
}) {
  const refs = useRef<(HTMLButtonElement | null)[]>([])

  function onKeyDown(e: KeyboardEvent<HTMLButtonElement>) {
    if (!['ArrowLeft', 'ArrowRight', 'ArrowUp', 'ArrowDown'].includes(e.key)) return
    e.preventDefault()
    const current = OPTIONS.findIndex(o => o.value === interval)
    const step = e.key === 'ArrowLeft' || e.key === 'ArrowUp' ? -1 : 1
    const next = (current + step + OPTIONS.length) % OPTIONS.length
    onChange(OPTIONS[next]!.value)
    refs.current[next]?.focus()
  }

  return (
    <div className="ps-pricing-switch">
      <div className="ps-pricing-toggle" role="radiogroup" aria-label="Billing interval">
        {OPTIONS.map((o, i) => {
          const checked = interval === o.value
          return (
            <button
              key={o.value}
              ref={el => {
                refs.current[i] = el
              }}
              type="button"
              role="radio"
              aria-checked={checked}
              tabIndex={checked ? 0 : -1}
              onClick={() => onChange(o.value)}
              onKeyDown={onKeyDown}
            >
              {o.label}
            </button>
          )
        })}
      </div>
      {interval === 'annual' && <span className="ps-pricing-save">{ANNUAL_SAVING}</span>}
    </div>
  )
}
