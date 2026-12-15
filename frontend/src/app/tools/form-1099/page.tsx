'use client'

/**
 * 1099 Vendor Threshold Review — Sprint 689e.
 *
 * Standalone tool page. Dual CSV upload (vendors + payments),
 * pivoted client-side into the JSON payload; backend returns filing
 * candidates, data-quality issues, and a W-9 collection queue.
 */

import { useAuthSession } from '@/contexts/AuthSessionContext'
import { Form1099FileUpload } from '@/components/form1099/Form1099FileUpload'
import { Form1099Results } from '@/components/form1099/Form1099Results'
import {
  CitationFooter,
  DisclaimerBox,
  GuestCTA,
  TaxFigureSources,
  TaxFiguresBanner,
  UnverifiedCTA,
  UpgradeGate,
} from '@/components/shared'
import { ReadingTheResults, ToolGuidance } from '@/components/toolGuide'
import { useForm1099 } from '@/hooks/useForm1099'
import { FORM_1099_TAX_FIGURES_BANNER } from '@/content/tax-figures'
import { BETA_TOOL_LABEL } from '@/content/tool-ledger'

export default function Form1099Page() {
  const { user, isAuthenticated, isLoading: authLoading } = useAuthSession()
  const isVerified = user?.is_verified !== false
  const { status, result, error, analyze, exportCsv } = useForm1099()

  return (
    <main id="main-content" className="min-h-screen bg-surface-page">
      <div className="page-container">
        <div className="text-center mb-10">
          <div className="inline-flex items-center gap-2 px-4 py-2 rounded-full bg-sage-50 border border-sage-200 mb-6">
            <div className="w-2 h-2 bg-sage-500 rounded-full animate-pulse" />
            <span className="text-sage-700 text-sm font-sans font-medium">
              IRS 1099-NEC / 1099-MISC / 1099-INT
            </span>
          </div>
          <h1 className="type-tool-title mb-3">1099 Vendor Threshold Review</h1>
          {/* Sprint 904 (AE-3): CSV export only — no PDF memo for this tool yet. */}
          <p className="font-sans text-xs uppercase tracking-wider text-content-tertiary mb-3">{BETA_TOOL_LABEL}</p>
          <p className="font-sans text-content-secondary text-lg max-w-2xl mx-auto">
            Identify vendors that meet 1099-NEC / 1099-MISC / 1099-INT reporting thresholds. Applies
            IRS corporation safe-harbor, processor-reported exemptions, and flags vendors that need a
            W-9 on file before filing.
          </p>
        </div>

        {/* Sprint 956: step cards + reference guide link */}
        <ToolGuidance toolKey="form_1099" status={status} />

        {!authLoading && !isAuthenticated && (
          <GuestCTA description="1099 Vendor Threshold Review requires a verified account. Sign in or create an account to continue." />
        )}

        {!authLoading && isAuthenticated && !isVerified && <UnverifiedCTA />}

        {isAuthenticated && isVerified && (
          <UpgradeGate toolName="form_1099">
            <div className="max-w-5xl mx-auto space-y-6">
              <TaxFiguresBanner>{FORM_1099_TAX_FIGURES_BANNER}</TaxFiguresBanner>

              <Form1099FileUpload
                onAnalyze={analyze}
                onExport={exportCsv}
                loading={status === 'loading'}
              />

              {error && (
                <div className="p-4 rounded-lg border border-clay-200 bg-clay-50 text-clay-700 text-sm font-sans">
                  {error}
                </div>
              )}

              {result && <div className="mb-6"><ReadingTheResults toolKey="form_1099" /></div>}
              {result && <Form1099Results result={result} />}

              <TaxFigureSources tool="form_1099" taxYear={result?.tax_year ?? null} />

              <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
                <div className="theme-card p-6">
                  <h3 className="font-serif text-content-primary text-sm mb-2">Thresholds by Tax Year</h3>
                  <p className="font-sans text-content-tertiary text-xs">
                    Applies the thresholds for the tax year you enter: $600 for 1099-NEC and most 1099-MISC
                    boxes through 2025, $2,000 from 2026 (One Big Beautiful Bill Act, 2025), and $10 for
                    royalties and 1099-INT. Each run lists the figures applied and their basis; payees between
                    $600 and the year&apos;s threshold are shown separately for review. Medical and legal
                    payments stay reportable for corporate vendors (see the IRS 1099 instructions).
                  </p>
                </div>
                <div className="theme-card p-6">
                  <h3 className="font-serif text-content-primary text-sm mb-2">Processor Safe-Harbor</h3>
                  <p className="font-sans text-content-tertiary text-xs">
                    Credit card and PayPal payments are excluded from 1099-NEC / MISC reporting under the
                    processor-reported safe-harbor (reported on 1099-K by the processor, not by the payer).
                  </p>
                </div>
                <div className="theme-card p-6">
                  <h3 className="font-serif text-content-primary text-sm mb-2">Your Data</h3>
                  <p className="font-sans text-content-tertiary text-xs">
                    Vendor master and payment register data are parsed in-browser, posted as JSON, analyzed
                    in memory, and discarded after the response.
                  </p>
                </div>
              </div>

              <DisclaimerBox tax>
                Filing candidates surfaced here reflect the IRS monetary thresholds and the corporate /
                processor safe-harbors under IRC §6041 and §6041A. Final classification of any payment
                (especially the medical / legal carve-out) and the decision to request a W-9 via Form W-9
                remains a preparer judgment; consult Publication 1220 for electronic-filing specifications.
              </DisclaimerBox>
              <CitationFooter standards={[]} />
            </div>
          </UpgradeGate>
        )}
      </div>
    </main>
  )
}
