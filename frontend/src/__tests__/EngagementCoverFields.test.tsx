/**
 * The TB page's Engagement Details reach the export requests.
 *
 * Each TB-page PDF request carries the panel's values (blank values left out, so
 * the cover prints "—" for those).
 */
import React from 'react'
import { act, fireEvent, render, renderHook, screen, waitFor } from '@testing-library/react'
import type { EngagementMetadata } from '@/components/diagnostic/EngagementDetailsPanel'
import { DEFAULT_ENGAGEMENT_METADATA, EngagementDetailsPanel } from '@/components/diagnostic/EngagementDetailsPanel'
import { DownloadReportButton } from '@/components/export/DownloadReportButton'
import { FinancialStatementsPreview } from '@/components/financialStatements/FinancialStatementsPreview'
import { useTrialBalanceExports } from '@/hooks/useTrialBalanceExports'
import type { AuditResult } from '@/types/diagnostic'
import type { LeadSheetGrouping } from '@/types/leadSheet'
import { diagnosticCoverFields, financialStatementsCoverFields, memoCoverFields } from '@/utils/engagementCoverFields'

jest.mock('framer-motion', () => {
  const R = require('react')
  const MOTION_PROPS = new Set([
    'initial', 'animate', 'exit', 'transition', 'variants', 'whileHover', 'whileTap',
    'whileFocus', 'whileInView', 'viewport', 'layout', 'layoutId', 'drag', 'custom',
  ])
  const strip = (props: Record<string, unknown>) =>
    Object.fromEntries(Object.entries(props).filter(([key]) => !MOTION_PROPS.has(key)))
  return {
    motion: new Proxy({}, {
      get: (_t, tag: string) => {
        const C = ({ children, ...rest }: any) => R.createElement(tag, strip(rest), children)
        C.displayName = `motion.${tag}`
        return C
      },
    }),
    AnimatePresence: ({ children }: any) => R.createElement(R.Fragment, null, children),
    useReducedMotion: () => true,
    useInView: () => true,
  }
})

const mockApiDownload = jest.fn()
// The button sits beside the Share link control, which reads the plan
// (Free here, so the control renders nothing).
jest.mock('@/contexts/AuthSessionContext', () => ({
  useAuthSession: () => ({ user: { tier: 'free' }, token: 'tok', isAuthenticated: true, isLoading: false }),
}))

jest.mock('@/utils/apiClient', () => ({
  apiDownload: (...args: unknown[]) => mockApiDownload(...args),
  downloadBlob: jest.fn(),
}))
jest.mock('@/utils', () => {
  const actual = jest.requireActual('@/utils')
  return { ...actual, downloadBlob: jest.fn() }
})
jest.mock('@/contexts/ToastContext', () => ({
  useToast: () => ({ error: jest.fn(), success: jest.fn(), info: jest.fn() }),
}))
jest.mock('@/contexts/EngagementContext', () => ({
  useOptionalEngagementContext: () => null,
}))

const DETAILS: EngagementMetadata = {
  entityName: '  Northwind Supply Co ',
  fiscalYearEnd: 'December 31, 2025',
  engagementPeriod: 'Year ended December 31, 2025',
  preparedBy: 'J. Preparer',
  reviewedBy: 'R. Reviewer',
  reportStatus: 'Final',
}

const okDownload = { ok: true, blob: new Blob(['x']), filename: 'f.pdf', error: null }

function lastBody(): Record<string, unknown> {
  const call = mockApiDownload.mock.calls.at(-1)
  return call[2].body as Record<string, unknown>
}

beforeEach(() => {
  jest.clearAllMocks()
  mockApiDownload.mockResolvedValue(okDownload)
})

describe('engagementCoverFields', () => {
  it('maps the panel to each request shape, trimmed', () => {
    expect(diagnosticCoverFields(DETAILS)).toEqual({
      client_name: 'Northwind Supply Co',
      fiscal_year_end: 'December 31, 2025',
      engagement_period: 'Year ended December 31, 2025',
      prepared_by: 'J. Preparer',
      reviewed_by: 'R. Reviewer',
      report_status: 'Final',
    })
    expect(financialStatementsCoverFields(DETAILS)).toEqual({
      entity_name: 'Northwind Supply Co',
      period_end: 'December 31, 2025',
      prepared_by: 'J. Preparer',
      reviewed_by: 'R. Reviewer',
      report_status: 'Final',
    })
    expect(memoCoverFields(DETAILS)).toEqual({
      client_name: 'Northwind Supply Co',
      fiscal_year_end: 'December 31, 2025',
      period_tested: 'Year ended December 31, 2025',
      prepared_by: 'J. Preparer',
      reviewed_by: 'R. Reviewer',
    })
  })

  it('leaves blank fields out so the cover prints a dash', () => {
    expect(diagnosticCoverFields({ ...DEFAULT_ENGAGEMENT_METADATA, preparedBy: '   ' })).toEqual({ report_status: 'Draft' })
    expect(memoCoverFields(DEFAULT_ENGAGEMENT_METADATA)).toEqual({})
    expect(diagnosticCoverFields(null)).toEqual({})
  })
})

