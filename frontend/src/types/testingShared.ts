/**
 * Shared Testing Types (Sprint 137)
 *
 * Common type definitions and color constants used across all 7 testing tools.
 * Domain-specific types extend these bases.
 */

import type { Severity } from './shared'

// ─── Shared Type Aliases ───────────────────────────────────────────────────────

export type TestingRiskTier = 'low' | 'elevated' | 'moderate' | 'high'
export type TestingTestTier = 'structural' | 'statistical' | 'advanced' | 'contract'
/** Domain alias for the canonical Severity type (Sprint 225). */
export type TestingSeverity = Severity

// ─── Base Interfaces ───────────────────────────────────────────────────────────

/** Shared shape for flagged-entry wrappers (identical across all 7 tools). */
export interface BaseFlaggedEntry<TEntry> {
  entry: TEntry
  test_name: string
  test_key: string
  test_tier: TestingTestTier
  severity: TestingSeverity
  issue: string
  confidence: number
  details: Record<string, unknown> | null
}

/** Sprint 1015: how many flags a capped list shows of how many the test flagged. */
export interface FlagListing {
  /** Flags in the list. */
  shown: number
  /** Flags the test raised (the count the flag rate uses). */
  flagged: number
  /** The cap that applied on this run. */
  cap: number
  /** How the listed flags were chosen. */
  selection: string
  /** Sprint 1018: every flag of the test by severity, listed or not. */
  by_severity?: { high: number; medium: number; low: number } | null
}

/** Sprint 1019: a group of which a test flags only the largest few entries. */
export interface RepresentativeGroup {
  group: string
  shown: number
  of: number
  /** "the 20 largest of 3,100 entries posted by user 'akim'" (built by the backend) */
  text: string
}

/** Shared shape for per-test results (6/7 tools). */
export interface BaseTestResult<TFlagged> {
  test_name: string
  test_key: string
  test_tier: TestingTestTier
  entries_flagged: number
  total_entries: number
  flag_rate: number
  severity: TestingSeverity
  description: string
  flagged_entries: TFlagged[]
  /** Sprint 998 (JE, AP, payroll, revenue, AR) and Sprint 1032 (fixed assets, inventory): the test did not run (disabled, a needed column absent, population below its minimum). It is not in the composite score. */
  skipped?: boolean
  skip_reason?: string | null
  /** Sprint 1015: present when the flagged list was cut at its cap ("50 of 812 shown"). */
  listing?: FlagListing | null
  /** Sprint 1019: groups of which only the largest few entries are flagged. */
  representative?: RepresentativeGroup[] | null
}

/** Shared shape for composite diagnostic scores (core fields only). */
export interface BaseCompositeScore<TFinding = string> {
  score: number
  risk_tier: TestingRiskTier
  tests_run: number
  total_flagged: number
  flags_by_severity: { high: number; medium: number; low: number }
  top_findings: TFinding[]
  /** Sprint 887: the listed flags with explicit tool and test identifiers (the memo's procedure keys). */
  top_flags?: { tool: string; test_key: string; text: string }[]
  /** Sprint 831: reasons a severity floor raised the score (empty when none applied). */
  score_basis?: string[]
}

/** Shared shape for data quality metrics (all 7 testing tools). */
export interface BaseDataQuality {
  completeness_score: number
  field_fill_rates: Record<string, number>
  detected_issues: string[]
}

/** Data quality for the 6 single-file tools, which count parsed rows (AR counts TB accounts + sub-ledger entries instead). */
export interface RowDataQuality extends BaseDataQuality {
  total_rows: number
}

/** Shared shape for column detection results (each tool's `*ColumnDetection` extends this). */
export interface BaseColumnDetection {
  overall_confidence: number
  all_columns: string[]
  detection_notes: string[]
}

// ─── Standardized Color Maps ───────────────────────────────────────────────────

/** Risk tier color mapping — Oat & Obsidian light theme (standardized -700 palette). */
export const TESTING_RISK_TIER_COLORS: Record<TestingRiskTier, { bg: string; border: string; text: string }> = {
  low: { bg: 'bg-sage-50', border: 'border-sage-200', text: 'text-sage-700' },
  elevated: { bg: 'bg-oatmeal-100', border: 'border-oatmeal-300', text: 'text-obsidian-500' },
  moderate: { bg: 'bg-clay-50', border: 'border-clay-200', text: 'text-clay-700' },
  high: { bg: 'bg-clay-100', border: 'border-clay-300', text: 'text-clay-700' },
}

export const TESTING_RISK_TIER_LABELS: Record<TestingRiskTier, string> = {
  low: 'Low Risk',
  elevated: 'Elevated',
  moderate: 'Moderate',
  high: 'High Risk',
}

export const TESTING_SEVERITY_COLORS: Record<TestingSeverity, string> = {
  high: 'text-clay-600',
  medium: 'text-content-primary',
  low: 'text-content-secondary',
  informational: 'text-content-tertiary',
}

// ─── Saved Settings Disclosure (Sprint 836) ────────────────────────────────────

/** A saved testing threshold value as the backend applied it. */
export type SavedSettingValue = number | boolean | number[]

/** A saved setting the run did not apply, and why. */
export interface SavedSettingIgnored {
  key: string
  reason: string
}

/**
 * JE / AP / Payroll / Three-Way Match results report which saved practice
 * settings changed a threshold from the Paciolus default, and which saved
 * keys were not applied.
 */
export interface SavedSettingsDisclosure {
  settings_applied?: Record<string, SavedSettingValue>
  settings_ignored?: SavedSettingIgnored[]
}

/** Sprint 1088: one effective setting or fixed rule (`adjustable: false`) of a run. */
export interface MethodologyParameter {
  key: string
  test_key: string
  name: string
  value: boolean | number | string | number[] | string[]
  default: boolean | number | string | number[] | string[]
  unit: string
  source: 'default' | 'user_set'
  adjustable: boolean
}

/**
 * Sprint 1088: what a run applied, built once by the engine. The page sends it back
 * unchanged with each export; the memo and the CSV print it.
 */
export interface MethodologyRecord {
  tool: string
  tool_name: string
  methodology_version: string
  app_version: string
  run_at_utc: string
  parameters: MethodologyParameter[]
  tests: { key: string; name: string; status: 'ran' | 'skipped' | 'unavailable'; reason: string }[]
  standards: { code: string; title: string; edition: string; applicability: string }[]
}
