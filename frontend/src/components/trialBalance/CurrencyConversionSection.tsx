'use client'

/**
 * Sprint 890 (CEO brief 15D): the trial balance's convenience currency conversion.
 *
 * Every converted figure is shown with the rate, the rate's date and its source. The backend's
 * label says plainly that this is a single closing rate per currency, not translation under
 * ASC 830 or IAS 21.
 */
import type { TBCurrencyConversion } from '@/types/diagnostic'

const ISSUE_TEXT: Record<string, string> = {
  missing_rate: 'No rate for this currency in your table',
  no_currency: 'No currency given for this account',
  mixed_currency: 'More than one currency on this account',
}

interface RateUsed {
  currency: string
  rate: string
  rateDate: string | null
  rateSource: string | null
}

/**
 * Sprint 985: the rates the conversion applied, one per foreign currency, read from the rows
 * (the engine applies a single closing rate per currency). Same-currency rows are left out.
 */
function ratesUsed(data: TBCurrencyConversion): RateUsed[] {
  const byCurrency = new Map<string, RateUsed>()
  for (const row of data.rows) {
    if (!row.currency || row.rate === null || row.converted_amount === null) continue
    if (row.currency === data.presentation_currency || byCurrency.has(row.currency)) continue
    byCurrency.set(row.currency, {
      currency: row.currency,
      rate: row.rate,
      rateDate: row.rate_date,
      rateSource: row.rate_source,
    })
  }
  return [...byCurrency.values()].sort((a, b) => a.currency.localeCompare(b.currency))
}

/** Sprint 985: how many accounts were not converted, by reason, in ISSUE_TEXT order. */
function issueCounts(data: TBCurrencyConversion): Array<{ issue: string; count: number }> {
  const counts = new Map<string, number>()
  for (const row of data.rows) {
    if (row.issue) counts.set(row.issue, (counts.get(row.issue) ?? 0) + 1)
  }
  const known = Object.keys(ISSUE_TEXT).filter(issue => counts.has(issue))
  const unknown = [...counts.keys()].filter(issue => !(issue in ISSUE_TEXT))
  return [...known, ...unknown].map(issue => ({ issue, count: counts.get(issue) ?? 0 }))
}

function amount(value: number | null): string {
  if (value === null) return '—'
  return value.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })
}

export function CurrencyConversionSection({ data }: { data: TBCurrencyConversion }) {
  const rates = ratesUsed(data)
  const issues = issueCounts(data)
  const total = data.converted_count + data.unconverted_count
  // The source is shown once, under the rates, when every rate came from the same place.
  const firstSource = rates[0]?.rateSource ?? null
  const sharedSource = firstSource && rates.every(r => r.rateSource === firstSource) ? firstSource : null
  return (
    <section className="ledger-panel p-6" data-testid="currency-conversion">
      <h3 className="font-serif text-lg text-content-primary mb-2">
        Convenience Conversion to {data.presentation_currency}
      </h3>
      <p className="font-sans text-sm text-content-secondary leading-relaxed mb-4">{data.label}</p>

      {/* Sprint 985: a summary above the per-account table. Counts are the engine's; rates are read from the rows. */}
      <dl className="grid grid-cols-1 sm:grid-cols-3 gap-4 mb-5 text-sm" data-testid="currency-conversion-summary">
        <div>
          <dt className="font-sans text-xs uppercase tracking-wider text-content-tertiary mb-1">Accounts converted</dt>
          <dd className="font-mono text-content-primary" data-testid="currency-converted-count">
            {data.converted_count.toLocaleString()} of {total.toLocaleString()}
          </dd>
        </div>
        <div>
          <dt className="font-sans text-xs uppercase tracking-wider text-content-tertiary mb-1">Accounts not converted</dt>
          <dd data-testid="currency-unconverted-count">
            <span className={`font-mono ${data.unconverted_count > 0 ? 'text-clay-700' : 'text-content-primary'}`}>
              {data.unconverted_count.toLocaleString()}
            </span>
            {issues.length > 0 && (
              <ul className="mt-1 space-y-0.5 font-sans text-xs text-content-secondary">
                {issues.map(({ issue, count }) => (
                  <li key={issue}>
                    <span className="font-mono">{count.toLocaleString()}</span>: {ISSUE_TEXT[issue] ?? issue}
                  </li>
                ))}
              </ul>
            )}
          </dd>
        </div>
        <div>
          <dt className="font-sans text-xs uppercase tracking-wider text-content-tertiary mb-1">
            Rates used (to {data.presentation_currency})
          </dt>
          <dd data-testid="currency-rates-used">
            {rates.length === 0 ? (
              <span className="font-sans text-content-secondary">None applied</span>
            ) : (
              <ul className="space-y-0.5">
                {rates.map(r => (
                  <li key={r.currency} className="text-content-primary">
                    <span className="font-mono">
                      {r.currency} {r.rate}
                    </span>
                    {r.rateDate && <span className="font-mono text-content-secondary"> ({r.rateDate})</span>}
                  </li>
                ))}
              </ul>
            )}
            {sharedSource && <p className="mt-1 font-sans text-xs text-content-secondary">{sharedSource}</p>}
          </dd>
        </div>
      </dl>
      <div className="overflow-x-auto">
        <table className="w-full text-sm">
          <thead>
            <tr className="text-left text-xs font-sans uppercase tracking-wider text-content-tertiary">
              <th className="py-2 pr-4">Account</th>
              <th className="py-2 pr-4">Currency</th>
              <th className="py-2 pr-4 text-right">Amount</th>
              <th className="py-2 pr-4 text-right">Rate</th>
              <th className="py-2 pr-4">Rate date</th>
              <th className="py-2 pr-4">Rate source</th>
              <th className="py-2 text-right">{data.presentation_currency}</th>
            </tr>
          </thead>
          <tbody>
            {data.rows.map(row => (
              <tr key={row.account} className="border-t border-theme">
                <td className="py-2 pr-4 font-sans text-content-primary">{row.account}</td>
                <td className="py-2 pr-4 font-mono text-content-secondary">{row.currency ?? '—'}</td>
                <td className="py-2 pr-4 font-mono text-right">{amount(row.original_amount)}</td>
                <td className="py-2 pr-4 font-mono text-right">{row.rate ?? '—'}</td>
                <td className="py-2 pr-4 font-mono">{row.rate_date ?? '—'}</td>
                <td className="py-2 pr-4 font-sans text-content-secondary">
                  {row.issue ? <span className="text-clay-700">{ISSUE_TEXT[row.issue] ?? row.issue}</span> : row.rate_source}
                </td>
                <td className="py-2 font-mono text-right">{amount(row.converted_amount)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  )
}
