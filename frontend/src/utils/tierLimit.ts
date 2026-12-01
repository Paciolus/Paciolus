/**
 * Paywall copy for TIER_LIMIT_EXCEEDED (Sprint 903, A8).
 *
 * The backend answers a plan limit with 403 and
 * `{ code: 'TIER_LIMIT_EXCEEDED', resource, current_tier, resets_on? }`.
 * Before this module every caller read it as "Access denied". The copy here is
 * frontend-owned and keyed by `resource`; prices and allowances come from the
 * plan file so they cannot drift from the pricing page.
 */

import { PLANS } from '@/content/plans.generated'

export const TIER_LIMIT_CODE = 'TIER_LIMIT_EXCEEDED'
export const PLANS_HREF = '/pricing'

export interface TierLimitNotice {
  message: string
  /** Whether a "View plans" link helps (false when no self-serve upgrade exists). */
  showPlans: boolean
}

const soloMonthly = `$${(PLANS.tiers.solo.price_cents.monthly / 100).toLocaleString()}/mo`
const freeUploads = PLANS.tiers.free.entitlements.uploads_per_month

function formatResetDate(iso: unknown): string | null {
  if (typeof iso !== 'string' || !/^\d{4}-\d{2}-\d{2}$/.test(iso)) return null
  const [y, m, d] = iso.split('-').map(Number) as [number, number, number]
  return new Date(Date.UTC(y, m - 1, d)).toLocaleDateString('en-US', {
    month: 'long', day: 'numeric', year: 'numeric', timeZone: 'UTC',
  })
}

/** The notice for a TIER_LIMIT_EXCEEDED error detail, or null for any other error. */
export function tierLimitNotice(detail: unknown): TierLimitNotice | null {
  if (!detail || typeof detail !== 'object') return null
  const d = detail as Record<string, unknown>
  if (d.code !== TIER_LIMIT_CODE) return null
  const tier = typeof d.current_tier === 'string' ? d.current_tier : ''

  switch (d.resource) {
    case 'export':
      return {
        message: `PDF, Excel and CSV exports are on Solo (${soloMonthly}). Your results stay on screen until you leave this page.`,
        showPlans: true,
      }
    case 'uploads': {
      if (tier === 'free' || tier === '') {
        return { message: `You've used this month's ${freeUploads} free uploads.`, showPlans: true }
      }
      const resets = formatResetDate(d.resets_on)
      return {
        message: `You've used this month's uploads.${resets ? ` Your allowance resets on ${resets}.` : ''} Need more? Contact sales@paciolus.com.`,
        showPlans: false,
      }
    }
    case 'tool_access':
      return {
        message: `This tool is on Solo (${soloMonthly}). The Free plan includes TB Diagnostics and Flux Analysis.`,
        showPlans: true,
      }
    case 'format_access':
      return {
        message: `This file type is on Solo (${soloMonthly}). The Free plan reads CSV, TSV, TXT and Excel.`,
        showPlans: true,
      }
    case 'clients':
      return { message: "You've reached your plan's client limit.", showPlans: tier === 'free' }
    case 'workspace':
      return { message: `The engagement workspace is on Solo (${soloMonthly}).`, showPlans: true }
    default:
      // Team and Enterprise features are sold by arrangement at launch.
      return { message: "This feature isn't included in your current plan. Contact sales@paciolus.com.", showPlans: false }
  }
}

/** Detail of a parsed error body: the legacy `{ detail: {...} }` shape, or the body itself. */
export function tierLimitFromBody(body: unknown): TierLimitNotice | null {
  if (!body || typeof body !== 'object') return null
  const b = body as Record<string, unknown>
  return tierLimitNotice(b.detail) ?? tierLimitNotice(b)
}
