/**
 * Pre-Flight Report Types
 *
 * Mirrors backend PreFlightReportResponse schema.
 */

export interface PreFlightColumnQuality {
  role: string
  detected_name: string | null
  confidence: number
  status: 'found' | 'inferred' | 'low_confidence' | 'missing'
  downstream_use?: string
}

export interface PreFlightIssue {
  category: string
  severity: 'high' | 'medium' | 'low'
  message: string
  affected_count: number
  remediation: string
}

export interface PreFlightDuplicate {
  account_code: string
  count: number
}

export interface PreFlightEncodingAnomaly {
  row_index: number
  value: string
  column: string
}

export interface PreFlightMixedSign {
  account: string
  positive_count: number
  negative_count: number
}

/** Read only by the memo, which the page sends the whole report to. */
export interface PreFlightBalanceCheck {
  total_debits: string | number
  total_credits: string | number
  difference: string | number
  balanced: boolean
  tolerance: string | number
  skipped?: boolean
}

export interface PreFlightReport {
  filename: string
  row_count: number
  column_count: number
  readiness_score: number
  readiness_label: 'Ready' | 'Review Recommended' | 'Issues Found'
  /** How the file was read: the sheet, repeated headers, Dr/Cr marks. */
  reading_notes?: string[]
  columns: PreFlightColumnQuality[]
  issues: PreFlightIssue[]
  duplicates: PreFlightDuplicate[]
  encoding_anomalies: PreFlightEncodingAnomaly[]
  mixed_sign_accounts: PreFlightMixedSign[]
  zero_balance_count: number
  null_counts: Record<string, number>
  balance_check?: PreFlightBalanceCheck | null
  score_breakdown?: { component: string; weight: number; score: number; contribution: number }[]
}
