/**
 * Sprint 96.5 / Sprint 548: AP Testing page tests
 * Refactored to use shared toolPageScenarios harness.
 */
import { act } from 'react'
import APTestingPage from '@/app/tools/ap-testing/page'
import { useAuthSession } from '@/contexts/AuthSessionContext'
import { useAPTesting } from '@/hooks/useAPTesting'
import { useFileUpload } from '@/hooks/useFileUpload'
import { render, screen } from '@/test-utils'
import { runStandardToolPageScenarios } from './helpers/toolPageScenarios'

jest.mock('@/contexts/AuthSessionContext', () => ({
  useAuthSession: jest.fn(() => ({
    user: { is_verified: true }, isAuthenticated: true, isLoading: false, logout: jest.fn(), token: 'test-token',
  })),
}))

jest.mock('@/hooks/useAPTesting', () => ({
  useAPTesting: jest.fn(() => ({ status: 'idle', result: null, error: null, runTests: jest.fn(), reset: jest.fn() })),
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

jest.mock('@/components/apTesting', () => ({
  APScoreCard: () => <div data-testid="ap-score-card">ScoreCard</div>,
  APTestResultGrid: () => <div data-testid="ap-test-grid">Grid</div>,
  APDataQualityBadge: () => <div data-testid="ap-quality-badge">Quality</div>,
  FlaggedPaymentTable: () => <div data-testid="ap-flagged-table">Flagged</div>,
}))

jest.mock('@/hooks/useCanvasAccentSync', () => ({ useCanvasAccentSync: jest.fn() }))
jest.mock('@/components/shared/proof', () => ({
  ProofSummaryBar: () => <div data-testid="proof-summary-bar">Proof</div>,
  ProofPanel: () => null,
  extractAPProof: () => ({ overallLevel: 'adequate', overallScore: 75, categories: [] }),
}))
jest.mock('framer-motion', () => ({
  motion: { div: ({ initial, animate, exit, transition, variants, whileHover, whileInView, whileTap, viewport, layout, layoutId, children, ...rest }: any) => <div {...rest}>{children}</div> },
  AnimatePresence: ({ children }: any) => <>{children}</>,
}))

runStandardToolPageScenarios({
  name: 'APTestingPage',
  Component: APTestingPage,
  hasTierGating: true,
  getToolHookMock: () => useAPTesting as jest.Mock,
  heroText: 'AP Payment Testing',
  uploadPromptPattern: /Upload AP Payment Register/,
  loadingTextPattern: /Running 14-test battery/,
  successTestIds: ['ap-score-card', 'ap-test-grid', 'ap-flagged-table'],
  infoCardLabels: ['Structural Tests', 'Statistical Tests', 'Fraud Indicators'],
  mockSuccessResult: { composite_score: {}, test_results: [], data_quality: {}, column_detection: {} },
  memoBodyFields: {
    duplicate_payment_summary: {
      exact_duplicate_count: 2, fuzzy_duplicate_count: 0, recovery_value_total: 151.42,
      vendor_rates: [{ vendor: 'Vendor 3', duplicate_payments: 2, total_payments: 6, duplicate_rate: 0.3333 }],
      monthly_trend: [{ month: '2025-03', duplicate_payments: 2 }], distinct_flagged_payments: 2,
    },
  },
})

/* Sprint 924 (QE-3): a wrong type or an oversized file gets a message and is not uploaded. */
describe('APTestingPage: refused files', () => {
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
    ;(useAPTesting as jest.Mock).mockReturnValue({ status: 'idle', result: null, error: '', runTests, reset: jest.fn() })
    render(<APTestingPage />)
    await act(async () => {
      await lastUploadHandler()(pick(name, size))
    })
    expect(screen.getByTestId('file-problem')).toHaveTextContent(message)
    expect(runTests).not.toHaveBeenCalled()
  })

  it('an accepted file is uploaded with no message', async () => {
    const runTests = jest.fn()
    ;(useAPTesting as jest.Mock).mockReturnValue({ status: 'idle', result: null, error: '', runTests, reset: jest.fn() })
    render(<APTestingPage />)
    await act(async () => {
      await lastUploadHandler()(pick('ledger.csv'))
    })
    expect(screen.queryByTestId('file-problem')).toBeNull()
    expect(runTests).toHaveBeenCalledTimes(1)
  })
})
