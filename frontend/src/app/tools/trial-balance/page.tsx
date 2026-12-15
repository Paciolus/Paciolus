'use client'

import { useState } from 'react'
import Link from 'next/link'
import { MappingProvider } from '@/contexts/MappingContext'
import { CurrencyRatePanel } from '@/components/currencyRates/CurrencyRatePanel'
import { EngagementDetailsPanel, MaterialityControl, DEFAULT_ENGAGEMENT_METADATA } from '@/components/diagnostic'
import type { EngagementMetadata } from '@/components/diagnostic'
import { ColumnMappingModal } from '@/components/mapping'
import { PreFlightSummary } from '@/components/preflight/PreFlightSummary'
import { GuestCTA, UnverifiedCTA, DisclaimerBox, Citation, CitationFooter, UploadHandlingNotice, FileProblemNotice, TemplateDownloadLink } from '@/components/shared'
import { PdfExtractionPreview } from '@/components/shared/PdfExtractionPreview'
import { ReadingTheResults, ToolGuidance } from '@/components/toolGuide'
import { AuditResultsPanel } from '@/components/trialBalance/AuditResultsPanel'
import { WorkbookInspector } from '@/components/workbook'
import { useCanvasAccentSync } from '@/hooks/useCanvasAccentSync'
import { useTrialBalanceAudit } from '@/hooks/useTrialBalanceAudit'
import { useUploadCapabilities } from '@/hooks/useUploadCapabilities'
import { PLANS_HREF } from '@/utils/tierLimit'

/** Extended preflight report type that includes balance_check (not in base PreFlightReport type) */
interface PreFlightReportWithBalance {
  balance_check?: {
    total_debits: number
    total_credits: number
    difference: number
    balanced: boolean
  }
}

/** "0:07", "1:23" — Sprint 906 (UX-3). */
function formatElapsed(seconds: number): string {
  return `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, '0')}`
}

