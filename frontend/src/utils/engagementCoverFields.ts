/**
 * Sprint 983: the TB page's Engagement Details (EngagementDetailsPanel) as the
 * fields each export request names them. Before this, the panel's values never
 * left the page, so every PDF cover read "—".
 *
 * Blank values are left out, so the cover prints "—" for them. Values are trimmed.
 */

import type { EngagementMetadata } from '@/components/diagnostic/EngagementDetailsPanel'

/** The backend caps each free-text field at 200 characters (max_length=200). */
export const ENGAGEMENT_FIELD_MAX_LENGTH = 200

function withoutBlanks(fields: Record<string, string>): Record<string, string> {
  const out: Record<string, string> = {}
  for (const [key, value] of Object.entries(fields)) {
    const trimmed = value.trim()
    if (trimmed) out[key] = trimmed
  }
  return out
}

/** `/export/pdf` (TB Diagnostic Summary) — `AuditResultInput`. */
export function diagnosticCoverFields(m: EngagementMetadata | null | undefined): Record<string, string> {
  if (!m) return {}
  return withoutBlanks({
    client_name: m.entityName,
    fiscal_year_end: m.fiscalYearEnd,
    engagement_period: m.engagementPeriod,
    prepared_by: m.preparedBy,
    reviewed_by: m.reviewedBy,
    report_status: m.reportStatus,
  })
}

/** `/export/financial-statements` — `FinancialStatementsInput` (period_end is the fiscal year end). */
export function financialStatementsCoverFields(m: EngagementMetadata | null | undefined): Record<string, string> {
  if (!m) return {}
  return withoutBlanks({
    entity_name: m.entityName,
    period_end: m.fiscalYearEnd,
    prepared_by: m.preparedBy,
    reviewed_by: m.reviewedBy,
    report_status: m.reportStatus,
  })
}

/** The memo routes — `WorkpaperMetadata` (no status field there). */
export function memoCoverFields(m: EngagementMetadata | null | undefined): Record<string, string> {
  if (!m) return {}
  return withoutBlanks({
    client_name: m.entityName,
    fiscal_year_end: m.fiscalYearEnd,
    period_tested: m.engagementPeriod,
    prepared_by: m.preparedBy,
    reviewed_by: m.reviewedBy,
  })
}
