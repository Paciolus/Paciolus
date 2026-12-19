/**
 * Sprint 979: a materiality default (saved firm setting or engagement performance
 * materiality) applied before a file is picked must not start the trial balance
 * audit on its own. Picking a file starts pre-flight only; the debounced
 * recalculation re-runs the audit only once a run exists for that file.
 *
 * Before the fix, the recalculation effect returned early while no file was
 * selected, so its "previous threshold" kept the hook's initial 500. Picking a
 * file then looked like a threshold change and called runAudit 300 ms later,
 * racing pre-flight.
 */
import { act, renderHook } from '@testing-library/react'
import { useTrialBalanceUpload } from '@/hooks/useTrialBalanceUpload'
import { uploadTrialBalance } from '@/utils/trialBalanceUpload'

const mockEngagement = { current: null as null | Record<string, unknown> }
const mockSettings = { current: { practiceSettings: null as unknown, isLoading: false } }

jest.mock('@/contexts/AuthSessionContext', () => ({
  useAuthSession: () => ({ user: { is_verified: true }, isAuthenticated: true, token: 't' }),
}))
jest.mock('@/contexts/EngagementContext', () => ({ useOptionalEngagementContext: () => mockEngagement.current }))
jest.mock('@/contexts/MappingContext', () => ({
  useMappings: () => ({ getOverridesForApi: () => ({}), initializeFromAudit: jest.fn() }),
}))
jest.mock('@/hooks/useSettings', () => ({ useSettings: () => mockSettings.current }))
jest.mock('@/utils', () => ({ apiPost: jest.fn().mockResolvedValue(undefined) }))
jest.mock('@/utils/trialBalanceUpload', () => ({
  uploadTrialBalance: jest.fn().mockResolvedValue({ kind: 'error', message: 'stop' }),
}))

const file = new File(['a'], 'tb.csv', { type: 'text/csv' })
const uploads = () => (uploadTrialBalance as jest.Mock).mock.calls

beforeEach(() => {
  jest.useFakeTimers()
  ;(uploadTrialBalance as jest.Mock).mockClear()
  mockEngagement.current = null
  mockSettings.current = { practiceSettings: null, isLoading: false }
})

afterEach(() => {
  jest.useRealTimers()
})

async function advance(ms: number) {
  await act(async () => {
    jest.advanceTimersByTime(ms)
  })
}

it('a saved firm default does not start the audit when a file is picked', async () => {
  mockSettings.current = {
    practiceSettings: { default_materiality: { type: 'fixed', value: 2500 }, show_immaterial_by_default: false },
    isLoading: false,
  }
  const { result } = renderHook(() => useTrialBalanceUpload())
  expect(result.current.materialityThreshold).toBe(2500)

  act(() => result.current.setSelectedFile(file))
  await advance(1000)

  expect(uploads()).toHaveLength(0)
})

it("an engagement's performance materiality does not start the audit when a file is picked", async () => {
  mockEngagement.current = {
    engagementId: 7, materiality: { performance_materiality: 1500 },
    refreshToolRuns: jest.fn(), triggerLinkToast: jest.fn(),
  }
  const { result } = renderHook(() => useTrialBalanceUpload())
  expect(result.current.materialityThreshold).toBe(1500)

  act(() => result.current.setSelectedFile(file))
  await advance(1000)

  expect(uploads()).toHaveLength(0)
})

it('moving the slider before the first run does not start the audit', async () => {
  const { result } = renderHook(() => useTrialBalanceUpload())
  act(() => result.current.setSelectedFile(file))
  act(() => result.current.setMaterialityThreshold(900))
  await advance(1000)

  expect(uploads()).toHaveLength(0)
})

it('still re-runs the audit when the slider moves after a run of that file', async () => {
  mockSettings.current = {
    practiceSettings: { default_materiality: { type: 'fixed', value: 2500 }, show_immaterial_by_default: false },
    isLoading: false,
  }
  const { result } = renderHook(() => useTrialBalanceUpload())
  act(() => result.current.setSelectedFile(file))
  await act(async () => { await result.current.runAudit(file, 2500) })
  expect(uploads()).toHaveLength(1)

  act(() => result.current.setMaterialityThreshold(4000))
  await advance(299)
  expect(uploads()).toHaveLength(1)
  await advance(1)

  expect(uploads()).toHaveLength(2)
  expect(uploads()[1][0].materialityThreshold).toBe(4000)
})

it('a new file does not re-run on the old file\'s run', async () => {
  const { result } = renderHook(() => useTrialBalanceUpload())
  act(() => result.current.setSelectedFile(file))
  await act(async () => { await result.current.runAudit(file, 500) })
  expect(uploads()).toHaveLength(1)

  const second = new File(['b'], 'tb2.csv', { type: 'text/csv' })
  act(() => result.current.setSelectedFile(second))
  act(() => result.current.setMaterialityThreshold(900))
  await advance(1000)

  expect(uploads()).toHaveLength(1)
})
