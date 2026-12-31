import { memo } from 'react'
import type { MovementSummaryResponse } from '@/hooks'

const SHOWN = 20

/** Names the lines of each file that were added together because they carry the same account name. */
export const CombinedAccountsNotice = memo(function CombinedAccountsNotice({
  comparison,
}: {
  comparison: Pick<MovementSummaryResponse, 'prior_label' | 'current_label' | 'budget_label' | 'duplicate_account_warnings'>
}) {
  const combined = comparison.duplicate_account_warnings ?? []
  if (combined.length === 0) return null
  const labels = {
    prior: comparison.prior_label,
    current: comparison.current_label,
    budget: comparison.budget_label ?? 'Budget',
  }
  const more = combined.length - SHOWN
  return (
    <section aria-label="Combined accounts" className="px-4 py-3 border-l-4 border-l-oatmeal-400 bg-oatmeal-50 rounded-sm">
      <p className="text-sm font-sans font-medium text-content-primary">
        Some lines were added together ({combined.length})
      </p>
      <p className="mt-1 text-xs font-sans text-content-secondary">
        Lines of one file that carry the same account name, apart from capitals, punctuation and common abbreviations,
        are compared as one account. Check that they belong together.
      </p>
      <ul className="mt-1 space-y-0.5">
        {combined.slice(0, SHOWN).map((c, i) => (
          <li key={`${c.period}-${i}`} className="text-sm font-sans text-content-primary">
            {labels[c.period]}: {c.original_accounts.map(name => name || '(no name)').join(', ')} ({c.line_count} lines)
          </li>
        ))}
      </ul>
      {more > 0 && <p className="mt-1 text-xs font-sans text-content-secondary">And {more} more. The CSV export lists them all.</p>}
    </section>
  )
})
