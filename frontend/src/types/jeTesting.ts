/**
 * Journal Entry Testing Types
 *
 * TypeScript interfaces matching the backend JETestingResult.to_dict() shape.
 */

import {
  TESTING_RISK_TIER_COLORS,
  TESTING_RISK_TIER_LABELS,
  TESTING_SEVERITY_COLORS,
} from './testingShared'
import type {
  MethodologyRecord,
  SavedSettingsDisclosure,
  TestingRiskTier,
  TestingTestTier,
  TestingSeverity,
  BaseFlaggedEntry,
  BaseTestResult,
  BaseCompositeScore,
  RowDataQuality,
  BaseColumnDetection,
} from './testingShared'

// Re-export shared types as domain aliases (backward compatibility)
export type JERiskTier = TestingRiskTier
export type JETestTier = TestingTestTier
export type JESeverity = TestingSeverity

export type JournalEntryData = {
  entry_id: string | null
  entry_date: string | null
  posting_date: string | null
  account: string
  description: string | null
  debit: number
  credit: number
  posted_by: string | null
  source: string | null
  reference: string | null
  currency: string | null
  row_number: number
}

export interface FlaggedJournalEntry extends BaseFlaggedEntry<JournalEntryData> {}

/** One row of a reciprocal pair group. */
export interface JEPairGroupMember {
  row_number: number
  side: 'debit' | 'credit' | 'both'
  date: string
  entry_id: string | null
  account: string
}

/**
 * Rows of one amount that pair with one another, listed once.
 * Every pair follows from `members` and `rule`; each flagged row names its
 * group in `details.pair_group` and carries `details.partner_count`.
 */
export interface JEPairGroup {
  group_id: string
  amount: number
  window_days: number
  dates: string[]
  rule: string
  members: JEPairGroupMember[]
  pair_count: number
}

export interface JETestResult extends BaseTestResult<FlaggedJournalEntry> {
  /** Present on the reciprocal entries test. */
  pair_groups?: JEPairGroup[] | null
}

export interface JECompositeScore extends BaseCompositeScore {
  total_entries: number
  flag_rate: number
}

export interface GLDataQuality extends RowDataQuality {}

export interface GLColumnDetection extends BaseColumnDetection {
  date_column: string | null
  account_column: string | null
  debit_column: string | null
  credit_column: string | null
  amount_column: string | null
  entry_date_column: string | null
  posting_date_column: string | null
  description_column: string | null
  reference_column: string | null
  posted_by_column: string | null
  source_column: string | null
  currency_column: string | null
  entry_id_column: string | null
  has_dual_dates: boolean
  has_separate_debit_credit: boolean
  requires_mapping: boolean
}

export interface MultiCurrencyWarning {
  currencies_found: string[]
  primary_currency: string | null
  entry_counts_by_currency: Record<string, number>
  warning_message: string
}

export interface BenfordResult {
  passed_prechecks: boolean
  precheck_message: string | null
  eligible_count: number
  total_count: number
  expected_distribution: Record<string, number>
  actual_distribution: Record<string, number>
  actual_counts: Record<string, number>
  deviation_by_digit: Record<string, number>
  mad: number
  chi_squared: number
  conformity_level: string
  most_deviated_digits: number[]
}

export interface SamplingStratum {
  name: string
  criteria: string
  population_size: number
  sample_size: number
  sampled_rows: number[]
}

export interface SamplingResult {
  total_population: number
  total_sampled: number
  strata: SamplingStratum[]
  sampled_entries: JournalEntryData[]
  sampling_seed: string
  parameters: {
    stratify_by: string[]
    sample_rate: number
    fixed_per_stratum: number | null
    /** How the file's amounts were read, when that needs saying. */
    reading_notes?: string[]
  }
}

export interface SamplingPreview {
  strata: Array<{ name: string; criteria: string; population_size: number }>
  total_population: number
  stratify_by: string[]
}

export type SamplingCriterion = 'account' | 'amount_range' | 'period' | 'user'

export const SAMPLING_CRITERIA_LABELS: Record<SamplingCriterion, string> = {
  account: 'Account',
  amount_range: 'Amount Range',
  period: 'Period',
  user: 'User',
}

/**
 * The auditor's holiday calendar for this client, sent with a run.
 * `exclude` names statutory holidays the client works; `closed_dates` adds
 * client-specific closure days (YYYY-MM-DD).
 */
export interface HolidayCalendar {
  exclude: string[]
  closed_dates: string[]
}

/**
 * US federal holidays (5 U.S.C. 6103), in calendar order. Must match
 * `shared/holiday_calendar.us_federal_holiday_names()` in the backend
 * (`tests/test_je_severity_floors_and_holidays.py` checks).
 */
export const US_FEDERAL_HOLIDAYS = [
  "New Year's Day",
  'Martin Luther King Jr. Day',
  "Presidents' Day",
  'Memorial Day',
  'Juneteenth',
  'Independence Day',
  'Labor Day',
  'Columbus Day',
  'Veterans Day',
  'Thanksgiving',
  'Christmas Day',
] as const

/** Statutory holidays most businesses work; postings on them are flagged LOW. */
export const COMMONLY_WORKED_HOLIDAYS: readonly string[] = ['Columbus Day', 'Veterans Day']

export interface JETestingResult extends SavedSettingsDisclosure {
  composite_score: JECompositeScore
  test_results: JETestResult[]
  data_quality: GLDataQuality
  multi_currency_warning: MultiCurrencyWarning | null
  column_detection: GLColumnDetection
  benford_result: BenfordResult | null
  sampling_result?: SamplingResult | null
  /** What this run applied; sent back with each export. */
  methodology?: MethodologyRecord | null
}

// Re-export standardized color maps (backward compat)
export const RISK_TIER_COLORS = TESTING_RISK_TIER_COLORS
export const RISK_TIER_LABELS = TESTING_RISK_TIER_LABELS
export const SEVERITY_COLORS = TESTING_SEVERITY_COLORS
