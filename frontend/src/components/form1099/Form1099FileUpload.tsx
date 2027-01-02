'use client'

/**
 * Form 1099 dual-CSV upload surface.
 */

import { useCallback, useMemo, useState } from 'react'
import {
  Form1099CsvParseError,
  parsePaymentsCsv,
  parseVendorsCsv,
  readFileAsText,
} from '@/components/form1099/parseCsv'
import { FileDropZone, PrimaryActionButton, TaxYearSelect, TemplateDownloadLink } from '@/components/shared'
import type { TaxYearState } from '@/hooks/useTaxYear'
import type {
  Form1099Request,
  InterestPayer1099,
  PaymentRequest,
  VendorRequest,
} from '@/types/form1099'

interface Form1099FileUploadProps {
  onAnalyze: (payload: Form1099Request) => void
  onExport: (payload: Form1099Request) => void
  loading: boolean
  /** The tax years with built-in thresholds and the one chosen; no run without one. */
  taxYears: TaxYearState
}

interface ParsedState {
  vendors: VendorRequest[]
  payments: PaymentRequest[]
}

export function Form1099FileUpload({ onAnalyze, onExport, loading, taxYears }: Form1099FileUploadProps) {
  const [vendorsFile, setVendorsFile] = useState<File | null>(null)
  const [paymentsFile, setPaymentsFile] = useState<File | null>(null)
  const { year } = taxYears
  const [parsed, setParsed] = useState<ParsedState>({ vendors: [], payments: [] })
  const [interestPayer, setInterestPayer] = useState<InterestPayer1099>('trade_or_business')
  const [parseError, setParseError] = useState('')

  const handleVendors = useCallback(async (f: File) => {
    setVendorsFile(f)
    setParseError('')
    try {
      const vendors = parseVendorsCsv(await readFileAsText(f))
      setParsed(prev => ({ ...prev, vendors }))
    } catch (err) {
      setParsed(prev => ({ ...prev, vendors: [] }))
      setParseError(err instanceof Form1099CsvParseError ? err.message : 'Failed to parse vendors CSV.')
    }
  }, [])

  const handlePayments = useCallback(async (f: File) => {
    setPaymentsFile(f)
    setParseError('')
    try {
      const payments = parsePaymentsCsv(await readFileAsText(f))
      setParsed(prev => ({ ...prev, payments }))
    } catch (err) {
      setParsed(prev => ({ ...prev, payments: [] }))
      setParseError(err instanceof Form1099CsvParseError ? err.message : 'Failed to parse payments CSV.')
    }
  }, [])

  const payload = useMemo<Form1099Request | null>(() => {
    if (parsed.vendors.length === 0 || parsed.payments.length === 0 || year === null) return null
    return {
      tax_year: year,
      vendors: parsed.vendors,
      payments: parsed.payments,
      interest_payer: interestPayer,
    }
  }, [parsed, year, interestPayer])

  const canRun = payload !== null && !loading

  return (
    <div className="ledger-panel p-6">
      <h2 className="font-serif text-lg text-content-primary mb-2">Upload Vendors and Payments</h2>
      <p className="font-sans text-sm text-content-secondary mb-5">
        Export the vendor master file and the AP payment register from your ERP. The tool aggregates
        payments by vendor, applies IRS exemptions (corporation safe-harbor, processor-reported
        amounts), and flags vendors below the reporting threshold.
      </p>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4 mb-4">
        <div>
          <FileDropZone
            label="Vendors"
            hint="Drop vendors.csv or click"
            file={vendorsFile}
            onFileSelect={handleVendors}
            disabled={loading}
            accept=".csv,.tsv,.txt"
          />
          <p className="text-xs font-sans text-content-tertiary mt-2">
            Columns: vendor_id, vendor_name, tin, entity_type
            (individual / partnership / llc / corporation / s_corporation / government / tax_exempt / unknown),
            address_line_1, city, state, postal_code.
            {parsed.vendors.length > 0 && (
              <span className="text-sage-700 font-medium"> &middot; {parsed.vendors.length} vendors parsed.</span>
            )}
          </p>
        </div>
        <div>
          <FileDropZone
            label="Payments"
            hint="Drop payments.csv or click"
            file={paymentsFile}
            onFileSelect={handlePayments}
            disabled={loading}
            accept=".csv,.tsv,.txt"
          />
          <p className="text-xs font-sans text-content-tertiary mt-2">
            Columns: vendor_id, amount, payment_category
            (nonemployee_comp / attorney_fees / rents / royalties / medical / legal = gross proceeds to an attorney / interest / other), payment_method
            (check / ach / wire / cash / credit_card / paypal), payment_date, invoice_number.
            {parsed.payments.length > 0 && (
              <span className="text-sage-700 font-medium"> &middot; {parsed.payments.length.toLocaleString()} payments parsed.</span>
            )}
          </p>
        </div>
      </div>

      <TemplateDownloadLink templates={[{ tool: 'form_1099_vendors', label: 'Vendors CSV template', format: 'csv' }, { tool: 'form_1099_payments', label: 'Payments CSV template', format: 'csv' }]} className="mb-4" />
      {parseError && (
        <div className="mb-4 p-3 rounded-xs border border-clay-200 bg-clay-50 text-clay-700 text-sm font-sans">
          {parseError}
        </div>
      )}

      <label className="flex flex-col gap-1 mb-4 text-xs font-sans text-content-secondary">
        <span>Interest in the payments is paid by</span>
        <select
          value={interestPayer}
          onChange={e => setInterestPayer(e.target.value as InterestPayer1099)}
          disabled={loading}
          className="max-w-xl px-2 py-1.5 rounded border border-theme bg-surface-card font-sans text-sm text-content-primary focus:outline-hidden focus:ring-2 focus:ring-sage-500"
        >
          <option value="trade_or_business">A business, in the course of its trade</option>
          <option value="bank_or_similar">
            A bank, broker, insurer or similar payer, or an issuer of publicly offered or registered debt
          </option>
        </select>
        <span className="text-content-tertiary">
          For a business, the year&apos;s general threshold applies. For the other payers, it is $10.
        </span>
      </label>

      {taxYears.note && <p className="mb-3 text-xs font-sans text-content-tertiary">{taxYears.note}</p>}
      <div className="flex flex-wrap items-start gap-3">
        <TaxYearSelect state={taxYears} disabled={loading} />
        <PrimaryActionButton
          onClick={() => payload && onAnalyze(payload)}
          disabled={payload === null}
          busy={loading}
          hint={year === null ? 'Choose a tax year to run' : 'Upload the required file above to prepare candidates'}
        >
          {loading ? 'Preparing…' : 'Prepare 1099 Candidates'}
        </PrimaryActionButton>
        <button
          type="button"
          onClick={() => payload && onExport(payload)}
          disabled={!canRun}
          className="px-5 py-2.5 rounded-xs border border-theme bg-surface-card text-content-primary font-sans font-medium hover:bg-oatmeal-100 disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
        >
          Download CSV
        </button>
      </div>
    </div>
  )
}
