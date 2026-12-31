'use client'

/**
 * Depreciation Calculator
 *
 * Form-input only — nothing is uploaded. Generates book and MACRS tax
 * depreciation schedules with a book/tax timing reconciliation.
 */

import { useState, useCallback, useMemo } from 'react'
import { useAuthSession } from '@/contexts/AuthSessionContext'
import { DisclaimerBox } from '@/components/shared/DisclaimerBox'
import { PrimaryActionButton } from '@/components/shared/PrimaryActionButton'
import { Reveal } from '@/components/ui/Reveal'
import { useResultInputs } from '@/hooks/useResultInputs'
import { apiDownload, apiPost, downloadBlob } from '@/utils/apiClient'

type BookMethod = 'straight_line' | 'declining_balance' | 'sum_of_years_digits' | 'units_of_production'
type MacrsSystem = '' | 'gds_200db' | 'gds_150db'
type MacrsConvention = 'half_year' | 'mid_quarter'

/**
 * Property classes each MACRS system can actually be computed for.
 *
 * The backend rejects combinations of system, class and convention it has no published table for,
 * so this form must not offer them. The lists below mirror
 * `backend/depreciation_engine.py::_macrs_percentages`; adding a table there is what unlocks an
 * option here.
 */
const MACRS_CLASSES: Record<Exclude<MacrsSystem, ''>, { value: string; label: string }[]> = {
  gds_200db: [
    { value: '3', label: '3-year (rents, tractors)' },
    { value: '5', label: '5-year (computers, autos)' },
    { value: '7', label: '7-year (office furniture)' },
    { value: '10', label: '10-year (vessels, fruit trees)' },
  ],
  gds_150db: [
    { value: '15', label: '15-year (land improvements)' },
    { value: '20', label: '20-year (farm buildings)' },
  ],
}

interface YearEntry {
  year_index: number
  calendar_year: number | null
  beginning_book_value: string
  depreciation: string
  accumulated_depreciation: string
  ending_book_value: string
}

interface ComparisonEntry {
  year_index: number
  book_depreciation: string
  tax_depreciation: string
  timing_difference: string
  deferred_tax_change: string
  cumulative_deferred_tax: string
}

interface DepreciationResponse {
  inputs: Record<string, unknown>
  book_schedule: YearEntry[]
  tax_schedule: YearEntry[]
  book_tax_comparison: ComparisonEntry[]
  total_book_depreciation: string
  total_tax_depreciation: string
  cumulative_deferred_tax: string
}

const formatCurrency = (raw: string) => {
  const num = Number(raw)
  if (Number.isNaN(num)) return raw
  return num.toLocaleString('en-US', {
    style: 'currency',
    currency: 'USD',
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  })
}

