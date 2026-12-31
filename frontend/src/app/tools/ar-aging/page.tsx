'use client'

import { useState, useCallback, useRef } from 'react'
import { useAuthSession } from '@/contexts/AuthSessionContext'
import { ARAgingScheduleTable, ARScoreCard, ARTestResultGrid, ARDataQualityBadge, FlaggedARTable } from '@/components/arAging'
import { ShareLinkControl } from '@/components/export/ShareLinkControl'
import { GuestCTA, UnverifiedCTA, UploadHandlingNotice, FileProblemNotice, TemplateDownloadLink, DisclaimerBox, ToolStatePresence, UpgradeGate, Citation, CitationFooter } from '@/components/shared'
import { ProofSummaryBar, ProofPanel, extractARProof } from '@/components/shared/proof'
import { BatteryInfoCards } from '@/components/shared/testing/BatteryInfoCards'
import { ReadingTheResults, ToolGuidance, ToolMasthead } from '@/components/toolGuide'
import { useARAging } from '@/hooks/useARAging'
import { useCanvasAccentSync } from '@/hooks/useCanvasAccentSync'
import { useTestingExport } from '@/hooks/useTestingExport'
import { useUploadCapabilities } from '@/hooks/useUploadCapabilities'
import { useUploadFileCheck } from '@/hooks/useUploadFileCheck'
import { batteryFor, registryStandards, testCountFor } from '@/content/tool-ledger'

/**
 * AR Aging Analysis — Tool 9
 *
 * ISA 500/540: Audit Evidence + Auditing Accounting Estimates.
 * Upload a trial balance (required) and optional AR sub-ledger for
 * automated receivables testing across structural, statistical, and advanced
 * tiers. The test list, and which tests need the sub-ledger, come from the registry.
 */
/** Checks that run from a trial balance alone: the registry's AR tests with no optional input. */
const TB_ONLY_CHECKS = batteryFor('ar_aging').filter(t => !t.requires)
const SUBLEDGER_KEYS = new Set(batteryFor('ar_aging').filter(t => t.requires).map(t => t.key))

