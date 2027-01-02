'use client'

import { useMappings } from '@/contexts/MappingContext'
import { KeyMetricsSection } from '@/components/analytics'
import { BenchmarkSection } from '@/components/benchmark'
import type { EngagementMetadata } from '@/components/diagnostic/EngagementDetailsPanel'
import { ClassificationQualitySection } from '@/components/diagnostics/ClassificationQualitySection'
import { DownloadReportButton } from '@/components/export'
import { FinancialStatementsPreview } from '@/components/financialStatements'
import { LeadSheetSection } from '@/components/leadSheet'
import { MappingToolbar } from '@/components/mapping'
import { RiskDashboard } from '@/components/risk'
import type { DisplayMode } from '@/components/sensitivity'
import { SensitivityToolbar } from '@/components/sensitivity'
import { FileReadingNotes } from '@/components/shared/FileReadingNotes'
import { AccrualCompletenessSection } from '@/components/trialBalance/AccrualCompletenessSection'
import { CurrencyConversionSection } from '@/components/trialBalance/CurrencyConversionSection'
import { ExpenseCategorySection } from '@/components/trialBalance/ExpenseCategorySection'
import { PopulationProfileSection } from '@/components/trialBalance/PopulationProfileSection'
import { LedgerTable } from '@/components/ui/ledger'
import type { TbShareKind } from '@/hooks/useTrialBalanceExports'
import type { BenchmarkComparisonResponse } from '@/hooks'
import type { AuditResult } from '@/types/diagnostic'
import type { ShareFormat } from '@/types/exportSharing'
import { AccountType } from '@/types/mapping'
import type { ApiDownloadResult } from '@/utils/downloadAdapter'
import { formatCurrency, formatNumber } from '@/utils/formatting'

interface AuditResultsPanelProps {
  result: AuditResult
  isRecalculating: boolean
  filename: string
  token: string | null
  /** Engagement Details for the PDF covers. */
  engagementMetadata?: EngagementMetadata | null
  materialityThreshold: number
  setMaterialityThreshold: (v: number) => void
  displayMode: DisplayMode
  onDisplayModeChange: (mode: DisplayMode) => void
  selectedIndustry: string
  availableIndustries: string[]
  comparisonResults: BenchmarkComparisonResponse | null
  isLoadingComparison: boolean
  onIndustryChange: (industry: string) => Promise<void>
  onRerunAudit: (overrides?: Record<string, string>) => void
  /** Account types changed since the run on screen; the page then asks for a re-run. */
  typeChangesPending?: boolean
  onReset: () => void
  onExportPopulationProfilePDF?: () => void
  onExportPopulationProfileCSV?: () => void
  onExportExpenseCategoryPDF?: () => void
  onExportExpenseCategoryCSV?: () => void
  onExportAccrualCompletenessPDF?: () => void
  onExportAccrualCompletenessCSV?: () => void
  /** Runs a TB export for the Share link controls (Professional+). */
  shareTbExport?: (kind: TbShareKind, format: ShareFormat) => Promise<ApiDownloadResult>
}

