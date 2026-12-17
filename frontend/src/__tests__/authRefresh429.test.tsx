/**
 * Sprint 976: a 429 from /auth/refresh is "too many refreshes for now", not "session over".
 * The provider waits and tries once more; a second 429 never ends the session.
 */
import { ReactNode } from 'react'
import { renderHook, waitFor } from '@testing-library/react'
import { AuthProvider, useAuth } from '@/contexts/AuthContext'
import { refreshRetryDelayMs } from '@/contexts/AuthSessionContext'
import { setTokenRefreshCallback } from '@/utils'

jest.mock('next/navigation', () => ({
  useRouter: jest.fn(() => ({ push: jest.fn(), replace: jest.fn() })),
}))

jest.mock('@/utils', () => ({
  apiPost: jest.fn().mockResolvedValue({ ok: false, error: 'Not mocked' }),
  apiGet: jest.fn().mockResolvedValue({ ok: false, error: 'Not mocked' }),
  apiPut: jest.fn().mockResolvedValue({ ok: false, error: 'Not mocked' }),
  isAuthError: jest.fn(() => false),
  setTokenRefreshCallback: jest.fn(),
  fetchCsrfToken: jest.fn().mockResolvedValue(null),
  setCsrfToken: jest.fn(),
  getCsrfToken: jest.fn(() => null),
}))

function wrapper({ children }: { children: ReactNode }) {
  return <AuthProvider>{children}</AuthProvider>
}

const USER = { id: 1, email: 'test@example.com', name: 'Test', is_verified: true, is_active: true, created_at: '2024-01-01' }

function tooMany(retryAfter?: string): Response {
  return { ok: false, status: 429, headers: new Headers(retryAfter ? { 'Retry-After': retryAfter } : {}) } as Response
}

function okRefresh(): Response {
  return { ok: true, status: 200, headers: new Headers(), json: () => Promise.resolve({ user: USER }) } as Response
}

describe('refreshRetryDelayMs', () => {
  it('uses Retry-After in seconds, defaults to 2 s, and never waits more than 10 s', () => {
    expect(refreshRetryDelayMs(tooMany('3'))).toBe(3000)
    expect(refreshRetryDelayMs(tooMany())).toBe(2000)
    expect(refreshRetryDelayMs(tooMany('soon'))).toBe(2000)
    expect(refreshRetryDelayMs(tooMany('120'))).toBe(10_000)
  })
})

describe('silent refresh after a 429', () => {
  const originalFetch = global.fetch
  afterEach(() => {
    global.fetch = originalFetch
    jest.useRealTimers()
  })

  it('waits and retries once, and stays signed in when the retry succeeds', async () => {
    jest.useFakeTimers()
    global.fetch = jest.fn().mockResolvedValueOnce(tooMany('1')).mockResolvedValueOnce(okRefresh())

    const { result } = renderHook(() => useAuth(), { wrapper })
    await waitFor(() => expect(global.fetch).toHaveBeenCalledTimes(1))
    expect(result.current.isAuthenticated).toBe(false)

    await jest.advanceTimersByTimeAsync(1000)
    await waitFor(() => expect(result.current.isAuthenticated).toBe(true))
    expect(global.fetch).toHaveBeenCalledTimes(2)
  })

  it('on a page load, a second 429 stops loading without retrying again or ending the session', async () => {
    jest.useFakeTimers()
    global.fetch = jest.fn().mockResolvedValue(tooMany())

    const { result } = renderHook(() => useAuth(), { wrapper })
    await jest.advanceTimersByTimeAsync(2000)
    await waitFor(() => expect(result.current.isLoading).toBe(false))
    expect(result.current.isAuthenticated).toBe(false)

    await jest.advanceTimersByTimeAsync(30_000)
    expect(global.fetch).toHaveBeenCalledTimes(2)
  })

  it('keeps a signed-in user signed in when a later refresh is rate-limited', async () => {
    jest.useFakeTimers()
    global.fetch = jest.fn().mockResolvedValueOnce(okRefresh()).mockResolvedValue(tooMany())

    const { result } = renderHook(() => useAuth(), { wrapper })
    await waitFor(() => expect(result.current.isAuthenticated).toBe(true))

    // The apiClient's 401 path calls the registered refresh callback.
    const calls = (setTokenRefreshCallback as jest.Mock).mock.calls
    const refresh = calls.map(c => c[0]).filter(Boolean).pop() as () => Promise<string | null>
    const pending = refresh()
    await jest.advanceTimersByTimeAsync(2000)
    expect(await pending).toBeNull()

    expect(result.current.isAuthenticated).toBe(true)
    expect(result.current.user?.email).toBe('test@example.com')
    expect(global.fetch).toHaveBeenCalledTimes(3)
  })
})
