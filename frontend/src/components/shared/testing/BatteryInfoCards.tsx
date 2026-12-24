import { batteryFor } from '@/content/tool-ledger'
import type { BatteryTest } from '@/content/tool-catalog.generated'

/**
 * Idle-state information cards for a testing tool (order 23, ROT-73).
 *
 * One card per engine tier, with its count and test names, read from the
 * registry's declared battery — the cards used to type their totals and fell
 * behind the engines. When some tests need an optional input, a note under the
 * cards says the full count depends on the upload and names those tests.
 *
 * Render inside the page's card grid; the note spans the full row.
 */

type Tier = BatteryTest['tier']

const TIER_ORDER: readonly Tier[] = ['structural', 'statistical', 'advanced', 'contract']

const DEFAULT_TIER_LABELS: Record<Tier, string> = {
  structural: 'Structural Tests',
  statistical: 'Statistical Tests',
  advanced: 'Advanced Tests',
  contract: 'Contract-Aware Tests',
}

/** The sentence a page shows when the full count depends on the input (order 23, item 3). */
export function upToChecksSentence(count: number): string {
  return `Up to ${count} checks. Checks requiring unavailable source fields or supporting files are identified separately.`
}

interface BatteryInfoCardsProps {
  /** Registry slug, e.g. `ap_testing`. */
  toolId: string
  /** Heading per tier where the page names a tier differently (e.g. "Fraud Indicators"). */
  tierLabels?: Partial<Record<Tier, string>>
}

export function BatteryInfoCards({ toolId, tierLabels }: BatteryInfoCardsProps) {
  const battery = batteryFor(toolId)
  const tiers = TIER_ORDER.map(tier => ({ tier, tests: battery.filter(t => t.tier === tier) })).filter(g => g.tests.length > 0)

  const byInput = new Map<string, string[]>()
  for (const t of battery) {
    if (!t.requires) continue
    byInput.set(t.requires, [...(byInput.get(t.requires) ?? []), t.name])
  }

  return (
    <>
      {tiers.map(({ tier, tests }) => (
        <div key={tier} className="ledger-panel p-6" data-testid={`battery-card-${tier}`}>
          <div className="text-2xl mb-3 font-mono">
            {tests.length} {tests.length === 1 ? 'Test' : 'Tests'}
          </div>
          <h3 className="font-serif text-content-primary text-sm mb-2">{tierLabels?.[tier] ?? DEFAULT_TIER_LABELS[tier]}</h3>
          <p className="font-sans text-content-secondary text-xs">{tests.map(t => t.name).join(', ')}</p>
        </div>
      ))}
      {byInput.size > 0 && (
        <div className="col-span-full font-sans text-xs text-content-secondary" data-testid="battery-input-note">
          <p>{upToChecksSentence(battery.length)}</p>
          <ul className="mt-1 space-y-0.5">
            {[...byInput.entries()].map(([input, names]) => (
              <li key={input}>
                Needs the {input}: {names.join(', ')}
              </li>
            ))}
          </ul>
        </div>
      )}
    </>
  )
}
