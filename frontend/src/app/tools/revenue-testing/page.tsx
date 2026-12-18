'use client'

import { useState, useCallback } from 'react'
import { useAuthSession } from '@/contexts/AuthSessionContext'
import { RevenueScoreCard, RevenueTestResultGrid, RevenueDataQualityBadge, FlaggedRevenueTable } from '@/components/revenueTesting'
import { GuestCTA, UnverifiedCTA, UploadHandlingNotice, FileProblemNotice, TemplateDownloadLink, DisclaimerBox, ToolStatePresence, UpgradeGate, Citation, CitationFooter } from '@/components/shared'
import { ProofSummaryBar, ProofPanel, extractRevenueProof } from '@/components/shared/proof'
import { ReadingTheResults, ToolGuidance, ToolMasthead } from '@/components/toolGuide'
import { Button } from '@/components/ui/Button'
import { useCanvasAccentSync } from '@/hooks/useCanvasAccentSync'
import { useFileUpload } from '@/hooks/useFileUpload'
import { useRevenueTesting } from '@/hooks/useRevenueTesting'
import { useTestingExport } from '@/hooks/useTestingExport'
import { useUploadCapabilities } from '@/hooks/useUploadCapabilities'
import { useUploadFileCheck } from '@/hooks/useUploadFileCheck'
import { testCountFor } from '@/content/tool-ledger'
import type { ContractEvidenceLevel } from '@/types/revenueTesting'

const EVIDENCE_LEVEL_CONFIG: Record<string, { label: string; color: string }> = {
  full: { label: 'Full Contract Data', color: 'bg-oatmeal-50 border-oatmeal-300 text-sage-700' },
  partial: { label: 'Partial Contract Data', color: 'bg-oatmeal-100 border-oatmeal-300 text-obsidian-500' },
  minimal: { label: 'Minimal Contract Data', color: 'bg-clay-50 border-clay-200 text-clay-700' },
}

function ContractEvidenceBadge({ evidence }: { evidence: ContractEvidenceLevel }) {
  const config = EVIDENCE_LEVEL_CONFIG[evidence.level]
  if (!config) return null

  return (
    <div className={`border rounded-xs p-4 ${config.color}`}>
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2">
          <span className="font-serif text-sm font-medium">{config.label}</span>
          <span className="font-mono text-xs opacity-75">
            ({evidence.detected_count}/{evidence.total_contract_fields} fields)
          </span>
        </div>
        <span className="font-mono text-xs">
          ASC 606 / IFRS 15
        </span>
      </div>
      {evidence.detected_fields.length > 0 && (
        <div className="flex flex-wrap gap-1.5 mt-2">
          {evidence.detected_fields.map((field) => (
            <span key={field} className="px-2 py-0.5 rounded-sm text-[10px] font-sans ledger-panel">
              {field.replace(/_/g, ' ')}
            </span>
          ))}
        </div>
      )}
    </div>
  )
}

/**
 * Revenue Testing — Tool 8 (Sprint 106)
 *
 * ISA 240: Presumed fraud risk in revenue recognition.
 * Upload a revenue GL extract for automated testing — up to 16-test battery
 * for revenue anomaly indicators across structural, statistical, advanced, and contract tiers.
 */
