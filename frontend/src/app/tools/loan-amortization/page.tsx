'use client'

/**
 * Loan Amortization Generator
 *
 * Form-input only — nothing is uploaded. Generates a period-by-period
 * amortization schedule with annual roll-ups and book journal entry templates.
 */

import { useState, useCallback, useMemo } from 'react'
import { useAuthSession } from '@/contexts/AuthSessionContext'
import { DisclaimerBox } from '@/components/shared/DisclaimerBox'
import { PrimaryActionButton } from '@/components/shared/PrimaryActionButton'
import { LedgerTable, PageMasthead, RuledSection } from '@/components/ui/ledger'
import { Reveal } from '@/components/ui/Reveal'
import { useResultInputs } from '@/hooks/useResultInputs'
import { apiDownload, apiPost, downloadBlob } from '@/utils/apiClient'

type Frequency = 'monthly' | 'quarterly' | 'semi-annual' | 'annual'
type Method = 'standard' | 'interest_only' | 'balloon'

interface PeriodEntry {
  period_number: number
  payment_date: string | null
  beginning_balance: string
  scheduled_payment: string
  interest: string
  principal: string
  extra_principal: string
  ending_balance: string
}

interface AnnualSummaryEntry {
  year_index: number
  calendar_year: number | null
  total_payments: string
  total_interest: string
  total_principal: string
  ending_balance: string
}

interface JournalEntryTemplate {
  description: string
  debits: { account: string; amount: string }[]
  credits: { account: string; amount: string }[]
}

