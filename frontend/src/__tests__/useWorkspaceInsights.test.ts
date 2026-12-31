import { act, renderHook } from '@testing-library/react'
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