export default function RevenueTestingPage() {
  const upload = useUploadCapabilities()
  const { user, isAuthenticated, isLoading: authLoading } = useAuthSession()
  const { status, result, error, runTests, reset } = useRevenueTesting()
  useCanvasAccentSync(status)
  const [selectedFile, setSelectedFile] = useState<File | null>(null)
  // Sprint 977: optional run details the route accepts (RT-07 trend; cut-off period dates).
  const [priorTotal, setPriorTotal] = useState('')
  const [periodStart, setPeriodStart] = useState('')
  const [periodEnd, setPeriodEnd] = useState('')
  const { exporting, handleExportMemo, handleExportCSV } = useTestingExport(
    '/export/revenue-testing-memo', '/export/csv/revenue-testing',
    'RevenueTesting_Memo.pdf', 'RevenueTesting_Flagged.csv',
  )

  const exportBody = result ? {
    composite_score: result.composite_score,
    test_results: result.test_results,
    data_quality: result.data_quality,
    column_detection: result.column_detection,
    total_revenue: result.total_revenue ?? null,
    amount_tested: result.amount_tested ?? null,
    filename: selectedFile?.name.replace(/\.[^.]+$/, '') || 'revenue_testing',
  } : null

  const { problem: fileProblem, check: checkFile, clear: clearFileProblem } = useUploadFileCheck()
  const handleFileUpload = useCallback(async (file: File) => {
    if (!checkFile(file)) return
    setSelectedFile(file)
    const prior = priorTotal.trim() === '' || Number.isNaN(Number(priorTotal)) ? undefined : Number(priorTotal)
    await runTests(file, {
      priorPeriodTotal: prior,
      periodStart: periodStart || undefined,
      periodEnd: periodEnd || undefined,
    })
  }, [runTests, checkFile, priorTotal, periodStart, periodEnd])

  const { isDragging, fileInputRef, handleDrop, handleDragOver, handleDragLeave, handleFileSelect } = useFileUpload(handleFileUpload)

  const handleNewTest = useCallback(() => {
    reset()
    clearFileProblem()
    setSelectedFile(null)
    if (fileInputRef.current) fileInputRef.current.value = ''
  }, [reset, fileInputRef, clearFileProblem])

  const isVerified = user?.is_verified !== false

  return (
    <main id="main-content" className="min-h-screen bg-surface-page">
      <div className="page-container">
        {/* Sprint 965 (E2): shared tool masthead */}
        <ToolMasthead
          toolKey="revenue_testing"
          eyebrow={<>References ISA 240 · ASC 606</>}
          title={<>Revenue Testing</>}
          subtitle={<>Upload a revenue GL extract for automated testing &mdash; up to {testCountFor('revenue_testing')}-test battery for revenue recognition anomaly indicators per ISA 240 and ASC 606 / IFRS 15.</>}
        />

        {/* Sprint 956: step cards + reference guide link */}
        <ToolGuidance toolKey="revenue_testing" status={status} showGuideLink={false} />

        {/* Guest CTA */}
        {!authLoading && !isAuthenticated && (
          <GuestCTA description="Revenue Testing requires a verified account. Sign in or create an account to analyze your revenue data." />
        )}

        {!authLoading && isAuthenticated && !isVerified && (
          <UnverifiedCTA />
        )}

        {/* Tool State Blocks */}
        {isAuthenticated && isVerified && (
          <UpgradeGate toolName="revenue_testing">
          <ToolStatePresence status={status}>
            {/* Upload Zone */}
            {status === 'idle' && (
              <div>
                {/* Sprint 977: optional run details, set before the file is dropped */}
                <fieldset className="mb-6 p-5 rounded-xs ledger-panel" data-testid="revenue-run-inputs">
                  <legend className="px-1 font-serif text-base text-content-primary">Run details (optional)</legend>
                  <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
                    <label className="font-sans text-sm text-content-secondary">
                      <span className="block font-bold text-content-primary mb-1">Prior-period revenue</span>
                      <input type="number" inputMode="decimal" step="any" value={priorTotal} onChange={e => setPriorTotal(e.target.value)} className="w-full min-h-[44px] px-3 rounded-xs bg-surface-input border border-theme text-content-primary font-mono" />
                      <span className="block text-xs mt-1">Lets the trend test (RT-07) run.</span>
                    </label>
                    <label className="font-sans text-sm text-content-secondary">
                      <span className="block font-bold text-content-primary mb-1">Period start</span>
                      <input type="date" value={periodStart} onChange={e => setPeriodStart(e.target.value)} className="w-full min-h-[44px] px-3 rounded-xs bg-surface-input border border-theme text-content-primary font-mono" />
                    </label>
                    <label className="font-sans text-sm text-content-secondary">
                      <span className="block font-bold text-content-primary mb-1">Period end</span>
                      <input type="date" value={periodEnd} onChange={e => setPeriodEnd(e.target.value)} className="w-full min-h-[44px] px-3 rounded-xs bg-surface-input border border-theme text-content-primary font-mono" />
                      <span className="block text-xs mt-1">Cut-off tests use it; otherwise the month-end of the last entry.</span>
                    </label>
                  </div>
                </fieldset>
                <div
                  onDrop={handleDrop}
                  onDragOver={handleDragOver}
                  onDragLeave={handleDragLeave}
                  className={`relative border-2 border-dashed rounded-xs p-12 text-center transition-all duration-200 cursor-pointer
                    ${isDragging
                      ? 'border-sage-700 bg-theme-success-bg'
                      : 'border-theme bg-surface-card-secondary hover:border-theme-hover hover:bg-surface-card'
                    }`}
                  onClick={() => fileInputRef.current?.click()}
                  onKeyDown={(e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); fileInputRef.current?.click() } }}
                  role="button"
                  tabIndex={0}
                >
                  <input
                    ref={fileInputRef}
                    type="file"
                    accept={upload.accept}
                    onChange={handleFileSelect}
                    className="hidden"
                  />
                  <div className="w-16 h-16 mx-auto mb-4 rounded-full bg-oatmeal-100 flex items-center justify-center">
                    <svg className="w-8 h-8 text-content-tertiary" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M7 16a4 4 0 01-.88-7.903A5 5 0 1115.9 6L16 6a5 5 0 011 9.9M15 13l-3-3m0 0l-3 3m3-3v12" />
                    </svg>
                  </div>
                  <h3 className="type-tool-section mb-2">
                    Upload Revenue GL Extract
                  </h3>
                  <p className="font-sans text-sm text-content-secondary mb-1">
                    Drop your revenue general ledger extract here or click to browse
                  </p>
                  <p className="font-sans text-xs text-content-secondary mb-1" data-testid="upload-needs">
                    Your file needs: a date, an amount, and an account name or number — header names can vary.
                  </p>
                  <p className="font-sans text-xs text-content-tertiary">
                    CSV, TSV, TXT, or Excel &mdash; up to {upload.sizeLabel}
                  </p>
                </div>

                <TemplateDownloadLink templates={[{ tool: 'revenue_testing' }]} className="mt-4" />
                <FileProblemNotice message={fileProblem} className="mt-4" />
                <UploadHandlingNotice className="mt-4" />
              </div>
            )}

            {/* Loading State */}
            {status === 'loading' && (
              <div className="text-center py-16" aria-live="polite">
                <div className="inline-flex items-center gap-3 px-6 py-4 ledger-panel">
                  <div className="w-5 h-5 border-2 border-oatmeal-300 border-t-obsidian-800 rounded-full animate-spin" />
                  <span className="font-sans text-content-primary">
                    Running revenue test battery on {selectedFile?.name}...
                  </span>
                </div>
              </div>
            )}

            {/* Error State */}
            {status === 'error' && (
              <div
                className="bg-theme-error-bg border border-theme-error-border border-l-4 border-l-clay-500 rounded-xs p-6 mb-6"
                role="alert"
              >
                <h3 className="font-serif text-sm text-theme-error-text mb-1">Analysis Failed</h3>
                <p className="font-sans text-sm text-content-secondary">{error}</p>
                <Button variant="secondary" onClick={handleNewTest} className="mt-3">
                  Try Again
                </Button>
              </div>
            )}

            {/* Results */}
            {status === 'success' && result && (
              <div className="space-y-6">
                <ReadingTheResults toolKey="revenue_testing" />
                {/* Action bar */}
                <div className="flex items-center justify-between flex-wrap gap-3">
                  <div>
                    <p className="font-sans text-sm text-content-secondary">
                      Results for <span className="text-content-primary">{selectedFile?.name}</span>
                    </p>
                  </div>
                  <div className="flex items-center gap-3">
                    <Button
                      variant="primary"
                      onClick={() => exportBody && handleExportMemo(exportBody)}
                      disabled={exporting !== null || !result}
                    >
                      {exporting === 'pdf' ? 'Generating...' : 'Download Testing Memo'}
                    </Button>
                    <Button
                      variant="secondary"
                      onClick={() => exportBody && handleExportCSV(exportBody)}
                      disabled={exporting !== null || !result}
                    >
                      {exporting === 'csv' ? 'Exporting...' : 'Export Flagged CSV'}
                    </Button>
                    <Button variant="secondary" onClick={handleNewTest}>
                      New Test
                    </Button>
                  </div>
                </div>

                {/* Evidence Summary */}
                <ProofSummaryBar proof={extractRevenueProof(result)} />
                <ProofPanel proof={extractRevenueProof(result)} />

                {/* Score Card */}
                <RevenueScoreCard score={result.composite_score} />

                {/* Contract Evidence Badge */}
                {result.contract_evidence && result.contract_evidence.level !== 'none' && (
                  <ContractEvidenceBadge evidence={result.contract_evidence} />
                )}

                {/* Data Quality */}
                <RevenueDataQualityBadge quality={result.data_quality} />

                {/* Test Results Grid */}
                <div>
                  <h2 className="type-tool-section mb-4">Test Results</h2>
                  <RevenueTestResultGrid results={result.test_results} />
                </div>

                {/* Flagged Revenue Table */}
                <div>
                  <h2 className="type-tool-section mb-4">Flagged Revenue Entries</h2>
                  <FlaggedRevenueTable results={result.test_results} />
                </div>

                {/* Disclaimer */}
                <DisclaimerBox sourcesFor="revenue_testing">
                  This automated revenue testing
                  tool provides analytical procedures to assist professional auditors in evaluating revenue recognition
                  anomaly indicators per <Citation code="ISA 240" /> (presumed fraud risk in revenue recognition).
                  Results are not fraud detection conclusions and should be interpreted in the context of the specific
                  engagement. They are not a substitute for professional judgment or sufficient audit evidence
                  per <Citation code="ISA 500" />.
                </DisclaimerBox>
                <CitationFooter standards={['ISA 240', 'ISA 500', 'ASC 606', 'IFRS 15']} />
              </div>
            )}
          </ToolStatePresence>
          </UpgradeGate>
        )}

        {/* Info cards for idle state */}
        {status === 'idle' && isAuthenticated && isVerified && (
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6 mt-12">
            <div className="ledger-panel p-6">
              <div className="text-2xl mb-3">5 Tests</div>
              <h3 className="font-serif text-content-primary text-sm mb-2">Structural Tests</h3>
              <p className="font-sans text-content-secondary text-xs">
                Large manual entries, year-end concentration, round amounts, sign anomalies, unclassified entries
              </p>
            </div>
            <div className="ledger-panel p-6">
              <div className="text-2xl mb-3">4 Tests</div>
              <h3 className="font-serif text-content-primary text-sm mb-2">Statistical Tests</h3>
              <p className="font-sans text-content-secondary text-xs">
                Z-score outliers, trend variance, concentration risk, cut-off risk indicators
              </p>
            </div>
            <div className="ledger-panel p-6">
              <div className="text-2xl mb-3">3 Tests</div>
              <h3 className="font-serif text-content-primary text-sm mb-2">Advanced Tests</h3>
              <p className="font-sans text-content-secondary text-xs">
                Benford&apos;s Law analysis, duplicate entry detection, contra-revenue anomalies
              </p>
            </div>
            <div className="ledger-panel p-6">
              <div className="text-2xl mb-3">4 Tests</div>
              <h3 className="font-serif text-content-primary text-sm mb-2">Contract-Aware Tests</h3>
              <p className="font-sans text-content-secondary text-xs">
                ASC 606 / IFRS 15: recognition timing, obligation linkage, modification treatment, SSP allocation
              </p>
            </div>
          </div>
        )}
      </div>
    </main>
  )
}
