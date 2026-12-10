/**
 * Sprint 924 (QE-3): a file of the wrong type, or over the size limit, is refused before
 * upload with a message under the drop zone. Before, eight tools ignored a wrong type without
 * a word, and an oversized file was sent in full before the server answered 413.
 *
 * The AP, JE and revenue pages (and through the AP page, the shared shell that fixed assets,
 * inventory and payroll also use) are covered in their own page tests; this file covers the
 * helper, AR aging's two drop zones and both sampling panels.
 */
import { act, renderHook } from '@testing-library/react'
import ARAgingPage from '@/app/tools/ar-aging/page'
import { SamplingDesignPanel } from '@/components/statisticalSampling/SamplingDesignPanel'
import { SamplingEvaluationPanel } from '@/components/statisticalSampling/SamplingEvaluationPanel'
import { useARAging } from '@/hooks/useARAging'
import { useUploadFileCheck } from '@/hooks/useUploadFileCheck'
import { DEFAULT_UPLOAD_CAPABILITIES, uploadFileProblem } from '@/utils/fileFormats'
import { fireEvent, render, screen } from '@/test-utils'

jest.mock('@/contexts/AuthSessionContext', () => ({
  useAuthSession: jest.fn(() => ({
    user: { is_verified: true, tier: 'solo' }, isAuthenticated: true, isLoading: false, logout: jest.fn(), token: 'test-token',
  })),
}))
jest.mock('@/utils/apiClient', () => ({
  apiGet: jest.fn(() => Promise.resolve({ ok: false })),
  apiPost: jest.fn(),
  apiFetch: jest.fn(),
}))
jest.mock('@/utils/telemetry', () => ({ trackEvent: jest.fn() }))
jest.mock('@/hooks/useARAging', () => ({
  useARAging: jest.fn(() => ({ status: 'idle', result: null, error: '', runTests: jest.fn(), reset: jest.fn() })),
}))
jest.mock('@/hooks/useTestingExport', () => ({
  useTestingExport: jest.fn(() => ({ exporting: null, handleExportMemo: jest.fn(), handleExportCSV: jest.fn() })),
}))
jest.mock('@/hooks/useCanvasAccentSync', () => ({ useCanvasAccentSync: jest.fn() }))
jest.mock('framer-motion', () => ({
  motion: {
    div: ({ initial, animate, exit, transition, variants, whileHover, whileInView, whileTap, viewport, layout, layoutId, children, ...rest }: any) => <div {...rest}>{children}</div>,
  },
  AnimatePresence: ({ children }: any) => <>{children}</>,
}))

const pick = (name: string, size?: number) => {
  const file = new File(['a'], name)
  if (size) Object.defineProperty(file, 'size', { value: size })
  return file
}
const TOO_LARGE = DEFAULT_UPLOAD_CAPABILITIES.max_file_size_bytes + 1

describe('uploadFileProblem', () => {
  it('names a wrong type', () => {
    expect(uploadFileProblem(pick('photo.png'))).toMatch(/Unsupported file format/)
    expect(uploadFileProblem(pick('no-extension'))).toMatch(/Unsupported file format/)
  })
  it('names a file over the limit', () => {
    expect(uploadFileProblem(pick('ledger.csv', TOO_LARGE))).toMatch(/File is too large.*100 MB/)
  })
  it('passes a file at the limit', () => {
    expect(uploadFileProblem(pick('ledger.csv', DEFAULT_UPLOAD_CAPABILITIES.max_file_size_bytes))).toBeNull()
    expect(uploadFileProblem(pick('Ledger.XLSX'))).toBeNull()
  })
})

describe('useUploadFileCheck', () => {
  it('keeps the reason a file was refused until the next good file or clear()', () => {
    const { result } = renderHook(() => useUploadFileCheck())
    let ok = true
    act(() => { ok = result.current.check(pick('photo.png')) })
    expect(ok).toBe(false)
    expect(result.current.problem).toMatch(/Unsupported/)
    act(() => { ok = result.current.check(pick('ledger.csv')) })
    expect(ok).toBe(true)
    expect(result.current.problem).toBeNull()
    act(() => { result.current.check(pick('ledger.csv', TOO_LARGE)) })
    expect(result.current.problem).toMatch(/too large/)
    act(() => { result.current.clear() })
    expect(result.current.problem).toBeNull()
  })
})

describe('AR aging drop zones', () => {
  const dropOn = (zone: HTMLElement, file: File) =>
    fireEvent.drop(zone, { dataTransfer: { files: [file] } })
  const zones = () => screen.getAllByRole('button').filter(el => el.querySelector('input[type="file"]'))

  it.each([
    ['trial balance', 0],
    ['sub-ledger', 1],
  ])('a wrong type on the %s zone shows a message and is not selected', (_label, index) => {
    render(<ARAgingPage />)
    dropOn(zones()[index]!, pick('photo.png'))
    expect(screen.getByTestId('file-problem')).toHaveTextContent(/Unsupported file format/)
    expect(screen.queryByText('photo.png')).toBeNull()
  })

  it('an oversized trial balance is refused; a good file then clears the message', () => {
    const runTests = jest.fn()
    ;(useARAging as jest.Mock).mockReturnValue({ status: 'idle', result: null, error: '', runTests, reset: jest.fn() })
    render(<ARAgingPage />)
    dropOn(zones()[0]!, pick('tb.csv', TOO_LARGE))
    expect(screen.getByTestId('file-problem')).toHaveTextContent(/File is too large/)
    dropOn(zones()[0]!, pick('tb.csv'))
    expect(screen.queryByTestId('file-problem')).toBeNull()
    expect(runTests).not.toHaveBeenCalled()
  })
})

describe('sampling panels', () => {
  const chooseFile = (file: File) => {
    const input = document.querySelector('input[type="file"]') as HTMLInputElement
    fireEvent.change(input, { target: { files: [file] } })
  }

  it.each([
    ['design', () => <SamplingDesignPanel status="idle" error="" onRun={jest.fn()} isVerified />],
    ['evaluation', () => <SamplingEvaluationPanel status="idle" error="" designResult={null} onRun={jest.fn()} isVerified />],
  ])('the %s panel names a refused file instead of ignoring it', (_name, Panel) => {
    render(Panel())
    chooseFile(pick('photo.png'))
    expect(screen.getByTestId('file-problem')).toHaveTextContent(/Unsupported file format/)
    chooseFile(pick('population.csv', TOO_LARGE))
    expect(screen.getByTestId('file-problem')).toHaveTextContent(/File is too large/)
    expect(screen.queryByText('population.csv')).toBeNull()
    chooseFile(pick('population.csv'))
    expect(screen.queryByTestId('file-problem')).toBeNull()
    expect(screen.getByText('population.csv')).toBeInTheDocument()
  })
})
