/**
 * Sprint 129 / Sprint 548: Revenue Testing page tests
 * Refactored to use shared toolPageScenarios harness.
 */
import { act } from 'react'
import RevenueTestingPage from '@/app/tools/revenue-testing/page'
import { useAuthSession } from '@/contexts/AuthSessionContext'
import { useFileUpload } from '@/hooks/useFileUpload'
import { useRevenueTesting } from '@/hooks/useRevenueTesting'
import { fireEvent, render, screen } from '@/test-utils'
import { runStandardToolPageScenarios } from './helpers/toolPageScenarios'

jest.mock('@/contexts/AuthSessionContext', () => ({
  useAuthSession: jest.fn(() => ({
    user: { is_verified: true, tier: 'professional' }, isAuthenticated: true, isLoading: false, logout: jest.fn(), token: 'test-token',
  })),
}))

jest.mock('@/hooks/useRevenueTesting', () => ({
  useRevenueTesting: jest.fn(() => ({ status: 'idle', result: null, error: null, runTests: jest.fn(), reset: jest.fn() })),
}))

jest.mock('@/hooks/useFileUpload', () => ({
  useFileUpload: jest.fn(() => ({
    isDragging: false, fileInputRef: { current: null },
    handleDrop: jest.fn(), handleDragOver: jest.fn(), handleDragLeave: jest.fn(), handleFileSelect: jest.fn(),
  })),
}))

jest.mock('@/hooks/useTestingExport', () => ({
  useTestingExport: jest.fn(() => ({ exporting: null, lastExportSuccess: null, handleExportMemo: jest.fn(), handleExportCSV: jest.fn() })),
}))

jest.mock('@/hooks/useCanvasAccentSync', () => ({ useCanvasAccentSync: jest.fn() }))

jest.mock('@/components/shared/proof', () => ({
  ProofSummaryBar: () => <div data-testid="proof-summary-bar">Proof</div>,
  ProofPanel: () => <div data-testid="proof-panel">Panel</div>,
  extractRevenueProof: () => ({}),
}))

jest.mock('@/components/revenueTesting', () => ({
  RevenueScoreCard: () => <div data-testid="revenue-score-card">ScoreCard</div>,
  RevenueTestResultGrid: () => <div data-testid="revenue-test-grid">Grid</div>,
  RevenueDataQualityBadge: () => <div data-testid="revenue-quality-badge">Quality</div>,
  FlaggedRevenueTable: () => <div data-testid="revenue-flagged-table">Flagged</div>,
}))

jest.mock('framer-motion', () => ({
  motion: { div: ({ initial, animate, exit, transition, variants, whileHover, whileInView, whileTap, viewport, layout, layoutId, children, ...rest }: any) => <div {...rest}>{children}</div> },
  AnimatePresence: ({ children }: any) => <>{children}</>,
}))

runStandardToolPageScenarios({
  name: 'RevenueTestingPage',
  Component: RevenueTestingPage,
  getToolHookMock: () => useRevenueTesting as jest.Mock,
  heroText: 'Revenue Testing',
  uploadPromptPattern: /Upload Revenue GL Extract/,
  loadingTextPattern: /Running revenue test battery/,
  successTestIds: ['revenue-score-card', 'revenue-test-grid', 'revenue-flagged-table'],
  infoCardLabels: ['Structural Tests', 'Statistical Tests', 'Advanced Tests'],
  mockSuccessResult: { composite_score: {}, test_results: [], data_quality: {}, column_detection: {} },
})

/* Sprint 924 (QE-3): a wrong type or an oversized file gets a message and is not uploaded. */
describe('RevenueTestingPage: refused files', () => {
  const lastUploadHandler = () =>
    (useFileUpload as jest.Mock).mock.calls.at(-1)![0] as (file: File) => Promise<void>
  const pick = (name: string, size?: number) => {
    const file = new File(['a'], name)
    if (size) Object.defineProperty(file, 'size', { value: size })
    return file
  }

  beforeEach(() => {
    // A paid plan, so the upload zone (and the message under it) is not behind the plan gate.
    ;(useAuthSession as jest.Mock).mockReturnValue({
      user: { is_verified: true, tier: 'solo' }, isAuthenticated: true, isLoading: false, logout: jest.fn(), token: 'test-token',
    })
  })

  it.each([
    ['photo.png', undefined, /Unsupported file format/],
    ['ledger.csv', 200 * 1024 * 1024, /File is too large/],
  ])('%s is refused with a message', async (name, size, message) => {
    const runTests = jest.fn()
    ;(useRevenueTesting as jest.Mock).mockReturnValue({ status: 'idle', result: null, error: '', runTests, reset: jest.fn() })
    render(<RevenueTestingPage />)
    await act(async () => {
      await lastUploadHandler()(pick(name, size))
    })
    expect(screen.getByTestId('file-problem')).toHaveTextContent(message)
    expect(runTests).not.toHaveBeenCalled()
  })

  it('an accepted file is uploaded with no message', async () => {
    const runTests = jest.fn()
    ;(useRevenueTesting as jest.Mock).mockReturnValue({ status: 'idle', result: null, error: '', runTests, reset: jest.fn() })
    render(<RevenueTestingPage />)
    await act(async () => {
      await lastUploadHandler()(pick('ledger.csv'))
    })
    expect(screen.queryByTestId('file-problem')).toBeNull()
    expect(runTests).toHaveBeenCalledTimes(1)
  })
})

/* Sprint 977: the route accepted a prior-period total and period dates; the page now sends them. */
describe('RevenueTestingPage: run details', () => {
  const lastUploadHandler = () =>
    (useFileUpload as jest.Mock).mock.calls.at(-1)![0] as (file: File) => Promise<void>

  beforeEach(() => {
    ;(useAuthSession as jest.Mock).mockReturnValue({
      user: { is_verified: true, tier: 'solo' }, isAuthenticated: true, isLoading: false, logout: jest.fn(), token: 'test-token',
    })
  })

  it('sends the prior-period total and period dates entered before the upload', async () => {
    const runTests = jest.fn()
    ;(useRevenueTesting as jest.Mock).mockReturnValue({ status: 'idle', result: null, error: '', runTests, reset: jest.fn() })
    render(<RevenueTestingPage />)
    fireEvent.change(screen.getByLabelText(/Prior-period revenue/), { target: { value: '1250000' } })
    fireEvent.change(screen.getByLabelText(/Period start/), { target: { value: '2026-01-01' } })
    fireEvent.change(screen.getByLabelText(/Period end/), { target: { value: '2026-12-31' } })
    await act(async () => {
      await lastUploadHandler()(new File(['a'], 'ledger.csv'))
    })
    expect(runTests).toHaveBeenCalledWith(expect.any(File), {
      priorPeriodTotal: 1250000, periodStart: '2026-01-01', periodEnd: '2026-12-31',
    })
  })

  it('sends nothing extra when the run details are left blank', async () => {
    const runTests = jest.fn()
    ;(useRevenueTesting as jest.Mock).mockReturnValue({ status: 'idle', result: null, error: '', runTests, reset: jest.fn() })
    render(<RevenueTestingPage />)
    await act(async () => {
      await lastUploadHandler()(new File(['a'], 'ledger.csv'))
    })
    expect(runTests).toHaveBeenCalledWith(expect.any(File), {
      priorPeriodTotal: undefined, periodStart: undefined, periodEnd: undefined,
    })
  })
})
