/**
 * One tax-year control on every page where a tax year applies.
 * Each page is rendered with its real upload form and hook, so the year chosen
 * is followed to the request and to the figure-sources panel.
 */
import { readFileSync } from 'fs'
import { join } from 'path'
import { configure } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import BookToTaxPage from '@/app/tools/book-to-tax/page'
import Form1099Page from '@/app/tools/form-1099/page'
import W2ReconciliationPage from '@/app/tools/w2-reconciliation/page'
import { useAuthSession } from '@/contexts/AuthSessionContext'
import { apiDownload, apiGet, apiPost, downloadBlob } from '@/utils/apiClient'
import { builtInYearOptions, defaultTaxYear, recentYearOptions, type SupportedTaxYears } from '@/utils/taxYears'
import { fireEvent, render, screen, waitFor, within } from '@/test-utils'

// Each case renders a whole page with its real form, which takes seconds on a busy machine.
jest.setTimeout(30_000)
configure({ asyncUtilTimeout: 10_000 })

jest.mock('@/contexts/AuthSessionContext', () => ({ useAuthSession: jest.fn() }))
jest.mock('@/utils/telemetry', () => ({ trackEvent: jest.fn() }))
jest.mock('@/utils/apiClient', () => ({
  ...jest.requireActual('@/utils/apiClient'),
  apiGet: jest.fn(),
  apiPost: jest.fn(),
  apiDownload: jest.fn(),
  downloadBlob: jest.fn(),
}))

const mockGet = apiGet as jest.Mock
const mockPost = apiPost as jest.Mock

const SUPPORTED: SupportedTaxYears = {
  tax_years: [2025, 2026],
  awaiting_sign_off: [2027],
  earlier_years: [],
  figures_for_earlier_years: null,
  note: 'Each year needs a sign-off.',
}
const SUPPORTED_1099: SupportedTaxYears = {
  ...SUPPORTED,
  earlier_years: [2022, 2023, 2024],
  figures_for_earlier_years: 2025,
}

const day = (iso: string) => new Date(`${iso}T12:00:00`)

describe('the years offered', () => {
  it('lists newest first, with an unsigned year disabled and labelled', () => {
    expect(builtInYearOptions(SUPPORTED)).toEqual([
      { year: 2027, label: '2027 (awaiting sign-off)', disabled: true },
      { year: 2026, label: '2026', disabled: false },
      { year: 2025, label: '2025', disabled: false },
    ])
  })

  it('says which figures an earlier 1099 year uses', () => {
    const labels = builtInYearOptions(SUPPORTED_1099).map(o => o.label)
    expect(labels.slice(-3)).toEqual(['2024 (uses 2025 figures)', '2023 (uses 2025 figures)', '2022 (uses 2025 figures)'])
  })

  it('starts on the year whose filing season it is', () => {
    expect(defaultTaxYear(builtInYearOptions(SUPPORTED), day('2026-12-28'))).toBe(2025)
    expect(defaultTaxYear(builtInYearOptions(SUPPORTED), day('2027-01-02'))).toBe(2026)
    expect(defaultTaxYear(recentYearOptions(day('2027-01-02')), day('2027-01-02'))).toBe(2026)
  })

  it('falls back to the newest signed-off year, never an unsigned one', () => {
    expect(defaultTaxYear(builtInYearOptions(SUPPORTED), day('2028-02-01'))).toBe(2026)
    expect(defaultTaxYear(builtInYearOptions({ ...SUPPORTED, tax_years: [] }), day('2028-02-01'))).toBeNull()
  })

  it('offers this year and the six before it when no figure depends on the year', () => {
    expect(recentYearOptions(day('2027-01-02')).map(o => o.year)).toEqual([2027, 2026, 2025, 2024, 2023, 2022, 2021])
  })
})

function csv(name: string, text: string): File {
  return new File([text], name, { type: 'text/csv' })
}

async function drop(index: number, file: File) {
  fireEvent.drop(screen.getAllByRole('button', { name: / file upload$/ })[index]!, { dataTransfer: { files: [file] } })
}

