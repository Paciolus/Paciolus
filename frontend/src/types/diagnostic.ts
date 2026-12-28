/**
 * Diagnostic Types
 * Phase 2 Refactor: Extracted from DiagnosticContext.tsx
 *
 * Types for flux analysis and reconciliation results.
 */

/**
 * Risk level for flux items.
 */
export enum RiskLevel {
  HIGH = 'high',
  MEDIUM = 'medium',
  LOW = 'low',
  NONE = 'none',
}

/**
 * Risk band for reconciliation scores.
 */
export enum RiskBand {
  HIGH = 'high',
  MEDIUM = 'medium',
  LOW = 'low',
}

/**
 * Individual flux analysis item.
 */
export interface FluxItem {
  account: string;
  type: string;
  current: number;
  prior: number;
  delta_amount: number;
  delta_percent: number | null;
  display_percent: string;
  /** The account with its name: "4000 — Product Revenue". */
  account_label?: string;
  /** The change on the economic basis: growth in a credit balance is positive for a credit-normal account. */
  display_change_amount?: number | null;
  display_change_percent?: number | null;
  is_new: boolean;
  is_removed: boolean;
  sign_flip: boolean;
  risk_level: RiskLevel;
  variance_indicators: string[];
  has_reclassification: boolean;
  prior_type: string;
}

/**
 * Summary statistics for flux analysis.
 */
export interface FluxSummary {
  total_items: number;
  high_risk_count: number;
  medium_risk_count: number;
  new_accounts: number;
  removed_accounts: number;
  reclassification_count: number;
  threshold: number;
}

/**
 * Individual reconciliation score.
 */
export interface ReconScore {
  account: string;
  score: number;
  band: RiskBand;
  factors: string[];
  action: string;
}

/**
 * Statistics for reconciliation scores by risk band.
 */
export interface ReconStats {
  high: number;
  medium: number;
  low: number;
}

/**
 * Complete diagnostic result from flux/recon analysis.
 */
export interface DiagnosticResult {
  flux: {
    items: FluxItem[];
    summary: FluxSummary;
  };
  recon: {
    scores: ReconScore[];
    stats: ReconStats;
  };
  filename: string;
  uploadedAt: string;
}

/**
 * Context type for diagnostic state management.
 */
export interface DiagnosticContextType {
  result: DiagnosticResult | null;
  setResult: (result: DiagnosticResult | null) => void;
  clearResult: () => void;
  isLoading: boolean;
  setIsLoading: (loading: boolean) => void;
}

// ─── Trial Balance Audit Result ──────────────────────────────────────────────
// Sprint 225: Relocated from useTrialBalanceAudit.ts (was also duplicated as
// AuditResultForExport in DownloadReportButton.tsx).

import type { ColumnDetectionInfo } from '@/components/mapping'
import type { AccrualCompletenessReport } from './accrualCompleteness'
import type { ExpenseCategoryReport } from './expenseCategoryAnalytics'
import type { LeadSheetGrouping } from './leadSheet'
import type { AbnormalBalanceExtended, RiskSummary, ConsolidatedAuditResult, Analytics } from './mapping'
import type { PopulationProfile } from './populationProfile'
import type { MethodologyRecord } from './testingShared'

export interface AuditResult {
  status: string
  balanced: boolean
  total_debits: number
  total_credits: number
  difference: number
  row_count: number
  message: string
  abnormal_balances: AbnormalBalanceExtended[]
  has_risk_alerts: boolean
  materiality_threshold: number
  material_count: number
  immaterial_count: number
  informational_count: number
  classification_summary?: {
    high: number
    medium: number
    low: number
    unknown: number
  }
  column_detection?: ColumnDetectionInfo
  risk_summary?: RiskSummary
  is_consolidated?: boolean
  sheet_count?: number
  selected_sheets?: string[]
  sheet_results?: ConsolidatedAuditResult['sheet_results']
  analytics?: Analytics
  /** Order 22: what this run applied. */
  methodology?: MethodologyRecord | null
  lead_sheet_grouping?: LeadSheetGrouping
  classification_quality?: {
    issues: Array<{
      account_number: string
      account_name: string
      issue_type: string
      description: string
      severity: string
      confidence: number
      category: string
      suggested_action: string
    }>
    /** Null when the check did not run (`skipped`). */
    quality_score: number | null
    issue_counts: Record<string, number>
    total_issues: number | null
    skipped?: boolean
    skip_reason?: string | null
  }
  population_profile?: PopulationProfile
  expense_category_analytics?: ExpenseCategoryReport
  accrual_completeness?: AccrualCompletenessReport

  // Sprint 573: Previously undeclared fields from pipeline
  data_quality?: Record<string, unknown>
  all_accounts?: Array<{
    account: string
    debit: number
    credit: number
    type: string
    type_supplied?: boolean
  }>
  account_balances?: Record<string, { debit: number; credit: number }>
  /** Sprint 890: currency codes per account, when the file has a currency column. */
  account_currencies?: Record<string, string[]>
  /** Sprint 890: convenience conversion at one closing rate per currency (not ASC 830 / IAS 21). */
  currency_conversion?: TBCurrencyConversion | null
  classified_accounts?: Record<string, string>
  account_subtypes?: Record<string, string>
  lease_diagnostic?: Record<string, unknown>
  cutoff_risk?: Record<string, unknown>
  going_concern?: Record<string, unknown>
  balance_sheet_validation?: Record<string, unknown>
  category_totals?: Record<string, string>
}

/**
 * Extended AuditResult as returned by the upload API response.
 * Sprint 527 F-004: Named type replacing inline cast in useTrialBalanceUpload.
 *
 * The API response includes `status` at the top level and may include
 * `requires_mapping` within `column_detection`.
 */
export interface AuditResultResponse extends AuditResult {
  status: string
  column_detection?: ColumnDetectionInfo & { requires_mapping?: boolean }
}

/**
 * Sprint 648: discriminated error shape for /audit/trial-balance.
 * Backend may return a JSON body with `status: 'error'` and either a
 * `message` or FastAPI-style `detail` string.
 */
export interface AuditErrorResponse {
  status: 'error' | string
  message?: string
  detail?: string
}

export type AuditRunResponse = AuditResultResponse | AuditErrorResponse

export function isAuditErrorResponse(
  data: AuditRunResponse | undefined | null,
): data is AuditErrorResponse {
  return !!data && data.status !== 'success'
}

/** Sprint 890 (15D): one account in the convenience conversion. */
export interface TBConvertedAccount {
  account: string
  currency: string | null
  original_amount: number
  converted_amount: number | null
  rate: string | null
  rate_date: string | null
  rate_source: string | null
  issue: string | null
}

/** Sprint 890 (15D): the TB's convenience conversion — a single closing rate per currency. */
export interface TBCurrencyConversion {
  method: string
  label: string
  presentation_currency: string
  converted_count: number
  unconverted_count: number
  rows: TBConvertedAccount[]
}
