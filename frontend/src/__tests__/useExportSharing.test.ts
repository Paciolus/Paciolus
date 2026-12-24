/**
 * Sprint 652: useExportSharing hook tests — happy + error paths for
 * list / create / revoke, plus the token-pass-through invariant.
 *
 * Export sharing is a Professional+ feature that delivers user data via
 * a shareable link, so the error path is at least as important as the
 * happy path — callers must not silently pretend a failed revocation
 * succeeded.
 */
import { renderHook, act } from '@testing-library/react'
import { useExportSharing } from '@/hooks/useExportSharing'

const mockApiGet = jest.fn()
const mockApiPost = jest.fn()
const mockApiDelete = jest.fn()

jest.mock('@/contexts/AuthSessionContext', () => ({
  useAuthSession: () => ({ token: 'tok-xyz' }),
}))

jest.mock('@/utils/apiClient', () => ({
  apiGet: (...args: unknown[]) => mockApiGet(...args),
  apiPost: (...args: unknown[]) => mockApiPost(...args),
  apiDelete: (...args: unknown[]) => mockApiDelete(...args),
}))

// Sprint 1039: the list API's real row shape (ExportShareResponse).
const shareA = {
  id: 1,
  tool_name: 'tb',
  export_format: 'pdf',
  shared_by_name: 'Pat Doe',
  created_at: '2026-04-01T00:00:00Z',
  expires_at: '2026-04-02T00:00:00Z',
  revoked_at: null,
  access_count: 0,
  single_use: false,
  has_passcode: false,
}
const shareB = { ...shareA, id: 2 }
const PDF = new Blob(['%PDF-1.4 a'], { type: 'application/pdf' })

describe('useExportSharing', () => {
  beforeEach(() => {
    jest.clearAllMocks()
  })

  it('initializes empty with no error', () => {
    const { result } = renderHook(() => useExportSharing())
    expect(result.current.shares).toEqual([])
    expect(result.current.isLoading).toBe(false)
    expect(result.current.error).toBeNull()
  })

  it('listShares: populates state on success and forwards the token', async () => {
    mockApiGet.mockResolvedValue({ ok: true, data: [shareA, shareB] })
    const { result } = renderHook(() => useExportSharing())

    await act(async () => {
      const rows = await result.current.listShares()
      expect(rows).toEqual([shareA, shareB])
    })

    expect(mockApiGet).toHaveBeenCalledWith('/export-sharing/', 'tok-xyz')
    expect(result.current.shares).toEqual([shareA, shareB])
    expect(result.current.error).toBeNull()
  })

  it('listShares: sets error message on failure', async () => {
    mockApiGet.mockResolvedValue({ ok: false, error: 'Forbidden' })
    const { result } = renderHook(() => useExportSharing())

    await act(async () => {
      const rows = await result.current.listShares()
      expect(rows).toBeNull()
    })

    expect(result.current.error).toBe('Forbidden')
    expect(result.current.shares).toEqual([])
  })

  it('createShare: prepends the new share (without its raw token) to state', async () => {
    mockApiGet.mockResolvedValue({ ok: true, data: [shareA] })
    mockApiPost.mockResolvedValue({ ok: true, data: { ...shareB, share_token: 'raw-b' } })

    const { result } = renderHook(() => useExportSharing())
    await act(async () => {
      await result.current.listShares()
    })

    await act(async () => {
      const created = await result.current.createShare('tb', 'pdf', PDF, 'export.sig')
      expect(created).toEqual({ ...shareB, share_token: 'raw-b' })
    })

    expect(result.current.shares[0]).toEqual(shareB)
    expect(result.current.shares[1]).toEqual(shareA)
  })

  it('createShare: sends CreateShareRequest field names with passcode and single_use', async () => {
    mockApiPost.mockResolvedValue({ ok: true, data: { ...shareA, share_token: 'raw-a' } })
    const { result } = renderHook(() => useExportSharing())

    await act(async () => {
      await result.current.createShare('tb', 'pdf', PDF, 'export.sig', { passcode: 'Str0ng-Passcode', singleUse: true })
    })

    expect(mockApiPost).toHaveBeenCalledWith('/export-sharing/create', 'tok-xyz', {
      tool_name: 'tb',
      export_format: 'pdf',
      export_data_b64: btoa('%PDF-1.4 a'),
      export_token: 'export.sig',
      passcode: 'Str0ng-Passcode',
      single_use: true,
    })
  })

  it('createShare: surfaces error and returns null on failure', async () => {
    mockApiPost.mockResolvedValue({ ok: false, error: 'Plan does not include sharing' })
    const { result } = renderHook(() => useExportSharing())

    await act(async () => {
      const created = await result.current.createShare('tb', 'pdf', PDF, 'export.sig')
      expect(created).toBeNull()
    })

    expect(result.current.error).toBe('Plan does not include sharing')
  })

  it('revokeShare: removes the target share on success', async () => {
    mockApiGet.mockResolvedValue({ ok: true, data: [shareA, shareB] })
    mockApiDelete.mockResolvedValue({ ok: true })

    const { result } = renderHook(() => useExportSharing())
    await act(async () => {
      await result.current.listShares()
    })

    await act(async () => {
      const ok = await result.current.revokeShare(1)
      expect(ok).toBe(true)
    })

    expect(result.current.shares.map(s => s.id)).toEqual([2])
    expect(mockApiDelete).toHaveBeenCalledWith('/export-sharing/shares/1', 'tok-xyz')
  })

  it('revokeShare: returns false and preserves state on failure', async () => {
    mockApiGet.mockResolvedValue({ ok: true, data: [shareA] })
    mockApiDelete.mockResolvedValue({ ok: false, error: 'Already revoked' })

    const { result } = renderHook(() => useExportSharing())
    await act(async () => {
      await result.current.listShares()
    })

    await act(async () => {
      const ok = await result.current.revokeShare(1)
      expect(ok).toBe(false)
    })

    expect(result.current.shares.map(s => s.id)).toEqual([1])
    expect(result.current.error).toBe('Already revoked')
  })
})
