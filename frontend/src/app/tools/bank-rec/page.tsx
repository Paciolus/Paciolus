'use client'

import { useState, useCallback, useMemo, useRef } from 'react'
import { useAuthSession } from '@/contexts/AuthSessionContext'
import { useOptionalEngagementContext } from '@/contexts/EngagementContext'
import { useToast } from '@/contexts/ToastContext'
import { MatchSummaryCards, BankRecMatchTable, ReconciliationBridge, SplitSearchNotice, BankRecTestsPanel } from '@/components/bankRec'
import { BankRecRunSettings, BankRecThresholdsApplied, validateBankRecThresholds, type BankRecThresholdInputs } from '@/components/bankRec/BankRecRunSettings'
import { FileDropZone, PrimaryActionButton, TemplateDownloadLink, GuestCTA, UnverifiedCTA, UploadHandlingNotice, DisclaimerBox, ToolStatePresence, UpgradeGate, Citation, CitationFooter } from '@/components/shared'
import { ProofSummaryBar, ProofPanel, extractBankRecProof } from '@/components/shared/proof'
import { ReadingTheResults, ToolGuidance, ToolMasthead } from '@/components/toolGuide'
import { useBankReconciliation } from '@/hooks/useBankReconciliation'
import { useCanvasAccentSync } from '@/hooks/useCanvasAccentSync'
import { registryStandards } from '@/content/tool-ledger'
import { bankRecExportBody, type BankColumnDetectionData } from '@/types/bankRec'
import { deliverDownload } from '@/utils/deliverDownload'
import { exportTooLargeMessage, prepareExportRequest } from '@/utils/exportRequest'
import { withLinkedEngagement } from '@/utils/linkedEngagement'
import { apiDownload } from '@/utils'

/**
 * Bank Statement Reconciliation — Full Tool (Sprint 78)
 *
 * Dual-file upload (bank statement + GL cash detail),
 * reconciliation via backend API, results display with export.
 */

// =============================================================================
// SUB-COMPONENTS
// =============================================================================

function ColumnDetectionWarning({ label, detection }: {
  label: string
  detection: BankColumnDetectionData
}) {
  if (!detection.requires_mapping && detection.detection_notes.length === 0) return null

  return (
    <div className={`border rounded-xs p-4 ${
      detection.requires_mapping
        ? 'bg-clay-50 border-clay-200'
        : 'bg-oatmeal-100 border-theme'
    }`}>
      <div className="flex items-start gap-2">
        <svg className={`w-4 h-4 mt-0.5 flex-shrink-0 ${detection.requires_mapping ? 'text-clay-700' : 'text-content-secondary'}`} fill="none" stroke="currentColor" viewBox="0 0 24 24">
          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 9v2m0 4h.01m-6.938 4h13.856c1.54 0 2.502-1.667 1.732-2.5L13.732 4c-.77-.833-1.964-.833-2.732 0L4.082 16.5c-.77.833.192 2.5 1.732 2.5z" />
        </svg>
        <div>
          <p className={`text-sm font-sans font-medium ${detection.requires_mapping ? 'text-clay-700' : 'text-content-primary'}`}>
            {label}: Column detection confidence {(detection.overall_confidence * 100).toFixed(0)}%
          </p>
          {detection.detection_notes.map((note, i) => (
            <p key={i} className="text-xs font-sans text-content-tertiary mt-1">{note}</p>
          ))}
          <p className="text-xs font-sans text-content-tertiary mt-1">
            Detected: date={detection.date_column || 'none'}, amount={detection.amount_column || 'none'},
            description={detection.description_column || 'none'}
          </p>
        </div>
      </div>
    </div>
  )
}

// =============================================================================
// MAIN PAGE
// =============================================================================

