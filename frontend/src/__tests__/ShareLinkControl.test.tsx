/**
 * Sprint 1038 (pre-launch order 36A): the Share link control.
 *
 * Shown only to plans with export sharing; runs the export itself, sends the
 * backend's create body, shows the server's passcode message on refusal, and on
 * success shows <origin>/shared/<share_token> once with the plan's lifetime.
 */
import userEvent from '@testing-library/user-event'
import { ShareLinkControl } from '@/components/export/ShareLinkControl'
import { render, screen, waitFor } from '@/test-utils'

let mockTier = 'professional'
jest.mock('@/contexts/AuthSessionContext', () => ({
  useAuthSession: () => ({ user: { tier: mockTier, is_verified: true }, token: 'tok', isAuthenticated: true, isLoading: false }),
}))

const mockApiPost = jest.fn()
jest.mock('@/utils/apiClient', () => ({
  apiGet: jest.fn(),
  apiPost: (...args: unknown[]) => mockApiPost(...args),
  apiDelete: jest.fn(),
}))

const PDF = new Blob(['%PDF-1.4 memo'], { type: 'application/pdf' })
const runExport = jest.fn()

function created(overrides: Record<string, unknown> = {}) {
  return {
    id: 5,
    tool_name: 'ap_testing',
    export_format: 'pdf',
    shared_by_name: 'Pat Doe',
    created_at: '2026-12-24T10:00:00+00:00',
    expires_at: '2026-12-25T10:00:00+00:00',
    revoked_at: null,
    access_count: 0,
    single_use: false,
    has_passcode: false,
    share_token: 'raw-share-token-xyz',
    ...overrides,
  }
}

/** The dialog focuses its first control 50 ms after opening; wait so typing lands in the field. */
async function openDialog() {
  await userEvent.click(screen.getByRole('button', { name: 'Share link' }))
  await waitFor(() => expect(screen.getByLabelText('Testing memo (PDF)')).toHaveFocus())
}

function renderControl() {
  return render(
    <div>
      <button>Export Flagged CSV</button>
      <ShareLinkControl
        toolName="ap_testing"
        options={[
          { format: 'pdf', label: 'Testing memo (PDF)' },
          { format: 'csv', label: 'Flagged entries (CSV)' },
        ]}
        runExport={runExport}
      />
    </div>,
  )
}

