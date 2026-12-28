'use client'

/**
 * W-2 / W-3 Reconciliation — Sprint 689d.
 *
 * Standalone tool page. Accepts three CSVs (payroll YTD + optional
 * W-2 drafts + optional Form 941 quarterlies), posts to
 * /audit/w2-reconciliation, and renders discrepancies, 941 mismatches,
 * and the W-3 totals. Free tier blocked by UpgradeGate + backend gate
 * added in Sprint 689d.
 */

import { useAuthSession } from '@/contexts/AuthSessionContext'
import {
  CitationFooter,
  DisclaimerBox,
  GuestCTA,
  TaxFigureSources,
  TaxFiguresBanner,
  UnverifiedCTA,
  UpgradeGate,
} from '@/components/shared'
import { ReadingTheResults, ToolGuidance, ToolMasthead } from '@/components/toolGuide'
import { W2FileUpload } from '@/components/w2Reconciliation/W2FileUpload'
import { W2Results } from '@/components/w2Reconciliation/W2Results'
import { useBuiltInTaxYear } from '@/hooks/useTaxYear'
import { useW2Reconciliation } from '@/hooks/useW2Reconciliation'
import { W2_TAX_FIGURES_BANNER } from '@/content/tax-figures'
import { BETA_TOOL_LABEL, registryStandards } from '@/content/tool-ledger'

export default function W2ReconciliationPage() {
  const { user, isAuthenticated, isLoading: authLoading } = useAuthSession()
  const isVerified = user?.is_verified !== false
  const { status, result, error, analyze, exportCsv } = useW2Reconciliation()
  // One tax year for the form, the request and the sources panel (Sprint 1134).
  const taxYears = useBuiltInTaxYear('w2_reconciliation')

  return (
    <main id="main-content" className="min-h-screen bg-surface-page">
      <div className="page-container">
        {/* Sprint 904 (AE-3): CSV export only — no PDF memo for this tool yet. */}
        {/* Sprint 965 (E2): shared tool masthead */}
        <ToolMasthead
          toolKey="w2_reconciliation"
          eyebrow={<>IRC &sect;6051 / Form W-2 &middot; W-3 &middot; 941</>}
          title={<>W-2 / W-3 Reconciliation</>}
          subtitle={<><span className="block eyebrow mb-1">{BETA_TOOL_LABEL}</span>Reconcile payroll year-to-date totals to draft W-2s and Form 941 quarterly filings before year-end filing. Detects per-employee box mismatches, SS wage-base overages, retirement plan limit breaches, and gaps between the 941 quarterlies and both payroll year-to-date totals and the W-3.</>}
        />

        {/* Sprint 956: step cards + reference guide link */}
        <ToolGuidance toolKey="w2_reconciliation" status={status} showGuideLink={false} />

        {!authLoading && !isAuthenticated && (
          <GuestCTA description="W-2 / W-3 Reconciliation requires a verified account. Sign in or create an account to continue." />
        )}

        {!authLoading && isAuthenticated && !isVerified && <UnverifiedCTA />}

        {isAuthenticated && isVerified && (
          <UpgradeGate toolName="w2_reconciliation">
            <div className="max-w-5xl mx-auto space-y-6">
              <TaxFiguresBanner>{W2_TAX_FIGURES_BANNER}</TaxFiguresBanner>

              <W2FileUpload
                onAnalyze={analyze}
                onExport={exportCsv}
                loading={status === 'loading'}
                taxYears={taxYears}
              />

              {error && (
                <div className="p-4 rounded-xs border border-clay-200 bg-clay-50 text-clay-700 text-sm font-sans">
                  {error}
                </div>
              )}

              {result && <div className="mb-6"><ReadingTheResults toolKey="w2_reconciliation" /></div>}
              {result && <W2Results result={result} />}

              {taxYears.status !== 'loading' && <TaxFigureSources tool="w2_reconciliation" taxYear={taxYears.year} />}

              <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
                <div className="ledger-panel p-6">
                  <h3 className="font-serif text-content-primary text-sm mb-2">Per-Box Reconciliation</h3>
                  <p className="font-sans text-content-tertiary text-xs">
                    Compares payroll YTD against draft W-2 Box 1–6 plus Box 12 codes W (HSA), D (401k),
                    and S (SIMPLE IRA). Severity reflects the size of the box-level delta relative to
                    your configured tolerance.
                  </p>
                </div>
                <div className="ledger-panel p-6">
                  <h3 className="font-serif text-content-primary text-sm mb-2">Form 941 Tie-Out</h3>
                  <p className="font-sans text-content-tertiary text-xs">
                    Sums the quarterly 941 totals and compares them with payroll year-to-date totals
                    and with the W-3 total of the draft W-2s &mdash; an annual comparison, so it runs
                    only with exactly one 941 for each quarter. A figure missing from the 941 file is
                    not compared.
                  </p>
                </div>
                <div className="ledger-panel p-6">
                  <h3 className="font-serif text-content-primary text-sm mb-2">Your Data</h3>
                  <p className="font-sans text-content-tertiary text-xs">
                    CSVs are parsed in-browser, posted as JSON, reconciled in memory, and discarded
                    after the response. The payroll data itself is not kept.
                  </p>
                </div>
              </div>

              <DisclaimerBox tax>
                Discrepancies surfaced here identify candidates for review before filing W-2 / W-3 with
                SSA and the matching 941 with the IRS. Classification of any error as a material
                misstatement, or the decision to file Form W-2c / 941-X, remains an auditor or preparer
                judgment per IRC &sect;6051 and the Form 941 instructions.
              </DisclaimerBox>
              <CitationFooter standards={registryStandards('w2_reconciliation')} />
            </div>
          </UpgradeGate>
        )}
      </div>
    </main>
  )
}
