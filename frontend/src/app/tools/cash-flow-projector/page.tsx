'use client'

/**
 * Cash Flow Projector — Sprint 689g.
 *
 * Standalone tool page. Form input (AR + AP aging buckets + recurring
 * flows). Backend returns a 90-day projection across base / stress /
 * best scenarios; UI surfaces scenario-level summaries and the 30/60/90
 * horizon grid. Daily detail lives in the CSV export.
 */

import { useAuthSession } from '@/contexts/AuthSessionContext'
import { CashFlowForm } from '@/components/cashFlowProjector/CashFlowForm'
import { CashFlowResults } from '@/components/cashFlowProjector/CashFlowResults'
import {
  Citation,
  CitationFooter,
  DisclaimerBox,
  GuestCTA,
  UnverifiedCTA,
  UpgradeGate,
} from '@/components/shared'
import { ReadingTheResults, ToolGuidance, ToolMasthead } from '@/components/toolGuide'
import { useCashFlowProjector } from '@/hooks/useCashFlowProjector'
import { BETA_TOOL_LABEL, registryStandards } from '@/content/tool-ledger'

export default function CashFlowProjectorPage() {
  const { user, isAuthenticated, isLoading: authLoading } = useAuthSession()
  const isVerified = user?.is_verified !== false
  const { status, result, error, project, exportCsv } = useCashFlowProjector()

  return (
    <main id="main-content" className="min-h-screen bg-surface-page">
      <div className="page-container">
        {/* Sprint 904 (AE-3): CSV export only — no PDF memo for this tool yet. */}
        {/* Sprint 965 (E2): shared tool masthead */}
        <ToolMasthead
          toolKey="cash_flow_projector"
          eyebrow={<>Direct-method 90-day forecast</>}
          title={<>Cash Flow Projector</>}
          subtitle={<><span className="block eyebrow mb-1">{BETA_TOOL_LABEL}</span>Project cash position 90 days forward across base, stress, and best scenarios. Uses AR and AP aging buckets plus recurring payroll / rent / subscription flows to surface liquidity breaches and collection / deferral priorities.</>}
        />

        {/* Sprint 956: step cards + reference guide link */}
        <ToolGuidance toolKey="cash_flow_projector" status={status} showGuideLink={false} />

        {!authLoading && !isAuthenticated && (
          <GuestCTA description="Cash Flow Projector requires a verified account. Sign in or create an account to continue." />
        )}

        {!authLoading && isAuthenticated && !isVerified && <UnverifiedCTA />}

        {isAuthenticated && isVerified && (
          <UpgradeGate toolName="cash_flow_projector">
            <div className="max-w-5xl mx-auto space-y-6">
              <CashFlowForm
                onProject={project}
                onExport={exportCsv}
                loading={status === 'loading'}
              />

              {error && (
                <div className="p-4 rounded-xs border border-clay-200 bg-clay-50 text-clay-700 text-sm font-sans">
                  {error}
                </div>
              )}

              {result && <div className="mb-6"><ReadingTheResults toolKey="cash_flow_projector" /></div>}
              {result && <CashFlowResults result={result} />}

              <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
                <div className="ledger-panel p-6">
                  <h3 className="font-serif text-content-primary text-sm mb-2">Three-Scenario Forecast</h3>
                  <p className="font-sans text-content-tertiary text-xs">
                    The engine runs base, stress, and best scenarios in parallel &mdash; each with its
                    own AR collection and AP deferral assumptions &mdash; so you see the envelope of
                    plausible outcomes, not a single point estimate.
                  </p>
                </div>
                <div className="ledger-panel p-6">
                  <h3 className="font-serif text-content-primary text-sm mb-2">Min-Safe-Cash Alerts</h3>
                  <p className="font-sans text-content-tertiary text-xs">
                    Provide a minimum operating cash threshold and any scenario that breaches it is
                    flagged with the first-breach day so you can size a revolver draw or defer a
                    planned outflow.
                  </p>
                </div>
                <div className="ledger-panel p-6">
                  <h3 className="font-serif text-content-primary text-sm mb-2">Your Data</h3>
                  <p className="font-sans text-content-tertiary text-xs">
                    Inputs are posted as JSON, the 90-day forecast computes in memory, and results
                    are not kept after the response.
                  </p>
                </div>
              </div>

              <DisclaimerBox sourcesFor="cash_flow_projector">
                Projections here use mechanical AR collection and AP payment curves derived from the
                supplied aging buckets. Business-judgment overrides (customer-specific risk, vendor
                negotiations, revolver availability) are not modelled; treat the output as a liquidity
                sensitivity, not a budget. An auditor may use it when evaluating management&apos;s going concern
                assessment (<Citation code="ISA 570" /> / <Citation code="AU-C 570" />); it does not conclude on
                going concern.
              </DisclaimerBox>
              <CitationFooter standards={registryStandards('cash_flow_projector')} />
            </div>
          </UpgradeGate>
        )}
      </div>
    </main>
  )
}
