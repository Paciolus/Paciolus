/**
 * The trial balance results always match the file, settings and account types on screen.
 *
 * Runs the real upload, pre-flight and mapping state against a fake server, so
 * each test reads what was sent and which answer the page kept.
 */
import { act, renderHook, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MappingProvider, useMappings } from '@/contexts/MappingContext'
import { MappingToolbar } from '@/components/mapping/MappingToolbar'
import { useTrialBalancePreflight } from '@/hooks/useTrialBalancePreflight'
import { useTrialBalanceUpload } from '@/hooks/useTrialBalanceUpload'

jest.mock('@/contexts/AuthSessionContext', () => ({
  useAuthSession: jest.fn(() => ({ user: { id: 1, is_verified: true }, token: 't', isAuthenticated: true })),
}))
jest.mock('@/contexts/EngagementContext', () => ({ useOptionalEngagementContext: jest.fn(() => null) }))
jest.mock('@/hooks/useSettings', () => ({ useSettings: jest.fn(() => ({ practiceSettings: null, isLoading: false })) }))
jest.mock('@/utils', () => ({ apiPost: jest.fn(() => Promise.resolve()), apiFetch: jest.fn() }))
jest.mock('@/utils/constants', () => ({ ...jest.requireActual('@/utils/constants'), API_URL: 'http://localhost:8000' }))
jest.mock('@/utils/apiClient', () => ({ getCsrfToken: jest.fn(() => 'csrf') }))

const mockFetch = jest.fn()
global.fetch = mockFetch

/** The server's answer; the threshold in it says which run it belongs to. */
function answer(threshold: number) {
  return {
    ok: true,
    status: 200,
    json: async () => ({
      status: 'success', balanced: true, total_debits: 500, total_credits: 500, difference: 0, row_count: 2,
      message: '', abnormal_balances: [{ account: 'Suspense', category: 'asset' }], has_risk_alerts: false,
      materiality_threshold: threshold, material_count: 1, immaterial_count: 0,
    }),
  }
}

const runs = () =>
  mockFetch.mock.calls.filter(([url]) => String(url).endsWith('/audit/trial-balance')).map(([, init]) => init.body as FormData)
const sent = (form: FormData | undefined, field: string) => JSON.parse(String(form?.get(field) ?? 'null'))

let page: { upload: ReturnType<typeof useTrialBalanceUpload>; preflight: ReturnType<typeof useTrialBalancePreflight>; mappings: ReturnType<typeof useMappings> }

function openPage(toolbar = false) {
  renderHook(
    () => {
      const upload = useTrialBalanceUpload()
      page = { upload, preflight: useTrialBalancePreflight(upload), mappings: useMappings() }
    },
    {
      wrapper: ({ children }) => (
        <MappingProvider>
          {children}
          {toolbar && <MappingToolbar onRerunAudit={overrides => page.upload.handleRerunAudit(overrides)} />}
        </MappingProvider>
      ),
    },
  )
}

const clientA = new File(['a'], 'clientA.xlsx')
const wait = (ms: number) => act(async () => { await jest.advanceTimersByTimeAsync(ms) })

async function runClientA(sheets: string[] | null = null) {
  act(() => {
    page.upload.setSelectedFile(clientA)
    page.upload.setSelectedSheets(sheets)
  })
  await act(async () => { await page.upload.runAudit(clientA, 500, false, null, sheets) })
}

async function drop(name: string) {
  await act(async () => {
    page.preflight.handleDrop({
      preventDefault() {}, stopPropagation() {}, dataTransfer: { files: [new File(['b'], name)] },
    } as unknown as React.DragEvent)
  })
  await wait(0)
}

beforeEach(() => {
  jest.useFakeTimers()
  mockFetch.mockReset()
  mockFetch.mockImplementation(async (_url, init) => answer(Number((init.body as FormData).get('materiality_threshold'))))
})
afterEach(() => jest.useRealTimers())