describe('TB diagnostic PDF request', () => {
  const auditResult = { status: 'success', balanced: true } as unknown as AuditResult

  it('carries the engagement details', async () => {
    render(<DownloadReportButton auditResult={auditResult} filename="tb.csv" token="t" engagementMetadata={DETAILS} />)
    fireEvent.click(screen.getByText('Export Diagnostic Summary'))
    await waitFor(() => expect(mockApiDownload).toHaveBeenCalled())
    expect(mockApiDownload.mock.calls[0][0]).toBe('/export/pdf')
    expect(lastBody()).toMatchObject({
      client_name: 'Northwind Supply Co',
      fiscal_year_end: 'December 31, 2025',
      engagement_period: 'Year ended December 31, 2025',
      prepared_by: 'J. Preparer',
      reviewed_by: 'R. Reviewer',
      report_status: 'Final',
      filename: 'tb.csv',
    })
  })

  it('sends no names when the panel is blank', async () => {
    render(<DownloadReportButton auditResult={auditResult} filename="tb.csv" token="t" />)
    fireEvent.click(screen.getByText('Export Diagnostic Summary'))
    await waitFor(() => expect(mockApiDownload).toHaveBeenCalled())
    expect(lastBody()).not.toHaveProperty('prepared_by')
    expect(lastBody()).not.toHaveProperty('client_name')
  })
})

describe('Financial statements PDF request', () => {
  const grouping = {
    summaries: [],
    unclassified_count: 0,
    unclassified_accounts: [],
    total_accounts: 0,
  } as unknown as LeadSheetGrouping

  it('carries the engagement details', async () => {
    render(<FinancialStatementsPreview leadSheetGrouping={grouping} filename="tb.csv" token="t" engagementMetadata={DETAILS} />)
    fireEvent.click(screen.getByText('Financial Statements'))
    fireEvent.click(screen.getByText('Download PDF'))
    await waitFor(() => expect(mockApiDownload).toHaveBeenCalled())
    expect(mockApiDownload.mock.calls[0][0]).toBe('/export/financial-statements?format=pdf')
    expect(lastBody()).toMatchObject({
      entity_name: 'Northwind Supply Co',
      period_end: 'December 31, 2025',
      prepared_by: 'J. Preparer',
      reviewed_by: 'R. Reviewer',
      report_status: 'Final',
    })
  })
})

describe('TB-page memo requests', () => {
  it('the pre-flight memo carries the engagement details', async () => {
    const { result } = renderHook(() =>
      useTrialBalanceExports({
        auditResult: null,
        preflightReport: { issues: [] } as never,
        selectedFile: null,
        token: 't',
        engagementMetadata: DETAILS,
      }),
    )
    await act(async () => {
      await result.current.handlePreflightExportPDF()
    })
    expect(mockApiDownload.mock.calls[0][0]).toBe('/export/preflight-memo')
    expect(lastBody()).toMatchObject({
      client_name: 'Northwind Supply Co',
      period_tested: 'Year ended December 31, 2025',
      prepared_by: 'J. Preparer',
      reviewed_by: 'R. Reviewer',
    })
  })

  it('the population profile memo carries them; its CSV does not', async () => {
    const auditResult = { population_profile: { account_count: 2 } } as unknown as AuditResult
    const { result } = renderHook(() =>
      useTrialBalanceExports({ auditResult, preflightReport: null, selectedFile: null, token: 't', engagementMetadata: DETAILS }),
    )
    await act(async () => {
      await result.current.handlePopulationProfileExportPDF()
    })
    expect(lastBody()).toMatchObject({ prepared_by: 'J. Preparer', client_name: 'Northwind Supply Co' })
    await act(async () => {
      await result.current.handlePopulationProfileExportCSV()
    })
    expect(lastBody()).not.toHaveProperty('prepared_by')
  })

  it.each([
    ['population_profile', 'PopulationProfile'],
    ['expense_category_analytics', 'ExpenseCategory'],
    ['accrual_completeness', 'AccrualCompleteness'],
  ] as const)('the %s memo and CSV carry the notes on how the file was read', async (section, name) => {
    const reading_notes = ['1 value in “Debit” could not be read as a number.']
    const auditResult = { [section]: {}, data_quality: { reading_notes } } as unknown as AuditResult
    const { result } = renderHook(() =>
      useTrialBalanceExports({ auditResult, preflightReport: null, selectedFile: null, token: 't' }),
    )
    await act(async () => {
      await result.current[`handle${name}ExportPDF`]()
    })
    expect(lastBody()).toMatchObject({ reading_notes })
    await act(async () => {
      await result.current[`handle${name}ExportCSV`]()
    })
    expect(lastBody()).toMatchObject({ reading_notes })
  })
})

describe('EngagementDetailsPanel', () => {
  it('caps each text field at the backend limit (200)', () => {
    render(<EngagementDetailsPanel value={DEFAULT_ENGAGEMENT_METADATA} onChange={jest.fn()} />)
    fireEvent.click(screen.getByText('Engagement Details'))
    for (const label of [/Entity \/ Client Name/, /Fiscal Year End/, /Engagement Period/]) {
      expect(screen.getByLabelText(label)).toHaveAttribute('maxLength', '200')
    }
    const textInputs = screen.getAllByRole('textbox')
    expect(textInputs).toHaveLength(5)
    textInputs.forEach(input => expect(input).toHaveAttribute('maxLength', '200'))
  })
})
