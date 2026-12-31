'use client'

/**
 * useTrialBalanceExports — PDF/CSV export handlers for TB diagnostics
 */

import { useCallback, useMemo } from 'react'
import { useOptionalEngagementContext } from '@/contexts/EngagementContext'
import { useToast } from '@/contexts/ToastContext'
import type { EngagementMetadata } from '@/components/diagnostic/EngagementDetailsPanel'
import type { AuditResult } from '@/types/diagnostic'
import type { ShareFormat } from '@/types/exportSharing'
import type { PreFlightReport } from '@/types/preflight'
import { apiDownload } from '@/utils/apiClient'
import { deliverDownload } from '@/utils/deliverDownload'
import type { ApiDownloadResult } from '@/utils/downloadAdapter'
import { memoCoverFields } from '@/utils/engagementCoverFields'
import { withLinkedEngagement } from '@/utils/linkedEngagement'

interface UseTrialBalanceExportsInput {
  auditResult: AuditResult | null
  preflightReport: PreFlightReport | null
  selectedFile: File | null
  token: string | null
  /** Engagement Details for the memo covers (client, FYE, period, prepared by, reviewer). */
  engagementMetadata?: EngagementMetadata | null
}

/** The TB exports a Share link control can share. */
export type TbShareKind = 'preflight' | 'population_profile' | 'expense_category' | 'accrual_completeness'

export interface UseTrialBalanceExportsReturn {
  /**
   * Runs one TB export (memo = pdf, table = csv)
   * with the same request as its download button and returns the bytes and export
   * token without downloading, for the Share link control.
   */
  shareExport: (kind: TbShareKind, format: ShareFormat) => Promise<ApiDownloadResult>
  handlePreflightExportPDF: () => Promise<void>
  handlePreflightExportCSV: () => Promise<void>
  handlePopulationProfileExportPDF: () => Promise<void>
  handlePopulationProfileExportCSV: () => Promise<void>
  handleExpenseCategoryExportPDF: () => Promise<void>
  handleExpenseCategoryExportCSV: () => Promise<void>
  handleAccrualCompletenessExportPDF: () => Promise<void>
  handleAccrualCompletenessExportCSV: () => Promise<void>
}

export function useTrialBalanceExports({
  auditResult,
  preflightReport,
  selectedFile,
  token,
  engagementMetadata = null,
}: UseTrialBalanceExportsInput): UseTrialBalanceExportsReturn {
  // Memos resolve the client's reporting framework from it.
  const engagementId = useOptionalEngagementContext()?.engagementId ?? null
  // A failed export says so (apiDownload resolves ok: false; it does not throw).
  const toast = useToast()
  // Memo covers print what the user entered in Engagement Details.
  const cover = useMemo(() => memoCoverFields(engagementMetadata), [engagementMetadata])

  // One request builder for each export's download and its Share link.
  const buildRequest = useCallback((kind: TbShareKind, format: ShareFormat): { endpoint: string; body: Record<string, unknown>; fallback: string; label: string } | null => {
    const stem = selectedFile?.name
    const memo = format === 'pdf'
    const label = memo ? 'PDF memo' : 'CSV export'
    if (kind === 'preflight') {
      if (!preflightReport) return null
      return memo
        ? { endpoint: '/export/preflight-memo', body: withLinkedEngagement({ ...preflightReport, ...cover, filename: stem || 'preflight_report' }, engagementId), fallback: 'PreFlight_Memo.pdf', label }
        : { endpoint: '/export/csv/preflight-issues', body: { issues: preflightReport.issues, filename: stem || 'preflight_issues' }, fallback: 'PreFlight_Issues.csv', label }
    }
    const spec = {
      population_profile: { source: auditResult?.population_profile, memo: '/export/population-profile-memo', csv: '/export/csv/population-profile', file: 'PopProfile' },
      expense_category: { source: auditResult?.expense_category_analytics, memo: '/export/expense-category-memo', csv: '/export/csv/expense-category-analytics', file: 'ExpenseCategory' },
      accrual_completeness: { source: auditResult?.accrual_completeness, memo: '/export/accrual-completeness-memo', csv: '/export/csv/accrual-completeness', file: 'AccrualCompleteness' },
    }[kind]
    if (!spec.source) return null
    // The section comes from the trial balance run, so its notes on the file go with it.
    const reading_notes = auditResult?.data_quality?.reading_notes ?? []
    return memo
      ? { endpoint: spec.memo, body: withLinkedEngagement({ ...spec.source, reading_notes, ...cover, methodology: auditResult?.methodology ?? null, filename: stem || kind }, engagementId), fallback: `${spec.file}_Memo.pdf`, label }
      : { endpoint: spec.csv, body: { ...spec.source, reading_notes, methodology: auditResult?.methodology ?? null, filename: stem || kind }, fallback: `${spec.file}.csv`, label }
  }, [selectedFile, preflightReport, auditResult?.population_profile, auditResult?.expense_category_analytics, auditResult?.accrual_completeness, auditResult?.methodology, auditResult?.data_quality, cover, engagementId])

  const download = useCallback(async (kind: TbShareKind, format: ShareFormat) => {
    const request = buildRequest(kind, format)
    if (!request || !token) return
    const result = await apiDownload(request.endpoint, token, { method: 'POST', body: request.body })
    deliverDownload(result, request.fallback, request.label, toast)
  }, [buildRequest, token, toast])

  const shareExport = useCallback(async (kind: TbShareKind, format: ShareFormat): Promise<ApiDownloadResult> => {
    if (!token) return { ok: false, error: 'Sign in to share this export.' }
    const request = buildRequest(kind, format)
    if (!request) return { ok: false, error: 'Nothing to share yet.' }
    return apiDownload(request.endpoint, token, { method: 'POST', body: request.body })
  }, [buildRequest, token])

  const handlePreflightExportPDF = useCallback(() => download('preflight', 'pdf'), [download])
  const handlePreflightExportCSV = useCallback(() => download('preflight', 'csv'), [download])
  const handlePopulationProfileExportPDF = useCallback(() => download('population_profile', 'pdf'), [download])
  const handlePopulationProfileExportCSV = useCallback(() => download('population_profile', 'csv'), [download])
  const handleExpenseCategoryExportPDF = useCallback(() => download('expense_category', 'pdf'), [download])
  const handleExpenseCategoryExportCSV = useCallback(() => download('expense_category', 'csv'), [download])
  const handleAccrualCompletenessExportPDF = useCallback(() => download('accrual_completeness', 'pdf'), [download])
  const handleAccrualCompletenessExportCSV = useCallback(() => download('accrual_completeness', 'csv'), [download])

  return {
    shareExport,
    handlePreflightExportPDF,
    handlePreflightExportCSV,
    handlePopulationProfileExportPDF,
    handlePopulationProfileExportCSV,
    handleExpenseCategoryExportPDF,
    handleExpenseCategoryExportCSV,
    handleAccrualCompletenessExportPDF,
    handleAccrualCompletenessExportCSV,
  }
}
