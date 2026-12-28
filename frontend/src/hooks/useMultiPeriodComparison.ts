/**
 * useMultiPeriodComparison Hook - Sprint 62 / Sprint 63
 *
 * Manages the dual-file or three-file upload and comparison flow for the
 * Multi-Period Comparison tool.
 *
 * Sprint 63: Three-way comparison (Prior + Current + Budget/Forecast)
 * and CSV export support.
 *
 * DATA HANDLING:
 * - All files processed in-memory only
 * - Comparison results are ephemeral (React state only)
 */

import { useState, useCallback } from 'react'
import type { ProposedActual } from '@/types/analytical-expectations'
import type { AuditResult } from '@/types/diagnostic'
import type { MethodologyRecord } from '@/types/testingShared'
import { apiPost, apiDownload, downloadBlob } from '@/utils'
import { useUnexportedResultsGuard } from '@/lib/unexportedResults'

// =============================================================================
// TYPES
// =============================================================================

export type BudgetVarianceDirection = 'favorable' | 'unfavorable' | 'on_budget' | 'neutral'

export interface BudgetVariance {
  budget_balance: number
  variance_amount: number
  variance_percent: number | null
  variance_significance: string
  // Sprint 917 (MP-9): counted and coloured by this, not by the raw sign.
  variance_direction?: BudgetVarianceDirection
  commentary_prompt?: string | null
}

export interface AccountMovement {
  account_name: string
  account_type: string
  prior_balance: number
  current_balance: number
  change_amount: number
  change_percent: number | null
  movement_type: string
  significance: string
  lead_sheet: string
  lead_sheet_name: string
  lead_sheet_category: string
  is_dormant: boolean
  // Sprint 917 (MP-4): the economic basis the movement_type label uses — for a
  // credit-normal account (liability, equity, revenue) growth is a positive change.
  display_change_amount?: number | null
  display_change_percent?: number | null
  is_credit_normal?: boolean
  // Sprint 945: the classifier's type in each period (null where the account is absent);
  // a reclassified account is placed by the current period's type and flagged.
  prior_type?: string | null
  current_type?: string | null
  classification_changed?: boolean
  budget_variance?: BudgetVariance | null
}

export interface LeadSheetMovementSummary {
  lead_sheet: string
  lead_sheet_name: string
  lead_sheet_category: string
  prior_total: number
  current_total: number
  net_change: number
  change_percent: number | null
  // Sprint 917 (MP-4): economic basis, as for accounts.
  display_net_change?: number | null
  display_change_percent?: number | null
  is_credit_normal?: boolean
  account_count: number
  movements: AccountMovement[]
  // Three-way fields (Sprint 63)
  budget_total?: number | null
  budget_variance?: number | null
  budget_variance_percent?: number | null
  budget_variance_direction?: BudgetVarianceDirection
}

/** Sprint 917 (MP-8): one period's debit and credit totals and whether they balance. */
export interface PeriodBalance {
  period: 'prior' | 'current' | 'budget'
  label: string
  total_debits: number
  total_credits: number
  difference: number
  balanced: boolean
}

/** Sprint 917 (MP-1): one period's ratio inputs over every account (the memo's Ratio Trends). */
export interface PeriodRatioInputs {
  net_sales: number
  cost_of_goods_sold: number
  gross_margin_percent: number | null
  marketing_expense: number
  largest_sales_account_share: number | null
  unclassified_account_count: number
  unclassified_abs_balance: number
}

export interface RatioTrends {
  basis: string
  prior: PeriodRatioInputs
  current: PeriodRatioInputs
}

