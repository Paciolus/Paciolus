'use client'

/**
 * Segregation of Duties Checker — Sprint 689b.
 *
 * Standalone tool page. Accepts a dual CSV upload (user-to-role +
 * role-to-permission matrices), parses client-side, and posts JSON to
 * /audit/sod/analyze. Results render inline with an optional CSV export.
 *
 * Tier gating (Sprint 789): the standard UpgradeGate, same as every other
 * paid tool. This page previously layered FeatureGate(feature="sod_checker")
 * on top to block Solo and Professional as well, mirroring a backend 403 that
 * contradicted the Terms of Service tier table, the pricing page and the
 * entitlements table — all three of which sell this tool to both.
 */

import { useEffect } from 'react'
import { useAuthSession } from '@/contexts/AuthSessionContext'
import {
  Citation,
  CitationFooter,
  DisclaimerBox,
  GuestCTA,
  UnverifiedCTA,
} from '@/components/shared'
import { UpgradeGate } from '@/components/shared/UpgradeGate'
import { SODFileUpload } from '@/components/sod/SODFileUpload'
import { SODResults } from '@/components/sod/SODResults'
import { SODRulesReference } from '@/components/sod/SODRulesReference'
import { ReadingTheResults, ToolGuidance, ToolMasthead } from '@/components/toolGuide'
import { useSOD } from '@/hooks/useSOD'
import { BETA_TOOL_LABEL, registryStandards } from '@/content/tool-ledger'

export default function SODPage() {
  const { user, isAuthenticated, isLoading: authLoading } = useAuthSession()
  const isVerified = user?.is_verified !== false
  const { status, result, rules, error, analyze, exportCsv, loadRules } = useSOD()

  useEffect(() => {
    if (isAuthenticated && isVerified) {
      loadRules()
    }
  }, [isAuthenticated, isVerified, loadRules])

  return (
    <main id="main-content" className="min-h-screen bg-surface-page">
      <div className="page-container">
        {/* Sprint 904 (AE-3): CSV export only — no PDF memo for this tool yet. */}
        {/* Sprint 965 (E2): shared tool masthead */}
        <ToolMasthead
          toolKey="sod_checker"
          eyebrow={<>COSO 2013 Principle 10</>}
          title={<>Segregation of Duties Checker</>}
          subtitle={<><span className="block eyebrow mb-1">{BETA_TOOL_LABEL}</span>Upload your user-to-role and role-to-permission matrices to detect incompatible access combinations across AP, revenue, payroll, journal entry, inventory, and system administration. Per-user risk ranking with mitigating control suggestions.</>}
        />

        {/* Sprint 956: step cards + reference guide link */}
        <ToolGuidance toolKey="sod_checker" status={status} showGuideLink={false} />

        {!authLoading && !isAuthenticated && (
          <GuestCTA description="The SoD Checker requires a verified account on a paid plan. Sign in or create an account to continue." />
        )}

        {!authLoading && isAuthenticated && !isVerified && <UnverifiedCTA />}

        {isAuthenticated && isVerified && (
          <UpgradeGate
            toolName="sod_checker"
            message="The Segregation of Duties Checker is available on all paid plans. Upgrade to analyze user-role matrices against the hardcoded SoD rule library with per-user risk ranking."
          >
            <div className="max-w-5xl mx-auto space-y-6">
              <SODFileUpload
                onAnalyze={analyze}
                onExport={exportCsv}
                loading={status === 'loading'}
              />

              {error && (
                <div className="p-4 rounded-xs border border-clay-200 bg-clay-50 text-clay-700 text-sm font-sans">
                  {error}
                </div>
              )}

              {result && <div className="mb-6"><ReadingTheResults toolKey="sod_checker" /></div>}
              {result && <SODResults result={result} />}

              <SODRulesReference rules={rules} />

              <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
                <div className="ledger-panel p-6">
                  <h3 className="font-serif text-content-primary text-sm mb-2">Hardcoded Rule Library</h3>
                  <p className="font-sans text-content-tertiary text-xs">
                    Eleven built-in SoD rules (Paciolus conventions) spanning AP, journal entry, payroll, revenue, inventory,
                    and system administration. Custom rules supplied at request time are additive.
                  </p>
                </div>
                <div className="ledger-panel p-6">
                  <h3 className="font-serif text-content-primary text-sm mb-2">Per-User Risk Ranking</h3>
                  <p className="font-sans text-content-tertiary text-xs">
                    Risk score = <code className="font-mono">3&times;high + 2&times;medium + 1&times;low</code>;
                    tier thresholds: <code className="font-mono">&ge;6 high</code>,{' '}
                    <code className="font-mono">&ge;3 moderate</code>, otherwise <code className="font-mono">low</code>.
                    Any high-severity conflict makes the user high, whatever the score.
                  </p>
                </div>
                <div className="ledger-panel p-6">
                  <h3 className="font-serif text-content-primary text-sm mb-2">Your Data</h3>
                  <p className="font-sans text-content-tertiary text-xs">
                    Matrices are processed in memory and not kept after analysis.
                  </p>
                </div>
              </div>

              <DisclaimerBox sourcesFor="sod_checker">
                The SoD Checker evaluates permission combinations against a Paciolus rule library informed by
                general segregation-of-incompatible-duties guidance and <Citation code="COSO 2013" /> Principle 10
                (selects and develops control activities). The analysis can support the auditor&apos;s understanding
                of control activities (<Citation code="ISA 315" />); it is not a test of controls.
                Detected conflicts are candidates for auditor review; suitability of compensating controls
                and the classification of any deficiency remain a judgment call per
                <Citation code="ISA 265" /> / <Citation code="AU-C 265" />.
              </DisclaimerBox>
              <CitationFooter standards={registryStandards('sod_checker')} />
            </div>
          </UpgradeGate>
        )}
      </div>
    </main>
  )
}
