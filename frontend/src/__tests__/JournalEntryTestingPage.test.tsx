/**
 * Sprint 96.5 / Sprint 548: Journal Entry Testing page tests
 * Refactored to use shared toolPageScenarios harness.
 */
import { act } from 'react'
import JournalEntryTestingPage from '@/app/tools/journal-entry-testing/page'
import { useAuthSession } from '@/contexts/AuthSessionContext'
import { useFileUpload } from '@/hooks/useFileUpload'
import { useJETesting } from '@/hooks/useJETesting'
import { render, screen } from '@/test-utils'
import jeTestingResponse from './fixtures/je-testing-response.json'
import { runStandardToolPageScenarios } from './helpers/toolPageScenarios'

jest.mock('@/contexts/AuthSessionContext', () => ({
  useAuthSession: jest.fn(() => ({
    user: { is_verified: true }, isAuthenticated: true, isLoading: false, logout: jest.fn(), token: 'test-token',
  })),
}))

jest.mock('@/hooks/useJETesting', () => ({
  useJETesting: jest.fn(() => ({ status: 'idle', result: null, error: null, runTests: jest.fn(), reset: jest.fn() })),
}))

jest.mock('@/hooks/useFileUpload', () => ({
  useFileUpload: jest.fn(() => ({
    isDragging: false, fileInputRef: { current: null },
    handleDrop: jest.fn(), handleDragOver: jest.fn(), handleDragLeave: jest.fn(), handleFileSelect: jest.fn(),
  })),
}))

jest.mock('@/hooks/useTestingExport', () => ({
  useTestingExport: jest.fn(() => ({ exporting: null, handleExportMemo: jest.fn(), handleExportCSV: jest.fn() })),
}))

jest.mock('@/components/jeTesting', () => ({
  JEScoreCard: ({ score }: { score: unknown }) => <div data-testid="je-score-card">ScoreCard</div>,
  TestResultGrid: () => <div data-testid="test-result-grid">Grid</div>,
  GLDataQualityBadge: () => <div data-testid="quality-badge">Quality</div>,
  BenfordChart: () => <div data-testid="benford-chart">Benford</div>,
  FlaggedEntryTable: () => <div data-testid="flagged-table">Flagged</div>,
  PairGroupsTable: () => null,
  SamplingPanel: () => <div data-testid="sampling-panel">Sampling</div>,
  HolidayCalendarPanel: () => <div data-testid="holiday-calendar-panel">Holiday calendar</div>,
}))

// Sprint 772a: page.tsx now imports BenfordChart via next/dynamic from
// the direct path, bypassing the barrel mock above. Re-mock the direct
// path so the chart still renders as a stub under jsdom.
jest.mock('@/components/jeTesting/BenfordChart', () => ({
  BenfordChart: () => <div data-testid="benford-chart">Benford</div>,
}))

jest.mock('@/hooks/useCanvasAccentSync', () => ({ useCanvasAccentSync: jest.fn() }))
jest.mock('@/components/shared/proof', () => ({
  ProofSummaryBar: () => <div data-testid="proof-summary-bar">Proof</div>,
  ProofPanel: () => null,
  extractJEProof: () => ({ overallLevel: 'adequate', overallScore: 75, categories: [] }),
}))
jest.mock('framer-motion', () => ({
  motion: { div: ({ initial, animate, exit, transition, variants, whileHover, whileInView, whileTap, viewport, layout, layoutId, children, ...rest }: any) => <div {...rest}>{children}</div> },
  AnimatePresence: ({ children }: any) => <>{children}</>,
}))

runStandardToolPageScenarios({
  name: 'JournalEntryTestingPage',
  Component: JournalEntryTestingPage,
  hasTierGating: true,
  getToolHookMock: () => useJETesting as jest.Mock,
  heroText: 'Journal Entry Testing',
  uploadPromptPattern: /Upload General Ledger Extract/,
  loadingTextPattern: /Running 19-test battery/,
  successTestIds: ['je-score-card', 'test-result-grid', 'flagged-table'],
  infoCardLabels: ['Structural Tests', 'Statistical Tests', 'Advanced Tests'],
  // Sprint 889 (14D): a body valid against JETestingResponse (checked by
  // backend/tests/test_sprint_889_frontend_fixtures_match_schemas.py), not empty objects.
  mockSuccessResult: jeTestingResponse,
})

/* Sprint 924 (QE-3): a wrong type or an oversized file gets a message and is not uploaded. */
describe('JournalEntryTestingPage: refused files', () => {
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
    ;(useJETesting as jest.Mock).mockReturnValue({ status: 'idle', result: null, error: '', runTests, reset: jest.fn() })
    render(<JournalEntryTestingPage />)
    await act(async () => {
      await lastUploadHandler()(pick(name, size))
    })
    expect(screen.getByTestId('file-problem')).toHaveTextContent(message)
    expect(runTests).not.toHaveBeenCalled()
  })

  it('an accepted file is uploaded with no message', async () => {
    const runTests = jest.fn()
    ;(useJETesting as jest.Mock).mockReturnValue({ status: 'idle', result: null, error: '', runTests, reset: jest.fn() })
    render(<JournalEntryTestingPage />)
    await act(async () => {
      await lastUploadHandler()(pick('ledger.csv'))
    })
    expect(screen.queryByTestId('file-problem')).toBeNull()
    expect(runTests).toHaveBeenCalledTimes(1)
  })
})