export default function BankRecPage() {
  const { user, isAuthenticated, isLoading: authLoading, token } = useAuthSession()
  const engagementId = useOptionalEngagementContext()?.engagementId ?? null
  // Sprint 893: a failed export says so instead of resetting the button silently.
  const toast = useToast()
  // Sprint 839: optional per-run materiality / performance materiality.
  const [thresholdInputs, setThresholdInputs] = useState<BankRecThresholdInputs>({ materiality: '', performanceMateriality: '' })
  const validated = useMemo(() => validateBankRecThresholds(thresholdInputs), [thresholdInputs])
  const { status, result, error, reconcile, reset } = useBankReconciliation(validated.thresholds)
  useCanvasAccentSync(status)
  const [bankFile, setBankFile] = useState<File | null>(null)
  const [ledgerFile, setLedgerFile] = useState<File | null>(null)
  const [exporting, setExporting] = useState(false)
  const [exportingMemo, setExportingMemo] = useState(false)
  const fileResetRef = useRef(0)

  const isVerified = user?.is_verified !== false

  const handleReconcile = useCallback(async () => {
    if (!bankFile || !ledgerFile || !validated.valid) return
    await reconcile(bankFile, ledgerFile)
  }, [bankFile, ledgerFile, reconcile, validated.valid])

  const handleNewReconciliation = useCallback(() => {
    reset()
    setBankFile(null)
    setLedgerFile(null)
    fileResetRef.current += 1
  }, [reset])

  const handleExportCSV = useCallback(async () => {
    if (!result || !token) return
    // Sprint 1011: compact (the match list once). Sprint 1012: not sent when the server would refuse its size.
    const request = prepareExportRequest(
      '/export/csv/bank-rec',
      bankRecExportBody(result, bankFile?.name.replace(/\.[^.]+$/, '') || 'bank_reconciliation', true),
    )
    if (!request.ok) {
      toast.error('Export too large', exportTooLargeMessage('CSV export', request.bytes, request.limit))
      return
    }
    setExporting(true)
    try {
      const { blob, filename, ok, error } = await apiDownload(
        '/export/csv/bank-rec',
        token,
        { method: 'POST', jsonBody: request.json, timeout: request.timeout },
      )
      deliverDownload({ ok, blob, filename, error }, 'BankRec_Export.csv', 'CSV export', toast)
    } catch {
      toast.error('Export failed', 'Unable to generate CSV export. Please try again.')
    } finally {
      setExporting(false)
    }
  }, [result, token, bankFile, toast])

  const handleExportMemo = useCallback(async () => {
    if (!result || !token) return
    // Sprint 1010: only the fields the memo reads, in the compact form. Sprint 1012: size checked first.
    const request = prepareExportRequest(
      '/export/bank-rec-memo',
      withLinkedEngagement(
        bankRecExportBody(result, bankFile?.name.replace(/\.[^.]+$/, '') || 'bank_reconciliation', false),
        engagementId,
      ),
    )
    if (!request.ok) {
      toast.error('Export too large', exportTooLargeMessage('PDF memo', request.bytes, request.limit))
      return
    }
    setExportingMemo(true)
    try {
      const memoResult = await apiDownload(
        '/export/bank-rec-memo',
        token,
        { method: 'POST', jsonBody: request.json, timeout: request.timeout },
      )
      deliverDownload(memoResult, 'BankRec_Memo.pdf', 'PDF memo', toast)
    } catch {
      toast.error('Export failed', 'Unable to generate PDF memo. Please try again.')
    } finally {
      setExportingMemo(false)
    }
  }, [result, token, bankFile, engagementId, toast])

  return (
    <main id="main-content" className="min-h-screen bg-surface-page">
      <div className="page-container">
        {/* Sprint 965 (E2): shared tool masthead */}
        <ToolMasthead
          toolKey="bank_reconciliation"
          eyebrow={<>Bank-to-book matching</>}
          title={<>Bank Statement Reconciliation</>}
          subtitle={<>Upload a bank statement (CSV, Excel, QBO, or OFX) and GL cash detail for automated matching &mdash; identify outstanding deposits, checks, and reconciling differences.</>}
        />

        {/* Sprint 956: step cards + reference guide link */}
        <ToolGuidance toolKey="bank_reconciliation" status={status} showGuideLink={false} />

        {/* Guest CTA */}
        {!authLoading && !isAuthenticated && (
          <GuestCTA description="Bank Reconciliation requires a verified account. Sign in or create an account to reconcile your data." />
        )}

        {!authLoading && isAuthenticated && !isVerified && (
          <UnverifiedCTA />
        )}

        {/* State blocks — wrapped in ToolStatePresence for unified transitions */}
        {isAuthenticated && isVerified && (
          <UpgradeGate toolName="bank_reconciliation">
          <ToolStatePresence status={status}>
            {/* Upload Zone */}
            {status === 'idle' && (
              <div>
                <div className="ledger-panel p-6 mb-6">
                  <div className="grid grid-cols-2 gap-4 mb-6">
                    <FileDropZone
                      label="Bank Statement"
                      hint="Drop bank statement here"
                      file={bankFile}
                      onFileSelect={setBankFile}
                      disabled={false}
                    />
                    <FileDropZone
                      label="GL Cash Detail"
                      hint="Drop GL cash detail here"
                      file={ledgerFile}
                      onFileSelect={setLedgerFile}
                      disabled={false}
                    />
                  </div>

                  <TemplateDownloadLink templates={[{ tool: 'bank_rec_bank', label: 'Bank statement template' }, { tool: 'bank_rec_ledger', label: 'GL cash detail template' }]} className="-mt-2 mb-4" />

                  <BankRecRunSettings
                    inputs={thresholdInputs}
                    onChange={setThresholdInputs}
                    errors={validated.errors}
                  />

                  <div className="flex items-start justify-between gap-4 flex-wrap">
                    <UploadHandlingNotice />
                    <PrimaryActionButton
                      onClick={handleReconcile}
                      disabled={!bankFile || !ledgerFile || !validated.valid}
                      hint={!bankFile || !ledgerFile ? 'Upload the bank statement and the ledger to reconcile' : 'Correct the settings above to reconcile'}
                    >
                      Reconcile
                    </PrimaryActionButton>
                  </div>
                </div>
              </div>
            )}

            {/* Loading State */}
            {status === 'loading' && (
              <div className="text-center py-16" aria-live="polite">
                <div className="inline-flex items-center gap-3 px-6 py-4 ledger-panel">
                  <div className="w-5 h-5 border-2 border-oatmeal-300 border-t-sage-600 rounded-full animate-spin" />
                  <span className="font-sans text-content-primary">
                    Reconciling {bankFile?.name} + {ledgerFile?.name}...
                  </span>
                </div>
              </div>
            )}

            {/* Error State */}
            {status === 'error' && (
              <div
                className="bg-clay-50 border border-l-4 border-clay-200 border-l-clay-500 rounded-xs p-6 mb-6"
                role="alert"
              >
                <h3 className="font-serif text-sm text-clay-700 mb-1">Reconciliation Failed</h3>
                <p className="font-sans text-sm text-content-secondary">{error}</p>
                <button
                  onClick={handleNewReconciliation}
                  className="mt-3 px-4 py-2 bg-surface-card border border-oatmeal-300 text-content-primary rounded-xs font-sans text-sm hover:bg-surface-card-secondary transition-colors"
                >
                  Try Again
                </button>
              </div>
            )}

            {/* Results */}
            {status === 'success' && result && (
              <div className="space-y-6">
                <ReadingTheResults toolKey="bank_reconciliation" />
                {/* Action bar */}
                <div className="flex items-center justify-between flex-wrap gap-3">
                  <div>
                    <p className="font-sans text-sm text-content-tertiary">
                      Results for <span className="text-content-primary">{bankFile?.name}</span>
                      {' '}+ <span className="text-content-primary">{ledgerFile?.name}</span>
                    </p>
                  </div>
                  <div className="flex items-center gap-3">
                    <button
                      onClick={handleExportMemo}
                      disabled={exportingMemo}
                      className="px-4 py-2 bg-sage-700 text-oatmeal-50 rounded-xs font-sans text-sm font-medium hover:bg-obsidian-800 transition-colors disabled:opacity-50 disabled:cursor-not-allowed"
                    >
                      {exportingMemo ? 'Generating...' : 'Download Memo'}
                    </button>
                    <button
                      onClick={handleExportCSV}
                      disabled={exporting}
                      className="px-4 py-2 bg-surface-card border border-oatmeal-300 text-content-primary rounded-xs font-sans text-sm font-medium hover:bg-surface-card-secondary transition-colors disabled:opacity-50 disabled:cursor-not-allowed"
                    >
                      {exporting ? 'Exporting...' : 'Export CSV'}
                    </button>
                    <button
                      onClick={handleNewReconciliation}
                      className="px-4 py-2 bg-surface-card border border-oatmeal-300 text-content-primary rounded-xs font-sans text-sm hover:bg-surface-card-secondary transition-colors"
                    >
                      New Reconciliation
                    </button>
                  </div>
                </div>

                {/* Evidence Summary */}
                <ProofSummaryBar proof={extractBankRecProof(result)} />
                <ProofPanel proof={extractBankRecProof(result)} />

                {/* Summary Cards */}
                <MatchSummaryCards summary={result.summary} />

                {/* Reconciliation Bridge */}
                <ReconciliationBridge summary={result.summary} />

                {/* Sprint 839: which materiality figures this run used, and where each came from */}
                {result.active_thresholds && <BankRecThresholdsApplied thresholds={result.active_thresholds} />}

                {/* Sprint 886: the run's tests, score and aging — the same figures the memo and CSV carry */}
                <BankRecTestsPanel result={result} />

                {/* Column Detection Warnings */}
                {(result.bank_column_detection.requires_mapping || result.bank_column_detection.detection_notes.length > 0) && (
                  <ColumnDetectionWarning label="Bank Statement" detection={result.bank_column_detection} />
                )}
                {(result.ledger_column_detection.requires_mapping || result.ledger_column_detection.detection_notes.length > 0) && (
                  <ColumnDetectionWarning label="GL Cash Detail" detection={result.ledger_column_detection} />
                )}

                {/* Match Table */}
                <div>
                  <h2 className="type-tool-section mb-4">Reconciliation Items</h2>
                  {result.split_search && <SplitSearchNotice disclosure={result.split_search} />}
                  <BankRecMatchTable matches={result.summary.matches} />
                </div>

                {/* Disclaimer */}
                <DisclaimerBox sourcesFor="bank_reconciliation">
                  This automated bank reconciliation
                  tool assists professional auditors by matching bank statement transactions against general ledger entries.
                  Results should be reviewed in the context of the specific engagement. Column auto-detection may require
                  manual verification for non-standard file formats. The tool reconciles the client&apos;s own bank
                  and ledger records (<Citation code="ISA 500" />); it is not a bank confirmation. Confirming balances
                  directly with the bank (<Citation code="ISA 505" /> / <Citation code="AS 2310" />) is a separate procedure the auditor may perform.
                </DisclaimerBox>
                <CitationFooter standards={registryStandards('bank_reconciliation')} />
              </div>
            )}
          </ToolStatePresence>
          </UpgradeGate>
        )}

        {/* Info cards for idle state */}
        {status === 'idle' && isAuthenticated && isVerified && (
          <div className="grid grid-cols-1 md:grid-cols-3 gap-6 mt-12">
 <div className="ledger-panel p-6">
              <div className="w-10 h-10 bg-oatmeal-50 rounded-xs flex items-center justify-center mb-3">
                <svg className="w-5 h-5 text-sage-700" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z" />
                </svg>
              </div>
              <h3 className="font-serif text-content-primary text-sm mb-2">Exact Matching</h3>
              <p className="font-sans text-content-tertiary text-xs">
                Matches transactions by amount and date with configurable tolerance. Greedy algorithm processes largest amounts first.
              </p>
            </div>
 <div className="ledger-panel p-6">
              <div className="w-10 h-10 bg-oatmeal-50 rounded-xs flex items-center justify-center mb-3">
                <svg className="w-5 h-5 text-sage-700" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M9 17v-2m3 2v-4m3 4v-6m2 10H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" />
                </svg>
              </div>
              <h3 className="font-serif text-content-primary text-sm mb-2">Auto-Detection</h3>
              <p className="font-sans text-content-tertiary text-xs">
                Column detection for date, amount, description, and reference fields. Works with CSV, Excel, QBO, and OFX formats.
              </p>
            </div>
 <div className="ledger-panel p-6">
              <div className="w-10 h-10 bg-oatmeal-50 rounded-xs flex items-center justify-center mb-3">
                <svg className="w-5 h-5 text-sage-700" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M12 10v6m0 0l-3-3m3 3l3-3m2 8H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" />
                </svg>
              </div>
              <h3 className="font-serif text-content-primary text-sm mb-2">CSV Export</h3>
              <p className="font-sans text-content-tertiary text-xs">
                Export matched items, outstanding deposits, outstanding checks, and reconciliation summary to CSV for your review.
              </p>
            </div>
          </div>
        )}
      </div>
    </main>
  )
}
