'use client'

import { APScoreCard, APTestResultGrid, APDataQualityBadge, FlaggedPaymentTable } from '@/components/apTesting'
import { DisclaimerBox, CitationFooter, SavedSettingsNotice } from '@/components/shared'
import { ProofSummaryBar, ProofPanel, extractAPProof } from '@/components/shared/proof'
import { BatteryInfoCards } from '@/components/shared/testing/BatteryInfoCards'
import { SingleFileTestingPage } from '@/components/shared/testing/SingleFileTestingPage'
import { useAPTesting } from '@/hooks/useAPTesting'
import { registryStandards, testCountFor } from '@/content/tool-ledger'

/**
 * AP Payment Testing — Full Tool (Sprint 75)
 *
 * Standalone tool for automated AP payment analysis.
 * Upload → Process → Results. The test count and list come from the registry.
 *
 * Sprint 893 (17C): the page shell is shared (SingleFileTestingPage); this file holds what is
 * specific to the tool.
 */
export default function APTestingPage() {
  const tool = useAPTesting()
  return (
    <SingleFileTestingPage
      toolName="ap_testing"
      templates={[{ tool: 'ap_testing' }]}
      tool={tool}
      settingsToolKey="ap"
      hero={{
        badge: <>References ISA 240 · AS 2401 · ISA 500</>,
        title: <>AP Payment Testing</>,
        subtitle: (
          <>
            Upload an AP Payment Register for automated testing &mdash; {testCountFor('ap_testing')}-test battery
            for duplicate payments, vendor anomalies, and fraud indicators.
          </>
        ),
      }}
      guestDescription="AP Payment Testing requires a verified account. Sign in or create an account to analyze your payment data."
      upload={{
        title: <>Upload AP Payment Register</>,
        prompt: <>Drop your payment register here or click to browse</>,
        iconClassName: 'w-8 h-8 text-content-secondary',
        needs: 'vendor name, payment amount, payment date',
      }}
      spinnerClassName="w-5 h-5 border-2 border-oatmeal-300 border-t-obsidian-800 rounded-full animate-spin"
      loadingText={name => <>Running {testCountFor('ap_testing')}-test battery on {name}...</>}
      exports={{
        memoEndpoint: '/export/ap-testing-memo',
        csvEndpoint: '/export/csv/ap-testing',
        memoFilename: 'APTesting_Memo.pdf',
        csvFilename: 'APTesting_Flagged.csv',
        defaultStem: 'ap_testing',
      }}
      extraExportFields={result => ({
        // Sprint 836: the memo states which thresholds differed from the defaults.
        settings_applied: result.settings_applied ?? null,
        settings_ignored: result.settings_ignored ?? null,
        // Sprint 1091: the run's methodology record, printed by the memo and the CSV.
        methodology: result.methodology ?? null,
        // Sprint 886 (OUT-12): the memo's Duplicate Payment Recovery Summary.
        duplicate_payment_summary: result.duplicate_payment_summary ?? null,
      })}
      renderResult={result => (
        <>
          {/* Sprint 836: saved settings that changed a threshold, or were not applied */}
          <SavedSettingsNotice tool="ap" applied={result.settings_applied} ignored={result.settings_ignored} />

          {/* Evidence Summary */}
          <ProofSummaryBar proof={extractAPProof(result)} />
          <ProofPanel proof={extractAPProof(result)} />

          {/* Score Card */}
          <APScoreCard score={result.composite_score} />

          {/* Data Quality — full width */}
          <APDataQualityBadge quality={result.data_quality} />

          {/* Test Results Grid */}
          <div>
            <h2 className="type-tool-section mb-4">Test Results</h2>
            <APTestResultGrid results={result.test_results} />
          </div>

          {/* Flagged Payment Table */}
          <div>
            <h2 className="type-tool-section mb-4">Flagged Payments</h2>
            <FlaggedPaymentTable results={result.test_results} />
          </div>

          <DisclaimerBox sourcesFor="ap_testing">
            This automated AP payment testing
            tool provides analytical procedures to assist professional auditors. Results should be interpreted in
            the context of the specific engagement and are not a substitute for professional judgment. Duplicate
            detection and fraud indicator tests use standard thresholds that may require adjustment for specific
            industries or entity sizes.
          </DisclaimerBox>
          <CitationFooter standards={registryStandards('ap_testing')} />
        </>
      )}
      infoCards={<BatteryInfoCards toolId="ap_testing" tierLabels={{ advanced: 'Fraud Indicators' }} />}
    />
  )
}