function HomeContent() {
  const upload = useUploadCapabilities()
  const {
    // Auth
    user, isAuthenticated, token, isVerified,
    // Pre-flight (Sprint 283)
    preflightStatus, preflightReport, preflightError,
    showPreflight,
    handlePreflightProceed, handlePreflightExportPDF, handlePreflightExportCSV,
    // Population Profile (Sprint 287)
    handlePopulationProfileExportPDF, handlePopulationProfileExportCSV,
    // Expense Category (Sprint 289)
    handleExpenseCategoryExportPDF, handleExpenseCategoryExportCSV,
    // Accrual Completeness (Sprint 290)
    handleAccrualCompletenessExportPDF, handleAccrualCompletenessExportCSV,
    // Audit state
    auditStatus, auditResult, auditError, isDuplicate, showPlansLink, forceRerunAudit,
    selectedFile, isRecalculating, elapsedSeconds,
    // Materiality
    materialityThreshold, setMaterialityThreshold,
    displayMode, handleDisplayModeChange,
    // Column mapping modal
    showColumnMappingModal, pendingColumnDetection,
    handleColumnMappingConfirm, handleColumnMappingClose,
    // Workbook inspector
    showWorkbookInspector, pendingWorkbookInfo,
    handleWorkbookInspectorConfirm, handleWorkbookInspectorClose,
    // PDF preview (Sprint 427)
    showPdfPreview, pendingPdfPreview,
    handlePdfPreviewConfirm, handlePdfPreviewClose,
    // Benchmarks
    selectedIndustry, availableIndustries, comparisonResults, isLoadingComparison, handleIndustryChange,
    // File upload
    isDragging, handleDrop, handleDragOver, handleDragLeave, handleFileSelect, fileProblem,
    // Actions
    resetAudit, handleRerunAudit,
  } = useTrialBalanceAudit()

  const [engagementMetadata, setEngagementMetadata] = useState<EngagementMetadata>(DEFAULT_ENGAGEMENT_METADATA)

  useCanvasAccentSync(auditStatus)

  // Derive total TB population for dynamic materiality range
  const totalPopulation = auditResult?.total_debits
    ?? (preflightReport as PreFlightReportWithBalance | null)?.balance_check?.total_debits
    ?? undefined

  return (
    <main id="main-content" className="min-h-screen bg-surface-page">
      <div className="page-container">
        {/* Hero Header */}
        <div className="text-center mb-10">
          <div className="inline-flex items-center gap-2 px-4 py-2 rounded-full bg-theme-success-bg border border-theme-success-border mb-6">
            <div className="w-2 h-2 bg-sage-500 rounded-full animate-pulse" />
            <span className="text-theme-success-text text-sm font-sans font-medium">References ISA 520</span>
          </div>
          <h1 className="type-tool-title mb-3">
            Trial Balance Diagnostics
          </h1>
          <p className="font-sans text-content-secondary text-lg max-w-2xl mx-auto">
            Upload a trial balance for streaming diagnostic analysis &mdash; ratio analysis,
            anomaly detection, benchmarks, and lead sheet generation.
          </p>
        </div>

        {/* Sprint 956: step cards + reference guide link */}
        <ToolGuidance toolKey="trial_balance" status={auditStatus} />

        {/* Guest CTA */}
        {!isAuthenticated && (
          <GuestCTA description="Trial Balance Diagnostics requires a verified account. Sign in or create an account to analyze your trial balance." />
        )}

        {isAuthenticated && !isVerified && (
          <UnverifiedCTA />
        )}

        {isAuthenticated && isVerified && (
          <>
            {/* Diagnostic Zone */}
            <section className="max-w-3xl mx-auto">
              <div className="space-y-4 mb-6">
                <MaterialityControl
                  idPrefix="workspace"
                  value={materialityThreshold}
                  onChange={setMaterialityThreshold}
                  showLiveIndicator={!!selectedFile && auditStatus === 'success'}
                  filename={selectedFile?.name}
                  totalPopulation={totalPopulation}
                />

                <CurrencyRatePanel />

                <EngagementDetailsPanel
                  value={engagementMetadata}
                  onChange={setEngagementMetadata}
                />
              </div>

              {/* Drop Zone */}
              <div
                onDrop={handleDrop}
                onDragOver={handleDragOver}
                onDragLeave={handleDragLeave}
                className={`drop-zone has-[input:focus-visible]:outline-2 has-[input:focus-visible]:outline-offset-2 has-[input:focus-visible]:outline-sage-500 ${auditStatus === 'idle' ? 'cursor-pointer' : ''} ${isDragging ? 'dragging' : ''}`}
              >
                <input
                  type="file"
                  accept={upload.accept}
                  aria-label="Upload a trial balance file"
                  onChange={handleFileSelect}
                  className={`absolute inset-0 w-full h-full opacity-0 ${auditStatus === 'idle' && !showPreflight && preflightStatus !== 'loading' ? 'cursor-pointer' : 'pointer-events-none'}`}
                  tabIndex={auditStatus === 'idle' && !showPreflight && preflightStatus !== 'loading' ? 0 : -1}
                />

                {auditStatus === 'idle' && !showPreflight && preflightStatus !== 'loading' && (
                  <>
                    <svg className="w-12 h-12 text-content-tertiary mx-auto mb-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M7 16a4 4 0 01-.88-7.903A5 5 0 1115.9 6L16 6a5 5 0 011 9.9M15 13l-3-3m0 0l-3 3m3-3v12" />
                    </svg>
                    <p className="text-content-secondary text-lg font-sans mb-2">Drag and drop your trial balance</p>
                    <p className="text-content-tertiary text-sm font-sans">or click to browse. CSV, TSV, TXT, or Excel &mdash; up to {upload.sizeLabel}</p>
                  </>
                )}

                {preflightStatus === 'loading' && (
                  <div className="flex flex-col items-center py-4" aria-live="polite">
                    <div className="w-10 h-10 border-3 border-oatmeal-200 border-t-sage-500 rounded-full animate-spin mb-3"></div>
                    <p className="text-content-secondary font-sans text-sm">Running data quality pre-flight check...</p>
                  </div>
                )}

                {showPreflight && preflightStatus === 'success' && preflightReport && (
                  <PreFlightSummary
                    report={preflightReport}
                    onProceed={handlePreflightProceed}
                    onExportPDF={handlePreflightExportPDF}
                    onExportCSV={handlePreflightExportCSV}
                  />
                )}

                {preflightStatus === 'error' && showPreflight && (
                  <div className="space-y-2" role="alert">
                    <p className="text-content-secondary font-sans text-sm">Pre-flight check failed: {preflightError}</p>
                    <button
                      onClick={resetAudit}
                      className="text-sage-600 hover:text-sage-700 text-sm font-sans font-medium"
                    >
                      Try again
                    </button>
                  </div>
                )}

                {auditStatus === 'loading' && (
                  <div className="flex flex-col items-center" aria-live="polite">
                    <div className="w-12 h-12 border-4 border-sage-200 border-t-sage-500 rounded-full animate-spin mb-4"></div>
                    {/* Sprint 906 (UX-3): stage + real elapsed time; no invented row count or progress bar. */}
                    <p className="text-content-secondary font-sans mb-2">
                      {elapsedSeconds < 3 ? 'Uploading…' : 'Analyzing…'}{' '}
                      <span className="font-mono text-content-primary">({formatElapsed(elapsedSeconds)})</span>
                    </p>
                    <p className="text-content-tertiary text-xs font-sans mt-1">Large files can take a minute or two.</p>
                  </div>
                )}

                {auditStatus === 'success' && auditResult && <div className="mb-6"><ReadingTheResults toolKey="trial_balance" /></div>}
                {auditStatus === 'success' && auditResult && (
                  <AuditResultsPanel
                    result={auditResult}
                    isRecalculating={isRecalculating}
                    filename={selectedFile?.name || 'diagnostic'}
                    token={token}
                    materialityThreshold={materialityThreshold}
                    setMaterialityThreshold={setMaterialityThreshold}
                    displayMode={displayMode}
                    onDisplayModeChange={handleDisplayModeChange}
                    selectedIndustry={selectedIndustry}
                    availableIndustries={availableIndustries}
                    comparisonResults={comparisonResults}
                    isLoadingComparison={isLoadingComparison}
                    onIndustryChange={handleIndustryChange}
                    onRerunAudit={handleRerunAudit}
                    onReset={resetAudit}
                    onExportPopulationProfilePDF={handlePopulationProfileExportPDF}
                    onExportPopulationProfileCSV={handlePopulationProfileExportCSV}
                    onExportExpenseCategoryPDF={handleExpenseCategoryExportPDF}
                    onExportExpenseCategoryCSV={handleExpenseCategoryExportCSV}
                    onExportAccrualCompletenessPDF={handleAccrualCompletenessExportPDF}
                    onExportAccrualCompletenessCSV={handleAccrualCompletenessExportCSV}
                  />
                )}

                {auditStatus === 'error' && (
                  <div className="space-y-4" role="alert">
                    <div className="w-16 h-16 bg-theme-error-bg rounded-full flex items-center justify-center mx-auto">
                      <svg className="w-10 h-10 text-theme-error-text" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
                      </svg>
                    </div>
                    <p className="text-theme-error-text font-sans font-medium">{auditError}</p>
                    {showPlansLink && (
                      <Link
                        href={PLANS_HREF}
                        className="inline-block px-5 py-2 bg-sage-600 text-oatmeal-50 rounded-lg text-sm font-sans font-medium hover:bg-sage-700 transition-colors"
                      >
                        View plans
                      </Link>
                    )}
                    {isDuplicate ? (
                      <div className="flex items-center justify-center gap-6">
                        <button
                          onClick={forceRerunAudit}
                          className="text-sage-600 hover:text-sage-700 text-sm font-sans font-medium"
                        >
                          Run it again
                        </button>
                        <button
                          onClick={resetAudit}
                          className="text-content-secondary hover:text-content-primary text-sm font-sans"
                        >
                          Upload a different file
                        </button>
                      </div>
                    ) : (
                      <button
                        onClick={resetAudit}
                        className="text-sage-600 hover:text-sage-700 text-sm font-sans font-medium"
                      >
                        Try again
                      </button>
                    )}
                  </div>
                )}
              </div>

              <TemplateDownloadLink templates={[{ tool: 'trial_balance' }]} className="mt-4" />
              <FileProblemNotice message={fileProblem} className="mt-4" />
              <UploadHandlingNotice className="mt-4" />
            </section>

            {/* Disclaimer — shown after results */}
            {auditStatus === 'success' && auditResult && (
              <div className="max-w-3xl mx-auto mt-8 space-y-0">
                <DisclaimerBox>
                  This automated trial balance diagnostic tool provides analytical procedures to assist
                  professional auditors per <Citation code="ISA 520" />. Results represent data anomalies
                  and ratio analysis and are not audit conclusions. They are not a substitute for professional
                  judgment or sufficient audit evidence per <Citation code="ISA 500" />.
                </DisclaimerBox>
                <CitationFooter standards={['ISA 520', 'ISA 500', 'ISA 315']} />
              </div>
            )}

            {pendingColumnDetection && (
              <ColumnMappingModal
                isOpen={showColumnMappingModal}
                onClose={handleColumnMappingClose}
                onConfirm={handleColumnMappingConfirm}
                columnDetection={pendingColumnDetection}
                filename={selectedFile?.name || 'uploaded file'}
              />
            )}

            {pendingWorkbookInfo && (
              <WorkbookInspector
                isOpen={showWorkbookInspector}
                onClose={handleWorkbookInspectorClose}
                onConfirm={handleWorkbookInspectorConfirm}
                workbookInfo={pendingWorkbookInfo}
              />
            )}

            {pendingPdfPreview && (
              <PdfExtractionPreview
                isOpen={showPdfPreview}
                onClose={handlePdfPreviewClose}
                onConfirm={handlePdfPreviewConfirm}
                previewResult={pendingPdfPreview}
              />
            )}
          </>
        )}
      </div>
    </main>
  )
}

export default function Home() {
  return (
    <MappingProvider>
      <HomeContent />
    </MappingProvider>
  )
}
