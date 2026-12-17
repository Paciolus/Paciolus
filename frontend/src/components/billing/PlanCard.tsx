'use client'

/**
 * PlanCard
 *
 * Displays current subscription plan details with status badge.
 * Uses plan display names (Solo/Professional/Enterprise) and trial-aware messaging.
 */

interface PlanCardProps {
  tier: string
  status: string
  interval: string | null
  periodEnd: string | null
  cancelAtPeriodEnd: boolean
}

const TIER_DISPLAY_NAMES: Record<string, string> = {
  free: 'Free',
  solo: 'Solo',
  professional: 'Professional',
  enterprise: 'Enterprise',
}

const STATUS_STYLES: Record<string, string> = {
  // Sprint 973 (E2): outline + text; sage-700 = active plan, clay-700 = problem.
  active: 'font-bold text-sage-700 border-sage-700',
  trialing: 'font-bold text-sage-700 border-sage-700',
  past_due: 'font-bold text-clay-700 border-clay-700',
  canceled: 'text-content-secondary border-oatmeal-400',
}

const STATUS_LABELS: Record<string, string> = {
  active: 'Active',
  trialing: 'Trialing',
  past_due: 'Past Due',
  canceled: 'Canceled',
}

function formatDate(iso: string): string {
  return new Date(iso).toLocaleDateString('en-US', {
    year: 'numeric',
    month: 'long',
    day: 'numeric',
  })
}

export function PlanCard({ tier, status, interval, periodEnd, cancelAtPeriodEnd }: PlanCardProps) {
  const statusStyle = STATUS_STYLES[status] ?? STATUS_STYLES.active
  const statusLabel = STATUS_LABELS[status] ?? status
  const displayName = TIER_DISPLAY_NAMES[tier] ?? tier

  return (
    // Sprint 973 (E2): a ruled panel, not a boxed card.
    <div className="ledger-panel pt-4">
      <div className="flex items-start justify-between gap-4 mb-4">
        <div>
          <h3 className="font-serif font-bold text-xl text-content-primary">{displayName}</h3>
          {interval && (
            <p className="text-sm text-content-secondary font-sans mt-1">
              Billed {interval === 'annual' ? 'annually' : 'monthly'}
            </p>
          )}
        </div>
        <span className={`text-xs font-sans font-medium px-2.5 py-1 rounded-xs border ${statusStyle}`}>
          {statusLabel}
        </span>
      </div>

      {/* Trial countdown */}
      {status === 'trialing' && periodEnd && !cancelAtPeriodEnd && (
        <div className="bg-oatmeal-100 border-l-2 border-obsidian-800 px-3 py-2.5 mb-4">
          <p className="text-sm text-content-primary font-sans">
            Your 7-day free trial converts to a paid subscription on{' '}
            <span className="font-medium">{formatDate(periodEnd)}</span>.
          </p>
        </div>
      )}

      {/* Cancel-at-period-end warning */}
      {cancelAtPeriodEnd && periodEnd && (
        <div className="bg-oatmeal-100 border-l-2 border-clay-700 px-3 py-2.5 mb-4">
          <p className="text-sm text-clay-700 font-sans">
            Your subscription will end on{' '}
            <span className="font-medium">{formatDate(periodEnd)}</span>.
            {' '}You will lose access to paid features after this date.
          </p>
        </div>
      )}

      {/* Next billing date (active, not canceling, not trialing — trialing has its own block) */}
      {periodEnd && !cancelAtPeriodEnd && status !== 'trialing' && (
        <p className="text-sm text-content-secondary font-sans">
          Next billing date:{' '}
          <span className="font-mono text-content-secondary">
            {formatDate(periodEnd)}
          </span>
        </p>
      )}
    </div>
  )
}
