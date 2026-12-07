/**
 * Sprint 919: uploads and downloads renew the session after a 401.
 *
 * Found on production 2026-12-07 (A1 iPhone check): after 20 idle minutes the
 * access cookie (15 min) had expired; POST /audit/preflight returned 401 and the
 * page said "Please sign in to run pre-flight checks" without ever calling
 * /auth/refresh. apiFetch renewed on 401; uploadFetch and apiDownload did not.
 */
import { setCsrfToken, setTokenRefreshCallback } from '@/utils/authMiddleware'
import { apiDownload } from '@/utils/downloadAdapter'
import { uploadFetch } from '@/utils/uploadTransport'

type FetchCall = [string, RequestInit]

function response(status: number, body: unknown = {}, blob = false) {
  return {
    ok: status >= 200 && status < 300,
    status,
    headers: new Headers(blob ? { 'Content-Disposition': 'attachment; filename="memo.pdf"' } : {}),
    json: async () => body,
    blob: async () => new Blob(['pdf']),
  }
}

describe('Sprint 919: renew on 401', () => {
  let fetchMock: jest.Mock

  beforeEach(() => {
    fetchMock = jest.fn()
    global.fetch = fetchMock as unknown as typeof fetch
    setCsrfToken('csrf-before')
  })

  afterEach(() => {
    setTokenRefreshCallback(null)
    setCsrfToken(null)
  })

  describe('uploadFetch', () => {
    it('renews the session and retries once with the new CSRF token', async () => {
      const refresh = jest.fn(async () => {
        setCsrfToken('csrf-after')
        return 'cookie'
      })
      setTokenRefreshCallback(refresh)
      fetchMock
        .mockResolvedValueOnce(response(401))
        .mockResolvedValueOnce(response(200, { ok: 'report' }))

      const result = await uploadFetch('/audit/preflight', new FormData(), null)

      expect(result).toEqual({ ok: true, status: 200, data: { ok: 'report' } })
      expect(refresh).toHaveBeenCalledTimes(1)
      expect(fetchMock).toHaveBeenCalledTimes(2)
      const retryHeaders = (fetchMock.mock.calls[1] as FetchCall)[1].headers as Record<string, string>
      expect(retryHeaders['X-CSRF-Token']).toBe('csrf-after')
    })

    it('reports 401 when the session cannot be renewed', async () => {
      setTokenRefreshCallback(jest.fn(async () => null))
      fetchMock.mockResolvedValueOnce(response(401))

      const result = await uploadFetch('/audit/preflight', new FormData(), null)

      expect(result).toEqual({ ok: false, status: 401, error: 'auth' })
      expect(fetchMock).toHaveBeenCalledTimes(1)
    })

    it('does not loop when the retry is also 401', async () => {
      const refresh = jest.fn(async () => 'cookie')
      setTokenRefreshCallback(refresh)
      fetchMock.mockResolvedValue(response(401))

      const result = await uploadFetch('/audit/trial-balance', new FormData(), null)

      expect(result.status).toBe(401)
      expect(refresh).toHaveBeenCalledTimes(1)
      expect(fetchMock).toHaveBeenCalledTimes(2)
    })
  })

  describe('apiDownload', () => {
    it('renews the session and retries a POST export once', async () => {
      const refresh = jest.fn(async () => {
        setCsrfToken('csrf-after')
        return 'cookie'
      })
      setTokenRefreshCallback(refresh)
      fetchMock
        .mockResolvedValueOnce(response(401))
        .mockResolvedValueOnce(response(200, {}, true))

      const result = await apiDownload('/export/pdf', null, { method: 'POST', body: { a: 1 } })

      expect(result.ok).toBe(true)
      expect(result.filename).toBe('memo.pdf')
      expect(refresh).toHaveBeenCalledTimes(1)
      const retryHeaders = (fetchMock.mock.calls[1] as FetchCall)[1].headers as Record<string, string>
      expect(retryHeaders['X-CSRF-Token']).toBe('csrf-after')
    })

    it('returns the error when the session cannot be renewed', async () => {
      setTokenRefreshCallback(jest.fn(async () => null))
      fetchMock.mockResolvedValue(response(401))

      const result = await apiDownload('/export/pdf', null, { method: 'POST', body: { a: 1 } })

      expect(result.ok).toBe(false)
      expect(fetchMock).toHaveBeenCalledTimes(1)
    })

    it('renews at most once', async () => {
      const refresh = jest.fn(async () => 'cookie')
      setTokenRefreshCallback(refresh)
      fetchMock.mockResolvedValue(response(401))

      const result = await apiDownload('/export/pdf', null, { method: 'POST', body: { a: 1 } })

      expect(result.ok).toBe(false)
      expect(refresh).toHaveBeenCalledTimes(1)
      expect(fetchMock).toHaveBeenCalledTimes(2)
    })
  })
})
