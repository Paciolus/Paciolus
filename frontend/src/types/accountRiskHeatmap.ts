/**
 * Account Risk Heatmap Types (Sprint 688)
 *
 * Mirrors backend `routes/account_risk_heatmap.py`. Aggregates per-account
 * audit signals across diagnostic engines into a triage-density view.
 */

export type PriorityTier = 'high' | 'moderate' | 'low'

/**
 * 3-value severity scale used by the Account Risk Heatmap aggregator.
 *
 * Distinct from the canonical 4-value `Severity` in `types/shared.ts`
 * (which adds `'critical'`); the heatmap input is stricter because the
 * backend aggregator only emits 3 buckets.
 */
export type HeatmapSeverity = 'high' | 'medium' | 'low'

export const PRIORITY_TIER_STYLES: Record<PriorityTier, string> = {
  high: 'bg-clay-50 text-clay-700 border-clay-200',
  moderate: 'bg-oatmeal-200 text-obsidian-700 border-oatmeal-400',
  low: 'bg-oatmeal-50 text-content-secondary border-oatmeal-300',
}

export const PRIORITY_TIER_LABELS: Record<PriorityTier, string> = {
  high: 'High',
  moderate: 'Moderate',
  low: 'Low',
}

export interface RawSignalInput {
  account_number?: string
  account_name: string
  source: string
  severity?: HeatmapSeverity | string
  issue: string
  materiality?: string
  confidence?: number
}

export interface HeatmapRequest {
  signals?: RawSignalInput[]
  audit_anomalies?: Record<string, unknown>[]
  classification_issues?: Record<string, unknown>[]
  cutoff_flags?: Record<string, unknown>[]
  accrual_findings?: Record<string, unknown>[]
  composite_risk_profile?: Record<string, unknown> | null
}

export interface HeatmapRow {
  account_number: string
  account_name: string
  signal_count: number
  weighted_score: number
  sources: string[]
  severities: Record<string, number>
  issues: string[]
  total_materiality: string
  priority_tier: PriorityTier
  rank: number
}

export interface HeatmapResponse {
  rows: HeatmapRow[]
  total_accounts_with_signals: number
  high_priority_count: number
  moderate_priority_count: number
  low_priority_count: number
  total_signals: number
  sources_active: string[]
}
