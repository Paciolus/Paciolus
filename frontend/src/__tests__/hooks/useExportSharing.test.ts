/**
 * useExportSharing Hook Tests — Sprint 545c / Sprint 593
 *
 * Sprint 1038–1040 (pre-launch order 36): rewritten against the real API.
 * The old tests mocked the hook's own wrong body ({ tool, format, data }) and
 * passed while every real create answered 422. The contract test below compares
 * the keys createShare sends with CreateShareRequest in the OpenAPI snapshot, so
 * the two can't drift again.
 */

import fs from 'fs'
import path from 'path'
import { renderHook, act } from '@testing-library/react'
import { buildCreateShareBody, useExportSharing } from '@/hooks/useExportSharing'

const mockToken = 'test-token'
jest.mock('@/contexts/AuthSessionContext', () => ({
  useAuthSession: () => ({ token: mockToken, isAuthenticated: true }),
}))

const mockApiGet = jest.fn()
const mockApiPost = jest.fn()
const mockApiDelete = jest.fn()
jest.mock('@/utils/apiClient', () => ({
  apiGet: (...args: unknown[]) => mockApiGet(...args),
  apiPost: (...args: unknown[]) => mockApiPost(...args),
  apiDelete: (...args: unknown[]) => mockApiDelete(...args),
}))

const snapshot = JSON.parse(
  fs.readFileSync(path.resolve(__dirname, '../../../../scripts/openapi-snapshot.json'), 'utf-8'),
) as { components: { schemas: Record<string, { properties: Record<string, unknown>; required?: string[] }> } }

// The list API's real row (ExportShareResponse) and the create response.
const mockShare = {
  id: 7,
  tool_name: 'trial_balance',
  export_format: 'pdf',
  shared_by_name: 'Pat Doe',
  created_at: '2026-03-17T10:00:00+00:00',
  expires_at: '2026-03-18T10:00:00+00:00',
  revoked_at: null,
  access_count: 3,
  single_use: false,
  has_passcode: false,
}
const created = { ...mockShare, id: 8, access_count: 0, share_token: 'raw-token' }
const PDF = new Blob(['%PDF-1.4 x'], { type: 'application/pdf' })

describe('createShare contract', () => {
  const schema = snapshot.components.schemas.CreateShareRequest!

  it('sends exactly the keys CreateShareRequest declares (all options set)', () => {
    const body = buildCreateShareBody('ap_testing', 'pdf', 'AAAA', 'tok.sig', { passcode: 'Str0ng-Passcode', singleUse: true })
    expect(Object.keys(body).sort()).toEqual(Object.keys(schema.properties).sort())
  })

  it('always sends every key the schema requires', () => {
    const body = buildCreateShareBody('ap_testing', 'csv', 'AAAA', 'tok.sig')
    for (const key of schema.required ?? []) expect(body).toHaveProperty(key)
    expect(Object.keys(body).every(k => k in schema.properties)).toBe(true)
  })

  it('the create response type carries share_token (ExportShareCreateResponse)', () => {
    expect(snapshot.components.schemas.ExportShareCreateResponse!.properties).toHaveProperty('share_token')
  })
})

describe('useExportSharing', () => {
  beforeEach(() => {
    mockApiGet.mockReset()
    mockApiPost.mockReset()
    mockApiDelete.mockReset()
  })

  it('initializes with empty state', () => {
    const { result } = renderHook(() => useExportSharing())
    expect(result.current.shares).toEqual([])
    expect(result.current.isLoading).toBe(false)
    expect(result.current.error).toBeNull()
  })

  it('listShares fetches share data', async () => {
    mockApiGet.mockResolvedValueOnce({ data: [mockShare], ok: true })
    const { result } = renderHook(() => useExportSharing())
    await act(async () => {
      await result.current.listShares()
    })
    expect(result.current.shares).toEqual([mockShare])
    expect(mockApiGet).toHaveBeenCalledWith('/export-sharing/', mockToken)
  })

  it('createShare sends the backend field names and returns the share with its token', async () => {
    mockApiPost.mockResolvedValueOnce({ data: created, ok: true })
    const { result } = renderHook(() => useExportSharing())

    await act(async () => {
      const share = await result.current.createShare('trial_balance', 'pdf', PDF, 'export.sig')
      expect(share).toEqual(created)
      expect(share?.share_token).toBe('raw-token')
    })

    expect(mockApiPost).toHaveBeenCalledWith('/export-sharing/create', mockToken, {
      tool_name: 'trial_balance',
      export_format: 'pdf',
      export_data_b64: btoa('%PDF-1.4 x'),
      export_token: 'export.sig',
    })
    // The list keeps the share without its raw token.
    expect(result.current.shares[0]).toEqual({ ...mockShare, id: 8, access_count: 0 })
    expect(result.current.shares[0]).not.toHaveProperty('share_token')
  })

  it('createShare passes passcode and single_use', async () => {
    mockApiPost.mockResolvedValueOnce({ data: { ...created, single_use: true, has_passcode: true }, ok: true })
    const { result } = renderHook(() => useExportSharing())
    await act(async () => {
      await result.current.createShare('trial_balance', 'pdf', PDF, 'export.sig', { passcode: 'Str0ng-Passcode', singleUse: true })
    })
    expect(mockApiPost.mock.calls[0]![2]).toMatchObject({ passcode: 'Str0ng-Passcode', single_use: true })
  })

  it('createShare surfaces the server refusal and returns null', async () => {
    mockApiPost.mockResolvedValueOnce({ ok: false, error: 'Passcode must include at least 3 of: lowercase, uppercase, digit, symbol.' })
    const { result } = renderHook(() => useExportSharing())
    await act(async () => {
      expect(await result.current.createShare('trial_balance', 'pdf', PDF, 'export.sig', { passcode: 'aaaaaaaaaaaa' })).toBeNull()
    })
    expect(result.current.error).toBe('Passcode must include at least 3 of: lowercase, uppercase, digit, symbol.')
    expect(result.current.shares).toEqual([])
  })

  it('revokeShare removes the share by ID', async () => {
    mockApiGet.mockResolvedValueOnce({ data: [mockShare], ok: true })
    const { result } = renderHook(() => useExportSharing())
    await act(async () => {
      await result.current.listShares()
    })
    mockApiDelete.mockResolvedValueOnce({ ok: true })
    await act(async () => {
      expect(await result.current.revokeShare(7)).toBe(true)
    })
    expect(result.current.shares).toHaveLength(0)
    expect(mockApiDelete).toHaveBeenCalledWith('/export-sharing/shares/7', mockToken)
  })

  it('handles list error', async () => {
    mockApiGet.mockResolvedValueOnce({ data: null, ok: false, error: 'Forbidden' })
    const { result } = renderHook(() => useExportSharing())
    await act(async () => {
      await result.current.listShares()
    })
    expect(result.current.error).toBe('Forbidden')
    expect(result.current.shares).toEqual([])
  })

  it('handles revoke error', async () => {
    mockApiDelete.mockResolvedValueOnce({ ok: false, error: 'Not found' })
    const { result } = renderHook(() => useExportSharing())
    await act(async () => {
      expect(await result.current.revokeShare(404)).toBe(false)
    })
    expect(result.current.error).toBe('Not found')
  })
})