export default function ARAgingPage() {
  const upload = useUploadCapabilities()
  const { user, isAuthenticated, isLoading: authLoading } = useAuthSession()
  const { status, result, error, runTests, reset } = useARAging()
  useCanvasAccentSync(status)
  const [tbFile, setTbFile] = useState<File | null>(null)
  const [slFile, setSlFile] = useState<File | null>(null)
  const [tbDragging, setTbDragging] = useState(false)
  const [slDragging, setSlDragging] = useState(false)
  // A sub-ledger run must be aged to a fixed date (the API refuses one without it).
  const [asOfDate, setAsOfDate] = useState('')
  const [priorDso, setPriorDso] = useState('')
  const [beginningAr, setBeginningAr] = useState('')
  const [collections, setCollections] = useState('')
  const tbInputRef = useRef<HTMLInputElement>(null)
  const slInputRef = useRef<HTMLInputElement>(null)

  const { exporting, handleExportMemo, handleExportCSV, fetchExport } = useTestingExport(
    '/export/ar-aging-memo', '/export/csv/ar-aging',
    'ARAging_Memo.pdf', 'ARAging_Flagged.csv',
  )

  const exportBody = result ? {
    composite_score: result.composite_score,
    test_results: result.test_results,
    data_quality: result.data_quality,
    tb_column_detection: result.tb_column_detection,
    sl_column_detection: result.sl_column_detection,
    ar_summary: result.ar_summary,
    // The sub-ledger aging schedule.
    aging_schedule: result.aging_schedule ?? null,
    // The run's methodology record, printed by the memo and the CSV.
    methodology: result.methodology ?? null,
    filename: tbFile?.name.replace(/\.[^.]+$/, '') || 'ar_aging',
  } : null

  const { problem: fileProblem, check: checkFile, clear: clearFileProblem } = useUploadFileCheck()
  const handleTbFile = useCallback((file: File) => {
    if (!checkFile(file)) return
    setTbFile(file)
  }, [checkFile])

  const handleSlFile = useCallback((file: File) => {
    if (!checkFile(file)) return
    setSlFile(file)
  }, [checkFile])

  const handleRunTests = useCallback(async () => {
    if (!tbFile) return
    if (slFile && !asOfDate) return
    const num = (v: string) => (v.trim() === '' || Number.isNaN(Number(v)) ? undefined : Number(v))
    await runTests(tbFile, slFile || undefined, {
      asOfDate: slFile ? asOfDate : undefined,
      priorPeriodDso: num(priorDso),
      beginningArBalance: num(beginningAr),
      collectionsTotal: num(collections),
    })
  }, [tbFile, slFile, asOfDate, priorDso, beginningAr, collections, runTests])

  const handleNewTest = useCallback(() => {
    reset()
    clearFileProblem()
    setTbFile(null)
    setSlFile(null)
    setAsOfDate('')
    setPriorDso('')
    setBeginningAr('')
    setCollections('')
    if (tbInputRef.current) tbInputRef.current.value = ''
    if (slInputRef.current) slInputRef.current.value = ''
  }, [reset, clearFileProblem])

  const isVerified = user?.is_verified !== false
  const hasFiles = tbFile !== null
  const skippedTests = result ? result.test_results.filter(t => t.skipped) : []
  const skippedForSubledger = skippedTests.filter(t => SUBLEDGER_KEYS.has(t.test_key))

  return (
    <main id="main-content" className="min-h-screen bg-surface-page">
      <div className="page-container">
        {/* Shared tool masthead */}
        <ToolMasthead
          toolKey="ar_aging"
          eyebrow={<>References ISA 540 · AS 2501 · ISA 500</>}
          title={<>AR Aging Analysis</>}
          subtitle={<>Upload a trial balance and optional AR sub-ledger for automated receivables testing &mdash; {testCountFor('ar_aging')}-test battery for aging, allowance, and concentration anomaly indicators.</>}
        />

        {/* Step cards + reference guide link */}
        <ToolGuidance toolKey="ar_aging" status={status} showGuideLink={false} />

        {/* Guest CTA */}
        {!authLoading && !isAuthenticated && (
          <GuestCTA description="AR Aging Analysis requires a verified account. Sign in or create an account to analyze your receivables data." />
        )}

        {!authLoading && isAuthenticated && !isVerified && (
          <UnverifiedCTA />
        )}

        {/* State blocks */}
        {isAuthenticated && isVerified && (
          <UpgradeGate toolName="ar_aging">
          <ToolStatePresence status={status}>
            {/* Dual Upload Zones */}
            {status === 'idle' && (
              <div>
                <div className="grid grid-cols-1 md:grid-cols-2 gap-6 mb-6">
                  {/* TB Dropzone (Required) */}
                  <div
                    onDrop={e => { e.preventDefault(); setTbDragging(false); if (e.dataTransfer.files[0]) handleTbFile(e.dataTransfer.files[0]) }}
                    onDragOver={e => { e.preventDefault(); setTbDragging(true) }}
                    onDragLeave={() => setTbDragging(false)}
                    onClick={() => tbInputRef.current?.click()}
                    onKeyDown={(e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); tbInputRef.current?.click() } }}
                    role="button"
                    tabIndex={0}
                    className={`relative border-2 border-dashed rounded-xs p-10 text-center transition-all duration-200 cursor-pointer
                      ${tbDragging
                        ? 'border-sage-700 bg-theme-success-bg'
                        : tbFile
                          ? 'border-sage-700 bg-theme-success-bg'
                          : 'border-theme bg-surface-card-secondary hover:border-theme-hover hover:bg-surface-card'
                      }`}
                  >
                    <input
                      ref={tbInputRef}
                      type="file"
                      accept={upload.accept}
                      onChange={e => { if (e.target.files?.[0]) handleTbFile(e.target.files[0]) }}
                      className="hidden"
                    />
                    <div className="w-12 h-12 mx-auto mb-3 rounded-full bg-oatmeal-100 flex items-center justify-center">
                      {tbFile ? (
                        <svg className="w-6 h-6 text-sage-700" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M5 13l4 4L19 7" />
                        </svg>
                      ) : (
                        <svg className="w-6 h-6 text-content-secondary" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M7 16a4 4 0 01-.88-7.903A5 5 0 1115.9 6L16 6a5 5 0 011 9.9M15 13l-3-3m0 0l-3 3m3-3v12" />
                        </svg>
                      )}
                    </div>
                    <h3 className="type-tool-section mb-1">
                      Trial Balance <span className="text-clay-700 text-sm">(Required)</span>
                    </h3>
                    {tbFile ? (
                      <p className="font-sans text-sm text-sage-700">{tbFile.name}</p>
                    ) : (
                      <>
                        <p className="font-sans text-sm text-content-secondary mb-1">
                          Drop your trial balance file here
                        </p>
                        <p className="font-sans text-xs text-content-secondary mb-1" data-testid="upload-needs">
                          Your file needs: an account name or number, and a balance or debit and credit columns — header names can vary.
                        </p>
                        <p className="font-sans text-xs text-content-tertiary">CSV, TSV, TXT, or Excel &mdash; up to {upload.sizeLabel} and {upload.rowLimitLabel('ar_aging')} per file</p>
                      </>
                    )}
                  </div>

                  {/* Sub-ledger Dropzone (Optional) */}
                  <div
                    onDrop={e => { e.preventDefault(); setSlDragging(false); if (e.dataTransfer.files[0]) handleSlFile(e.dataTransfer.files[0]) }}
                    onDragOver={e => { e.preventDefault(); setSlDragging(true) }}
                    onDragLeave={() => setSlDragging(false)}
                    onClick={() => slInputRef.current?.click()}
                    onKeyDown={(e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); slInputRef.current?.click() } }}
                    role="button"
                    tabIndex={0}
                    className={`relative border-2 border-dashed rounded-xs p-10 text-center transition-all duration-200 cursor-pointer
                      ${slDragging
                        ? 'border-sage-700 bg-theme-success-bg'
                        : slFile
                          ? 'border-sage-700 bg-theme-success-bg'
                          : 'border-theme bg-surface-card-secondary hover:border-theme-hover hover:bg-surface-card'
                      }`}
                  >
                    <input
                      ref={slInputRef}
                      type="file"
                      accept={upload.accept}
                      onChange={e => { if (e.target.files?.[0]) handleSlFile(e.target.files[0]) }}
                      className="hidden"
                    />
                    <div className="w-12 h-12 mx-auto mb-3 rounded-full bg-oatmeal-100 flex items-center justify-center">
                      {slFile ? (
                        <svg className="w-6 h-6 text-sage-700" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M5 13l4 4L19 7" />
                        </svg>
                      ) : (
                        <svg className="w-6 h-6 text-content-secondary" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" />
                        </svg>
                      )}
                    </div>
                    <h3 className="type-tool-section mb-1">
                      AR Sub-Ledger <span className="text-content-tertiary text-sm">(Optional)</span>
                    </h3>
                    {slFile ? (
                      <p className="font-sans text-sm text-sage-700">{slFile.name}</p>
                    ) : (
                      <>
                        <p className="font-sans text-sm text-content-secondary mb-1">
                          Add a sub-ledger for full {testCountFor('ar_aging')}-test analysis
                        </p>
                        <p className="font-sans text-xs text-content-tertiary">Customer aging detail with invoice dates</p>
                        <p className="font-sans text-xs text-content-secondary mt-1" data-testid="upload-needs">
                          Your file needs: an amount, and a customer name or ID — header names can vary.
                        </p>
                      </>
                    )}
                  </div>
                </div>

                {/* As-of date (required with a sub-ledger) and optional prior-period figures */}
                {hasFiles && (
                  <fieldset className="mb-6 p-5 rounded-xs ledger-panel" data-testid="ar-run-inputs">
                    <legend className="px-1 font-serif text-base text-content-primary">Run details</legend>
                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                      <label className="font-sans text-sm text-content-secondary">
                        <span className="block font-bold text-content-primary mb-1">
                          As-of date{slFile ? ' (required with a sub-ledger)' : ' (used with a sub-ledger)'}
                        </span>
                        <input
                          type="date"
                          value={asOfDate}
                          onChange={e => setAsOfDate(e.target.value)}
                          required={!!slFile}
                          className="w-full min-h-[44px] px-3 rounded-xs bg-surface-input border border-theme text-content-primary font-mono"
                        />
                        <span className="block text-xs mt-1">Invoices are aged to this date, usually the period end.</span>
                      </label>
                      <label className="font-sans text-sm text-content-secondary">
                        <span className="block font-bold text-content-primary mb-1">Prior-period DSO (optional)</span>
                        <input type="number" inputMode="decimal" step="any" value={priorDso} onChange={e => setPriorDso(e.target.value)} className="w-full min-h-[44px] px-3 rounded-xs bg-surface-input border border-theme text-content-primary font-mono" />
                        <span className="block text-xs mt-1">Lets the DSO trend test (AR-09) run.</span>
                      </label>
                      <label className="font-sans text-sm text-content-secondary">
                        <span className="block font-bold text-content-primary mb-1">Beginning AR balance (optional)</span>
                        <input type="number" inputMode="decimal" step="any" value={beginningAr} onChange={e => setBeginningAr(e.target.value)} className="w-full min-h-[44px] px-3 rounded-xs bg-surface-input border border-theme text-content-primary font-mono" />
                      </label>
                      <label className="font-sans text-sm text-content-secondary">
                        <span className="block font-bold text-content-primary mb-1">Collections in the period (optional)</span>
                        <input type="number" inputMode="decimal" step="any" value={collections} onChange={e => setCollections(e.target.value)} className="w-full min-h-[44px] px-3 rounded-xs bg-surface-input border border-theme text-content-primary font-mono" />
                        <span className="block text-xs mt-1">With beginning AR, lets the roll-forward test (AR-10) run.</span>
                      </label>
                    </div>
                  </fieldset>
                )}

                {/* Run button */}
                {hasFiles && (
                  <div className="text-center mb-6">
                    <button
                      onClick={handleRunTests}
                      disabled={!!slFile && !asOfDate}
                      className="disabled:opacity-50 disabled:cursor-not-allowed px-8 py-3 bg-sage-700 border border-sage-700 rounded-xs text-oatmeal-50 font-sans text-sm hover:bg-obsidian-800 transition-colors"
                    >
                      Run AR Aging Analysis{slFile ? ' (Full Mode)' : ' (TB-Only)'}
                    </button>
                    <p className="font-sans text-xs text-content-tertiary mt-2">
                      {slFile ? `${testCountFor('ar_aging')} tests: structural + statistical + advanced` : `${TB_ONLY_CHECKS.length} trial-balance checks: ${TB_ONLY_CHECKS.map(t => t.name).join(', ')} (add a sub-ledger for full coverage)`}
                    </p>
                  </div>
                )}

                {/* Data-handling notice */}
                <TemplateDownloadLink templates={[{ tool: 'trial_balance', label: 'Trial balance template' }, { tool: 'ar_aging', label: 'AR sub-ledger template' }]} className="mt-4" />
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
                    Running {slFile ? `${testCountFor('ar_aging')}-test` : `${TB_ONLY_CHECKS.length}-test`} AR aging battery on {tbFile?.name}...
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
                <button
                  onClick={handleNewTest}
                  className="mt-3 px-4 py-2 bg-surface-card border border-oatmeal-300 rounded-xs text-content-primary font-sans text-sm hover:bg-surface-card-secondary transition-colors"
                >
                  Try Again
                </button>
              </div>
            )}

            {/* Results */}
            {status === 'success' && result && (
              <div className="space-y-6">
                <ReadingTheResults toolKey="ar_aging" />
                {/* Action bar */}
                <div className="flex items-center justify-between flex-wrap gap-3">
                  <div>
                    <p className="font-sans text-sm text-content-secondary">
                      Results for <span className="text-content-primary">{tbFile?.name}</span>
                      {slFile && (
                        <span className="text-content-secondary"> + <span className="text-content-primary">{slFile.name}</span></span>
                      )}
                    </p>
                  </div>
                  <div className="flex items-center gap-3">
                    <button
                      onClick={() => exportBody && handleExportMemo(exportBody)}
                      disabled={exporting !== null || !result}
                      className="px-4 py-2 bg-sage-700 border border-sage-700 rounded-xs text-oatmeal-50 font-sans text-sm hover:bg-obsidian-800 transition-colors disabled:opacity-50 disabled:cursor-not-allowed"
                    >
                      {exporting === 'pdf' ? 'Generating...' : 'Download Testing Memo'}
                    </button>
                    <button
                      onClick={() => exportBody && handleExportCSV(exportBody)}
                      disabled={exporting !== null || !result}
                      className="px-4 py-2 bg-surface-card border border-oatmeal-300 rounded-xs text-content-primary font-sans text-sm hover:bg-surface-card-secondary transition-colors disabled:opacity-50 disabled:cursor-not-allowed"
                    >
                      {exporting === 'csv' ? 'Exporting...' : 'Export Flagged CSV'}
                    </button>
{/* Professional and Enterprise only (hidden for other plans). */}
<ShareLinkControl
  toolName="ar_aging"
  options={[
    { format: 'pdf', label: 'Testing memo (PDF)' },
    { format: 'csv', label: 'Flagged entries (CSV)' },
  ]}
  runExport={format =>
    exportBody
      ? fetchExport(format === 'csv' ? 'csv' : 'pdf', format === 'csv' ? exportBody : exportBody)
      : Promise.resolve({ ok: false, error: 'Run the tests first.' })
  }
  disabled={exporting !== null || !result}
/>
                    <button
                      onClick={handleNewTest}
                      className="px-4 py-2 bg-surface-card border border-oatmeal-300 rounded-xs text-content-primary font-sans text-sm hover:bg-surface-card-secondary transition-colors"
                    >
                      New Test
                    </button>
                  </div>
                </div>

                {/* Evidence Summary */}
                <ProofSummaryBar proof={extractARProof(result)} />
                <ProofPanel proof={extractARProof(result)} />

                {/* Score Card */}
                <ARScoreCard score={result.composite_score} />

                {/* Data Quality */}
                <ARDataQualityBadge quality={result.data_quality} />

                {/* Skipped tests notice */}
                {skippedTests.length > 0 && (
                  <div className="ledger-panel rounded-xs p-4">
                    <p className="font-sans text-xs text-content-secondary">
                      <span className="text-content-secondary font-medium">{skippedTests.length} tests skipped</span> &mdash; each is
                      marked in the results below with what it needs.
                      {skippedForSubledger.length > 0 && (
                        <> Upload an AR sub-ledger to run {skippedForSubledger.length} of them, for up to {testCountFor('ar_aging')}-test coverage.</>
                      )}
                    </p>
                  </div>
                )}

                {/* Aging schedule (sub-ledger runs only) */}
                {result.aging_schedule && (
                  <div>
                    <h2 className="type-tool-section mb-4">Aging Schedule</h2>
                    <ARAgingScheduleTable schedule={result.aging_schedule} />
                  </div>
                )}

                {/* Test Results Grid */}
                <div>
                  <h2 className="type-tool-section mb-4">Test Results</h2>
                  <ARTestResultGrid results={result.test_results} />
                </div>

                {/* Flagged AR Table */}
                <div>
                  <h2 className="type-tool-section mb-4">Flagged AR Items</h2>
                  <FlaggedARTable results={result.test_results} />
                </div>

                {/* Disclaimer */}
                <DisclaimerBox sourcesFor="ar_aging">
                  This automated AR aging analysis
                  tool provides analytical procedures to assist professional auditors in evaluating receivables
                  anomaly indicators per <Citation code="ISA 500" /> and <Citation code="ISA 540" />.
                  Results represent data anomalies and are not determinations of allowance sufficiency, net
                  realizable value, or expected credit losses. They are not a substitute for professional judgment
                  or sufficient audit evidence. Confirming balances with customers (<Citation code="AS 2310" />)
                  is a separate procedure the auditor may perform.
                </DisclaimerBox>
                <CitationFooter standards={registryStandards('ar_aging')} />
              </div>
            )}
          </ToolStatePresence>
          </UpgradeGate>
        )}

        {/* Info cards for idle state */}
        {status === 'idle' && isAuthenticated && isVerified && !hasFiles && (
          <div className="grid grid-cols-1 md:grid-cols-3 gap-6 mt-12">
            <BatteryInfoCards toolId="ar_aging" />
          </div>
        )}
      </div>
    </main>
  )
}