export default function DepreciationPage() {
  const { token } = useAuthSession()
  const [assetName, setAssetName] = useState('Office Equipment')
  const [cost, setCost] = useState('10000')
  const [salvageValue, setSalvageValue] = useState('0')
  const [usefulLifeYears, setUsefulLifeYears] = useState('5')
  const [placedInServiceYear, setPlacedInServiceYear] = useState(String(new Date().getFullYear()))
  const [placedInServiceQuarter, setPlacedInServiceQuarter] = useState<1 | 2 | 3 | 4>(1)
  const [bookMethod, setBookMethod] = useState<BookMethod>('straight_line')
  const [dbFactor, setDbFactor] = useState('2')
  const [macrsSystem, setMacrsSystem] = useState<MacrsSystem>('gds_200db')
  const [macrsPropertyClass, setMacrsPropertyClass] = useState('5')
  const [macrsConvention, setMacrsConvention] = useState<MacrsConvention>('half_year')
  const [taxRatePct, setTaxRatePct] = useState('21')
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [result, setResult] = useState<DepreciationResponse | null>(null)
  const { remember, forExport } = useResultInputs<ReturnType<typeof buildPayload>>()

  /**
   * Keep the three MACRS selects mutually consistent.
   *
   * The backend rejects combinations it has no table for, so
   * the form must never be able to assemble one. Switching system resets the
   * class to that system's first valid option; mid-quarter is only reachable
   * for 200% DB 5-year property and resets otherwise.
   */
  const handleMacrsSystemChange = useCallback((next: MacrsSystem) => {
    setMacrsSystem(next)
    if (next === '') return
    const classes = MACRS_CLASSES[next]
    const first = classes[0]
    // `noUncheckedIndexedAccess` is on, and a system with no classes would be
    // a configuration error rather than a runtime state worth rendering.
    if (!first) return
    const stillValid = classes.some((c) => c.value === macrsPropertyClass)
    const nextClass = stillValid ? macrsPropertyClass : first.value
    setMacrsPropertyClass(nextClass)
    if (!(next === 'gds_200db' && nextClass === '5')) setMacrsConvention('half_year')
  }, [macrsPropertyClass])

  const handleMacrsClassChange = useCallback((next: string) => {
    setMacrsPropertyClass(next)
    if (!(macrsSystem === 'gds_200db' && next === '5')) setMacrsConvention('half_year')
  }, [macrsSystem])

  const buildPayload = useCallback(() => {
    return {
      asset_name: assetName.trim(),
      cost: cost.trim(),
      salvage_value: salvageValue.trim() || '0',
      useful_life_years: Number(usefulLifeYears),
      placed_in_service_year: placedInServiceYear ? Number(placedInServiceYear) : null,
      placed_in_service_quarter: placedInServiceQuarter,
      placed_in_service_month: 1,
      book_method: bookMethod,
      db_factor: dbFactor || '2',
      units_total: null,
      units_per_year: [],
      macrs_system: macrsSystem || null,
      macrs_property_class: macrsSystem ? Number(macrsPropertyClass) : null,
      macrs_convention: macrsConvention,
      tax_rate: (Number(taxRatePct) / 100).toString(),
    }
  }, [
    assetName,
    cost,
    salvageValue,
    usefulLifeYears,
    placedInServiceYear,
    placedInServiceQuarter,
    bookMethod,
    dbFactor,
    macrsSystem,
    macrsPropertyClass,
    macrsConvention,
    taxRatePct,
  ])

  const onSubmit = useCallback(
    async (event: React.FormEvent) => {
      event.preventDefault()
      setSubmitting(true)
      setError(null)
      setResult(null)
      remember(null)
      const payload = buildPayload()
      try {
        const response = await apiPost<DepreciationResponse>('/audit/depreciation', token, payload)
        if (response.ok && response.data) {
          setResult(response.data)
          remember(payload)
        } else {
          setError(response.error || 'Calculation failed')
        }
      } catch (err) {
        setError(err instanceof Error ? err.message : 'Failed to compute schedule.')
      } finally {
        setSubmitting(false)
      }
    },
    [buildPayload, remember, token]
  )

  const onDownloadCsv = useCallback(async () => {
    if (!token) return
    const payload = forExport(buildPayload())
    try {
      const result = await apiDownload(
        '/audit/depreciation/export.csv',
        token,
        { method: 'POST', body: payload },
      )
      if (!result.ok || !result.blob) {
        throw new Error(result.error ?? 'Failed to download CSV.')
      }
      const filename = result.filename ?? `depreciation_${payload.asset_name.replace(/\W+/g, '_')}.csv`
      downloadBlob(result.blob, filename)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to download CSV.')
    }
  }, [buildPayload, forExport, token])

  const summaryCards = useMemo(() => {
    if (!result) return null
    return (
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4 mb-6">
        <div className="rounded-lg border border-obsidian-200 bg-oatmeal-50 p-4">
          <div className="text-xs font-sans text-obsidian-600 uppercase tracking-wide">Total Book Depreciation</div>
          <div className="font-mono text-2xl text-obsidian-900 mt-1">{formatCurrency(result.total_book_depreciation)}</div>
        </div>
        <div className="rounded-lg border border-obsidian-200 bg-oatmeal-50 p-4">
          <div className="text-xs font-sans text-obsidian-600 uppercase tracking-wide">Total Tax (MACRS) Depreciation</div>
          <div className="font-mono text-2xl text-obsidian-900 mt-1">
            {result.tax_schedule.length ? formatCurrency(result.total_tax_depreciation) : '—'}
          </div>
        </div>
        <div className="rounded-lg border border-obsidian-200 bg-oatmeal-50 p-4">
          <div className="text-xs font-sans text-obsidian-600 uppercase tracking-wide">Cumulative Deferred Tax</div>
          <div className="font-mono text-2xl text-obsidian-900 mt-1">
            {result.book_tax_comparison.length ? formatCurrency(result.cumulative_deferred_tax) : '—'}
          </div>
        </div>
      </div>
    )
  }, [result])

  return (
    <div className="min-h-screen bg-oatmeal-100">
      <div className="max-w-6xl mx-auto px-6 py-10">
        <Reveal>
          <h1 className="font-serif text-4xl text-obsidian-900 mb-2">Depreciation Calculator</h1>
          <p className="font-sans text-obsidian-700 mb-8">
            Book methods (straight-line, declining balance, SYD, units of production) and MACRS tax depreciation
            with a book-vs-tax timing reconciliation. Form input — nothing is uploaded.
          </p>
        </Reveal>

        <form onSubmit={onSubmit} className="bg-white rounded-lg border border-obsidian-200 p-6 mb-8 shadow-sm">
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            <label className="block">
              <span className="block text-xs font-sans text-obsidian-700 uppercase tracking-wide mb-1">Asset Name</span>
              <input
                type="text"
                value={assetName}
                onChange={(e) => setAssetName(e.target.value)}
                className="w-full border border-obsidian-300 rounded px-3 py-2 font-sans"
                required
              />
            </label>
            <label className="block">
              <span className="block text-xs font-sans text-obsidian-700 uppercase tracking-wide mb-1">Cost ($)</span>
              <input
                type="number"
                step="0.01"
                value={cost}
                onChange={(e) => setCost(e.target.value)}
                className="w-full border border-obsidian-300 rounded px-3 py-2 font-mono"
                required
              />
            </label>
            <label className="block">
              <span className="block text-xs font-sans text-obsidian-700 uppercase tracking-wide mb-1">Salvage Value ($)</span>
              <input
                type="number"
                step="0.01"
                value={salvageValue}
                onChange={(e) => setSalvageValue(e.target.value)}
                className="w-full border border-obsidian-300 rounded px-3 py-2 font-mono"
              />
            </label>
            <label className="block">
              <span className="block text-xs font-sans text-obsidian-700 uppercase tracking-wide mb-1">Useful Life (years)</span>
              <input
                type="number"
                min="1"
                max="50"
                value={usefulLifeYears}
                onChange={(e) => setUsefulLifeYears(e.target.value)}
                className="w-full border border-obsidian-300 rounded px-3 py-2 font-mono"
                required
              />
            </label>
            <label className="block">
              <span className="block text-xs font-sans text-obsidian-700 uppercase tracking-wide mb-1">Placed-in-Service Year</span>
              <input
                type="number"
                min="1900"
                max="2100"
                value={placedInServiceYear}
                onChange={(e) => setPlacedInServiceYear(e.target.value)}
                className="w-full border border-obsidian-300 rounded px-3 py-2 font-mono"
              />
            </label>
            <label className="block">
              <span className="block text-xs font-sans text-obsidian-700 uppercase tracking-wide mb-1">Quarter (mid-quarter)</span>
              <select
                value={placedInServiceQuarter}
                onChange={(e) => setPlacedInServiceQuarter(Number(e.target.value) as 1 | 2 | 3 | 4)}
                className="w-full border border-obsidian-300 rounded px-3 py-2 font-sans"
              >
                <option value={1}>Q1</option>
                <option value={2}>Q2</option>
                <option value={3}>Q3</option>
                <option value={4}>Q4</option>
              </select>
            </label>

            <label className="block">
              <span className="block text-xs font-sans text-obsidian-700 uppercase tracking-wide mb-1">Book Method</span>
              <select
                value={bookMethod}
                onChange={(e) => setBookMethod(e.target.value as BookMethod)}
                className="w-full border border-obsidian-300 rounded px-3 py-2 font-sans"
              >
                <option value="straight_line">Straight-Line</option>
                <option value="declining_balance">Declining Balance</option>
                <option value="sum_of_years_digits">Sum-of-Years-Digits</option>
              </select>
            </label>
            {bookMethod === 'declining_balance' && (
              <label className="block">
                <span className="block text-xs font-sans text-obsidian-700 uppercase tracking-wide mb-1">DB Factor (e.g. 2 = DDB)</span>
                <input
                  type="number"
                  step="0.1"
                  value={dbFactor}
                  onChange={(e) => setDbFactor(e.target.value)}
                  className="w-full border border-obsidian-300 rounded px-3 py-2 font-mono"
                />
              </label>
            )}

            <label className="block">
              <span className="block text-xs font-sans text-obsidian-700 uppercase tracking-wide mb-1">MACRS System</span>
              <select
                value={macrsSystem}
                onChange={(e) => handleMacrsSystemChange(e.target.value as MacrsSystem)}
                className="w-full border border-obsidian-300 rounded px-3 py-2 font-sans"
              >
                <option value="">No MACRS (book only)</option>
                <option value="gds_200db">GDS 200% DB (3, 5, 7, 10-year)</option>
                <option value="gds_150db">GDS 150% DB (15, 20-year)</option>
              </select>
              <span className="block mt-1 text-xs font-sans text-obsidian-600">
                The GDS straight-line election and the mid-month convention for real property
                are not available — see the note below the schedule.
              </span>
            </label>
            {macrsSystem && (
              <>
                <label className="block">
                  <span className="block text-xs font-sans text-obsidian-700 uppercase tracking-wide mb-1">MACRS Property Class</span>
                  <select
                    value={macrsPropertyClass}
                    onChange={(e) => handleMacrsClassChange(e.target.value)}
                    className="w-full border border-obsidian-300 rounded px-3 py-2 font-sans"
                  >
                    {MACRS_CLASSES[macrsSystem].map((opt) => (
                      <option key={opt.value} value={opt.value}>{opt.label}</option>
                    ))}
                  </select>
                </label>
                <label className="block">
                  <span className="block text-xs font-sans text-obsidian-700 uppercase tracking-wide mb-1">MACRS Convention</span>
                  <select
                    value={macrsConvention}
                    onChange={(e) => setMacrsConvention(e.target.value as MacrsConvention)}
                    className="w-full border border-obsidian-300 rounded px-3 py-2 font-sans"
                  >
                    <option value="half_year">Half-Year</option>
                    {macrsSystem === 'gds_200db' && macrsPropertyClass === '5' && (
                      <option value="mid_quarter">Mid-Quarter (5-yr only)</option>
                    )}
                  </select>
                </label>
                <label className="block">
                  <span className="block text-xs font-sans text-obsidian-700 uppercase tracking-wide mb-1">Tax Rate (%)</span>
                  <input
                    type="number"
                    step="0.1"
                    value={taxRatePct}
                    onChange={(e) => setTaxRatePct(e.target.value)}
                    className="w-full border border-obsidian-300 rounded px-3 py-2 font-mono"
                  />
                </label>
              </>
            )}
          </div>

          <div className="flex flex-wrap items-center gap-3 mt-6">
            <PrimaryActionButton type="submit" busy={submitting}>
              {submitting ? 'Computing…' : 'Calculate Schedule'}
            </PrimaryActionButton>
            {result && (
              <button
                type="button"
                onClick={onDownloadCsv}
                className="px-5 py-2.5 rounded-xl bg-surface-card border border-oatmeal-300 text-content-primary font-sans text-sm font-medium hover:bg-surface-card-secondary transition-colors"
              >
                Download CSV
              </button>
            )}
            {error && <span className="font-sans text-clay-700">{error}</span>}
          </div>
        </form>

        {result && (
          <Reveal>
            {summaryCards}
            <h2 className="font-serif text-2xl text-obsidian-900 mb-3">Book Schedule</h2>
            <div className="overflow-x-auto bg-white rounded-lg border border-obsidian-200 mb-8">
              <table className="min-w-full text-sm">
                <thead className="bg-oatmeal-100">
                  <tr>
                    <th className="px-3 py-2 text-left font-sans text-obsidian-700">Year</th>
                    <th className="px-3 py-2 text-left font-sans text-obsidian-700">Calendar Year</th>
                    <th className="px-3 py-2 text-right font-sans text-obsidian-700">Beginning BV</th>
                    <th className="px-3 py-2 text-right font-sans text-obsidian-700">Depreciation</th>
                    <th className="px-3 py-2 text-right font-sans text-obsidian-700">Accumulated</th>
                    <th className="px-3 py-2 text-right font-sans text-obsidian-700">Ending BV</th>
                  </tr>
                </thead>
                <tbody>
                  {result.book_schedule.map((entry) => (
                    <tr key={entry.year_index} className="border-t border-obsidian-100">
                      <td className="px-3 py-2 font-mono">{entry.year_index}</td>
                      <td className="px-3 py-2 font-mono">{entry.calendar_year ?? '—'}</td>
                      <td className="px-3 py-2 font-mono text-right">{formatCurrency(entry.beginning_book_value)}</td>
                      <td className="px-3 py-2 font-mono text-right">{formatCurrency(entry.depreciation)}</td>
                      <td className="px-3 py-2 font-mono text-right">{formatCurrency(entry.accumulated_depreciation)}</td>
                      <td className="px-3 py-2 font-mono text-right">{formatCurrency(entry.ending_book_value)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            {result.tax_schedule.length > 0 && (
              <>
                <h2 className="font-serif text-2xl text-obsidian-900 mb-3">Tax (MACRS) Schedule</h2>
                <div className="overflow-x-auto bg-white rounded-lg border border-obsidian-200 mb-8">
                  <table className="min-w-full text-sm">
                    <thead className="bg-oatmeal-100">
                      <tr>
                        <th className="px-3 py-2 text-left font-sans text-obsidian-700">Year</th>
                        <th className="px-3 py-2 text-right font-sans text-obsidian-700">Beginning Basis</th>
                        <th className="px-3 py-2 text-right font-sans text-obsidian-700">Depreciation</th>
                        <th className="px-3 py-2 text-right font-sans text-obsidian-700">Accumulated</th>
                        <th className="px-3 py-2 text-right font-sans text-obsidian-700">Ending Basis</th>
                      </tr>
                    </thead>
                    <tbody>
                      {result.tax_schedule.map((entry) => (
                        <tr key={entry.year_index} className="border-t border-obsidian-100">
                          <td className="px-3 py-2 font-mono">{entry.year_index}</td>
                          <td className="px-3 py-2 font-mono text-right">{formatCurrency(entry.beginning_book_value)}</td>
                          <td className="px-3 py-2 font-mono text-right">{formatCurrency(entry.depreciation)}</td>
                          <td className="px-3 py-2 font-mono text-right">{formatCurrency(entry.accumulated_depreciation)}</td>
                          <td className="px-3 py-2 font-mono text-right">{formatCurrency(entry.ending_book_value)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>

                <h2 className="font-serif text-2xl text-obsidian-900 mb-3">Book vs Tax Timing</h2>
                <div className="overflow-x-auto bg-white rounded-lg border border-obsidian-200 mb-8">
                  <table className="min-w-full text-sm">
                    <thead className="bg-oatmeal-100">
                      <tr>
                        <th className="px-3 py-2 text-left font-sans text-obsidian-700">Year</th>
                        <th className="px-3 py-2 text-right font-sans text-obsidian-700">Book</th>
                        <th className="px-3 py-2 text-right font-sans text-obsidian-700">Tax</th>
                        <th className="px-3 py-2 text-right font-sans text-obsidian-700">Timing Diff</th>
                        <th className="px-3 py-2 text-right font-sans text-obsidian-700">Deferred Tax Δ</th>
                        <th className="px-3 py-2 text-right font-sans text-obsidian-700">Cumulative DTL/DTA</th>
                      </tr>
                    </thead>
                    <tbody>
                      {result.book_tax_comparison.map((row) => (
                        <tr key={row.year_index} className="border-t border-obsidian-100">
                          <td className="px-3 py-2 font-mono">{row.year_index}</td>
                          <td className="px-3 py-2 font-mono text-right">{formatCurrency(row.book_depreciation)}</td>
                          <td className="px-3 py-2 font-mono text-right">{formatCurrency(row.tax_depreciation)}</td>
                          <td className="px-3 py-2 font-mono text-right">{formatCurrency(row.timing_difference)}</td>
                          <td className="px-3 py-2 font-mono text-right">{formatCurrency(row.deferred_tax_change)}</td>
                          <td className="px-3 py-2 font-mono text-right">{formatCurrency(row.cumulative_deferred_tax)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </>
            )}
          </Reveal>
        )}
        {/* The standard tax-tool disclaimer */}
        <DisclaimerBox sourcesFor="depreciation" tax />
      </div>
    </div>
  )
}
