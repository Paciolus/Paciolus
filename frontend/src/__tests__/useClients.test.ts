/**
 * useClients hook tests
 */
import { renderHook, act } from '@testing-library/react'
import { useAuthSession } from '@/contexts/AuthSessionContext'
import { useClients } from '@/hooks/useClients'

const mockApiGet = jest.fn()
const mockApiPost = jest.fn()
const mockApiPut = jest.fn()
const mockApiDelete = jest.fn()

jest.mock('@/contexts/AuthSessionContext', () => ({
  useAuthSession: jest.fn(() => ({ token: 'test-token', isAuthenticated: true })),
}))

jest.mock('@/utils', () => ({
  apiGet: (...args: unknown[]) => mockApiGet(...args),
  apiPost: (...args: unknown[]) => mockApiPost(...args),
  apiPut: (...args: unknown[]) => mockApiPut(...args),
  apiDelete: (...args: unknown[]) => mockApiDelete(...args),
  isAuthError: jest.fn(() => false),
}))


const mockUseAuthSession = useAuthSession as jest.Mock

const mockClient = { id: 1, name: 'Acme Corp', industry: 'technology', fiscal_year_end: '12-31' }

describe('useClients', () => {
  beforeEach(() => {
    jest.clearAllMocks()
    mockUseAuthSession.mockReturnValue({ token: 'test-token', isAuthenticated: true })
    mockApiGet.mockResolvedValue({
      ok: true,
      data: { items: [mockClient], total_count: 1, page: 1 },
    })
  })

  it('initializes with empty clients and loading state', () => {
    const { result } = renderHook(() => useClients({ autoFetch: false }))
    expect(result.current.clients).toEqual([])
    expect(result.current.error).toBeNull()
  })

  it('fetchClients calls API and populates clients', async () => {
    const { result } = renderHook(() => useClients({ autoFetch: false }))

    await act(async () => { await result.current.fetchClients() })

    expect(mockApiGet).toHaveBeenCalledWith(
      expect.stringContaining('/clients'),
      'test-token'
    )
    expect(result.current.clients).toEqual([mockClient])
    expect(result.current.totalCount).toBe(1)
  })

  it('createClient calls POST and refreshes list', async () => {
    mockApiPost.mockResolvedValue({ ok: true, data: { id: 2, name: 'New Client' } })

    const { result } = renderHook(() => useClients({ autoFetch: false }))

    await act(async () => {
      await result.current.createClient({ name: 'New Client', industry: 'healthcare', fiscal_year_end: '06-30' })
    })

    expect(mockApiPost).toHaveBeenCalledWith(
      '/clients',
      'test-token',
      expect.objectContaining({ name: 'New Client' })
    )
  })

  it('updateClient calls PUT', async () => {
    mockApiPut.mockResolvedValue({ ok: true, data: { ...mockClient, name: 'Updated' } })

    const { result } = renderHook(() => useClients({ autoFetch: false }))

    await act(async () => {
      await result.current.updateClient(1, { name: 'Updated' })
    })

    expect(mockApiPut).toHaveBeenCalledWith(
      '/clients/1',
      'test-token',
      expect.objectContaining({ name: 'Updated' })
    )
  })

  it('deleteClient calls DELETE', async () => {
    mockApiDelete.mockResolvedValue({ ok: true })

    const { result } = renderHook(() => useClients({ autoFetch: false }))

    await act(async () => {
      await result.current.deleteClient(1)
    })

    expect(mockApiDelete).toHaveBeenCalledWith('/clients/1', 'test-token')
  })

  it('getClient fetches single client', async () => {
    mockApiGet.mockResolvedValueOnce({ ok: true, data: mockClient })

    const { result } = renderHook(() => useClients({ autoFetch: false }))

    let client: unknown
    await act(async () => {
      client = await result.current.getClient(1)
    })

    expect(client).toEqual(mockClient)
    expect(mockApiGet).toHaveBeenCalledWith(
      '/clients/1',
      'test-token'
    )
  })

  it('loads every client, so a search over the list covers all of them', async () => {
    // 120 clients, 100 to a page: "Zeta" is on the second page.
    const all = Array.from({ length: 120 }, (_, i) => ({ ...mockClient, id: i + 1, name: i === 119 ? 'Zeta' : `Client ${i}` }))
    mockApiGet.mockImplementation(async (url: string) => {
      const page = Number(new URLSearchParams(url.split('?')[1]).get('page'))
      return { ok: true, data: { items: all.slice((page - 1) * 100, page * 100), total_count: 120, page } }
    })
    const { result } = renderHook(() => useClients({ autoFetch: false }))
    await act(async () => { await result.current.fetchClients() })
    expect(result.current.clients).toHaveLength(120)
    expect(result.current.clients.some(c => c.name === 'Zeta')).toBe(true)

    let enriched: unknown[] = []
    await act(async () => { enriched = await result.current.fetchClientsWithSummary() })
    expect(enriched).toHaveLength(120)
  })

  it('sets error on failed fetch', async () => {
    mockApiGet.mockResolvedValue({ ok: false, error: 'Server error', status: 500 })

    const { result } = renderHook(() => useClients({ autoFetch: false }))

    await act(async () => { await result.current.fetchClients() })

    expect(result.current.error).toBe('Server error')
  })

  it('provides industries list when autoFetch is enabled', async () => {
    mockApiGet
      .mockResolvedValueOnce({
        ok: true,
        data: { items: [], total_count: 0, page: 1 },
      })
      .mockResolvedValueOnce({
        ok: true,
        data: [{ value: 'technology', label: 'Technology' }],
      })

    const { result } = renderHook(() => useClients({ autoFetch: true }))

    // Wait for both fetchClients and fetchIndustries to complete
    await act(async () => {})

    expect(result.current.industries.length).toBeGreaterThan(0)
  })

  it('does nothing when not authenticated', async () => {
    mockUseAuthSession.mockReturnValue({ token: null, isAuthenticated: false })

    const { result } = renderHook(() => useClients({ autoFetch: false }))

    await act(async () => { await result.current.fetchClients() })

    expect(mockApiGet).not.toHaveBeenCalled()
  })
})
