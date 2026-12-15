/**
 * Sprint 961 — AR aging with a sub-ledger failed from the page: the API refuses a
 * sub-ledger run without `as_of_date` and the page never sent one. The page now asks
 * for the as-of date (required with a sub-ledger) and the optional prior-period figures.
 */
import { fireEvent, render, screen } from '@testing-library/react'
import ARAgingPage from '@/app/tools/ar-aging/page'
import { useARAging } from '@/hooks/useARAging'

jest.mock('@/contexts/AuthSessionContext', () => ({
  useAuthSession: jest.fn(() => ({
    user: { is_verified: true, tier: 'enterprise' }, isAuthenticated: true, isLoading: false, logout: jest.fn(), token: 'test-token',
  })),
}))
jest.mock('@/utils/telemetry', () => ({ trackEvent: jest.fn() }))
jest.mock('@/hooks/useARAging', () => ({ useARAging: jest.fn() }))
jest.mock('@/hooks/useTestingExport', () => ({
  useTestingExport: jest.fn(() => ({ exporting: null, handleExportMemo: jest.fn(), handleExportCSV: jest.fn() })),
}))
jest.mock('@/hooks/useCanvasAccentSync', () => ({ useCanvasAccentSync: jest.fn() }))
jest.mock('framer-motion', () => ({
  motion: { div: ({ initial, animate, exit, transition, variants, whileHover, whileInView, whileTap, viewport, layout, layoutId, children, ...rest }: any) => <div {...rest}>{children}</div> },
  AnimatePresence: ({ children }: any) => <>{children}</>,
}))

const runTests = jest.fn()

beforeEach(() => {
  runTests.mockReset()
  ;(useARAging as jest.Mock).mockReturnValue({ status: 'idle', result: null, error: '', runTests, reset: jest.fn() })
})

function pickFiles(withSubledger: boolean) {
  const inputs = document.querySelectorAll('input[type="file"]')
  fireEvent.change(inputs[0], { target: { files: [new File(['a,b'], 'tb.csv', { type: 'text/csv' })] } })
  if (withSubledger) {
    fireEvent.change(inputs[1], { target: { files: [new File(['a,b'], 'sl.csv', { type: 'text/csv' })] } })
  }
}

describe('AR aging run details', () => {
  it('requires an as-of date before a sub-ledger run and sends it', () => {
    render(<ARAgingPage />)
    pickFiles(true)
    const run = screen.getByRole('button', { name: /Run AR Aging Analysis \(Full Mode\)/ })
    expect(run).toBeDisabled()

    fireEvent.change(screen.getByLabelText(/As-of date/), { target: { value: '2026-12-31' } })
    fireEvent.change(screen.getByLabelText(/Prior-period DSO/), { target: { value: '42.5' } })
    expect(run).toBeEnabled()
    fireEvent.click(run)

    expect(runTests).toHaveBeenCalledTimes(1)
    const [, sl, options] = runTests.mock.calls[0]
    expect(sl).toBeInstanceOf(File)
    expect(options).toEqual({ asOfDate: '2026-12-31', priorPeriodDso: 42.5, beginningArBalance: undefined, collectionsTotal: undefined })
  })

  it('runs a trial-balance-only analysis without an as-of date', () => {
    render(<ARAgingPage />)
    pickFiles(false)
    const run = screen.getByRole('button', { name: /Run AR Aging Analysis \(TB-Only\)/ })
    expect(run).toBeEnabled()
    fireEvent.click(run)
    expect(runTests).toHaveBeenCalledWith(expect.any(File), undefined, expect.objectContaining({ asOfDate: undefined }))
  })
})

describe('arAgingFormFields', () => {
  const { arAgingFormFields } = jest.requireActual('@/hooks/useARAging')

  it('names the fields the API reads', () => {
    expect(arAgingFormFields({ asOfDate: '2026-12-31', priorPeriodDso: 40, beginningArBalance: 1000, collectionsTotal: 0 })).toEqual([
      ['as_of_date', '2026-12-31'],
      ['prior_period_dso', '40'],
      ['beginning_ar_balance', '1000'],
      ['collections_total', '0'],
    ])
    expect(arAgingFormFields({})).toEqual([])
  })
})
