// Feature comparison table for all pricing tiers. Rows come from
// `comparisonRows` in `@/domain/pricing` (the plan file). Sprint 953: compact
// stage table; the section heading now lives on the page.

import { type CellValue, comparisonRows } from '@/domain/pricing'
import { scrollRegion } from '@/utils/scrollRegion'

type Column = 'free' | 'solo' | 'professional' | 'enterprise'

const COLUMNS: { key: Column; label: string }[] = [
  { key: 'free', label: 'Free' },
  { key: 'solo', label: 'Solo' },
  { key: 'professional', label: 'Professional' },
  { key: 'enterprise', label: 'Enterprise' },
]

function CellContent({ value }: { value: CellValue }) {
  if (value === true) {
    return <span className="ps-pricing-yes" role="img" aria-label="Included" />
  }
  if (value === false) {
    return (
      <span className="ps-pricing-no">
        <span aria-hidden="true">&mdash;</span>
        <span className="sr-only">Not included</span>
      </span>
    )
  }
  // Plain counts ("10", "3", "1") are set in mono; words stay in the body face.
  if (/^\d[\d,]*$/.test(value)) return <span className="ps-pricing-mono font-mono">{value}</span>
  return <>{value}</>
}

export default function PricingComparison({ highlight = 'solo' }: { highlight?: Column }) {
  return (
    <div className="ps-card ps-pricing-cmp-card">
      <div className="ps-pricing-cmp-scroll" {...scrollRegion('Plan comparison table')} aria-describedby="pricing-comparison-scroll-hint">
        <span id="pricing-comparison-scroll-hint" className="sr-only">
          Scroll horizontally to reveal the full comparison table on narrow viewports.
        </span>
        <table className="ps-table ps-pricing-cmp">
          <caption className="sr-only">Feature comparison across Free, Solo, Professional, and Enterprise tiers</caption>
          <thead>
            <tr>
              <th scope="col">Feature</th>
              {COLUMNS.map(c => (
                <th key={c.key} scope="col" className={c.key === highlight ? 'ps-pricing-hi' : undefined}>
                  {c.label}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {comparisonRows.map(row => (
              <tr key={row.feature}>
                <th scope="row">{row.feature}</th>
                {COLUMNS.map(c => (
                  <td key={c.key} className={c.key === highlight ? 'ps-pricing-hi' : undefined}>
                    <CellContent value={row[c.key]} />
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  )
}
