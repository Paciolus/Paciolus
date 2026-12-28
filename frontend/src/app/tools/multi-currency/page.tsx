'use client'

/**
 * Multi-Currency Conversion — Sprint 689a
 *
 * Standalone page for managing exchange rate tables outside the TB upload flow.
 * Wraps the existing `CurrencyRatePanel` (defaultOpen) so paid tiers can
 * establish rates ahead of a multi-currency TB diagnostic run.
 *
 * Conversion itself still runs during TB upload — this page only manages the
 * session-scoped rate table the conversion engine consumes.
 */

import { useAuthSession } from '@/contexts/AuthSessionContext'
import { CurrencyRatePanel } from '@/components/currencyRates/CurrencyRatePanel'
import {
  GuestCTA,
  UnverifiedCTA,
  UpgradeGate,
  DisclaimerBox,
  Citation,
  CitationFooter,
} from '@/components/shared'
import { PageMasthead } from '@/components/ui/ledger'
import { registryStandards } from '@/content/tool-ledger'

export default function MultiCurrencyPage() {
  const { user, isAuthenticated, isLoading: authLoading } = useAuthSession()
  const isVerified = user?.is_verified !== false

  return (
    <main id="main-content" className="min-h-screen bg-surface-page">
      <div className="page-container">
        {/* E2: shared page masthead (not a catalog tool, so no guide link) */}
        <PageMasthead
          compact
          className="mb-6"
          eyebrow="IAS 21 / ASC 830 Foreign Currency"
          title="Multi-Currency Conversion"
        >
          <p className="m-0 max-w-3xl text-base text-content-secondary">
            Upload an exchange-rate table or enter rates manually to convert foreign-currency trial
            balances into a single presentation currency &mdash; with ISO 4217 validation, cohort-aware
            staleness detection, and defense-in-depth rate validation.
          </p>
        </PageMasthead>

        {!authLoading && !isAuthenticated && (
          <GuestCTA description="Multi-Currency Conversion requires a verified account. Sign in or create an account to manage exchange rates." />
        )}

        {!authLoading && isAuthenticated && !isVerified && <UnverifiedCTA />}

        {isAuthenticated && isVerified && (
          <UpgradeGate toolName="currency_rates">
            <div className="max-w-3xl mx-auto">
              <CurrencyRatePanel defaultOpen />

              <div className="grid grid-cols-1 md:grid-cols-3 gap-6 mt-10">
                <div className="ledger-panel p-6">
                  <h3 className="font-serif text-content-primary text-sm mb-2">ISO 4217 Validation</h3>
                  <p className="font-sans text-content-secondary text-xs">
                    Every currency code is checked against the ISO 4217 registry before it reaches the
                    conversion engine &mdash; typos and retired codes are rejected at upload.
                  </p>
                </div>
                <div className="ledger-panel p-6">
                  <h3 className="font-serif text-content-primary text-sm mb-2">Staleness Detection</h3>
                  <p className="font-sans text-content-secondary text-xs">
                    Rates older than the configured threshold &mdash; or out of cohort with the newest rate
                    in the table &mdash; surface as <code className="font-mono">stale_rate</code> flags on
                    the affected accounts.
                  </p>
                </div>
                <div className="ledger-panel p-6">
                  <h3 className="font-serif text-content-primary text-sm mb-2">Session-Scoped Rates</h3>
                  <p className="font-sans text-content-secondary text-xs">
                    Rate tables are saved with your session for 2 hours so the next upload can use
                    them, then deleted within 30 minutes.
                  </p>
                </div>
              </div>

              <DisclaimerBox sourcesFor="currency_rates">
                Multi-Currency Conversion applies closing-rate translation to account balances and
                surfaces unconverted items &mdash; missing rates, unknown currencies, zero/negative
                rates, and stale cohort rates &mdash; for auditor review. Historical-rate and
                average-rate translation under <Citation code="IAS 21" /> and{' '}
                <Citation code="ASC 830" /> are not applied automatically; select an appropriate
                rate per the engagement&apos;s functional-currency determination.
              </DisclaimerBox>
              <CitationFooter standards={registryStandards('currency_rates')} />
            </div>
          </UpgradeGate>
        )}
      </div>
    </main>
  )
}
