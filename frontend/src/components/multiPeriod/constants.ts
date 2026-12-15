export const MOVEMENT_TYPE_LABELS: Record<string, string> = {
  new_account: 'New',
  closed_account: 'Closed',
  sign_change: 'Sign Change',
  increase: 'Increase',
  decrease: 'Decrease',
  unchanged: 'Unchanged',
  // Sprint 917 (MP-3): three-way only — a budget line with no actuals in either period.
  budget_only: 'Budget Only',
}

export const MOVEMENT_TYPE_COLORS: Record<string, string> = {
  budget_only: 'bg-surface-card-secondary text-content-secondary border-theme',
  new_account: 'bg-oatmeal-50 text-sage-700 border-oatmeal-300',
  closed_account: 'bg-clay-50 text-clay-700 border-clay-500/30',
  sign_change: 'bg-clay-50 text-clay-700 border-clay-500/30',
  increase: 'bg-oatmeal-50 text-sage-700 border-oatmeal-300',
  decrease: 'bg-clay-50 text-clay-700 border-clay-500/20',
  unchanged: 'bg-surface-card-secondary text-content-tertiary border-theme',
}

export const SIGNIFICANCE_COLORS: Record<string, string> = {
  material: 'text-clay-700 font-bold',
  significant: 'text-content-primary font-medium',
  minor: 'text-content-tertiary',
}

export const fadeIn = {
  hidden: { opacity: 0, y: 20 },
  visible: { opacity: 1, y: 0, transition: { duration: 0.4, ease: 'easeOut' as const } },
}

export const stagger = {
  hidden: { opacity: 0 },
  visible: { opacity: 1, transition: { staggerChildren: 0.06 } },
}

export const formatCurrency = (val: number): string => {
  const abs = Math.abs(val)
  const formatted = abs >= 1000 ? `$${(abs / 1000).toFixed(1)}K` : `$${abs.toFixed(0)}`
  return val < 0 ? `-${formatted}` : formatted
}

/** Sprint 917 (MP-4): a debit-positive balance as "$8.2K Dr" / "$9.1K Cr". */
export const formatBalance = (val: number, format: (v: number) => string = formatCurrency): string => {
  if (Math.abs(val) < 0.005) return format(0)
  return `${format(Math.abs(val))} ${val > 0 ? 'Dr' : 'Cr'}`
}

/** Sprint 917 (MP-4): change amount and % on the economic basis (raw when the response lacks it). */
export function economicChange(m: {
  change_amount: number
  change_percent: number | null
  display_change_amount?: number | null
  display_change_percent?: number | null
}): { amount: number; percent: number | null } {
  if (m.display_change_amount === undefined || m.display_change_amount === null) {
    return { amount: m.change_amount, percent: m.change_percent }
  }
  return { amount: m.display_change_amount, percent: m.display_change_percent ?? null }
}

/** Sprint 917 (MP-4): colour a change by its economic direction (matches the Increase/Decrease badge). */
export const changeColor = (amount: number): string =>
  amount > 0 ? 'text-sage-700' : amount < 0 ? 'text-clay-700' : 'text-content-tertiary'

/** Sprint 917 (MP-9): colour a budget variance by favorable / unfavorable, never by its raw sign. */
export const budgetDirectionColor = (direction: string | undefined | null): string =>
  direction === 'favorable' ? 'text-sage-700' : direction === 'unfavorable' ? 'text-clay-700' : 'text-content-tertiary'