describe('account type changes', () => {
  // jsdom's File has no text().
  const importFile = (content: string) =>
    Object.assign(new File([content], 'mappings.json', { type: 'application/json' }), { text: async () => content })
  const setup = async () => {
    openPage(true)
    await runClientA(['Q1', 'Q2'])
    return userEvent.setup({ advanceTimers: jest.advanceTimersByTime })
  }

  it('an import re-runs with the imported types and the chosen sheets', async () => {
    const user = await setup()
    act(() => page.mappings.setAccountType('Cash', 'asset'))
    await user.upload(
      screen.getByLabelText('Import mappings file'),
      importFile('{"version":"1.0","mappings":{"Suspense":"liability"}}'),
    )
    await wait(1000)

    expect(runs()).toHaveLength(2)
    // The type set by hand stays, and the imported one is added.
    expect(sent(runs()[1], 'account_type_overrides')).toEqual({ Cash: 'asset', Suspense: 'liability' })
    expect(sent(runs()[1], 'selected_sheets')).toEqual(['Q1', 'Q2'])
    expect(page.upload.auditStatus).toBe('success')
    expect(page.upload.typeChangesPending).toBe(false)
  })

  it('a clear re-runs without any types and keeps the chosen sheets', async () => {
    const user = await setup()
    act(() => page.mappings.setAccountType('Suspense', 'liability'))
    await act(async () => { page.upload.handleRerunAudit() })
    expect(sent(runs()[1], 'account_type_overrides')).toEqual({ Suspense: 'liability' })

    await user.click(screen.getByRole('button', { name: 'Clear' }))
    await user.click(screen.getByRole('button', { name: 'Clear All' }))
    await wait(1000)
    expect(runs()).toHaveLength(3)
    expect(runs()[2]?.get('account_type_overrides')).toBeNull()
    expect(sent(runs()[2], 'selected_sheets')).toEqual(['Q1', 'Q2'])
  })

  it('one changed type waits for a re-run and says so', async () => {
    await setup()
    expect(page.upload.typeChangesPending).toBe(false)
    act(() => page.mappings.setAccountType('Suspense', 'liability'))
    await wait(1000)
    expect(runs()).toHaveLength(1)
    expect(page.upload.typeChangesPending).toBe(true)

    await act(async () => { page.upload.handleRerunAudit() })
    expect(sent(runs()[1], 'account_type_overrides')).toEqual({ Suspense: 'liability' })
    expect(page.upload.typeChangesPending).toBe(false)
  })

  it('an import that changes nothing does not run the file again', async () => {
    const user = await setup()
    await user.upload(screen.getByLabelText('Import mappings file'), importFile('{"version":"1.0","mappings":{}}'))
    await wait(1000)
    expect(runs()).toHaveLength(1)
    expect(page.upload.auditStatus).toBe('success')
  })

  it.each([
    ['text that is not JSON', 'Account,Type'],
    ['JSON without mappings', '{"accounts":[]}'],
    ['an unknown account type', '{"mappings":{"Cash":"assets"}}'],
    ['null', 'null'],
  ])('%s is refused with a message and changes nothing', async (_name, content) => {
    const user = await setup()
    await user.upload(screen.getByLabelText('Import mappings file'), importFile(content))
    await wait(1000)
    expect(screen.getByRole('alert')).toHaveTextContent('not a Paciolus mappings file')
    expect(page.mappings.manualMappingCount).toBe(0)
    expect(runs()).toHaveLength(1)
  })
})