describe('ShareLinkControl', () => {
  beforeEach(() => {
    jest.clearAllMocks()
    mockTier = 'professional'
    runExport.mockResolvedValue({ ok: true, blob: PDF, filename: 'memo.pdf', exportToken: 'export.sig' })
  })

  it.each(['free', 'solo'])('is absent for %s (the export buttons stay as they are)', tier => {
    mockTier = tier
    renderControl()
    expect(screen.queryByRole('button', { name: 'Share link' })).not.toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Export Flagged CSV' })).toBeInTheDocument()
  })

  it.each(['professional', 'enterprise'])('is present for %s', tier => {
    mockTier = tier
    renderControl()
    expect(screen.getByRole('button', { name: 'Share link' })).toBeInTheDocument()
  })

  it('a weak passcode shows the server message', async () => {
    mockApiPost.mockResolvedValue({
      ok: false,
      status: 400,
      error: 'Passcode must include at least 3 of: lowercase, uppercase, digit, symbol.',
    })
    renderControl()
    await openDialog()
    await userEvent.type(screen.getByLabelText('Passcode'), 'aaaaaaaaaaaa')
    await userEvent.click(screen.getByRole('button', { name: 'Create link' }))

    await waitFor(() =>
      expect(screen.getByRole('alert')).toHaveTextContent(
        'Passcode must include at least 3 of: lowercase, uppercase, digit, symbol.',
      ),
    )
    expect(screen.queryByText(/raw-share-token/)).not.toBeInTheDocument()
    const body = mockApiPost.mock.calls[0]![2]
    expect(body.passcode).toBe('aaaaaaaaaaaa')
  })

  it.each([
    ['professional', '24 hours'],
    ['enterprise', '48 hours'],
  ])('success on %s shows the link once with a %s lifetime', async (tier, lifetime) => {
    mockTier = tier
    mockApiPost.mockResolvedValue({ ok: true, status: 200, data: created() })
    renderControl()
    await userEvent.click(screen.getByRole('button', { name: 'Share link' }))
    await userEvent.click(screen.getByLabelText('Single use: the link stops after one download'))
    await userEvent.click(screen.getByRole('button', { name: 'Create link' }))

    const link = `${window.location.origin}/shared/raw-share-token-xyz`
    await waitFor(() => expect(screen.getByDisplayValue(link)).toBeInTheDocument())
    expect(screen.getAllByDisplayValue(link)).toHaveLength(1)
    expect(screen.getByText(lifetime, { selector: 'span' })).toBeInTheDocument()
    expect(screen.getByText("This link can't be shown again. Copy it now.")).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Copy' })).toBeInTheDocument()

    // The export ran once, for the preselected memo, and its token went to create.
    expect(runExport).toHaveBeenCalledTimes(1)
    expect(runExport).toHaveBeenCalledWith('pdf')
    const [endpoint, , body] = mockApiPost.mock.calls[0]!
    expect(endpoint).toBe('/export-sharing/create')
    expect(body).toEqual({
      tool_name: 'ap_testing',
      export_format: 'pdf',
      export_data_b64: btoa('%PDF-1.4 memo'),
      export_token: 'export.sig',
      single_use: true,
    })

    // Closing drops the link: it can't be shown again.
    await userEvent.click(screen.getByRole('button', { name: 'Done' }))
    expect(screen.queryByDisplayValue(link)).not.toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Share link' }))
    expect(screen.queryByDisplayValue(link)).not.toBeInTheDocument()
  })

  it('shares the chosen format', async () => {
    runExport.mockResolvedValue({ ok: true, blob: new Blob(['a,b\n1,2\n'], { type: 'text/csv' }), exportToken: 'csv.sig' })
    mockApiPost.mockResolvedValue({ ok: true, status: 200, data: created({ export_format: 'csv' }) })
    renderControl()
    await userEvent.click(screen.getByRole('button', { name: 'Share link' }))
    await userEvent.click(screen.getByLabelText('Flagged entries (CSV)'))
    await userEvent.click(screen.getByRole('button', { name: 'Create link' }))

    await waitFor(() => expect(mockApiPost).toHaveBeenCalled())
    expect(runExport).toHaveBeenCalledWith('csv')
    expect(mockApiPost.mock.calls[0]![2]).toMatchObject({ export_format: 'csv', export_token: 'csv.sig' })
  })

  it('an export without a token is not sent to create', async () => {
    runExport.mockResolvedValue({ ok: true, blob: PDF })
    renderControl()
    await userEvent.click(screen.getByRole('button', { name: 'Share link' }))
    await userEvent.click(screen.getByRole('button', { name: 'Create link' }))

    await waitFor(() => expect(screen.getByRole('alert')).toHaveTextContent("This export can't be shared."))
    expect(mockApiPost).not.toHaveBeenCalled()
  })

  it('a failed export shows its error and is not sent to create', async () => {
    runExport.mockResolvedValue({ ok: false, error: 'Download timed out' })
    renderControl()
    await userEvent.click(screen.getByRole('button', { name: 'Share link' }))
    await userEvent.click(screen.getByRole('button', { name: 'Create link' }))

    await waitFor(() => expect(screen.getByRole('alert')).toHaveTextContent('Download timed out'))
    expect(mockApiPost).not.toHaveBeenCalled()
  })

  it('writes nothing to browser storage or cookies', async () => {
    mockApiPost.mockResolvedValue({ ok: true, status: 200, data: created() })
    const setItem = jest.spyOn(Storage.prototype, 'setItem')
    const cookieBefore = document.cookie
    renderControl()
    await openDialog()
    await userEvent.type(screen.getByLabelText('Passcode'), 'Str0ng-Passcode')
    await userEvent.click(screen.getByRole('button', { name: 'Create link' }))
    await waitFor(() => expect(screen.getByRole('button', { name: 'Copy' })).toBeInTheDocument())

    expect(setItem).not.toHaveBeenCalled()
    expect(document.cookie).toBe(cookieBefore)
    setItem.mockRestore()
  })
})
