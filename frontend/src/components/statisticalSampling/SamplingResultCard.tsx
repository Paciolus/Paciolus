'use client'

import { motion } from 'framer-motion'
import { FileReadingNotes } from '@/components/shared/FileReadingNotes'
import type { EvaluatedStratum, SamplingEvaluationResult } from '@/types/statisticalSampling'
import { SAMPLING_CONCLUSION_COLORS, SAMPLING_CONCLUSION_BG } from '@/types/statisticalSampling'

interface SamplingResultCardProps {
  result: SamplingEvaluationResult
  onExportMemo: () => void
  exporting: boolean
}

const money = (value: number) =>
  `$${value.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`

const STRATA_COLUMNS: { label: string; value: (row: EvaluatedStratum) => string }[] = [
  { label: 'Population', value: row => money(row.population_value) },
  { label: 'Items tested', value: row => row.items_evaluated.toLocaleString() },
  { label: 'Value tested', value: row => money(row.sample_value) },
  { label: 'Over found', value: row => money(row.overstatement_found) },
  { label: 'Under found', value: row => money(row.understatement_found) },
  { label: 'Over projected', value: row => money(row.overstatement_projected) },
  { label: 'Under projected', value: row => money(row.understatement_projected) },
]

export function SamplingResultCard({ result, onExportMemo, exporting }: SamplingResultCardProps) {
  const conclusionColor = SAMPLING_CONCLUSION_COLORS[result.conclusion]
  const conclusionBg = SAMPLING_CONCLUSION_BG[result.conclusion]
  const underUel = result.understatement_upper_error_limit
  const hasUnderBound = typeof underUel === 'number'
  const strata = result.strata ?? []

  return (
    <motion.div
      initial={{ opacity: 0, y: 12 }}
      animate={{ opacity: 1, y: 0 }}
      className="space-y-6"
    >
      {/* Conclusion Banner */}
      <div className={`rounded-xs border p-6 text-center ${conclusionBg}`}>
        <h3 className={`font-serif text-2xl font-bold ${conclusionColor}`}>
          {/* The memo's wording: a comparison, not a verdict on the population. */}
          {result.conclusion === 'pass' ? 'UEL ≤ TM' : 'UEL > TM'}
        </h3>
        <p className="font-sans text-sm text-content-secondary mt-2 max-w-2xl mx-auto">
          {result.conclusion_detail}
        </p>
      </div>

      <FileReadingNotes notes={result.reading_notes} />

      {/* Metrics Grid */}
      <div className="ledger-panel rounded-xs p-6">
        <div className="flex items-center justify-between mb-4">
          <h3 className="font-serif text-lg text-content-primary">Evaluation Summary</h3>
          <button
            onClick={onExportMemo}
            disabled={exporting}
            className="btn-secondary text-xs px-3 py-1.5"
          >
            {exporting ? 'Exporting...' : 'Export Memo'}
          </button>
        </div>
        <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
          <MetricCard label="Errors Found" value={result.errors_found.toString()} highlight={result.errors_found > 0} />
          <MetricCard label="Total Misstatement" value={`$${result.total_misstatement.toLocaleString(undefined, { minimumFractionDigits: 2 })}`} />
          <MetricCard label="Projected Misstatement" value={`$${result.projected_misstatement.toLocaleString(undefined, { minimumFractionDigits: 2 })}`} />
          <MetricCard label="Basic Precision" value={`$${result.basic_precision.toLocaleString(undefined, { minimumFractionDigits: 2 })}`} />
          {result.incremental_allowance > 0 && (
            <MetricCard label="Incremental Allowance" value={`$${result.incremental_allowance.toLocaleString(undefined, { minimumFractionDigits: 2 })}`} />
          )}
          {/* Overstatement and understatement bounds are evaluated separately and never netted;
              each is compared with TM. */}
          <MetricCard
            label={hasUnderBound ? 'Upper Error Limit (Over)' : 'Upper Error Limit'}
            value={`$${result.upper_error_limit.toLocaleString(undefined, { minimumFractionDigits: 2 })}`}
            highlight={hasUnderBound ? result.upper_error_limit > result.tolerable_misstatement : result.conclusion === 'fail'}
          />
          {hasUnderBound && (
            <MetricCard
              label="Upper Error Limit (Under)"
              value={`$${underUel.toLocaleString(undefined, { minimumFractionDigits: 2 })}`}
              highlight={underUel > result.tolerable_misstatement}
            />
          )}
          <MetricCard label="Tolerable Misstatement" value={`$${result.tolerable_misstatement.toLocaleString(undefined, { minimumFractionDigits: 2 })}`} />
          <MetricCard label="Confidence" value={`${(result.confidence_level * 100).toFixed(0)}%`} />
        </div>
      </div>

      {result.missing_audited_warning && (
        <p role="status" className="rounded-xs border border-clay-500/30 bg-clay-500/10 p-4 font-sans text-sm text-theme-error-text">
          {result.missing_audited_warning}
        </p>
      )}

      {strata.length > 0 && (
        <div className="ledger-panel rounded-xs p-6">
          <h3 className="font-serif text-lg text-content-primary mb-4">Results by Stratum</h3>
          <div className="overflow-x-auto">
            <table className="w-full text-sm" aria-label="Results by stratum">
              <thead>
                <tr className="border-b border-theme bg-surface-elevated">
                  <th scope="col" className="text-left py-2 font-sans text-content-secondary font-medium">Stratum</th>
                  {STRATA_COLUMNS.map(column => (
                    <th key={column.label} scope="col" className="text-right py-2 pl-3 font-sans text-content-secondary font-medium">{column.label}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {strata.map(row => (
                  <tr key={row.stratum} className="border-b border-theme/30">
                    <th scope="row" className="text-left py-1.5 font-sans font-normal text-content-primary text-xs">
                      {row.stratum === 'high_value' ? 'High value (all tested)' : 'Remainder (sampled)'}
                    </th>
                    {STRATA_COLUMNS.map(column => (
                      <td key={column.label} className="py-1.5 pl-3 font-mono text-content-primary text-xs text-right">{column.value(row)}</td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="font-sans text-xs text-content-tertiary mt-3">
            Threshold <span className="font-mono">{money(result.stratification_threshold ?? 0)}</span>. High-value items were all
            tested, so their misstatements are added as found. Only the sampled items are projected, to the value of the remainder.
          </p>
        </div>
      )}

      {/* Error Details */}
      {result.errors.length > 0 && (
        <div className="ledger-panel rounded-xs p-6">
          <h3 className="font-serif text-lg text-content-primary mb-4">Error Details</h3>
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-theme bg-surface-elevated sticky top-0">
                  <th className="text-left py-2 font-sans text-content-secondary font-medium">#</th>
                  <th className="text-left py-2 font-sans text-content-secondary font-medium">Item ID</th>
                  <th className="text-right py-2 font-sans text-content-secondary font-medium">Recorded</th>
                  <th className="text-right py-2 font-sans text-content-secondary font-medium">Audited</th>
                  <th className="text-right py-2 font-sans text-content-secondary font-medium">Misstatement</th>
                  <th className="text-right py-2 font-sans text-content-secondary font-medium">Tainting</th>
                </tr>
              </thead>
              <tbody>
                {result.errors.map((err, i) => (
                  <tr key={i} className="border-b border-theme/30 even:bg-oatmeal-50/50">
                    <td className="py-1.5 font-mono text-content-tertiary text-xs">{i + 1}</td>
                    <td className="py-1.5 font-mono text-content-primary text-xs">{err.item_id}</td>
                    <td className="py-1.5 font-mono text-content-primary text-xs text-right">
                      ${err.recorded_amount.toLocaleString(undefined, { minimumFractionDigits: 2 })}
                    </td>
                    <td className="py-1.5 font-mono text-content-primary text-xs text-right">
                      ${err.audited_amount.toLocaleString(undefined, { minimumFractionDigits: 2 })}
                    </td>
                    <td className="py-1.5 font-mono text-theme-error-text text-xs text-right">
                      ${err.misstatement.toLocaleString(undefined, { minimumFractionDigits: 2 })}
                    </td>
                    <td className="py-1.5 font-mono text-content-secondary text-xs text-right">
                      {(err.tainting * 100).toFixed(1)}%
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </motion.div>
  )
}

function MetricCard({ label, value, highlight = false }: { label: string; value: string; highlight?: boolean }) {
  return (
    <div className={`card-inset p-3 border-l-4 ${highlight ? 'border-l-clay-500' : 'border-l-oatmeal-300'}`}>
      <p className="font-sans text-xs text-content-tertiary mb-1">{label}</p>
      <p className={`font-mono text-sm font-medium text-right ${highlight ? 'text-theme-error-text' : 'text-content-primary'}`}>
        {value}
      </p>
    </div>
  )
}
