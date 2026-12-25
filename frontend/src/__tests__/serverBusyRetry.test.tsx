/**
 * Sprint 1013: a busy-server 503 is retried after the stated delay with the same request,
 * so an upload completes without the user choosing the file again, and the user is told why.
 */
import { renderHook, act } from '@testing-library/react'
import { ToastProvider } from '@/contexts/ToastContext'
import { ToastContainer } from '@/components/shared/ToastContainer'
import { useAuditUpload } from '@/hooks/useAuditUpload'
import { apiDownload } from '@/utils/downloadAdapter'
import {
  MAX_BUSY_RETRIES,
  SERVER_BUSY_EVENT,
  busyRetrySeconds,
  serverBusyMessage,
} from '@/utils/serverBusy'
import { getActionableError } from '@/utils/uploadErrors'
import { uploadFetch } from '@/utils/uploadTransport'
import { render, screen } from '@/test-utils'

jest.mock('framer-motion', () => ({
  motion: {
    div: ({ initial, animate, exit, transition, variants, whileHover, whileTap, layout, layoutId, children, ...rest }: any) =>
      <div {...rest}>{children}</div>,
  },
  AnimatePresence: ({ children }: any) => <>{children}</>,
}))

jest.mock('@/contexts/AuthSessionContext', () => ({
  useAuthSession: jest.fn(() => ({ token: 'cookie', user: { email: 'u@test.com', is_verified: true } })),
}))

jest.mock('@/contexts/EngagementContext', () => ({
  useOptionalEngagementContext: jest.fn(() => null),
}))

jest.mock('@/utils/constants', () => ({
  API_URL: 'http://test',
  DOWNLOAD_TIMEOUT: 60000,
}))

jest.mock('@/utils/apiClient', () => ({
  getCsrfToken: jest.fn(() => 'csrf'),
}))

jest.mock('@/utils/authMiddleware', () => ({
  injectAuthHeaders: jest.fn(),
  CSRF_METHODS: new Set(['POST', 'PUT', 'PATCH', 'DELETE']),
  getCsrfToken: jest.fn(() => 'csrf'),
  renewSessionAfter401: jest.fn(async () => false),
}))

jest.mock('@/lib/unexportedResults', () => ({
  markResultsExported: jest.fn(),
  useUnexportedResultsGuard: jest.fn(),
}))

const BUSY_TEXT = 'The server is finishing another large analysis. Please try again in 3 seconds.'

function busyResponse(seconds = 3) {
  const body = { code: 'SERVER_BUSY', message: BUSY_TEXT, detail: BUSY_TEXT, retry_after: seconds, request_id: 'r1' }
  const response = {
    ok: false,
    status: 503,
    headers: new Headers({ 'Retry-After': String(seconds) }),
    json: async () => body,
    clone: () => response,
  }
  return response
}

function okResponse(data: unknown) {
  return { ok: true, status: 200, headers: new Headers(), json: async () => data, blob: async () => new Blob(['x']) }
}

const mockFetch = jest.fn()

beforeEach(() => {
  jest.useFakeTimers()
  mockFetch.mockReset()
  global.fetch = mockFetch
})

afterEach(() => {
  jest.useRealTimers()
})

/** Run a promise while advancing fake timers until it settles. */
async function settle<T>(promise: Promise<T>): Promise<T> {
  let done = false
  const tracked = promise.finally(() => { done = true })
  for (let i = 0; i < 200 && !done; i++) {
    await jest.advanceTimersByTimeAsync(1000)
  }
  return tracked
}