interface ScheduleResponse {
  schedule: PeriodEntry[]
  annual_summary: AnnualSummaryEntry[]
  inputs: Record<string, unknown>
  total_interest: string
  total_payments: string
  payoff_date: string | null
  journal_entry_templates: JournalEntryTemplate[]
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

export default function LoanAmortizationPage() {
  const { token } = useAuthSession()
  const [principal, setPrincipal] = useState('200000')
  const [annualRatePct, setAnnualRatePct] = useState('6.0')
  const [termPeriods, setTermPeriods] = useState('360')
  const [frequency, setFrequency] = useState<Frequency>('monthly')
  const [method, setMethod] = useState<Method>('standard')
  const [startDate, setStartDate] = useState('')
  const [balloonAmount, setBalloonAmount] = useState('')
  const [extraPaymentPeriod, setExtraPaymentPeriod] = useState('')
  const [extraPaymentAmount, setExtraPaymentAmount] = useState('')
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [result, setResult] = useState<ScheduleResponse | null>(null)
  const { remember, forExport } = useResultInputs<ReturnType<typeof buildPayload>>()

  const buildPayload = useCallback(() => {
    const annualRateDecimal = (Number(annualRatePct) / 100).toString()
    const extras: { period_number: number; amount: string }[] = []
    const extraPeriod = Number(extraPaymentPeriod)
    const extraAmount = Number(extraPaymentAmount)
    if (extraPeriod > 0 && extraAmount > 0) {
      extras.push({ period_number: extraPeriod, amount: extraAmount.toString() })
    }
    return {
      principal: principal.trim(),
      annual_rate: annualRateDecimal,
      term_periods: Number(termPeriods),
      frequency,
      method,
      start_date: startDate || null,
      balloon_amount: method === 'balloon' && balloonAmount ? balloonAmount.trim() : null,
      extra_payments: extras,
      rate_changes: [],
    }
  }, [
    principal,
    annualRatePct,
    termPeriods,
    frequency,
    method,
    startDate,
    balloonAmount,
    extraPaymentPeriod,
    extraPaymentAmount,
  ])

  const submit = useCallback(async () => {
    setError(null)
    setResult(null)
    remember(null)
    setSubmitting(true)
    const payload = buildPayload()
    try {
      const response = await apiPost<ScheduleResponse>('/audit/loan-amortization', token, payload)
      if (response.ok && response.data) {
        setResult(response.data)
        remember(payload)
      } else {
        setError(response.error || 'Calculation failed')
      }
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Calculation failed')
    } finally {
      setSubmitting(false)
    }
  }, [token, buildPayload, remember])

  const downloadExport = useCallback(
    async (format: 'csv' | 'xlsx' | 'pdf') => {
      if (!token) return
      const result = await apiDownload(
        `/audit/loan-amortization/export.${format}`,
        token,
        { method: 'POST', body: forExport(buildPayload()) },
      )
      if (!result.ok || !result.blob) {
        setError(result.error ?? `${format.toUpperCase()} export failed`)
        return
      }
      downloadBlob(result.blob, result.filename ?? `loan_amortization_schedule.${format}`)
    },
    [token, buildPayload, forExport]
  )

  const monthlyPayment = useMemo(() => {
    const first = result?.schedule[0]
    return first ? first.scheduled_payment : null
  }, [result])

  return (
    <main id="main-content" className="min-h-screen bg-surface-page">
      <div className="max-w-5xl mx-auto px-6 pt-8 pb-16">
        <Reveal>
          {/* E2: shared page masthead (not a catalog tool, so no guide link) */}
          <PageMasthead compact className="mb-8" title="Loan Amortization">
            <p className="m-0 max-w-3xl text-base text-content-secondary">
              Generate a period-by-period schedule with annual roll-ups and book journal entry templates.
              Form input only — no file upload, no data persisted.
            </p>
          </PageMasthead>
        </Reveal>

        <Reveal delay={0.1}>
          <RuledSection title="Loan Inputs" className="mb-10">
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4 mt-4">
              <label className="block">
                <span className="block text-xs font-sans font-medium text-content-secondary mb-1">Principal ($)</span>
                <input
                  type="number"
                  min="0"
                  step="0.01"
                  value={principal}
                  onChange={e => setPrincipal(e.target.value)}
                  className="w-full px-3 py-2 rounded-xs bg-surface-input border border-theme text-content-primary font-mono focus:outline-hidden focus:ring-2 focus:ring-sage-700 transition"
                />
              </label>
              <label className="block">
                <span className="block text-xs font-sans font-medium text-content-secondary mb-1">Annual Rate (%)</span>
                <input
                  type="number"
                  min="0"
                  step="0.001"
                  value={annualRatePct}
                  onChange={e => setAnnualRatePct(e.target.value)}
                  className="w-full px-3 py-2 rounded-xs bg-surface-input border border-theme text-content-primary font-mono focus:outline-hidden focus:ring-2 focus:ring-sage-700 transition"
                />
              </label>
              <label className="block">
                <span className="block text-xs font-sans font-medium text-content-secondary mb-1">Term (periods)</span>
                <input
                  type="number"
                  min="1"
                  step="1"
                  value={termPeriods}
                  onChange={e => setTermPeriods(e.target.value)}
                  className="w-full px-3 py-2 rounded-xs bg-surface-input border border-theme text-content-primary font-mono focus:outline-hidden focus:ring-2 focus:ring-sage-700 transition"
                />
              </label>
              <label className="block">
                <span className="block text-xs font-sans font-medium text-content-secondary mb-1">Payment Frequency</span>
                <select
                  value={frequency}
                  onChange={e => setFrequency(e.target.value as Frequency)}
                  className="w-full px-3 py-2 rounded-xs bg-surface-input border border-theme text-content-primary font-sans focus:outline-hidden focus:ring-2 focus:ring-sage-700 transition"
                >
                  <option value="monthly">Monthly</option>
                  <option value="quarterly">Quarterly</option>
                  <option value="semi-annual">Semi-Annual</option>
                  <option value="annual">Annual</option>
                </select>
              </label>
              <label className="block">
                <span className="block text-xs font-sans font-medium text-content-secondary mb-1">Amortization Method</span>
                <select
                  value={method}
                  onChange={e => setMethod(e.target.value as Method)}
                  className="w-full px-3 py-2 rounded-xs bg-surface-input border border-theme text-content-primary font-sans focus:outline-hidden focus:ring-2 focus:ring-sage-700 transition"
                >
                  <option value="standard">Standard (level payment)</option>
                  <option value="interest_only">Interest Only</option>
                  <option value="balloon">Balloon</option>
                </select>
              </label>
              <label className="block">
                <span className="block text-xs font-sans font-medium text-content-secondary mb-1">Start Date (optional)</span>
                <input
                  type="date"
                  value={startDate}
                  onChange={e => setStartDate(e.target.value)}
                  className="w-full px-3 py-2 rounded-xs bg-surface-input border border-theme text-content-primary font-sans focus:outline-hidden focus:ring-2 focus:ring-sage-700 transition"
                />
              </label>
              {method === 'balloon' && (
                <label className="block md:col-span-2">
                  <span className="block text-xs font-sans font-medium text-content-secondary mb-1">Balloon Amount ($)</span>
                  <input
                    type="number"
                    min="0"
                    step="0.01"
                    value={balloonAmount}
                    onChange={e => setBalloonAmount(e.target.value)}
                    className="w-full px-3 py-2 rounded-xs bg-surface-input border border-theme text-content-primary font-mono focus:outline-hidden focus:ring-2 focus:ring-sage-700 transition"
                  />
                </label>
              )}
              <label className="block">
                <span className="block text-xs font-sans font-medium text-content-secondary mb-1">Extra Payment — Period</span>
                <input
                  type="number"
                  min="0"
                  step="1"
                  placeholder="e.g. 12"
                  value={extraPaymentPeriod}
                  onChange={e => setExtraPaymentPeriod(e.target.value)}
                  className="w-full px-3 py-2 rounded-xs bg-surface-input border border-theme text-content-primary font-mono focus:outline-hidden focus:ring-2 focus:ring-sage-700 transition"
                />
              </label>
              <label className="block">
                <span className="block text-xs font-sans font-medium text-content-secondary mb-1">Extra Payment — Amount ($)</span>
                <input
                  type="number"
                  min="0"
                  step="0.01"
                  placeholder="e.g. 5000"
                  value={extraPaymentAmount}
                  onChange={e => setExtraPaymentAmount(e.target.value)}
                  className="w-full px-3 py-2 rounded-xs bg-surface-input border border-theme text-content-primary font-mono focus:outline-hidden focus:ring-2 focus:ring-sage-700 transition"
                />
              </label>
            </div>

            <div className="mt-6 flex flex-wrap items-start gap-3">
              <PrimaryActionButton
                onClick={submit}
                disabled={!token}
                busy={submitting}
                hint="Sign in to generate a schedule"
              >
                {submitting ? 'Calculating…' : 'Generate Schedule'}
              </PrimaryActionButton>
              {result && (
                <>
                  <button
                    type="button"
                    onClick={() => downloadExport('csv')}
                    className="btn-secondary px-5 py-2.5"
                  >
                    Download CSV
                  </button>
                  <button
                    type="button"
                    onClick={() => downloadExport('xlsx')}
                    className="btn-secondary px-5 py-2.5"
                  >
                    Download XLSX
                  </button>
                  <button
                    type="button"
                    onClick={() => downloadExport('pdf')}
                    className="btn-secondary px-5 py-2.5"
                  >
                    Download PDF
                  </button>
                </>
              )}
            </div>

            {error && (
              <p className="mt-4 text-sm font-sans text-clay-700" role="alert">
                {error}
              </p>
            )}
          </RuledSection>
        </Reveal>

        {result && (
          <Reveal delay={0.15}>
            <RuledSection title="Summary" className="mb-10">
              <div className="grid grid-cols-1 sm:grid-cols-3 gap-6 mt-4">
                <div>
                  <p className="eyebrow m-0">Period Payment</p>
                  <p className="font-mono text-2xl text-content-primary mt-1 mb-0">
                    {monthlyPayment ? formatCurrency(monthlyPayment) : '—'}
                  </p>
                </div>
                <div>
                  <p className="eyebrow m-0">Total Interest</p>
                  <p className="font-mono text-2xl text-content-primary mt-1 mb-0">{formatCurrency(result.total_interest)}</p>
                </div>
                <div>
                  <p className="eyebrow m-0">Payoff</p>
                  <p className="font-mono text-2xl text-content-primary mt-1 mb-0">
                    {result.payoff_date || `${result.schedule.length} periods`}
                  </p>
                </div>
              </div>
            </RuledSection>

            <RuledSection title="Annual Summary" className="mb-10">
              <LedgerTable wrapperClassName="mt-2">
                <thead>
                  <tr>
                    <th>Year</th>
                    <th className="ledger-num">Payments</th>
                    <th className="ledger-num">Interest</th>
                    <th className="ledger-num">Principal</th>
                    <th className="ledger-num">Ending Balance</th>
                  </tr>
                </thead>
                <tbody>
                  {result.annual_summary.map(row => (
                    <tr key={row.year_index}>
                      <td className="font-mono">
                        {row.calendar_year ?? `Year ${row.year_index}`}
                      </td>
                      <td className="ledger-num">{formatCurrency(row.total_payments)}</td>
                      <td className="ledger-num">{formatCurrency(row.total_interest)}</td>
                      <td className="ledger-num">{formatCurrency(row.total_principal)}</td>
                      <td className="ledger-num">{formatCurrency(row.ending_balance)}</td>
                    </tr>
                  ))}
                </tbody>
              </LedgerTable>
            </RuledSection>

            <RuledSection
              title={<>Period-by-Period Schedule ({result.schedule.length} entries)</>}
              className="mb-10"
            >
              <LedgerTable wrapperClassName="mt-2 max-h-[500px] overflow-y-auto">
                <thead className="sticky top-0 bg-surface-page">
                  <tr>
                    <th>#</th>
                    <th>Date</th>
                    <th className="ledger-num">Payment</th>
                    <th className="ledger-num">Interest</th>
                    <th className="ledger-num">Principal</th>
                    <th className="ledger-num">Extra</th>
                    <th className="ledger-num">Balance</th>
                  </tr>
                </thead>
                <tbody>
                  {result.schedule.map(row => (
                    <tr key={row.period_number}>
                      <td className="font-mono">{row.period_number}</td>
                      <td className="font-mono text-content-secondary">{row.payment_date || '—'}</td>
                      <td className="ledger-num">{formatCurrency(row.scheduled_payment)}</td>
                      <td className="ledger-num">{formatCurrency(row.interest)}</td>
                      <td className="ledger-num">{formatCurrency(row.principal)}</td>
                      <td className="ledger-num">
                        {row.extra_principal !== '0.00' ? formatCurrency(row.extra_principal) : '—'}
                      </td>
                      <td className="ledger-num">{formatCurrency(row.ending_balance)}</td>
                    </tr>
                  ))}
                </tbody>
              </LedgerTable>
            </RuledSection>

            <RuledSection title="Suggested Journal Entries" className="mb-10">
              <div className="mt-4 space-y-6">
                {result.journal_entry_templates.map((tmpl, idx) => (
                  <div key={idx} className="ledger-panel pt-3">
                    <p className="font-sans font-bold text-content-primary mt-0 mb-2">{tmpl.description}</p>
                    <div className="overflow-x-auto">
                    <table className="w-full text-sm">
                      <tbody>
                        {tmpl.debits.map((d, i) => (
                          <tr key={`dr-${i}`} className="border-b border-oatmeal-300">
                            <td className="py-1.5 pr-3 font-sans text-content-secondary w-24">DR</td>
                            <td className="py-1.5 pr-3 font-sans text-content-primary">{d.account}</td>
                            <td className="py-1.5 ledger-num text-content-primary">{formatCurrency(d.amount)}</td>
                          </tr>
                        ))}
                        {tmpl.credits.map((c, i) => (
                          <tr key={`cr-${i}`} className="border-b border-oatmeal-300 last:border-b-0">
                            <td className="py-1.5 pr-3 font-sans text-content-secondary w-24 pl-6">CR</td>
                            <td className="py-1.5 pr-3 font-sans text-content-primary pl-6">{c.account}</td>
                            <td className="py-1.5 ledger-num text-content-primary">{formatCurrency(c.amount)}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                    </div>
                  </div>
                ))}
              </div>
            </RuledSection>
          </Reveal>
        )}
        {/* The standard tax-tool disclaimer */}
        <DisclaimerBox sourcesFor="loan_amortization" tax />
      </div>
    </main>
  )
}