describe('a new file', () => {
  it('clears the earlier results, account types, columns and sheets', async () => {
    openPage()
    await runClientA(['Q1'])
    act(() => page.mappings.setAccountType('Suspense', 'liability'))
    await drop('clientB.csv')

    expect(page.upload.selectedFile?.name).toBe('clientB.csv')
    expect(page.upload.auditResult).toBeNull()
    expect(page.upload.auditStatus).toBe('idle')
    expect(page.mappings.getOverridesForApi()).toEqual({})
    expect(page.upload.selectedSheets).toBeNull()
    expect(page.upload.userColumnMapping).toBeNull()
  })

  it('a refused file leaves the results and their file name in place', async () => {
    openPage()
    await runClientA()
    await drop('photo.png')
    expect(page.upload.selectedFile?.name).toBe('clientA.xlsx')
    expect(page.upload.auditResult).not.toBeNull()
  })

  it("ignores the earlier file's run when it finishes late", async () => {
    let finish: (value: unknown) => void = () => {}
    openPage()
    mockFetch.mockImplementationOnce(() => new Promise(resolve => { finish = resolve }))
    act(() => page.upload.setSelectedFile(clientA))
    act(() => { void page.upload.runAudit(clientA, 500) })
    await drop('clientB.csv')
    await act(async () => { finish(answer(500)) })
    expect(page.upload.auditResult).toBeNull()
    expect(page.upload.selectedFile?.name).toBe('clientB.csv')
  })
})

describe('a reset', () => {
  it('clears the account types, so they cannot reach the next client', async () => {
    openPage()
    await runClientA()
    act(() => page.mappings.setAccountType('Suspense', 'liability'))
    act(() => page.preflight.resetAll())
    expect(page.mappings.getOverridesForApi()).toEqual({})
  })

  it('during a run keeps the page empty when the run finishes', async () => {
    let finish: (value: unknown) => void = () => {}
    openPage()
    mockFetch.mockImplementationOnce(() => new Promise(resolve => { finish = resolve }))
    act(() => page.upload.setSelectedFile(clientA))
    act(() => { void page.upload.runAudit(clientA, 500) })
    act(() => page.preflight.resetAll())
    await act(async () => { finish(answer(500)) })
    expect(page.upload.auditStatus).toBe('idle')
    expect(page.upload.auditResult).toBeNull()
  })

  it('cancels a recalculation that was about to start', async () => {
    openPage()
    await runClientA()
    act(() => page.upload.setMaterialityThreshold(900))
    await wait(100)
    act(() => page.preflight.resetAll())
    await wait(1000)
    expect(runs()).toHaveLength(1)
  })
})

describe('changing materiality', () => {
  it('keeps the answer for the newest amount when an older one arrives last', async () => {
    const waiting: Array<(value: unknown) => void> = []
    openPage()
    await runClientA()
    mockFetch.mockImplementation(() => new Promise(resolve => waiting.push(resolve)))
    act(() => page.upload.setMaterialityThreshold(1000))
    await wait(400)
    act(() => page.upload.setMaterialityThreshold(9000))
    await wait(400)
    expect(waiting).toHaveLength(2)

    await act(async () => { waiting[1]?.(answer(9000)) })
    await act(async () => { waiting[0]?.(answer(1000)) })
    expect(page.upload.materialityThreshold).toBe(9000)
    expect(page.upload.auditResult).toMatchObject({ materiality_threshold: 9000 })
    expect(page.upload.isRecalculating).toBe(false)
  })

  it('back to an amount used a minute ago shows results, not a duplicate error', async () => {
    // The server refuses the same file and settings sent twice within 5 minutes unless told to run again.
    const seen = new Set<string>()
    mockFetch.mockImplementation(async (_url, init) => {
      const form = init.body as FormData
      const threshold = String(form.get('materiality_threshold'))
      if (seen.has(threshold) && form.get('force_resubmit') !== 'true') {
        return { ok: false, status: 409, json: async () => ({ code: 'CONFLICT', message: 'duplicate' }) }
      }
      seen.add(threshold)
      return answer(Number(threshold))
    })
    openPage()
    await runClientA()
    for (const amount of [1000, 500]) {
      act(() => page.upload.setMaterialityThreshold(amount))
      await wait(400)
    }
    expect(page.upload.auditStatus).toBe('success')
    expect(page.upload.auditResult).toMatchObject({ materiality_threshold: 500 })
  })
})
