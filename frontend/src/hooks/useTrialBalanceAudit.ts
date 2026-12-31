'use client'

/**
 * useTrialBalanceAudit — Thin composite hook
 *
 * Wires together 4 focused hooks for the trial-balance page which
 * genuinely needs the combined surface. Individual consumers should
 * import from the focused hooks directly:
 *   - useTrialBalanceUpload    (core upload, materiality, progress)
 *   - useTrialBalancePreflight (preflight, gates, column mapping)
 *   - useTrialBalanceExports   (PDF/CSV export handlers)
 *   - useTrialBalanceBenchmarks (industry benchmarks)
 */

import type { EngagementMetadata } from '@/components/diagnostic/EngagementDetailsPanel'
import { useTrialBalanceBenchmarks } from './useTrialBalanceBenchmarks'
import { useTrialBalanceExports } from './useTrialBalanceExports'
import { useTrialBalancePreflight } from './useTrialBalancePreflight'
import { useTrialBalanceUpload } from './useTrialBalanceUpload'

// AuditResult lives in types/diagnostic.ts (single source of truth)
export type { AuditResult } from '@/types/diagnostic'

interface UseTrialBalanceAuditOptions {
  /** The page's Engagement Details, for the memo PDF covers. */
  engagementMetadata?: EngagementMetadata | null
}

export function useTrialBalanceAudit({ engagementMetadata = null }: UseTrialBalanceAuditOptions = {}) {
  const upload = useTrialBalanceUpload()

  const preflight = useTrialBalancePreflight(upload)

  const exports = useTrialBalanceExports({
    auditResult: upload.auditResult,
    preflightReport: preflight.preflightReport,
    selectedFile: upload.selectedFile,
    token: upload.token,
    engagementMetadata,
  })

  const benchmarks = useTrialBalanceBenchmarks({
    auditStatus: upload.auditStatus,
    auditResult: upload.auditResult,
  })

  return {
    // Auth
    user: upload.user,
    isAuthenticated: upload.isAuthenticated,
    token: upload.token,
    isVerified: upload.isVerified,
    // Pre-flight
    preflightStatus: preflight.preflightStatus,
    preflightReport: preflight.preflightReport,
    preflightError: preflight.preflightError,
    showPreflight: preflight.showPreflight,
    handlePreflightProceed: preflight.handlePreflightProceed,
    handlePreflightExportPDF: exports.handlePreflightExportPDF,
    handlePreflightExportCSV: exports.handlePreflightExportCSV,
    // Population Profile
    handlePopulationProfileExportPDF: exports.handlePopulationProfileExportPDF,
    handlePopulationProfileExportCSV: exports.handlePopulationProfileExportCSV,
    // Expense Category
    handleExpenseCategoryExportPDF: exports.handleExpenseCategoryExportPDF,
    handleExpenseCategoryExportCSV: exports.handleExpenseCategoryExportCSV,
    // Accrual Completeness
    handleAccrualCompletenessExportPDF: exports.handleAccrualCompletenessExportPDF,
    handleAccrualCompletenessExportCSV: exports.handleAccrualCompletenessExportCSV,
    // The Share link control's export runner
    shareTbExport: exports.shareExport,
    // Audit state
    auditStatus: upload.auditStatus,
    auditResult: upload.auditResult,
    auditError: upload.auditError,
    isDuplicate: upload.isDuplicate,
    showPlansLink: upload.showPlansLink,
    forceRerunAudit: upload.forceRerunAudit,
    selectedFile: upload.selectedFile,
    isRecalculating: upload.isRecalculating,
    elapsedSeconds: upload.elapsedSeconds,
    // Materiality
    materialityThreshold: upload.materialityThreshold,
    setMaterialityThreshold: upload.setMaterialityThreshold,
    displayMode: upload.displayMode,
    handleDisplayModeChange: upload.handleDisplayModeChange,
    // Column mapping
    showColumnMappingModal: preflight.showColumnMappingModal,
    pendingColumnDetection: preflight.pendingColumnDetection,
    handleColumnMappingConfirm: preflight.handleColumnMappingConfirm,
    handleColumnMappingClose: preflight.handleColumnMappingClose,
    columnMappingSource: preflight.columnMappingSource,
    // Workbook inspector
    showWorkbookInspector: preflight.showWorkbookInspector,
    pendingWorkbookInfo: preflight.pendingWorkbookInfo,
    handleWorkbookInspectorConfirm: preflight.handleWorkbookInspectorConfirm,
    handleWorkbookInspectorClose: preflight.handleWorkbookInspectorClose,
    // PDF preview
    showPdfPreview: preflight.showPdfPreview,
    pendingPdfPreview: preflight.pendingPdfPreview,
    handlePdfPreviewConfirm: preflight.handlePdfPreviewConfirm,
    handlePdfPreviewClose: preflight.handlePdfPreviewClose,
    // Benchmarks
    selectedIndustry: benchmarks.selectedIndustry,
    availableIndustries: benchmarks.availableIndustries,
    comparisonResults: benchmarks.comparisonResults,
    isLoadingComparison: benchmarks.isLoadingComparison,
    handleIndustryChange: benchmarks.handleIndustryChange,
    // File upload
    isDragging: preflight.isDragging,
    handleDrop: preflight.handleDrop,
    handleDragOver: preflight.handleDragOver,
    handleDragLeave: preflight.handleDragLeave,
    handleFileSelect: preflight.handleFileSelect,
    fileProblem: preflight.fileProblem,
    // Actions
    resetAudit: preflight.resetAll,
    handleRerunAudit: upload.handleRerunAudit,
    typeChangesPending: upload.typeChangesPending,
  }
}

/** Inferred return type — composite of upload, preflight, exports, and benchmarks */
export type UseTrialBalanceAuditReturn = ReturnType<typeof useTrialBalanceAudit>
