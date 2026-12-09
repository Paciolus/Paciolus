/**
 * Sprint 924 (QE-3): the trial balance drop zone refuses a wrong type or an oversized file
 * before pre-flight sends it, and says why. Before, the file was uploaded in full and the
 * server's 413/415 came back as "Pre-flight check failed".
 */
import { act, renderHook } from '@testing-library/react'
import { useTrialBalancePreflight } from '@/hooks/useTrialBalancePreflight'
import { DEFAULT_UPLOAD_CAPABILITIES } from '@/utils/fileFormats'

const mockRunPreflight = jest.fn()
jest.mock('@/hooks/usePreflight', () => ({
  usePreflight: () => ({
    status: 'idle',
    report: null,
    error: '',
    runPreflight: mockRunPreflight,
    reset: jest.fn(),
  }),
}))
jest.mock('@/utils', () => ({ apiFetch: jest.fn() }))

function controls() {
  return {
    runAudit: jest.fn(),
    selectedFile: null,
    setSelectedFile: jest.fn(),
    setAuditStatus: jest.fn(),
    materialityThreshold: 0,
    startProgressIndicator: jest.fn(),
    stopProgressIndicator: jest.fn(),
    token: null,
    user: { is_verified: true },
    userColumnMapping: null,
    setUserColumnMapping: jest.fn(),
    selectedSheets: null,
    setSelectedSheets: jest.fn(),
    resetAudit: jest.fn(),
    mappingRequired: null,
    clearMappingRequired: jest.fn(),
  } as unknown as Parameters<typeof useTrialBalancePreflight>[0]
}

const choose = (file: File) => ({ target: { files: [file] } }) as unknown as React.ChangeEvent<HTMLInputElement>
const pick = (name: string, size?: number) => {
  const file = new File(['a'], name)
  if (size) Object.defineProperty(file, 'size', { value: size })
  return file
}

beforeEach(() => mockRunPreflight.mockReset())

describe('useTrialBalancePreflight file check', () => {
  it.each([
    ['photo.png', undefined, /Unsupported file format/],
    ['tb.xlsx', DEFAULT_UPLOAD_CAPABILITIES.max_file_size_bytes + 1, /File is too large/],
  ])('%s is refused before pre-flight with a reason', async (name, size, reason) => {
    const upload = controls()
    const { result } = renderHook(() => useTrialBalancePreflight(upload))
    await act(async () => { result.current.handleFileSelect(choose(pick(name, size))) })
    expect(result.current.fileProblem).toMatch(reason)
    expect(mockRunPreflight).not.toHaveBeenCalled()
    expect(upload.setSelectedFile).not.toHaveBeenCalled()
  })

  it('a good file runs pre-flight and clears an earlier reason; reset clears it too', async () => {
    const upload = controls()
    const { result } = renderHook(() => useTrialBalancePreflight(upload))
    await act(async () => { result.current.handleFileSelect(choose(pick('photo.png'))) })
    expect(result.current.fileProblem).not.toBeNull()
    await act(async () => { result.current.handleFileSelect(choose(pick('tb.csv'))) })
    expect(result.current.fileProblem).toBeNull()
    expect(mockRunPreflight).toHaveBeenCalledTimes(1)
    await act(async () => { result.current.handleFileSelect(choose(pick('photo.png'))) })
    act(() => result.current.resetAll())
    expect(result.current.fileProblem).toBeNull()
  })
})
