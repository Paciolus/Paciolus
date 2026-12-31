'use client'

import { useState, useCallback, useMemo } from 'react'
import { useAuthSession } from '@/contexts/AuthSessionContext'
import { ShareLinkControl } from '@/components/export/ShareLinkControl'
import { GuestCTA, UnverifiedCTA, UploadHandlingNotice, DisclaimerBox, ToolStatePresence, FileDropZone, PrimaryActionButton, TemplateDownloadLink, UpgradeGate, ToolSettingsDrawer, CitationFooter, SavedSettingsNotice } from '@/components/shared'
import { FileReadingNotes } from '@/components/shared/FileReadingNotes'
import { ProofSummaryBar, ProofPanel, extractTWMProof } from '@/components/shared/proof'
import { MatchSummaryCard, MatchResultsTable, UnmatchedDocumentsPanel, VarianceDetailCard } from '@/components/threeWayMatch'
import { TWMRunSettings, computeTWMRunOverrides, twmBaseline, type TWMRunEdits } from '@/components/threeWayMatch/TWMRunSettings'
import { ReadingTheResults, ToolGuidance, ToolMasthead } from '@/components/toolGuide'
import { useCanvasAccentSync } from '@/hooks/useCanvasAccentSync'
import { useSettings } from '@/hooks/useSettings'
import { useTestingExport } from '@/hooks/useTestingExport'
import { useThreeWayMatch } from '@/hooks/useThreeWayMatch'
import { registryStandards } from '@/content/tool-ledger'

/**
 * Three-Way Match Validator — Tool 7
 *
 * Upload PO, Invoice, and Receipt files for automated matching.
 * Validates AP completeness and detects procurement variances.
 */

// =============================================================================
// SUB-COMPONENTS
// =============================================================================

// =============================================================================
// PAGE
// =============================================================================