export function AuditResultsPanel({
  result,
  isRecalculating,
  filename,
  token,
  engagementMetadata = null,
  materialityThreshold,
  setMaterialityThreshold,
  displayMode,
  onDisplayModeChange,
  selectedIndustry,
  availableIndustries,
  comparisonResults,
  isLoadingComparison,
  onIndustryChange,
  onRerunAudit,
  typeChangesPending = false,
  onReset,
  onExportPopulationProfilePDF,
  onExportPopulationProfileCSV,
  onExportExpenseCategoryPDF,
  onExportExpenseCategoryCSV,
  onExportAccrualCompletenessPDF,
  onExportAccrualCompletenessCSV,
  shareTbExport,
}: AuditResultsPanelProps) {
  const mappingContext = useMappings()
  // The pipeline drops a TOTAL row equal to the column sums
  // and reports it in data_quality; show it so the row count and totals reconcile.
  const totalsRowsExcluded = Number(result.data_quality?.totals_rows_excluded ?? 0) || 0
  const rawLabels = result.data_quality?.totals_row_labels
  const totalsRowLabels = Array.isArray(rawLabels) ? rawLabels.filter((l): l is string => typeof l === 'string') : []

  return (
    <div className="space-y-4 transition-opacity">
      {isRecalculating && (
        <div className="space-y-4">
          <div className="flex items-center justify-center gap-2 border-y border-obsidian-800 px-4 py-2">
            <div className="w-4 h-4 border-2 border-oatmeal-300 border-t-obsidian-800 rounded-full animate-spin"></div>
            <span className="text-content-primary text-sm font-sans font-bold">Recalculating with the new settings...</span>
          </div>
          <div className="flex flex-col items-center">
            <div className="w-16 h-16 rounded-full bg-oatmeal-200 animate-pulse relative overflow-hidden">
              <div className="absolute inset-0 -translate-x-full animate-[shimmer_1.5s_infinite] bg-gradient-to-r from-transparent via-oatmeal-100 to-transparent" />
            </div>
            <div className="w-24 h-6 mt-3 rounded-sm bg-oatmeal-200 animate-pulse relative overflow-hidden">
              <div className="absolute inset-0 -translate-x-full animate-[shimmer_1.5s_infinite] bg-gradient-to-r from-transparent via-oatmeal-100 to-transparent" />
            </div>
          </div>
          <div className="border-y border-oatmeal-300 py-4 max-w-sm mx-auto">
            <div className="space-y-3">
              {[1, 2, 3, 4].map((i) => (
                <div key={i} className="flex justify-between">
                  <div className="w-24 h-4 rounded-sm bg-oatmeal-200 animate-pulse relative overflow-hidden">
                    <div className="absolute inset-0 -translate-x-full animate-[shimmer_1.5s_infinite] bg-gradient-to-r from-transparent via-oatmeal-100 to-transparent" />
                  </div>
                  <div className="w-20 h-4 rounded-sm bg-oatmeal-200 animate-pulse relative overflow-hidden">
                    <div className="absolute inset-0 -translate-x-full animate-[shimmer_1.5s_infinite] bg-gradient-to-r from-transparent via-oatmeal-100 to-transparent" />
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      <div className={isRecalculating ? 'hidden' : ''}>
        <FileReadingNotes notes={result.data_quality?.reading_notes} className="mb-4" />
        {/* The status over a ruled totals table —
            Difference is the total line, with a single rule above and a double underline. */}
        <div className="border-t-4 border-obsidian-800 pt-4 grid grid-cols-1 md:grid-cols-[minmax(0,1fr)_minmax(0,26rem)] gap-x-10 gap-y-4 items-start">
          <div className="flex items-center gap-3">
            {result.balanced ? (
              <>
                <svg aria-hidden="true" className="w-8 h-8 text-sage-700 flex-none" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2.4} d="M5 13l4 4L19 7" />
                </svg>
                <p className="m-0 text-sage-700 text-[28px] leading-tight font-serif font-bold">Balanced</p>
              </>
            ) : (
              <>
                <svg aria-hidden="true" className="w-8 h-8 text-clay-700 flex-none" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 9v2m0 4h.01m-6.938 4h13.856c1.54 0 2.502-1.667 1.732-3L13.732 4c-.77-1.333-2.694-1.333-3.464 0L3.34 16c-.77 1.333.192 3 1.732 3z" />
                </svg>
                <p className="m-0 text-clay-700 text-[28px] leading-tight font-serif font-bold">Out of Balance</p>
              </>
            )}
          </div>

          <div className="text-left">
            <LedgerTable aria-label="Trial balance totals">
              <tbody>
                <tr>
                  <td className="text-content-secondary">Total Debits:</td>
                  <td className="ledger-num">{formatCurrency(result.total_debits)}</td>
                </tr>
                <tr>
                  <td className="text-content-secondary">Total Credits:</td>
                  <td className="ledger-num">{formatCurrency(result.total_credits)}</td>
                </tr>
              </tbody>
              <tfoot>
                <tr>
                  <td>Difference:</td>
                  <td className={`ledger-num ${result.difference === 0 ? 'text-sage-700' : 'text-clay-700'}`}>
                    {formatCurrency(result.difference)}
                  </td>
                </tr>
              </tfoot>
            </LedgerTable>
            <div className="flex justify-between text-sm font-sans pt-2.5">
              <span className="text-content-secondary">Rows Analyzed:</span>
              <span className="text-content-primary text-right font-mono">{formatNumber(result.row_count)}</span>
            </div>
            {totalsRowsExcluded > 0 && (
              <p className="mt-3 pt-3 border-t border-oatmeal-300 text-xs font-sans text-content-secondary" data-testid="totals-rows-excluded">
                {totalsRowsExcluded === 1 ? '1 summary row' : `${formatNumber(totalsRowsExcluded)} summary rows`}
                {totalsRowLabels.length > 0 && ` (${totalsRowLabels.map(l => `“${l}”`).join(', ')})`}
                {' '}left out of the totals: {totalsRowsExcluded === 1 ? 'it equals' : 'each equals'} the sum of the account rows.
              </p>
            )}
          </div>
        </div>

        {/* The report download sits right under the totals, as on the testing
            tools, instead of below the lead sheets and the financial statements preview. */}
        <div className="mt-5 text-left" data-testid="tb-report-download">
          <DownloadReportButton
            auditResult={result}
            filename={filename}
            disabled={isRecalculating}
            token={token}
            engagementMetadata={engagementMetadata}
          />
        </div>

        {(result.material_count > 0 || result.immaterial_count > 0) && (
          <div className="mt-6">
            <MappingToolbar
              disabled={isRecalculating}
              onRerunAudit={onRerunAudit}
            />
          </div>
        )}

        {typeChangesPending && (
          <div role="status" className="mt-4 flex flex-wrap items-center justify-between gap-3 border-l-4 border-clay-700 bg-oatmeal-100 px-4 py-3">
            <p className="m-0 text-sm font-sans text-content-primary">
              You changed account types after this run. The results and exports still use the earlier types.
            </p>
            <button type="button" onClick={() => onRerunAudit()} disabled={isRecalculating} className="ledger-link text-sm">
              Re-run with the new types
            </button>
          </div>
        )}

        <div className="mt-4">
          <SensitivityToolbar
            threshold={materialityThreshold}
            displayMode={displayMode}
            onThresholdChange={setMaterialityThreshold}
            onDisplayModeChange={onDisplayModeChange}
            disabled={isRecalculating}
          />
        </div>

        {(result.material_count > 0 || result.immaterial_count > 0 || (result.informational_count ?? 0) > 0) && (
          <div className="mt-4">
            <RiskDashboard
              anomalies={result.abnormal_balances}
              riskSummary={result.risk_summary}
              materialityThreshold={result.materiality_threshold}
              disabled={isRecalculating}
              displayMode={displayMode}
              getMappingForAccount={(accountName) => {
                const mapping = mappingContext.mappings.get(accountName)
                const anomaly = result.abnormal_balances.find(a => a.account === accountName)
                return {
                  currentType: mapping?.overrideType || (anomaly?.category as AccountType) || 'unknown',
                  isManual: mapping?.isManual || false,
                }
              }}
              onTypeChange={(accountName, type, detectedType) => {
                mappingContext.setAccountType(accountName, type, detectedType)
              }}
            />
          </div>
        )}

        {result.classification_quality && (
          <div className="mt-4">
            <ClassificationQualitySection data={result.classification_quality} />
          </div>
        )}

        {result.population_profile && (
          <div className="mt-4">
            <PopulationProfileSection
              data={result.population_profile}
              onExportPDF={onExportPopulationProfilePDF}
              onExportCSV={onExportPopulationProfileCSV}
              shareExport={shareTbExport ? format => shareTbExport('population_profile', format) : undefined}
            />
          </div>
        )}

        {result.expense_category_analytics && (
          <div className="mt-4">
            <ExpenseCategorySection
              data={result.expense_category_analytics}
              onExportPDF={onExportExpenseCategoryPDF}
              onExportCSV={onExportExpenseCategoryCSV}
              shareExport={shareTbExport ? format => shareTbExport('expense_category', format) : undefined}
            />
          </div>
        )}

        {result.accrual_completeness && result.accrual_completeness.accrual_account_count > 0 && (
          <div className="mt-4">
            <AccrualCompletenessSection
              data={result.accrual_completeness}
              onExportPDF={onExportAccrualCompletenessPDF}
              onExportCSV={onExportAccrualCompletenessCSV}
              shareExport={shareTbExport ? format => shareTbExport('accrual_completeness', format) : undefined}
            />
          </div>
        )}

        {result.analytics && (
          <div className="mt-6">
            <KeyMetricsSection
              analytics={result.analytics}
              disabled={isRecalculating}
            />
          </div>
        )}

        {result.analytics && availableIndustries.length > 0 && (
          <div className="mt-8 border-t-4 border-obsidian-800 pt-4">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 mb-4">
              <div>
                <h4 className="font-serif text-xl font-bold text-content-primary mb-1">
                  Industry Benchmark Comparison
                </h4>
                <p className="text-xs text-content-secondary">
                  Compare your ratios against industry benchmarks
                </p>
              </div>
              <select
                value={selectedIndustry}
                onChange={(e) => onIndustryChange(e.target.value)}
                disabled={isRecalculating || isLoadingComparison}
                className="
                  px-3 py-2 rounded-xs text-sm font-sans
                  bg-surface-input border border-oatmeal-400 text-content-primary
                  focus:outline-hidden focus:ring-2 focus:ring-sage-700/40 focus:border-obsidian-800
                  disabled:opacity-50 disabled:cursor-not-allowed
                "
              >
                <option value="">Select an industry...</option>
                {availableIndustries.map((industry) => (
                  <option key={industry} value={industry}>
                    {industry.split('_').map(w => w.charAt(0).toUpperCase() + w.slice(1)).join(' ')}
                  </option>
                ))}
              </select>
            </div>

            {selectedIndustry && (
              <BenchmarkSection
                data={comparisonResults}
                isLoading={isLoadingComparison}
                industryDisplay={selectedIndustry.split('_').map(w => w.charAt(0).toUpperCase() + w.slice(1)).join(' ')}
                disabled={isRecalculating}
              />
            )}
          </div>
        )}

        {result.lead_sheet_grouping && (
          <LeadSheetSection
            data={result.lead_sheet_grouping}
            disabled={isRecalculating}
          />
        )}

        {result.currency_conversion && <CurrencyConversionSection data={result.currency_conversion} />}

        {result.lead_sheet_grouping && (
          <FinancialStatementsPreview
            leadSheetGrouping={result.lead_sheet_grouping}
            filename={filename}
            token={token}
            engagementMetadata={engagementMetadata}
            methodology={result.methodology}
            disabled={isRecalculating}
          />
        )}

        {/* Disclaimer */}
        <div className="border-t border-obsidian-800 pt-3 mt-8 text-left">
          <p className="font-sans text-xs text-content-secondary leading-relaxed">
            <span className="text-content-secondary font-medium">Disclaimer:</span> This automated trial balance
            diagnostic tool provides analytical procedures to assist professional auditors. Results should be
            interpreted in the context of the specific engagement and are not a substitute for professional
            judgment or sufficient audit evidence per ISA 500.
          </p>
        </div>

        <button
          onClick={onReset}
          className="ledger-link text-sm mt-3"
          disabled={isRecalculating}
        >
          Upload another file
        </button>
      </div>
    </div>
  )
}
