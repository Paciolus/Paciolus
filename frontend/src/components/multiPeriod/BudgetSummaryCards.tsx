import { memo } from 'react'
import type { MovementSummaryResponse } from '@/hooks'

/**
 * Budget variance tallies (Sprint 917, MP-9): counted by favorable / unfavorable
 * direction, not by the raw sign — revenue below budget is unfavorable, an expense
 * overrun is unfavorable. Balance-sheet accounts have no direction and are not
 * tallied; budget lines with no actuals (MP-3) are counted separately.
 */
export const BudgetSummaryCards = memo(function BudgetSummaryCards({ comparison }: { comparison: MovementSummaryResponse }) {
  if (!comparison.budget_label) return null
  const neutral = comparison.accounts_budget_neutral || 0
  const budgetOnly = comparison.budget_only_accounts ?? []
  return (
    <div className="ledger-panel p-4">
      <h3 className="font-serif text-sm text-content-secondary mb-3">
        Budget Variance: {comparison.current_label} vs {comparison.budget_label}
      </h3>
      <div className="grid grid-cols-3 gap-4">
        <div className="text-center">
          <div className="text-xl font-mono font-bold text-sage-700">{comparison.accounts_favorable || 0}</div>
          <div className="text-xs font-sans text-content-tertiary">Favorable</div>
        </div>
        <div className="text-center">
          <div className="text-xl font-mono font-bold text-clay-700">{comparison.accounts_unfavorable || 0}</div>
          <div className="text-xs font-sans text-content-tertiary">Unfavorable</div>
        </div>
        <div className="text-center">
          <div className="text-xl font-mono font-bold text-content-secondary">{comparison.accounts_on_budget || 0}</div>
          <div className="text-xs font-sans text-content-tertiary">On Budget</div>
        </div>
      </div>
      <p className="mt-3 text-xs font-sans text-content-tertiary">
        Income statement accounts only.
        {neutral > 0 && ` ${neutral} balance sheet account${neutral === 1 ? '' : 's'} with a budget ${neutral === 1 ? 'is' : 'are'} not counted: a balance has no favorable or unfavorable direction.`}
      </p>
      {budgetOnly.length > 0 && (
        <p className="mt-1 text-xs font-sans text-content-secondary">
          {budgetOnly.length} budget line{budgetOnly.length === 1 ? '' : 's'} with no actuals in either period
          (shown as Budget Only): {budgetOnly.join(', ')}
        </p>
      )}
    </div>
  )
})