describe('uploadFetch on a busy server', () => {
  it('waits the stated delay, sends the same FormData again and succeeds', async () => {
    const events: number[] = []
    const onBusy = (e: Event) => events.push((e as CustomEvent<{ seconds: number }>).detail.seconds)
    window.addEventListener(SERVER_BUSY_EVENT, onBusy)
    mockFetch.mockResolvedValueOnce(busyResponse(3)).mockResolvedValueOnce(okResponse({ score: 1 }))

    const formData = new FormData()
    const promise = uploadFetch('/audit/ap-payments', formData, null)
    await jest.advanceTimersByTimeAsync(2000)
    expect(mockFetch).toHaveBeenCalledTimes(1) // still waiting out the 3 seconds
    const result = await settle(promise)
    window.removeEventListener(SERVER_BUSY_EVENT, onBusy)

    expect(result).toEqual({ ok: true, status: 200, data: { score: 1 } })
    expect(mockFetch).toHaveBeenCalledTimes(2)
    expect(mockFetch.mock.calls[1][1].body).toBe(formData)
    expect(events).toEqual([3])
  })

  it('does not retry a 503 that is not the busy refusal', async () => {
    mockFetch.mockResolvedValue({
      ok: false, status: 503, headers: new Headers(), json: async () => ({ code: 'HTTP_503', message: 'down' }),
    })
    const result = await settle(uploadFetch('/audit/ap-payments', new FormData(), null))
    expect(mockFetch).toHaveBeenCalledTimes(1)
    expect(result.ok).toBe(false)
  })

  it('gives up after the retry limit and shows the server message', async () => {
    mockFetch.mockImplementation(async () => busyResponse(1))
    const result = await settle(uploadFetch('/audit/ap-payments', new FormData(), null))
    expect(mockFetch).toHaveBeenCalledTimes(MAX_BUSY_RETRIES + 1)
    expect(result).toMatchObject({ ok: false, status: 503, errorCode: 'SERVER_BUSY', error: BUSY_TEXT })
    expect(getActionableError('AP Testing', 503, result.errorCode, result.error)).toBe(BUSY_TEXT)
  })
})

describe('useAuditUpload on a busy server', () => {
  it('completes without the user choosing the file again', async () => {
    mockFetch.mockResolvedValueOnce(busyResponse(2)).mockResolvedValueOnce(okResponse({ score: 95 }))
    const { result } = renderHook(() => useAuditUpload({
      endpoint: '/audit/ap-payments',
      toolName: 'AP Testing',
      buildFormData: (...files: File[]) => {
        const fd = new FormData()
        files.forEach(f => fd.append('file', f))
        return fd
      },
      parseResult: (data: unknown) => data as { score: number },
    }))
    const file = new File(['Vendor,Amount\nAcme,1\n'], 'ap.csv')

    let run: Promise<void> = Promise.resolve()
    act(() => { run = result.current.run(file) })
    await act(async () => { await jest.advanceTimersByTimeAsync(500) })
    expect(result.current.status).toBe('loading') // waiting, not failed
    await act(async () => { await settle(run) })

    expect(result.current.status).toBe('success')
    expect(result.current.result).toEqual({ score: 95 })
    expect(mockFetch).toHaveBeenCalledTimes(2)
    const sent = mockFetch.mock.calls[1][1].body as FormData
    expect(sent.get('file')).toBe(file)
  })
})

describe('apiDownload on a busy server', () => {
  it('retries a busy export after the stated delay and downloads it', async () => {
    mockFetch.mockResolvedValueOnce(busyResponse(2)).mockResolvedValueOnce(okResponse(null))
    const result = await settle(apiDownload('/export/csv/ap-testing', null, { method: 'POST', jsonBody: '{"a":1}' }))
    expect(result.ok).toBe(true)
    expect(mockFetch).toHaveBeenCalledTimes(2)
    expect(mockFetch.mock.calls[1][1].body).toBe('{"a":1}')
  })
})

describe('the busy message', () => {
  it('appears as a toast while the request waits', async () => {
    render(
      <ToastProvider>
        <ToastContainer />
      </ToastProvider>,
    )
    act(() => {
      window.dispatchEvent(new CustomEvent(SERVER_BUSY_EVENT, { detail: { seconds: 10 } }))
    })
    expect(screen.getByText('Server busy')).toBeInTheDocument()
    expect(screen.getByText(serverBusyMessage(10))).toBeInTheDocument()
    expect(serverBusyMessage(10)).toBe(
      "The server is finishing another large analysis. Trying again in 10 seconds. You don't need to do anything.",
    )
  })

  it('reads the delay from the body, then the header, within bounds', () => {
    const headers = (v?: string) => ({ headers: new Headers(v ? { 'Retry-After': v } : {}) })
    expect(busyRetrySeconds(headers('7'), { retry_after: 4 })).toBe(4)
    expect(busyRetrySeconds(headers('7'), {})).toBe(7)
    expect(busyRetrySeconds(headers(), null)).toBe(10)
    expect(busyRetrySeconds(headers('600'), null)).toBe(60)
    expect(busyRetrySeconds(headers(), { retry_after: 0.2 })).toBe(1)
  })
})