const PAYROLL =
  'employee_id,employee_name,federal_wages,federal_withholding,ss_wages,ss_tax_withheld,medicare_wages,medicare_tax_withheld\n' +
  'E1,Alice,1000,100,1000,62,1000,14.5\n'
const VENDORS = 'vendor_id,vendor_name,tin,entity_type\nV1,Payee,12-3456789,llc\n'
const PAYMENTS = 'vendor_id,amount,payment_category\nV1,2500,rents\n'

const PAGES = [
  {
    name: 'W-2 / W-3 reconciliation',
    Page: W2ReconciliationPage,
    endpoint: '/audit/w2-reconciliation',
    button: /Run Reconciliation/i,
    fill: async () => {
      await drop(0, csv('payroll.csv', PAYROLL))
      await screen.findByText(/1 employees\./)
    },
  },
  {
    name: '1099 vendor review',
    Page: Form1099Page,
    endpoint: '/audit/form-1099',
    button: /Prepare 1099 Candidates/i,
    fill: async () => {
      await drop(0, csv('vendors.csv', VENDORS))
      await drop(1, csv('payments.csv', PAYMENTS))
      await screen.findByText(/1 vendors parsed/)
      await screen.findByText(/1 payments parsed/)
    },
  },
]

function serve(options: { yearsFail?: boolean; awaiting?: unknown } = {}) {
  mockGet.mockImplementation((url: string) => {
    if (url.endsWith('/supported-years')) {
      if (options.yearsFail) return Promise.resolve({ ok: false, status: 500, error: 'down' })
      const base = url.includes('1099') ? SUPPORTED_1099 : SUPPORTED
      return Promise.resolve({
        ok: true,
        status: 200,
        data: 'awaiting' in options ? { ...base, awaiting_sign_off: options.awaiting } : base,
      })
    }
    return Promise.resolve({ ok: false, status: 500, error: 'not under test' })
  })
  mockPost.mockResolvedValue({ ok: false, status: 500, error: 'not under test' })
}

beforeEach(() => {
  jest.clearAllMocks()
  jest.useFakeTimers({ now: day('2027-01-15'), doNotFake: ['setTimeout', 'setInterval', 'setImmediate', 'queueMicrotask', 'nextTick', 'requestAnimationFrame', 'performance'] })
  ;(useAuthSession as jest.Mock).mockReturnValue({
    user: { is_verified: true, tier: 'professional' },
    isAuthenticated: true,
    isLoading: false,
    token: 't',
  })
  serve()
})
afterEach(() => jest.useRealTimers())

describe.each(PAGES)('$name page', ({ Page, endpoint, button, fill }) => {
  it('has one tax-year control: last calendar year chosen, the unsigned year disabled', async () => {
    render(<Page />)
    await waitFor(() => expect(screen.getByLabelText('Tax year')).toHaveValue('2026'))
    const select = screen.getByRole('combobox', { name: 'Tax year' })
    expect(within(select).getByRole('option', { name: '2027 (awaiting sign-off)' })).toBeDisabled()
    expect(within(select).getAllByRole('option')[0]).toHaveTextContent('2027')
    expect(screen.queryByRole('textbox', { name: 'Tax year' })).not.toBeInTheDocument()
  })

  it('sends the chosen year and the sources panel follows it', async () => {
    const user = userEvent.setup()
    render(<Page />)
    await waitFor(() => expect(screen.getByLabelText('Tax year')).toHaveValue('2026'))
    await user.selectOptions(screen.getByLabelText('Tax year'), '2025')
    await waitFor(() => expect(mockGet).toHaveBeenCalledWith(`${endpoint}/sources?tax_year=2025`, 't'))
    await fill()
    await user.click(screen.getByRole('button', { name: button }))
    expect(mockPost).toHaveBeenCalledWith(endpoint, 't', expect.objectContaining({ tax_year: 2025 }))
  })

  it('never submits an unsigned year', async () => {
    const user = userEvent.setup()
    render(<Page />)
    await waitFor(() => expect(screen.getByLabelText('Tax year')).toHaveValue('2026'))
    // Even if the browser reported the disabled option as chosen.
    fireEvent.change(screen.getByLabelText('Tax year'), { target: { value: '2027' } })
    await fill()
    await user.click(screen.getByRole('button', { name: button }))
    expect(mockPost).toHaveBeenCalledWith(endpoint, 't', expect.objectContaining({ tax_year: 2026 }))
  })

  it('cannot run when the years could not be read, and offers to try again', async () => {
    serve({ yearsFail: true })
    render(<Page />)
    const retry = await screen.findByRole('button', { name: 'Try again' })
    await fill()
    expect(screen.getByRole('button', { name: button })).toBeDisabled()
    expect(screen.getByRole('button', { name: 'Download CSV' })).toBeDisabled()
    serve()
    fireEvent.click(retry)
    await waitFor(() => expect(screen.getByLabelText('Tax year')).toHaveValue('2026'))
    expect(screen.getByRole('button', { name: button })).toBeEnabled()
  })

  it('treats a list that does not name the unsigned years as unread', async () => {
    serve({ awaiting: undefined })
    render(<Page />)
    expect(await screen.findByRole('button', { name: 'Try again' })).toBeInTheDocument()
  })
})

