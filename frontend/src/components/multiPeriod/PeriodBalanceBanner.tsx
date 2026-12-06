import { memo } from 'react'
import type { PeriodBalance } from '@/hooks'
import { formatCurrency } from '@/utils/formatting'

/**
 * Sprint 917 (MP-8): a period whose trial balance does not balance is compared
 * as uploaded — say so above the results, with the difference.
 */
export const PeriodBalanceBanner = memo(function PeriodBalanceBanner({ periods }: { periods: PeriodBalance[] | undefined }) {
  const outOfBalance = (periods ?? []).filter(p => !p.balanced)
  if (outOfBalance.length === 0) return null
  return (
    <div className="px-4 py-3 border-l-4 border-l-clay-500 bg-clay-50 rounded-sm" role="alert">
      <p className="text-sm font-sans font-medium text-clay-700">
        {outOfBalance.length === 1 ? 'A trial balance does not balance.' : 'Trial balances do not balance.'}
      </p>
      <ul className="mt-1 space-y-0.5">
        {outOfBalance.map(p => (
          <li key={p.period} className="text-sm font-sans text-clay-600">
            {p.label}: debits <span className="font-mono">{formatCurrency(p.total_debits)}</span>, credits{' '}
            <span className="font-mono">{formatCurrency(p.total_credits)}</span>, out of balance by{' '}
            <span className="font-mono">{formatCurrency(Math.abs(p.difference))}</span>
          </li>
        ))}
      </ul>
      <p className="mt-1 text-xs font-sans text-clay-600">
        Movements are compared as uploaded. The memo scope records the difference.
      </p>
    </div>
  )
})