export default function ThreeWayMatchPage() {
  const { user, isAuthenticated, isLoading: authLoading } = useAuthSession()
  // Per-run tolerances, prefilled from saved settings.
  const { practiceSettings, isLoading: settingsLoading, error: settingsError, fetchPracticeSettings } = useSettings()
  const savedTwm = practiceSettings?.three_way_match_config ?? null
  const baseline = useMemo(() => twmBaseline(savedTwm), [savedTwm])
  const [runEdits, setRunEdits] = useState<TWMRunEdits>({})
  // Until saved settings load, the panel would show defaults
  // while the backend applied saved values. Wait for them; if they cannot be
  // loaded, send every displayed value so the panel and the run agree.
  const settingsFailed = Boolean(settingsError) && practiceSettings === null
  const settingsReady = practiceSettings !== null || settingsFailed
  const validatedRun = useMemo(
    () => computeTWMRunOverrides(runEdits, baseline, { sendAll: settingsFailed }),
    [runEdits, baseline, settingsFailed],
  )
  const { status, result, error, runMatch, reset } = useThreeWayMatch(validatedRun.overrides)
  useCanvasAccentSync(status)
  const { exporting, handleExportMemo, handleExportCSV, fetchExport } = useTestingExport(
    '/export/three-way-match-memo',
    '/export/csv/three-way-match',
    'three_way_match_memo.pdf',
    'three_way_match_results.csv',
  )
  const [poFile, setPoFile] = useState<File | null>(null)
  const [invoiceFile, setInvoiceFile] = useState<File | null>(null)
  const [receiptFile, setReceiptFile] = useState<File | null>(null)

  const isVerified = user?.is_verified !== false
  const canRun =
    poFile && invoiceFile && receiptFile && status !== 'loading' && validatedRun.valid && settingsReady && !settingsLoading
  const [settingsOpen, setSettingsOpen] = useState(false)

  const handleRunMatch = useCallback(async () => {
    if (!poFile || !invoiceFile || !receiptFile || !validatedRun.valid || !settingsReady) return
    await runMatch(poFile, invoiceFile, receiptFile)
  }, [poFile, invoiceFile, receiptFile, runMatch, validatedRun.valid, settingsReady])

  // The drawer saves through its own settings instance; refresh the prefill
  // when it closes so the run settings show the newly saved values.
  const handleSettingsClose = useCallback(() => {
    setSettingsOpen(false)
    void fetchPracticeSettings()
  }, [fetchPracticeSettings])

  const handleNewMatch = useCallback(() => {
    reset()
    setPoFile(null)
    setInvoiceFile(null)
    setReceiptFile(null)
  }, [reset])

  return (
    <main id="main-content" className="min-h-screen bg-surface-page">
      <div className="page-container">
        {/* Shared tool masthead */}
        <ToolMasthead
          toolKey="three_way_match"
          eyebrow={<>References ISA 500 · AS 1105</>}
          title={<>Three-Way Match Validator</>}
          subtitle={<>Match purchase orders, invoices, and receipts to validate AP completeness and detect procurement variances.</>}
          leadingActions={
            isAuthenticated && isVerified ? (
            <button
            onClick={() => setSettingsOpen(true)}
            className="p-2.5 rounded-xs border border-oatmeal-400 text-content-secondary hover:text-content-primary hover:border-obsidian-800 transition-colors"
            aria-label="Open matching settings"
            title="Matching settings"
            >
            <svg className="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M9.594 3.94c.09-.542.56-.94 1.11-.94h2.593c.55 0 1.02.398 1.11.94l.213 1.281c.063.374.313.686.645.87.074.04.147.083.22.127.324.196.72.257 1.075.124l1.217-.456a1.125 1.125 0 011.37.49l1.296 2.247a1.125 1.125 0 01-.26 1.431l-1.003.827c-.293.24-.438.613-.431.992a6.759 6.759 0 010 .255c-.007.378.138.75.43.99l1.005.828c.424.35.534.954.26 1.43l-1.298 2.247a1.125 1.125 0 01-1.369.491l-1.217-.456c-.355-.133-.75-.072-1.076.124a6.57 6.57 0 01-.22.128c-.331.183-.581.495-.644.869l-.213 1.28c-.09.543-.56.941-1.11.941h-2.594c-.55 0-1.02-.398-1.11-.94l-.213-1.281c-.062-.374-.312-.686-.644-.87a6.52 6.52 0 01-.22-.127c-.325-.196-.72-.257-1.076-.124l-1.217.456a1.125 1.125 0 01-1.369-.49l-1.297-2.247a1.125 1.125 0 01.26-1.431l1.004-.827c.292-.24.437-.613.43-.992a6.932 6.932 0 010-.255c.007-.378-.138-.75-.43-.99l-1.004-.828a1.125 1.125 0 01-.26-1.43l1.297-2.247a1.125 1.125 0 011.37-.491l1.216.456c.356.133.751.072 1.076-.124.072-.044.146-.087.22-.128.332-.183.582-.495.644-.869l.214-1.281z" />
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M15 12a3 3 0 11-6 0 3 3 0 016 0z" />
            </svg>
            </button>
            ) : null
          }
        />

        {/* Step cards + reference guide link */}
        <ToolGuidance toolKey="three_way_match" status={status} showGuideLink={false} />

        {/* Guest CTA */}
        {!authLoading && !isAuthenticated && (
          <GuestCTA description="Three-Way Match Validation requires a verified account. Sign in or create an account to match your procurement documents." />
        )}

        {!authLoading && isAuthenticated && !isVerified && (
          <UnverifiedCTA />
        )}

        {/* State blocks — wrapped in ToolStatePresence for unified transitions */}
        {isAuthenticated && isVerified && (
          <UpgradeGate toolName="three_way_match">
          <ToolStatePresence status={status}>
            {/* Upload Zone */}
            {status === 'idle' && (
              <div>
                {/* 3-File Dropzones */}
                <div className="grid grid-cols-1 md:grid-cols-3 gap-4 mb-4">
                  <FileDropZone
                    label="Purchase Orders"
                    hint="Drop PO file here"
                    icon={
                      <svg className="w-8 h-8 text-content-tertiary" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" />
                      </svg>
                    }
                    file={poFile}
                    onFileSelect={setPoFile}
                    disabled={false}
                  />
                  <FileDropZone
                    label="Invoices"
                    hint="Drop invoice file here"
                    icon={
                      <svg className="w-8 h-8 text-content-tertiary" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M19 21V5a2 2 0 00-2-2H7a2 2 0 00-2 2v16m14 0h2m-2 0h-5m-9 0H3m2 0h5M9 7h1m-1 4h1m4-4h1m-1 4h1m-5 10v-5a1 1 0 011-1h2a1 1 0 011 1v5m-4 0h4" />
                      </svg>
                    }
                    file={invoiceFile}
                    onFileSelect={setInvoiceFile}
                    disabled={false}
                  />
                  <FileDropZone
                    label="Receipts / GRN"
                    hint="Drop receipt file here"
                    icon={
                      <svg className="w-8 h-8 text-content-tertiary" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M9 5H7a2 2 0 00-2 2v12a2 2 0 002 2h10a2 2 0 002-2V7a2 2 0 00-2-2h-2M9 5a2 2 0 002 2h2a2 2 0 002-2M9 5a2 2 0 012-2h2a2 2 0 012 2m-6 9l2 2 4-4" />
                      </svg>
                    }
                    file={receiptFile}
                    onFileSelect={setReceiptFile}
                    disabled={false}
                  />
                </div>

                <TemplateDownloadLink templates={[{ tool: 'three_way_match_po', label: 'PO template' }, { tool: 'three_way_match_invoice', label: 'Invoice template' }, { tool: 'three_way_match_receipt', label: 'Receipt template' }]} className="mb-6" />

                <TWMRunSettings
                  baseline={baseline}
                  fromSavedSettings={savedTwm !== null}
                  edits={runEdits}
                  onEditsChange={setRunEdits}
                  validated={validatedRun}
                />
                {!settingsReady && (
                  <p className="mt-2 font-sans text-xs text-content-tertiary" role="status">
                    Loading your saved settings…
                  </p>
                )}
                {settingsFailed && (
                  <p className="mt-2 font-sans text-xs text-clay-700" role="status">
                    Your saved settings could not be loaded, so every value shown above will be sent for this run.
                  </p>
                )}

                {/* Run Match Button */}
                <div className="flex items-center justify-center gap-4 mt-6">
                  <PrimaryActionButton
                    onClick={handleRunMatch}
                    disabled={!canRun}
                    hint="Upload all three files to run the match"
                  >
                    Run Match
                  </PrimaryActionButton>
                </div>

                <UploadHandlingNotice className="mt-4" />
              </div>
            )}

            {/* Loading State */}
            {status === 'loading' && (
              <div className="text-center py-16" aria-live="polite">
                <div className="inline-flex items-center gap-3 px-6 py-4 ledger-panel">
                  <div className="w-5 h-5 border-2 border-oatmeal-300 border-t-sage-600 rounded-full animate-spin" />
                  <span className="font-sans text-content-primary">
                    Matching 3 files...
                  </span>
                </div>
              </div>
            )}

            {/* Error State */}
            {status === 'error' && (
              <div
                className="bg-surface-card border border-l-4 border-theme border-l-clay-500 rounded-xs p-6 mb-6 shadow-theme-card"
                role="alert"
              >
                <h3 className="font-serif text-sm text-clay-700 mb-1">Matching Failed</h3>
                <p className="font-sans text-sm text-content-secondary">{error}</p>
                <button
                  onClick={handleNewMatch}
                  className="mt-3 px-4 py-2 bg-surface-card border border-oatmeal-300 rounded-xs text-content-primary font-sans text-sm hover:bg-surface-card-secondary transition-colors"
                >
                  Try Again
                </button>
              </div>
            )}

            {/* Results */}
            {status === 'success' && result && (
              <div className="space-y-6">
                <ReadingTheResults toolKey="three_way_match" />
                {/* Action bar */}
                <div className="flex items-center justify-between flex-wrap gap-3">
                  <div>
                    <p className="font-sans text-sm text-content-tertiary">
                      Match results for <span className="text-content-primary">{poFile?.name}</span> + <span className="text-content-primary">{invoiceFile?.name}</span> + <span className="text-content-primary">{receiptFile?.name}</span>
                    </p>
                  </div>
                  <div className="flex items-center gap-3">
                    <div className="flex items-center gap-2">
                      <button
                        onClick={() => result && handleExportMemo(result)}
                        disabled={!!exporting}
                        className="px-4 py-2 bg-surface-card border border-oatmeal-300 rounded-xs text-content-primary font-sans text-sm hover:bg-surface-card-secondary transition-colors disabled:opacity-40"
                      >
                        {exporting === 'pdf' ? 'Exporting...' : 'Download Memo'}
                      </button>
                      <button
                        onClick={() => result && handleExportCSV(result)}
                        disabled={!!exporting}
                        className="px-4 py-2 bg-surface-card border border-oatmeal-300 rounded-xs text-content-primary font-sans text-sm hover:bg-surface-card-secondary transition-colors disabled:opacity-40"
                      >
                        {exporting === 'csv' ? 'Exporting...' : 'Export CSV'}
                      </button>
{/* Professional and Enterprise only (hidden for other plans). */}
<ShareLinkControl
  toolName="three_way_match"
  options={[
    { format: 'pdf', label: 'Match memo (PDF)' },
    { format: 'csv', label: 'Match results (CSV)' },
  ]}
  runExport={format =>
    result
      ? fetchExport(format === 'csv' ? 'csv' : 'pdf', format === 'csv' ? result : result)
      : Promise.resolve({ ok: false, error: 'Run the tests first.' })
  }
  disabled={!!exporting}
/>
                      <button
                        onClick={handleNewMatch}
                        className="px-4 py-2 bg-surface-card border border-oatmeal-300 rounded-xs text-content-primary font-sans text-sm hover:bg-surface-card-secondary transition-colors"
                      >
                        New Match
                      </button>
                    </div>
                  </div>
                </div>

                {/* Saved settings that changed a threshold, or were not applied; values set for this run */}
                <SavedSettingsNotice tool="three_way_match" applied={result.settings_applied} ignored={result.settings_ignored} runOverrides={result.settings_run_overrides} />

                <FileReadingNotes notes={result.data_quality?.detected_issues} />

                {/* Evidence Summary */}
                <ProofSummaryBar proof={extractTWMProof(result)} />
                <ProofPanel proof={extractTWMProof(result)} />

                {/* Summary Card */}
                <MatchSummaryCard summary={result.summary} />

                {/* Match Results Table */}
                <div>
                  <h2 className="type-tool-section mb-4">Matched Documents</h2>
                  <MatchResultsTable
                    fullMatches={result.full_matches}
                    partialMatches={result.partial_matches}
                  />
                </div>

                {/* Variance Detail */}
                {result.variances.length > 0 && (
                  <div>
                    <h2 className="type-tool-section mb-4">Variance Analysis</h2>
                    <VarianceDetailCard variances={result.variances} />
                  </div>
                )}

                {/* Unmatched Documents */}
                <div>
                  <h2 className="type-tool-section mb-4">Unmatched Documents</h2>
                  <UnmatchedDocumentsPanel
                    unmatchedPOs={result.unmatched_pos}
                    unmatchedInvoices={result.unmatched_invoices}
                    unmatchedReceipts={result.unmatched_receipts}
                  />
                </div>

                <DisclaimerBox sourcesFor="three_way_match">
                  This automated three-way match validator
                  provides analytical procedures to assist professional auditors. Results should be interpreted in the context
                  of the specific engagement and are not a substitute for professional judgment. Matching uses configurable
                  thresholds that may require adjustment for specific industries or entity procurement processes.
                </DisclaimerBox>
                <CitationFooter standards={registryStandards('three_way_match')} />
              </div>
            )}
          </ToolStatePresence>
          </UpgradeGate>
        )}

        {/* Info cards for idle state */}
        {status === 'idle' && isAuthenticated && isVerified && (
          <div className="grid grid-cols-1 md:grid-cols-3 gap-6 mt-12">
 <div className="ledger-panel p-6">
              <div className="text-2xl mb-3">Phase 1</div>
              <h3 className="font-serif text-content-primary text-sm mb-2">Exact PO# Linkage</h3>
              <p className="font-sans text-content-tertiary text-xs">
                Match invoices and receipts to purchase orders via PO number reference for high-confidence matches.
              </p>
            </div>
 <div className="ledger-panel p-6">
              <div className="text-2xl mb-3">Phase 2</div>
              <h3 className="font-serif text-content-primary text-sm mb-2">Fuzzy Fallback</h3>
              <p className="font-sans text-content-tertiary text-xs">
                Unmatched documents are compared using vendor name similarity, amount proximity, and date proximity scoring.
              </p>
            </div>
 <div className="ledger-panel p-6">
              <div className="text-2xl mb-3">Analysis</div>
              <h3 className="font-serif text-content-primary text-sm mb-2">Variance Detection</h3>
              <p className="font-sans text-content-tertiary text-xs">
                Quantity, price, amount, and date variances between matched documents with severity classification.
              </p>
            </div>
          </div>
        )}
      </div>

      <ToolSettingsDrawer toolKey="three_way_match" open={settingsOpen} onClose={handleSettingsClose} />
    </main>
  )
}
