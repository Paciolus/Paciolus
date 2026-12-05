/**
 * Sprint 860 (CEO decision 2026-12-05): the Sources panel shows each statutory
 * figure with its value, the IRS document (a link, new tab) and the quoted
 * sentence, plus the sign-off line, for the selected tax year.
 */
import { useAuthSession } from '@/contexts/AuthSessionContext'
import { TaxFigureSources } from '@/components/shared/TaxFigureSources'
import type { TaxFigureSourcesResponse } from '@/types/taxFigureSources'
import { apiGet } from '@/utils/apiClient'
import { fireEvent, render, screen, waitFor } from '@/test-utils'

jest.mock('@/contexts/AuthSessionContext', () => ({
  useAuthSession: jest.fn(),
}))

jest.mock('@/utils/apiClient', () => ({
  apiGet: jest.fn(),
}))

const mockApiGet = apiGet as jest.Mock
const mockUseAuthSession = useAuthSession as jest.Mock

function sources(year: number, overrides: Partial<TaxFigureSourcesResponse> = {}): TaxFigureSourcesResponse {
  const wage = year === 2025 ? '$176,100' : '$184,500'
  return {
    tool: 'w2_reconciliation',
    tax_year: year,
    figures_from_tax_year: year,
    built_in_years: [2025, 2026],
    sources_read_on: year === 2025 ? '2026-12-05' : '2026-11-24',
    signed_off: true,
    signed_off_by: 'Collin McGee',
    signed_off_on: '2026-12-05',
    sign_off_line: `Tax year ${year} figures signed off by Collin McGee on 2026-12-05.`,
    figures: [
      {
        key: 'ss_wage_base',
        label: 'Social Security wage base',
        value: wage.replace(/[$,]/g, ''),
        display_value: wage,
        citation: `SSA ${year} contribution and benefit base`,
        source_url: `https://www.irs.gov/example-${year}`,
        excerpt: `The base limit is ${wage}.`,
      },
    ],
    ...overrides,
  }
}

describe('TaxFigureSources', () => {
  beforeEach(() => {
    jest.clearAllMocks()
    mockUseAuthSession.mockReturnValue({ token: 't' })
    mockApiGet.mockImplementation((url: string) => {
      const year = /tax_year=(\d+)/.exec(url)?.[1]
      return Promise.resolve({ ok: true, status: 200, data: sources(year ? Number(year) : 2026) })
    })
  })

  it('lists each figure with its value, linked document and quoted sentence, and the sign-off', async () => {
    render(<TaxFigureSources tool="w2_reconciliation" />)
    expect(mockApiGet).toHaveBeenCalledWith('/audit/w2-reconciliation/sources', 't')

    const table = await screen.findByRole('table', { name: /statutory figures for tax year 2026/i })
    expect(table).toBeInTheDocument()
    const value = screen.getByText('$184,500')
    expect(value).toHaveClass('font-mono')

    const link = screen.getByRole('link', { name: /SSA 2026 contribution and benefit base/i })
    expect(link).toHaveAttribute('href', 'https://www.irs.gov/example-2026')
    expect(link).toHaveAttribute('target', '_blank')
    expect(link).toHaveAttribute('rel', 'noopener noreferrer')
    expect(link).toHaveTextContent(/opens in a new tab/i)

    expect(screen.getByText('The base limit is $184,500.')).toBeInTheDocument()
    expect(screen.getByText('Tax year 2026 figures signed off by Collin McGee on 2026-12-05.')).toBeInTheDocument()
  })

  it('is a collapsible section with a keyboard-reachable summary', async () => {
    render(<TaxFigureSources tool="w2_reconciliation" />)
    const panel = screen.getByTestId('tax-figure-sources')
    expect(panel.tagName).toBe('DETAILS')
    expect(screen.getByText('Sources of the statutory figures').tagName).toBe('SUMMARY')
    await screen.findByRole('table')
  })

  it('follows the tax year of the latest run', async () => {
    const { rerender } = render(<TaxFigureSources tool="w2_reconciliation" taxYear={2026} />)
    await screen.findByText('$184,500')
    rerender(<TaxFigureSources tool="w2_reconciliation" taxYear={2025} />)
    expect(await screen.findByText('$176,100')).toBeInTheDocument()
    expect(mockApiGet).toHaveBeenLastCalledWith('/audit/w2-reconciliation/sources?tax_year=2025', 't')
  })

  it('switches year from its labelled selector', async () => {
    render(<TaxFigureSources tool="w2_reconciliation" />)
    await screen.findByText('$184,500')
    fireEvent.change(screen.getByLabelText('Tax year'), { target: { value: '2025' } })
    expect(await screen.findByText('$176,100')).toBeInTheDocument()
    expect(screen.queryByText('$184,500')).not.toBeInTheDocument()
  })

  it('says when an early 1099 year uses the first table', async () => {
    mockApiGet.mockResolvedValue({
      ok: true,
      status: 200,
      data: sources(2019, { tool: 'form_1099', figures_from_tax_year: 2025 }),
    })
    render(<TaxFigureSources tool="form_1099" taxYear={2019} />)
    expect(await screen.findByText(/uses the/)).toHaveTextContent('Tax year 2019 uses the 2025 figures.')
    expect(screen.getByRole('option', { name: '2025 and earlier' })).toBeInTheDocument()
  })

  it('shows the refusal instead of another year’s figures', async () => {
    mockApiGet.mockResolvedValue({ ok: false, status: 400, error: 'Tax year 2027 has no built-in figures.' })
    render(<TaxFigureSources tool="form_1099" taxYear={2027} />)
    await waitFor(() => expect(screen.getByRole('alert')).toHaveTextContent('Tax year 2027 has no built-in figures.'))
    expect(screen.queryByRole('table')).not.toBeInTheDocument()
  })
})
