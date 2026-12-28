'use client'

import { InventoryScoreCard, InventoryTestResultGrid, InventoryDataQualityBadge, FlaggedInventoryTable } from '@/components/inventoryTesting'
import { DisclaimerBox, Citation, CitationFooter } from '@/components/shared'
import { ProofSummaryBar, ProofPanel, extractInventoryProof } from '@/components/shared/proof'
import { BatteryInfoCards } from '@/components/shared/testing/BatteryInfoCards'
import { SingleFileTestingPage } from '@/components/shared/testing/SingleFileTestingPage'
import { useInventoryTesting } from '@/hooks/useInventoryTesting'
import { registryStandards, testCountFor } from '@/content/tool-ledger'

/**
 * Inventory Testing — Tool 11 (Sprint 119)
 *
 * IAS 2 / ISA 500 / ISA 540: inventory register anomaly indicators (no count attendance — ISA 501 not cited).
 * Upload an inventory register for automated testing — the battery declared in the registry
 * for inventory anomaly indicators across structural, statistical, and advanced tiers.
 *
 * Sprint 892 (17C): the page shell is shared (SingleFileTestingPage); this file holds what is
 * specific to the tool.
 */
export default function InventoryTestingPage() {
  const tool = useInventoryTesting()
  return (
    <SingleFileTestingPage
      toolName="inventory_testing"
      templates={[{ tool: 'inventory_testing' }]}
      tool={tool}
      hero={{
        badge: <>References IAS 2 · ASC 330 · ISA 540</>,
        title: <>Inventory Testing</>,
        subtitle: (
          <>
            Upload an inventory register for automated testing &mdash; {testCountFor('inventory_testing')}-test battery
            for inventory anomaly indicators per IAS 2.
          </>
        ),
      }}
      guestDescription="Inventory Testing requires a verified account. Sign in or create an account to analyze your inventory register."
      upload={{
        title: <>Upload Inventory Register</>,
        prompt: <>Drop your inventory register here or click to browse</>,
        iconClassName: 'w-8 h-8 text-content-tertiary',
        needs: 'quantity, unit cost or extended value, and an item ID or description',
      }}
      spinnerClassName="w-5 h-5 border-2 border-oatmeal-300 border-t-obsidian-800 rounded-full animate-spin"
      loadingText={name => <>Running {testCountFor('inventory_testing')}-test inventory battery on {name}...</>}
      exports={{
        memoEndpoint: '/export/inventory-memo',
        csvEndpoint: '/export/csv/inventory',
        memoFilename: 'InventoryTesting_Memo.pdf',
        csvFilename: 'InventoryTesting_Flagged.csv',
        defaultStem: 'inventory_testing',
      }}
      extraExportFields={result => ({
        // Sprint 1096: the run's methodology record, printed by the memo and the CSV.
        methodology: result.methodology ?? null,
      })}
      renderResult={result => (
        <>
          {/* Evidence Summary */}
          <ProofSummaryBar proof={extractInventoryProof(result)} />
          <ProofPanel proof={extractInventoryProof(result)} />

          {/* Score Card */}
          <InventoryScoreCard score={result.composite_score} />

          {/* Data Quality */}
          <InventoryDataQualityBadge quality={result.data_quality} />

          {/* Test Results Grid */}
          <div>
            <h2 className="type-tool-section mb-4">Test Results</h2>
            <InventoryTestResultGrid results={result.test_results} />
          </div>

          {/* Flagged Inventory Table */}
          <div>
            <h2 className="type-tool-section mb-4">Flagged Inventory Items</h2>
            <FlaggedInventoryTable results={result.test_results} />
          </div>

          <DisclaimerBox sourcesFor="inventory_testing">
            This automated inventory testing
            tool provides analytical procedures to assist professional auditors in evaluating inventory register
            anomaly indicators per <Citation code="IAS 2" /> and <Citation code="ISA 540" />. It analyses
            register data only and does not replace attendance at a physical inventory count.
            Results are not NRV adequacy conclusions or obsolescence determinations and should be interpreted
            in the context of the specific engagement. They are not a substitute for professional judgment or
            sufficient audit evidence per <Citation code="ISA 500" />.
          </DisclaimerBox>
          <CitationFooter standards={registryStandards('inventory_testing')} />
        </>
      )}
      infoCards={<BatteryInfoCards toolId="inventory_testing" />}
    />
  )
}
