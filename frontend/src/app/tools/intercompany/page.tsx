'use client'

/**
 * Intercompany Elimination — Sprint 689c.
 *
 * Standalone tool page for multi-entity consolidation. Accepts a
 * single long-format CSV (one row per account per entity) and pivots
 * client-side into the per-entity JSON payload the backend expects.
 * Renders the consolidation worksheet, proposed elimination journal
 * entries, and a mismatch detail list.
 *
 * Tier gating: Free tier is blocked client-side by UpgradeGate and
 * server-side by the Sprint 689c enforce_tool_access check. All paid
 * tiers (Solo / Professional / Enterprise) have access.
 */

import { useAuthSession } from '@/contexts/AuthSessionContext'
import { IntercompanyFileUpload } from '@/components/intercompany/IntercompanyFileUpload'
import { IntercompanyResults } from '@/components/intercompany/IntercompanyResults'
import {
  Citation,
  CitationFooter,
  DisclaimerBox,
  GuestCTA,
  UnverifiedCTA,
  UpgradeGate,
} from '@/components/shared'
import { ReadingTheResults, ToolGuidance, ToolMasthead } from '@/components/toolGuide'
import { useIntercompanyElimination } from '@/hooks/useIntercompanyElimination'
import { BETA_TOOL_LABEL, registryStandards } from '@/content/tool-ledger'

export default function IntercompanyEliminationPage() {
  const { user, isAuthenticated, isLoading: authLoading } = useAuthSession()
  const isVerified = user?.is_verified !== false
  const { status, result, error, analyze, exportCsv } = useIntercompanyElimination()

  return (
    <main id="main-content" className="min-h-screen bg-surface-page">
      <div className="page-container">
        {/* Sprint 904 (AE-3): CSV export only — no PDF memo for this tool yet. */}
        {/* Sprint 965 (E2): shared tool masthead */}
        <ToolMasthead
          toolKey="intercompany_elimination"
          eyebrow={<>ASC 810 / IFRS 10 / ISA 600</>}
          title={<>Intercompany Elimination</>}
          subtitle={<><span className="block eyebrow mb-1">{BETA_TOOL_LABEL}</span>Upload a multi-entity trial balance to match reciprocal intercompany balances, propose elimination journal entries, and produce a consolidation worksheet &mdash; with mismatch detection for unreciprocated, off-amount, and same-direction entries.</>}
        />

        {/* Sprint 956: step cards + reference guide link */}
        <ToolGuidance toolKey="intercompany_elimination" status={status} showGuideLink={false} />

        {!authLoading && !isAuthenticated && (
          <GuestCTA description="Intercompany Elimination requires a verified account. Sign in or create an account to continue." />
        )}

        {!authLoading && isAuthenticated && !isVerified && <UnverifiedCTA />}

        {isAuthenticated && isVerified && (
          <UpgradeGate toolName="intercompany_elimination">
            <div className="max-w-5xl mx-auto space-y-6">
              <IntercompanyFileUpload
                onAnalyze={analyze}
                onExport={exportCsv}
                loading={status === 'loading'}
              />

              {error && (
                <div className="p-4 rounded-xs border border-clay-200 bg-clay-50 text-clay-700 text-sm font-sans">
                  {error}
                </div>
              )}

              {result && <div className="mb-6"><ReadingTheResults toolKey="intercompany_elimination" /></div>}
              {result && <IntercompanyResults result={result} />}

              <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
                <div className="ledger-panel p-6">
                  <h3 className="font-serif text-content-primary text-sm mb-2">Automatic Direction Inference</h3>
                  <p className="font-sans text-content-tertiary text-xs">
                    Account names are parsed into intercompany directions (receivable, payable, revenue,
                    expense, investment). Manual overrides can be added by setting the counterparty column
                    on any standalone-looking account.
                  </p>
                </div>
                <div className="ledger-panel p-6">
                  <h3 className="font-serif text-content-primary text-sm mb-2">Configurable Tolerance</h3>
                  <p className="font-sans text-content-tertiary text-xs">
                    Pairs reconcile when the net residual falls within the supplied tolerance
                    (default <code className="font-mono">$1.00</code>). Values outside tolerance are
                    reported as <code className="font-mono">amount_mismatch</code> rather than silently netted.
                  </p>
                </div>
                <div className="ledger-panel p-6">
                  <h3 className="font-serif text-content-primary text-sm mb-2">Your Data</h3>
                  <p className="font-sans text-content-tertiary text-xs">
                    Uploaded trial balances are parsed in-browser, posted as JSON, consolidated in
                    memory, and not kept after the response.
                  </p>
                </div>
              </div>

              <DisclaimerBox sourcesFor="intercompany_elimination" independence>
                The consolidation output applies elimination entries on matched reciprocal intercompany
                balances per <Citation code="ASC 810" /> and <Citation code="IFRS 10" />. Identification
                of the reporting group, determination of controlling interests, and accounting policy
                harmonization remain auditor/management judgments; mismatches surfaced here indicate
                candidates for engagement-team follow-up rather than control deficiencies under
                <Citation code="ISA 600" /> group audits.
              </DisclaimerBox>
              <CitationFooter standards={registryStandards('intercompany_elimination')} />
            </div>
          </UpgradeGate>
        )}
      </div>
    </main>
  )
}
