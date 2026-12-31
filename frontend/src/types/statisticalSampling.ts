/**
 * Statistical Sampling Types
 *
 * ISA 530 / PCAOB AS 2315: Two-phase workflow types.
 * Phase 1 (Design): population upload → sample selection
 * Phase 2 (Evaluate): completed sample → projected misstatement → Pass/Fail
 */

import type { MethodologyRecord } from './testingShared'

// ═══════════════════════════════════════════════════════════════
// Enums & Constants
// ═══════════════════════════════════════════════════════════════

export type SamplingMethod = 'mus' | 'random'

export type SamplingConclusion = 'pass' | 'fail'

export const SAMPLING_METHOD_LABELS: Record<SamplingMethod, string> = {
  mus: 'Monetary Unit Sampling (MUS)',
  random: 'Simple Random Sampling',
} as const

export const SAMPLING_CONCLUSION_COLORS: Record<SamplingConclusion, string> = {
  pass: 'text-theme-success-text',
  fail: 'text-theme-error-text',
} as const

export const SAMPLING_CONCLUSION_BG: Record<SamplingConclusion, string> = {
  pass: 'bg-sage-500/10 border-sage-500/30',
  fail: 'bg-clay-500/10 border-clay-500/30',
} as const

export const CONFIDENCE_LEVELS = [
  { value: 0.80, label: '80%' },
  { value: 0.85, label: '85%' },
  { value: 0.90, label: '90%' },
  { value: 0.95, label: '95% (Recommended)' },
  { value: 0.99, label: '99%' },
] as const

// ═══════════════════════════════════════════════════════════════
// Design Phase (Phase 1)
// ═══════════════════════════════════════════════════════════════

export interface SamplingDesignConfig {
  method: SamplingMethod
  confidence_level: number
  tolerable_misstatement: number
  expected_misstatement: number
  stratification_threshold: number | null
  sample_size_override: number | null
}

export interface SelectedSampleItem {
  row_index: number
  item_id: string
  description: string
  recorded_amount: number
  stratum: 'high_value' | 'remainder'
  selection_method: 'high_value_100pct' | 'mus_interval' | 'random'
  interval_position: number | null
}

export interface StratumSummary {
  stratum: string
  threshold: string
  count: number
  total_value: number
  sample_size: number
}

export interface SamplingDesignResult {
  method: SamplingMethod
  confidence_level: number
  confidence_factor: number
  tolerable_misstatement: number
  expected_misstatement: number
  population_size: number
  population_value: number
  sampling_interval: number | null
  calculated_sample_size: number
  actual_sample_size: number
  high_value_count: number
  high_value_total: number
  remainder_count: number
  remainder_sample_size: number
  selected_items: SelectedSampleItem[]
  random_start: number | null
  strata_summary: StratumSummary[]
  /** Set when the sample was stratified; the evaluation needs it with high_value_total. */
  stratification_threshold?: number | null
  /** Credit balances MUS could not select (disclosed in the memo). */
  mus_negative_excluded_count?: number
  mus_negative_excluded_value?: number
  /** How the file was read, and what in it could not be. */
  reading_notes?: string[]
  /** Order 22: what this run applied. */
  methodology?: MethodologyRecord | null
}

// ═══════════════════════════════════════════════════════════════
// Evaluation Phase (Phase 2)
// ═══════════════════════════════════════════════════════════════

export interface SamplingEvaluationConfig {
  method: SamplingMethod
  confidence_level: number
  tolerable_misstatement: number
  expected_misstatement: number
  population_value: number
  sample_size: number
  sampling_interval: number | null
  /** A stratified sample: items at or above this amount are all tested. Null when not stratified. */
  stratification_threshold: number | null
  /** Recorded value of every population item at or above the threshold. */
  high_value_total: number | null
}

export interface EvaluatedStratum {
  stratum: 'high_value' | 'remainder'
  population_value: number
  items_evaluated: number
  sample_value: number
  errors_found: number
  overstatement_found: number
  understatement_found: number
  /** The high-value stratum is tested in full, so these equal what was found. */
  overstatement_projected: number
  understatement_projected: number
}

export interface SamplingError {
  row_index: number
  item_id: string
  recorded_amount: number
  audited_amount: number
  misstatement: number
  tainting: number
  stratum?: 'high_value' | 'remainder' | null
}

export interface SamplingEvaluationResult {
  method: SamplingMethod
  confidence_level: number
  tolerable_misstatement: number
  expected_misstatement: number
  population_value: number
  sample_size: number
  sample_value: number
  errors_found: number
  total_misstatement: number
  // projected_misstatement, incremental_allowance,
  // upper_error_limit and taintings_ranked are the OVERSTATEMENT side.
  // Overstatements and understatements are bounded separately and never
  // netted (AICPA Audit Sampling Guide); `conclusion` fails if either side's
  // upper limit exceeds tolerable misstatement.
  projected_misstatement: number
  basic_precision: number
  incremental_allowance: number
  upper_error_limit: number
  conclusion: SamplingConclusion
  /** How the file was read, and what in it could not be. */
  reading_notes?: string[]
  conclusion_detail: string
  errors: SamplingError[]
  taintings_ranked: number[]
  overstatement_errors_found?: number
  understatement_errors_found?: number
  total_overstatement?: number
  total_understatement?: number
  understatement_projected_misstatement?: number
  understatement_basic_precision?: number
  understatement_incremental_allowance?: number
  understatement_upper_error_limit?: number
  understatement_taintings_ranked?: number[]
  /** Rows whose audited amount could not be read are unassessed; the warning is set past 10%. */
  evaluated_count?: number
  skipped_missing_audited?: number
  missing_audited_warning?: string | null
  stratification_threshold?: number | null
  /** Both strata of a stratified sample; empty otherwise. */
  strata?: EvaluatedStratum[]
  /** Order 22: what this run applied. */
  methodology?: MethodologyRecord | null
}