export interface MovementSummaryResponse {
  prior_label: string
  current_label: string
  total_accounts: number
  movements_by_type: Record<string, number>
  movements_by_significance: Record<string, number>
  all_movements: AccountMovement[]
  lead_sheet_summaries: LeadSheetMovementSummary[]
  significant_movements: AccountMovement[]
  new_accounts: string[]
  closed_accounts: string[]
  dormant_accounts: string[]
  // Sprint 945: accounts typed differently in the two periods (names capped; count is the full number).
  reclassified_accounts?: string[]
  reclassified_account_count?: number
  prior_total_debits: number
  prior_total_credits: number
  current_total_debits: number
  current_total_credits: number
  // Sprint 887: the thresholds the engine applied (the memo summary states them).
  active_thresholds?: {
    significant_variance_percent: number
    significant_variance_amount: number
    materiality_threshold?: number | null
    // Sprint 917 (MP-15): the de minimis floor applied and where it came from.
    de_minimis_amount?: number | null
    de_minimis_basis?: string | null
  } | null
  // Sprint 917: MP-8 balance check per period; MP-1 ratio inputs for the memo.
  period_balances?: PeriodBalance[]
  /** Sprint 1099: what this comparison applied. */
  methodology?: MethodologyRecord | null
  ratio_trends?: RatioTrends | null
  // Three-way fields (Sprint 63)
  budget_label?: string
  budget_total_debits?: number
  budget_total_credits?: number
  budget_variances_by_significance?: Record<string, number>
  accounts_over_budget?: number
  accounts_under_budget?: number
  accounts_on_budget?: number
  // Sprint 917: MP-9 tallies by variance direction; MP-3 budget lines with no actuals.
  accounts_favorable?: number
  accounts_unfavorable?: number
  accounts_budget_neutral?: number
  budget_only_accounts?: string[]
  // Sprint 879b: proposals for open expectations — nothing is saved until captured
  proposed_actuals?: ProposedActual[]
}

// Sprint 573: AuditResultForComparison replaced by canonical AuditResult
export type AuditResultForComparison = AuditResult

/** One account as the comparison endpoints take it (backend ``AccountEntry``). */
export interface PeriodAccountEntry {
  account: string
  debit: number
  credit: number
  type: string
  /** Sprint 945: the file's subtype, when it supplied one. */
  subtype?: string
}

export interface UseMultiPeriodComparisonReturn {
  comparison: MovementSummaryResponse | null
  isComparing: boolean
  isExporting: boolean
  error: string | null
  compareResults: (
    priorResult: AuditResultForComparison,
    currentResult: AuditResultForComparison,
    priorLabel: string,
    currentLabel: string,
    materialityThreshold: number,
    token: string | null,
    budgetResult?: AuditResultForComparison | null,
    budgetLabel?: string,
  ) => Promise<boolean>
  exportCsv: (
    priorResult: AuditResultForComparison,
    currentResult: AuditResultForComparison,
    priorLabel: string,
    currentLabel: string,
    materialityThreshold: number,
    token: string | null,
    budgetResult?: AuditResultForComparison | null,
    budgetLabel?: string,
  ) => Promise<void>
  clear: () => void
}

// =============================================================================
// HOOK
// =============================================================================

