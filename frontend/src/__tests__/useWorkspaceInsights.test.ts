import { act, renderHook, waitFor } from '@testing-library/react'
import { useWorkspaceInsights } from '@/hooks/useWorkspaceInsights'

const mockGet = jest.fn()
jest.mock('@/contexts/AuthSessionContext', () => ({ useAuthSession: () => ({ token: 't', isAuthenticated: true }) }))
jest.mock('@/utils', () => ({ apiGet: (...args: unknown[]) => mockGet(...args) }))

it('shows the engagement selected last, even when an earlier one answers after it', async () => {
  // Engagement 1 has 9 open items and answers last; engagement 2 has 1.
  const answers: Record<string, () => void> = {}
  mockGet.mockImplementation((url: string) => {
    if (!url.includes('follow-up-items')) return Promise.resolve({ ok: true, data: [] })
    const id = url.split('/')[2]!
    const total = id === '1' ? 9 : 1
    return new Promise(resolve => {
      answers[id] = () => resolve({ ok: true, data: { total_count: total, by_severity: {}, by_disposition: {} } })
    })
  })
  const { result, rerender } = renderHook(({ id }) => useWorkspaceInsights(id), { initialProps: { id: 1 } })
  rerender({ id: 2 })
  await act(async () => { answers['2']?.() })
  await act(async () => { answers['1']?.() })
  expect(result.current.followUpSummary).toMatchObject({ total_count: 1 })
})

describe('one engagement', () => {
  const SUMMARY = { total_count: 1, by_severity: { high: 1 }, by_disposition: { not_reviewed: 1 } }
  const TRENDS = [{ tool_name: 'ap_testing', direction: 'stable' }]
  const HISTORY = {
    items: [{ id: 7, filename_display: 'tb_2025.csv', timestamp: '2026-01-02T15:00:00+00:00', record_count: 12 }],
    total_count: 1, page: 1, page_size: 5,
  }
  const answer = (failing?: string) => (url: string) => {
    if (failing && url.includes(failing)) return Promise.resolve({ ok: false, status: 500, error: 'down' })
    const data = url.includes('/activity/history') ? HISTORY : url.includes('trends') ? TRENDS : SUMMARY
    return Promise.resolve({ ok: true, data })
  }

  it('reads the latest analyses from the first page of the history and stops loading', async () => {
    mockGet.mockImplementation(answer())
    const { result } = renderHook(() => useWorkspaceInsights(1))
    await waitFor(() => expect(result.current.recentActivity).toEqual([
      { id: 7, action: 'Trial balance: tb_2025.csv', timestamp: '2026-01-02T15:00:00+00:00' },
    ]))
    expect(result.current).toMatchObject({ isLoading: false, hasError: false, toolsCovered: 1 })
    expect(mockGet).toHaveBeenCalledWith('/activity/history?page=1&page_size=5', 't', { skipCache: true })
  })

  it.each(['follow-up-items', 'tool-run-trends', '/activity/history'])(
    'reports a failed %s request, and retry loads it',
    async failing => {
      mockGet.mockImplementation(answer(failing))
      const { result } = renderHook(() => useWorkspaceInsights(1))
      await waitFor(() => expect(result.current.hasError).toBe(true))
      expect(result.current.isLoading).toBe(false)

      mockGet.mockImplementation(answer())
      await act(async () => { result.current.retry() })
      expect(result.current).toMatchObject({ hasError: false, isLoading: false, followUpSummary: SUMMARY })
    },
  )

  it('does not keep the figures of the engagement before when the next one fails', async () => {
    mockGet.mockImplementation(answer())
    const { result, rerender } = renderHook(({ id }) => useWorkspaceInsights(id), { initialProps: { id: 1 } })
    await waitFor(() => expect(result.current.followUpSummary).toEqual(SUMMARY))
    mockGet.mockImplementation(answer('/engagements/2/'))
    rerender({ id: 2 })
    await waitFor(() => expect(result.current.hasError).toBe(true))
    expect(result.current).toMatchObject({ followUpSummary: null, toolRunTrends: [], toolsCovered: 0 })
  })
})
