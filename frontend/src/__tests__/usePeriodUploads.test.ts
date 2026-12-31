/**
 * usePeriodUploads hook tests.
 *
 * Demonstrates the value of the Phase 4 tool-page template — the upload
 * state machine is now testable in isolation without rendering the
 * multi-period page or its children.
 */
import { createElement, Fragment, type ReactNode } from 'react'
import { act, renderHook } from '@testing-library/react'
import { MappingProvider, useMappings } from '@/contexts/MappingContext'
import { usePeriodUploads } from '@/hooks/usePeriodUploads'
import { uploadTrialBalance } from '@/utils/trialBalanceUpload'

jest.mock('@/utils/trialBalanceUpload', () => ({
  uploadTrialBalance: jest.fn(),
}))

const mockUpload = uploadTrialBalance as jest.MockedFunction<typeof uploadTrialBalance>

const baseOptions = {
  token: 'test-token',
  materialityThreshold: 500,
  engagementId: null,
}

describe('usePeriodUploads', () => {
  beforeEach(() => {
    jest.clearAllMocks()
  })

  it('initializes all three slots in idle state with showBudget off', () => {
    const { result } = renderHook(() => usePeriodUploads(baseOptions))

    expect(result.current.prior.status).toBe('idle')
    expect(result.current.current.status).toBe('idle')
    expect(result.current.budget.status).toBe('idle')
    expect(result.current.showBudget).toBe(false)
    expect(result.current.canCompare).toBe(false)
    expect(result.current.anyLoading).toBe(false)
  })

  it('transitions a slot through loading → success on a successful upload', async () => {
    mockUpload.mockResolvedValue({
      kind: 'success',
      result: { filename: 'tb.csv' } as any,
    })

    const { result } = renderHook(() => usePeriodUploads(baseOptions))
    const file = new File(['x'], 'prior.csv', { type: 'text/csv' })

    await act(async () => {
      result.current.handlePriorFile(file)
    })

    expect(result.current.prior.status).toBe('success')
    expect(result.current.prior.file).toBe(file)
    expect(mockUpload).toHaveBeenCalledWith(
      expect.objectContaining({ file, materialityThreshold: 500 }),
      'test-token',
    )
  })

  it.each([
    ['a reset', (api: ReturnType<typeof usePeriodUploads>) => api.reset(), 'prior'],
    ['removing the budget', (api: ReturnType<typeof usePeriodUploads>) => api.toggleBudget(), 'budget'],
  ] as const)('%s during a load keeps the slot empty when the answer arrives', async (_name, clear, slot) => {
    let answer: (value: any) => void = () => {}
    mockUpload.mockReturnValue(new Promise(resolve => { answer = resolve }))
    const { result } = renderHook(() => usePeriodUploads(baseOptions))
    act(() => result.current.toggleBudget())
    const file = new File(['x'], 'clientA.csv', { type: 'text/csv' })
    act(() => (slot === 'prior' ? result.current.handlePriorFile(file) : result.current.handleBudgetFile(file)))
    expect(result.current[slot].status).toBe('loading')

    act(() => clear(result.current))
    await act(async () => { answer({ kind: 'success', result: { filename: 'clientA.csv' } }) })
    expect(result.current[slot]).toEqual({ file: null, status: 'idle', result: null, error: null })
  })

  it('keeps the newest file of a slot when an earlier one is answered last', async () => {
    const answers: Array<(value: any) => void> = []
    mockUpload.mockImplementation(() => new Promise(resolve => answers.push(resolve)))
    const { result } = renderHook(() => usePeriodUploads(baseOptions))
    act(() => result.current.handlePriorFile(new File(['a'], 'a.csv')))
    act(() => result.current.handlePriorFile(new File(['b'], 'b.csv')))
    await act(async () => { answers[1]?.({ kind: 'success', result: { filename: 'b.csv' } }) })
    await act(async () => { answers[0]?.({ kind: 'success', result: { filename: 'a.csv' } }) })
    expect(result.current.prior.file?.name).toBe('b.csv')
    expect(result.current.prior.result).toEqual({ filename: 'b.csv' })
  })

  it('transitions to error state on upload failure', async () => {
    mockUpload.mockResolvedValue({ kind: 'error', message: 'upload failed' })

    const { result } = renderHook(() => usePeriodUploads(baseOptions))
    const file = new File(['x'], 'current.csv', { type: 'text/csv' })

    await act(async () => {
      result.current.handleCurrentFile(file)
    })

    expect(result.current.current.status).toBe('error')
    expect(result.current.current.error).toBe('upload failed')
  })

  it('canCompare is true once prior + current succeed without budget', async () => {
    mockUpload.mockResolvedValue({
      kind: 'success',
      result: { filename: 'x' } as any,
    })

    const { result } = renderHook(() => usePeriodUploads(baseOptions))
    const file = new File(['x'], 'tb.csv', { type: 'text/csv' })

    await act(async () => {
      result.current.handlePriorFile(file)
    })
    await act(async () => {
      result.current.handleCurrentFile(file)
    })

    expect(result.current.canCompare).toBe(true)
  })

  it('canCompare requires the budget slot to also succeed when showBudget is on', async () => {
    mockUpload.mockResolvedValue({
      kind: 'success',
      result: { filename: 'x' } as any,
    })

    const { result } = renderHook(() => usePeriodUploads(baseOptions))
    const file = new File(['x'], 'tb.csv', { type: 'text/csv' })

    await act(async () => {
      result.current.handlePriorFile(file)
    })
    await act(async () => {
      result.current.handleCurrentFile(file)
    })
    act(() => {
      result.current.toggleBudget()
    })

    // Budget zone is still idle → canCompare flips back to false
    expect(result.current.showBudget).toBe(true)
    expect(result.current.canCompare).toBe(false)

    await act(async () => {
      result.current.handleBudgetFile(file)
    })

    expect(result.current.canCompare).toBe(true)
  })

  it('toggleBudget OFF clears any existing budget state', async () => {
    mockUpload.mockResolvedValue({
      kind: 'success',
      result: { filename: 'x' } as any,
    })

    const { result } = renderHook(() => usePeriodUploads(baseOptions))
    act(() => {
      result.current.toggleBudget()
    })
    await act(async () => {
      result.current.handleBudgetFile(new File(['x'], 'b.csv', { type: 'text/csv' }))
    })
    expect(result.current.budget.status).toBe('success')

    act(() => {
      result.current.toggleBudget()
    })

    expect(result.current.showBudget).toBe(false)
    expect(result.current.budget.status).toBe('idle')
    expect(result.current.budget.file).toBe(null)
  })

  it('reset clears all three slots', async () => {
    mockUpload.mockResolvedValue({
      kind: 'success',
      result: { filename: 'x' } as any,
    })

    const { result } = renderHook(() => usePeriodUploads(baseOptions))
    const file = new File(['x'], 'tb.csv', { type: 'text/csv' })

    await act(async () => {
      result.current.handlePriorFile(file)
    })

    act(() => {
      result.current.reset()
    })

    expect(result.current.prior.status).toBe('idle')
    expect(result.current.prior.file).toBe(null)
  })

  it('calls onBeforeUpload before each upload (so the consumer can clear stale comparison results)', async () => {
    mockUpload.mockResolvedValue({
      kind: 'success',
      result: { filename: 'x' } as any,
    })
    const onBeforeUpload = jest.fn()

    const { result } = renderHook(() =>
      usePeriodUploads({ ...baseOptions, onBeforeUpload }),
    )
    const file = new File(['x'], 'tb.csv', { type: 'text/csv' })

    await act(async () => {
      result.current.handlePriorFile(file)
    })
    await act(async () => {
      result.current.handleCurrentFile(file)
    })

    expect(onBeforeUpload).toHaveBeenCalledTimes(2)
  })

  // The TB tool's Account Type mappings apply to every period.
  it('passes the Account Type mappings to every period upload', async () => {
    mockUpload.mockResolvedValue({ kind: 'success', result: { filename: 'tb.csv' } as any })

    let mappings: ReturnType<typeof useMappings> | null = null
    const wrapper = ({ children }: { children: ReactNode }) => createElement(MappingProvider, null, children)
    const { result } = renderHook(
      () => {
        mappings = useMappings()
        return usePeriodUploads(baseOptions)
      },
      { wrapper },
    )
    act(() => {
      mappings!.setAccountType('Customer Deposits', 'liability')
    })

    const file = new File(['x'], 'tb.csv', { type: 'text/csv' })
    await act(async () => {
      result.current.handlePriorFile(file)
    })
    await act(async () => {
      result.current.handleCurrentFile(file)
    })
    await act(async () => {
      result.current.toggleBudget()
    })
    await act(async () => {
      result.current.handleBudgetFile(file)
    })

    expect(mockUpload).toHaveBeenCalledTimes(3)
    for (const call of mockUpload.mock.calls) {
      expect(call[0].accountTypeOverrides).toEqual({ 'Customer Deposits': 'liability' })
    }
  })

  it('a nested MappingProvider shares the outer mappings (the TB page inside the tools layout)', async () => {
    mockUpload.mockResolvedValue({ kind: 'success', result: { filename: 'tb.csv' } as any })

    let outer: ReturnType<typeof useMappings> | null = null
    const OuterProbe = ({ children }: { children: ReactNode }) => {
      outer = useMappings()
      return createElement(Fragment, null, children)
    }
    const wrapper = ({ children }: { children: ReactNode }) =>
      createElement(MappingProvider, null, createElement(OuterProbe, null, createElement(MappingProvider, null, children)))
    const { result } = renderHook(() => ({ inner: useMappings(), uploads: usePeriodUploads(baseOptions) }), { wrapper })
    act(() => {
      result.current.inner.setAccountType('Accrued Rent', 'liability')
    })
    expect(outer!.getOverridesForApi()).toEqual({ 'Accrued Rent': 'liability' })

    await act(async () => {
      result.current.uploads.handlePriorFile(new File(['x'], 'tb.csv', { type: 'text/csv' }))
    })
    expect(mockUpload.mock.calls[0][0].accountTypeOverrides).toEqual({ 'Accrued Rent': 'liability' })
  })

  it('sends no overrides when no MappingProvider is mounted', async () => {
    mockUpload.mockResolvedValue({ kind: 'success', result: { filename: 'tb.csv' } as any })
    const { result } = renderHook(() => usePeriodUploads(baseOptions))
    await act(async () => {
      result.current.handlePriorFile(new File(['x'], 'tb.csv', { type: 'text/csv' }))
    })
    expect(mockUpload.mock.calls[0][0].accountTypeOverrides).toEqual({})
  })
})