describe('1099 vendor review page', () => {
  it('asks who pays the interest, and sends a business paying it in its trade by default', async () => {
    const user = userEvent.setup()
    render(<Form1099Page />)
    await waitFor(() => expect(screen.getByLabelText('Tax year')).toHaveValue('2026'))
    await PAGES[1]!.fill()
    const run = screen.getByRole('button', { name: PAGES[1]!.button })
    await user.click(run)
    expect(mockPost).toHaveBeenLastCalledWith('/audit/form-1099', 't', expect.objectContaining({ interest_payer: 'trade_or_business' }))

    await user.selectOptions(screen.getByRole('combobox', { name: /Interest in the payments is paid by/ }), 'bank_or_similar')
    await user.click(run)
    expect(mockPost).toHaveBeenLastCalledWith('/audit/form-1099', 't', expect.objectContaining({ interest_payer: 'bank_or_similar' }))
  })
})

describe('book-to-tax page', () => {
  it('offers recent years, starts on last calendar year and sends the chosen one', async () => {
    const user = userEvent.setup()
    render(<BookToTaxPage />)
    const select = screen.getByRole('combobox', { name: 'Tax year' })
    expect(select).toHaveValue('2026')
    expect(within(select).getAllByRole('option').map(o => o.textContent)).toEqual([
      '2027', '2026', '2025', '2024', '2023', '2022', '2021',
    ])
    await user.selectOptions(select, '2024')
    fireEvent.change(screen.getByLabelText('Book pretax income'), { target: { value: '500000' } })
    fireEvent.change(screen.getByLabelText('Total assets'), { target: { value: '5000000' } })
    await user.click(screen.getByRole('button', { name: /Compute M-1/ }))
    expect(mockPost).toHaveBeenCalledWith('/audit/book-to-tax', 't', expect.objectContaining({ tax_year: 2024 }))
  })
})

it.each([
  'w2Reconciliation/W2FileUpload.tsx',
  'form1099/Form1099FileUpload.tsx',
  'bookToTax/BookToTaxForm.tsx',
])('%s uses the shared control and keeps no year of its own', file => {
  const source = readFileSync(join(__dirname, '../components', file), 'utf8')
  expect(source).toContain('<TaxYearSelect ')
  expect(source).not.toMatch(/setTaxYear|getUTCFullYear|getFullYear/)
})

it('exports download under a name with the chosen year', async () => {
  const user = userEvent.setup()
  ;(apiDownload as jest.Mock).mockResolvedValue({ ok: true, blob: new Blob(['x']) })
  render(<W2ReconciliationPage />)
  await waitFor(() => expect(screen.getByLabelText('Tax year')).toHaveValue('2026'))
  await PAGES[0]!.fill()
  await user.click(screen.getByRole('button', { name: 'Download CSV' }))
  expect(apiDownload).toHaveBeenCalledWith(
    '/audit/w2-reconciliation/export.csv',
    't',
    expect.objectContaining({ body: expect.objectContaining({ tax_year: 2026 }) }),
  )
  await waitFor(() => expect(downloadBlob).toHaveBeenCalledWith(expect.anything(), 'w2_reconciliation_2026.csv'))
})
