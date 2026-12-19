/**
 * Sprint 890 (CEO brief 15D): every converted figure is shown with its rate, the rate's date and
 * its source, under a label that says it is a convenience conversion.
 */
import { CurrencyConversionSection } from '@/components/trialBalance/CurrencyConversionSection'
import type { TBCurrencyConversion } from '@/types/diagnostic'
import { render, screen, within } from '@/test-utils'

const data: TBCurrencyConversion = {
  method: 'convenience_single_closing_rate',
  label: 'Convenience conversion: ... This is not translation under ASC 830 or IAS 21, ...',
  presentation_currency: 'USD',
  converted_count: 1,
  unconverted_count: 1,
  rows: [
    {
      account: 'Cash - Euro Account', currency: 'EUR', original_amount: 1000, converted_amount: 1100,
      rate: '1.10', rate_date: '2026-10-31', rate_source: 'Your rate table (uploaded 2026-11-01)', issue: null,
    },
    {
      account: 'Accounts Payable - UK', currency: 'GBP', original_amount: -500, converted_amount: null,
      rate: null, rate_date: null, rate_source: null, issue: 'missing_rate',
    },
  ],
}

it('shows the label and, beside each converted figure, its rate, date and source', () => {
  render(<CurrencyConversionSection data={data} />)
  expect(screen.getByText(/not translation under ASC 830 or IAS 21/)).toBeInTheDocument()
  const eurRow = screen.getByText('Cash - Euro Account').closest('tr') as HTMLElement
  expect(within(eurRow).getByText('1.10')).toBeInTheDocument()
  expect(within(eurRow).getByText('2026-10-31')).toBeInTheDocument()
  expect(within(eurRow).getByText('Your rate table (uploaded 2026-11-01)')).toBeInTheDocument()
  expect(within(eurRow).getByText('1,100.00')).toBeInTheDocument()
})

it('says why an account was not converted', () => {
  render(<CurrencyConversionSection data={data} />)
  const gbpRow = screen.getByText('Accounts Payable - UK').closest('tr') as HTMLElement
  expect(within(gbpRow).getByText('No rate for this currency in your table')).toBeInTheDocument()
})

/* Sprint 985: a summary above the table: the engine's counts, reasons, and the rates applied. */
describe('summary', () => {
  const summary = () => within(screen.getByTestId('currency-conversion-summary'))

  it('shows the converted and not-converted counts with the reason', () => {
    render(<CurrencyConversionSection data={data} />)
    expect(within(screen.getByTestId('currency-converted-count')).getByText('1 of 2')).toBeInTheDocument()
    const unconverted = within(screen.getByTestId('currency-unconverted-count'))
    expect(unconverted.getByText('1', { selector: 'span.font-mono.text-clay-700' })).toBeInTheDocument()
    expect(unconverted.getByText(/No rate for this currency in your table/)).toBeInTheDocument()
  })

  it('lists each foreign rate once with its date and source, leaving out same-currency rows', () => {
    const withMore: TBCurrencyConversion = {
      ...data,
      converted_count: 3,
      rows: [
        ...data.rows,
        {
          account: 'Euro Deposits', currency: 'EUR', original_amount: 10, converted_amount: 11,
          rate: '1.10', rate_date: '2026-10-31', rate_source: 'Your rate table (uploaded 2026-11-01)', issue: null,
        },
        {
          account: 'US Bank', currency: 'USD', original_amount: 5, converted_amount: 5,
          rate: '1', rate_date: null, rate_source: 'Same currency', issue: null,
        },
      ],
    }
    render(<CurrencyConversionSection data={withMore} />)
    const rates = within(screen.getByTestId('currency-rates-used'))
    expect(rates.getAllByRole('listitem')).toHaveLength(1)
    expect(rates.getByText('EUR 1.10')).toBeInTheDocument()
    expect(rates.getByText('(2026-10-31)')).toBeInTheDocument()
    expect(rates.getByText('Your rate table (uploaded 2026-11-01)')).toBeInTheDocument()
    expect(rates.queryByText(/USD 1/)).not.toBeInTheDocument()
    expect(summary().getByText('3 of 4')).toBeInTheDocument()
  })

  it('says no rate was applied when nothing was converted at a foreign rate', () => {
    const none: TBCurrencyConversion = { ...data, converted_count: 0, unconverted_count: 1, rows: [data.rows[1]] }
    render(<CurrencyConversionSection data={none} />)
    expect(within(screen.getByTestId('currency-rates-used')).getByText('None applied')).toBeInTheDocument()
  })

  it('groups the not-converted accounts by reason', () => {
    const mixed: TBCurrencyConversion = {
      ...data,
      converted_count: 0,
      unconverted_count: 3,
      rows: [
        data.rows[1],
        { ...data.rows[1], account: 'Suspense', currency: null, issue: 'no_currency' },
        { ...data.rows[1], account: 'Clearing', currency: null, issue: 'no_currency' },
      ],
    }
    render(<CurrencyConversionSection data={mixed} />)
    const items = within(screen.getByTestId('currency-unconverted-count')).getAllByRole('listitem')
    expect(items.map(li => li.textContent)).toEqual([
      '1: No rate for this currency in your table',
      '2: No currency given for this account',
    ])
  })
})
