/**
 * AR Aging page tests, on the shared toolPageScenarios harness.
 */
import ARAgingPage from '@/app/tools/ar-aging/page'
import { ARAgingScheduleTable } from '@/components/arAging/ARAgingScheduleTable'
import { useARAging } from '@/hooks/useARAging'
import { render, screen } from '@/test-utils'
import { runStandardToolPageScenarios } from './helpers/toolPageScenarios'

jest.mock('@/contexts/AuthSessionContext', () => ({
  useAuthSession: jest.fn(() => ({
    user: { is_verified: true, tier: 'enterprise' }, isAuthenticated: true, isLoading: false, logout: jest.fn(), token: 'test-token',
  })),
}))

jest.mock('@/utils/telemetry', () => ({ trackEvent: jest.fn() }))

jest.mock('@/hooks/useARAging', () => ({
  useARAging: jest.fn(() => ({ status: 'idle', result: null, error: null, runTests: jest.fn(), reset: jest.fn() })),
}))

jest.mock('@/hooks/useTestingExport', () => ({
  useTestingExport: jest.fn(() => ({ exporting: null, handleExportMemo: jest.fn(), handleExportCSV: jest.fn() })),
}))

jest.mock('@/components/arAging', () => ({
  ARAgingScheduleTable: () => <div data-testid="ar-aging-schedule">Schedule</div>,
  ARScoreCard: () => <div data-testid="ar-score-card">ScoreCard</div>,
  ARTestResultGrid: () => <div data-testid="ar-test-grid">Grid</div>,
  ARDataQualityBadge: () => <div data-testid="ar-quality-badge">Quality</div>,
  FlaggedARTable: () => <div data-testid="ar-flagged-table">Flagged</div>,
}))

jest.mock('@/hooks/useCanvasAccentSync', () => ({ useCanvasAccentSync: jest.fn() }))
jest.mock('framer-motion', () => ({
  motion: { div: ({ initial, animate, exit, transition, variants, whileHover, whileInView, whileTap, viewport, layout, layoutId, children, ...rest }: any) => <div {...rest}>{children}</div> },
  AnimatePresence: ({ children }: any) => <>{children}</>,
}))

runStandardToolPageScenarios({
  name: 'ARAgingPage',
  Component: ARAgingPage,
  getToolHookMock: () => useARAging as jest.Mock,
  heroText: 'AR Aging Analysis',
  uploadPromptPattern: /Trial Balance/,
  loadingTextPattern: /Running.*AR aging battery/,
  successTestIds: ['ar-score-card', 'ar-test-grid', 'ar-flagged-table'],
  infoCardLabels: ['Structural Tests', 'Statistical Tests', 'Advanced Tests'],
  mockSuccessResult: { composite_score: {}, test_results: [], data_quality: {}, tb_column_detection: {}, sl_column_detection: {}, ar_summary: {} },
  hasTierGating: true,
  memoBodyFields: {
    aging_schedule: [{ bucket: 'Current (0-30)', count: 1, amount: 4000, percentage: 44.4 }],
  },
})

describe('the aging schedule', () => {
  const schedule = [
    { bucket: 'Current (0-30)', count: 1, amount: 400, percentage: 66.7 },
    { bucket: 'Not aged', count: 1, amount: 200, percentage: 33.3 },
  ]

  it('lists items whose age could not be read and totals to the ledger', () => {
    render(<ARAgingScheduleTable schedule={schedule} />)
    expect(screen.getByRole('row', { name: 'Not aged 1 $200.00 33.3%' })).toBeInTheDocument()
    expect(screen.getByRole('row', { name: /Total 2 \$600\.00/ })).toBeInTheDocument()
    expect(screen.getByText(/not counted as past due/)).toBeInTheDocument()
  })

  it('has no note when every item has an age', () => {
    render(<ARAgingScheduleTable schedule={schedule.slice(0, 1)} />)
    expect(screen.queryByText(/not counted as past due/)).not.toBeInTheDocument()
  })
})