export function useMultiPeriodComparison(engagementId?: number | null): UseMultiPeriodComparisonReturn {
  const [comparison, setComparison] = useState<MovementSummaryResponse | null>(null)
  useUnexportedResultsGuard(comparison)
  const [isComparing, setIsComparing] = useState(false)
  const [isExporting, setIsExporting] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const extractAccounts = useCallback((result: AuditResultForComparison) => {
    const accounts: PeriodAccountEntry[] = []
    // Sprint 945: the file's subtype ("Current Asset" ...) decides current / non-current,
    // as on the financial statements. Sent only when the file supplied one.
    const subtypes = result.account_subtypes ?? {}
    const withSubtype = (entry: PeriodAccountEntry): PeriodAccountEntry => {
      const subtype = subtypes[entry.account]?.trim()
      return subtype ? { ...entry, subtype } : entry
    }

    // Prefer all_accounts (full parsed TB) over lead_sheet_grouping (abnormal only)
    if (result.all_accounts && result.all_accounts.length > 0) {
      for (const acct of result.all_accounts) {
        accounts.push(withSubtype({
          account: acct.account,
          debit: acct.debit || 0,
          credit: acct.credit || 0,
          type: acct.type || 'unknown',
        }))
      }
    } else if (result.lead_sheet_grouping?.summaries) {
      // Fallback for older audit results without all_accounts
      for (const summary of result.lead_sheet_grouping.summaries) {
        if (summary.accounts) {
          for (const acct of summary.accounts) {
            accounts.push(withSubtype({
              account: acct.account,
              debit: acct.debit || 0,
              credit: acct.credit || 0,
              type: (acct as unknown as { type?: string }).type || acct.category || 'unknown',
            }))
          }
        }
      }
    }
    return accounts
  }, [])

  const compareResults = useCallback(async (
    priorResult: AuditResultForComparison,
    currentResult: AuditResultForComparison,
    priorLabel: string,
    currentLabel: string,
    materialityThreshold: number,
    token: string | null,
    budgetResult?: AuditResultForComparison | null,
    budgetLabel?: string,
  ): Promise<boolean> => {
    setIsComparing(true)
    setError(null)

    try {
      const priorAccounts = extractAccounts(priorResult)
      const currentAccounts = extractAccounts(currentResult)

      if (priorAccounts.length === 0 || currentAccounts.length === 0) {
        setError('Could not extract account data from one or both audit results.')
        setIsComparing(false)
        return false
      }

      const hasBudget = budgetResult != null
      const budgetAccounts = hasBudget ? extractAccounts(budgetResult) : null

      if (hasBudget && budgetAccounts && budgetAccounts.length === 0) {
        setError('Could not extract account data from the budget file.')
        setIsComparing(false)
        return false
      }

      // Use three-way endpoint if budget exists, otherwise two-way
      const endpoint = hasBudget ? '/audit/compare-three-way' : '/audit/compare-periods'
      const payload: Record<string, unknown> = {
        prior_accounts: priorAccounts,
        current_accounts: currentAccounts,
        prior_label: priorLabel,
        current_label: currentLabel,
        materiality_threshold: materialityThreshold,
      }

      // Sprint 103: Link to engagement workspace if active
      if (engagementId) {
        payload.engagement_id = engagementId
      }

      if (hasBudget && budgetAccounts) {
        payload.budget_accounts = budgetAccounts
        payload.budget_label = budgetLabel || 'Budget'
      }

      const { data, error: apiError, ok } = await apiPost<MovementSummaryResponse>(
        endpoint,
        token,
        payload,
      )

      if (!ok || !data) {
        setError(apiError || 'Failed to compare periods.')
        setIsComparing(false)
        return false
      }

      setComparison(data)
      setIsComparing(false)
      return true
    } catch {
      setError('An unexpected error occurred during comparison.')
      setIsComparing(false)
      return false
    }
  }, [extractAccounts, engagementId])

  const exportCsv = useCallback(async (
    priorResult: AuditResultForComparison,
    currentResult: AuditResultForComparison,
    priorLabel: string,
    currentLabel: string,
    materialityThreshold: number,
    token: string | null,
    budgetResult?: AuditResultForComparison | null,
    budgetLabel?: string,
  ) => {
    setIsExporting(true)
    try {
      const priorAccounts = extractAccounts(priorResult)
      const currentAccounts = extractAccounts(currentResult)

      const payload: Record<string, unknown> = {
        prior_accounts: priorAccounts,
        current_accounts: currentAccounts,
        prior_label: priorLabel,
        current_label: currentLabel,
        materiality_threshold: materialityThreshold,
        methodology: comparison?.methodology ?? null,
      }

      // Sprint 103: Link to engagement workspace if active
      if (engagementId) {
        payload.engagement_id = engagementId
      }

      if (budgetResult) {
        payload.budget_accounts = extractAccounts(budgetResult)
        payload.budget_label = budgetLabel || 'Budget'
      }

      const { blob, filename, ok, error: dlError } = await apiDownload(
        '/export/csv/movements',
        token,
        { method: 'POST', body: payload },
      )

      if (!ok || !blob) {
        setError(dlError || 'Failed to export CSV.')
        return
      }

      downloadBlob(blob, filename || 'Movement_Comparison.csv')
    } catch {
      setError('Failed to download CSV export.')
    } finally {
      setIsExporting(false)
    }
  }, [extractAccounts, engagementId, comparison])

  const clear = useCallback(() => {
    setComparison(null)
    setError(null)
  }, [])

  return {
    comparison,
    isComparing,
    isExporting,
    error,
    compareResults,
    exportCsv,
    clear,
  }
}
