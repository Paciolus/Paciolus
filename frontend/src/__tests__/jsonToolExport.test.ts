/**
 * A tool's CSV holds the result on screen, not form changes made after the run.
 *
 * Covers the factory behind the six tools that post a form: Segregation of Duties, 1099, W-2/W-3,
 * Book-to-Tax, Intercompany and Cash Flow Projector.
 */
import { act, renderHook } from '@testing-library/react'
import { createJsonAnalysisHook } from '@/hooks/createJsonAnalysisHook'

const mockPost = jest.fn()
const mockDownload = jest.fn()
const mockInfo = jest.fn()
const mockToast = { info: mockInfo }

jest.mock('@/contexts/AuthSessionContext', () => ({ useAuthSession: () => ({ token: 't' }) }))
jest.mock('@/contexts/EngagementContext', () => ({ useOptionalEngagementContext: () => null }))
jest.mock('@/contexts/ToastContext', () => ({ useToast: () => mockToast }))
jest.mock('@/utils/apiClient', () => ({
  apiPost: (...args: unknown[]) => mockPost(...args),
  apiDownload: (...args: unknown[]) => mockDownload(...args),
  downloadBlob: jest.fn(),
}))

const useTool = createJsonAnalysisHook<{ rate: string }, { tax: number }>({
  endpoint: '/run', exportEndpoint: '/csv', toolName: 'Tool', analyzeErrorMessage: 'failed',
  exportFilename: payload => `tax_${payload.rate}.csv`,
})
const exported = () => mockDownload.mock.calls.at(-1)?.[2].body

beforeEach(() => {
  jest.clearAllMocks()
  mockPost.mockResolvedValue({ ok: true, data: { tax: 21 } })
  mockDownload.mockResolvedValue({ ok: true, blob: new Blob(['x']) })
})

it('exports the inputs of the run and says the form has changed since', async () => {
  const { result } = renderHook(() => useTool())
  await act(async () => { await result.current.analyze({ rate: '0.21' }) })

  await act(async () => { await result.current.exportCsv({ rate: '0.21' }) })
  expect(mockInfo).not.toHaveBeenCalled()

  await act(async () => { await result.current.exportCsv({ rate: '0.35' }) })
  expect(exported()).toEqual({ rate: '0.21', methodology: null })
  expect(mockInfo).toHaveBeenCalledWith('The file matches the results on screen', expect.stringContaining('Run it again'))
})

it('a failed second run leaves the first result and its export in place', async () => {
  const { result } = renderHook(() => useTool())
  await act(async () => { await result.current.analyze({ rate: '0.21' }) })
  mockPost.mockResolvedValue({ ok: false, error: 'bad rate' })
  await act(async () => { await result.current.analyze({ rate: '9' }) })
  expect(result.current.result).toEqual({ tax: 21 })
  await act(async () => { await result.current.exportCsv({ rate: '9' }) })
  expect(exported()).toEqual({ rate: '0.21', methodology: null })
})

it('exports the form when nothing has been run', async () => {
  const { result } = renderHook(() => useTool())
  await act(async () => { await result.current.exportCsv({ rate: '0.35' }) })
  expect(exported()).toEqual({ rate: '0.35', methodology: null })
})
