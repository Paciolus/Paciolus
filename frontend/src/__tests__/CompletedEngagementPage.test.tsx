/**
 * An engagement is completed on purpose, and is then read-only on its page until someone reopens it.
 *
 * Renders the real page and panels over a fake server, so a change control that comes back shows here.
 */
import userEvent from '@testing-library/user-event'
import WorkspaceDetailPage from '@/app/(workspace)/portfolio/[clientId]/workspace/[engagementId]/page'
import { apiGet } from '@/utils'
import { render, screen, waitFor } from '@/test-utils'

const mockReopen = jest.fn()
const mockComplete = jest.fn()
const mockArchive = jest.fn()

jest.mock('next/navigation', () => ({
  useRouter: () => ({ push: jest.fn(), replace: jest.fn() }),
  useParams: () => ({ clientId: '1', engagementId: '7' }),
  usePathname: () => '/portfolio/1/workspace/7',
}))
jest.mock('@/contexts/AuthSessionContext', () => ({
  useAuthSession: () => ({ user: { id: 1 }, token: 'tok', isAuthenticated: true }),
}))
jest.mock('@/contexts/WorkspaceContext', () => ({
  useWorkspaceContext: () => ({
    clients: [{ id: 1, name: 'Acme Corp' }],
    getToolRuns: jest.fn().mockResolvedValue([]),
    getMateriality: jest.fn().mockResolvedValue(null),
    getConvergence: jest.fn().mockResolvedValue(null),
    downloadConvergenceCsv: jest.fn(),
    archiveEngagement: (...args: unknown[]) => mockArchive(...args),
    reopenEngagement: (...args: unknown[]) => mockReopen(...args),
    completeEngagement: (...args: unknown[]) => mockComplete(...args),
  }),
}))
jest.mock('@/utils', () => ({ ...jest.requireActual('@/utils'), apiGet: jest.fn() }))

const engagement = (status: string) => ({
  id: 7, client_id: 1, status, completed_at: '2026-02-10T15:00:00+00:00',
  period_start: '2025-01-01T00:00:00', period_end: '2025-12-31T00:00:00',
})
const list = (item: object) => ({ items: [{ id: 1, engagement_id: 7, ...item }], total_count: 1, page: 1, page_size: 100 })
const zero = { net_income: 0, net_assets: 0, driver: 0, largest_item: 0 }

function serve(status: string) {
  ;(apiGet as jest.Mock).mockImplementation(async (url: string) => {
    const data = url.includes('/comments') ? []
      : url.includes('/follow-up-items') ? list({
        tool_source: 'trial_balance', description: 'Suspense account', severity: 'high', disposition: 'not_reviewed',
        auditor_notes: null, assigned_to: null, created_at: '2026-01-15T10:00:00+00:00',
      })
      : url.includes('/analytical-expectations') ? list({
        procedure_target_type: 'account', procedure_target_label: 'Revenue', expected_value: 1000,
        expected_range_low: null, expected_range_high: null, precision_threshold_amount: 50,
        precision_threshold_percent: null, corroboration_basis_text: 'Prior year', corroboration_tags: [],
        result_actual_value: null, result_variance_amount: null, result_status: 'not_evaluated',
      })
      : url.includes('/sum-schedule') ? {
        engagement_id: 7, subtotals: {}, aggregate: zero, bucket: 'clearly_trivial', unreviewed_count: 1,
        materiality: { overall: 0, performance: 0, trivial: 0 },
        items: [{
          id: 1, classification: 'factual', source_type: 'known_error', description: 'Cutoff', source_reference: 'YE',
          fs_impact_net_income: 0, fs_impact_net_assets: 0, cpa_disposition: 'not_yet_reviewed', cpa_notes: null,
        }],
      }
      : url.endsWith('/workpaper-index') ? null
      : engagement(status)
    return { ok: true, status: 200, data }
  })
}

/** The controls that change something, tab by tab. */
async function changeControls(user: ReturnType<typeof userEvent.setup>) {
  const found: string[] = []
  const note = (name: RegExp) => {
    for (const el of screen.queryAllByRole('button', { name })) found.push(el.textContent ?? '')
  }
  await user.click(screen.getByRole('tab', { name: /Follow-Up/ }))
  await user.click(await screen.findByText('Suspense account'))
  note(/Assign to me|Delete Item|^Send$/)
  if (!(screen.getByLabelText('Disposition:') as HTMLSelectElement).disabled) found.push('Follow-up disposition')
  if (!(screen.getByLabelText('Auditor Notes') as HTMLTextAreaElement).readOnly) found.push('Auditor Notes')
  await user.click(screen.getByRole('tab', { name: 'Expectations' }))
  await screen.findByText('Revenue')
  note(/Add Expectation|Remove|Capture/)
  await user.click(screen.getByRole('tab', { name: 'SUM' }))
  await screen.findByText('Cutoff')
  note(/Add Misstatement|Remove|Add note/)
  if (!(screen.getByLabelText('Disposition:') as HTMLSelectElement).disabled) found.push('Misstatement disposition')
  return found
}

const ALL_CONTROLS = [
  'Assign to me', 'Send', 'Delete Item', 'Follow-up disposition', 'Auditor Notes',
  '+ Add Expectation', 'Remove', 'Capture', '+ Add Misstatement', 'Remove', 'Add note', 'Misstatement disposition',
]

beforeEach(() => { mockReopen.mockReset(); mockComplete.mockReset(); mockArchive.mockReset() })

it('an active engagement offers every change control', async () => {
  serve('active')
  const user = userEvent.setup()
  render(<WorkspaceDetailPage />)
  await screen.findByRole('tablist')
  expect((await changeControls(user)).sort()).toEqual([...ALL_CONTROLS].sort())
  expect(screen.queryByRole('button', { name: 'Reopen engagement' })).not.toBeInTheDocument()
})

it.each(['completed', 'archived'])('a %s engagement offers no change control and says why', async status => {
  serve(status)
  const user = userEvent.setup()
  render(<WorkspaceDetailPage />)
  await screen.findByRole('tablist')
  expect(screen.getByText(status === 'completed' ? 'Completed' : 'Archived')).toBeInTheDocument()
  expect(screen.getByRole('status')).toHaveTextContent(
    status === 'completed' ? /completed on Feb 10, 2026.*cannot be changed until it is reopened/ : /archived/,
  )
  expect(await changeControls(user)).toEqual([])
  expect(screen.queryByRole('button', { name: 'Complete engagement' })).not.toBeInTheDocument()
})

it('completes only after a confirmation, then offers no changes', async () => {
  serve('active')
  mockComplete.mockResolvedValue({ engagement: engagement('completed'), refusal: null })
  const user = userEvent.setup()
  render(<WorkspaceDetailPage />)
  await user.click(await screen.findByRole('button', { name: 'Complete engagement' }))
  expect(screen.getByRole('alertdialog')).toHaveTextContent('You can reopen it later.')
  await user.click(screen.getByRole('button', { name: 'Cancel' }))
  expect(mockComplete).not.toHaveBeenCalled()

  await user.click(screen.getByRole('button', { name: 'Complete engagement' }))
  await user.click(screen.getAllByRole('button', { name: 'Complete engagement' })[1]!)
  await waitFor(() => expect(screen.queryByRole('alertdialog')).not.toBeInTheDocument())
  expect(mockComplete).toHaveBeenCalledWith(7)
  expect(screen.getByRole('status')).toHaveTextContent(/completed on Feb 10, 2026/)
  expect(await changeControls(user)).toEqual([])
})

it('archives only after a confirmation that says it is permanent, and says when it failed', async () => {
  serve('active')
  mockArchive.mockResolvedValueOnce(false).mockResolvedValueOnce(true)
  const user = userEvent.setup()
  render(<WorkspaceDetailPage />)
  await user.click(await screen.findByRole('button', { name: 'Archive' }))
  expect(screen.getByRole('alertdialog')).toHaveTextContent('An archived engagement cannot be reopened.')
  expect(mockArchive).not.toHaveBeenCalled()

  await user.click(screen.getByRole('button', { name: 'Archive permanently' }))
  expect(await screen.findByRole('alert')).toHaveTextContent('The engagement was not archived.')
  await user.click(screen.getByRole('button', { name: 'Archive permanently' }))
  await waitFor(() => expect(screen.queryByRole('alertdialog')).not.toBeInTheDocument())
  expect(mockArchive).toHaveBeenCalledWith(7)
})

it('says what is still open when the engagement cannot be completed yet', async () => {
  serve('active')
  const refusal = 'This engagement cannot be completed yet. 2 follow-up items have not been reviewed.'
  mockComplete.mockResolvedValue({ engagement: null, refusal })
  const user = userEvent.setup()
  render(<WorkspaceDetailPage />)
  await user.click(await screen.findByRole('button', { name: 'Complete engagement' }))
  await user.click(screen.getAllByRole('button', { name: 'Complete engagement' })[1]!)
  expect(await screen.findByRole('alert')).toHaveTextContent(refusal)
  expect(screen.getByText('Active')).toBeInTheDocument()
})

it('reopens only after a confirmation, then allows changes', async () => {
  serve('completed')
  mockReopen.mockResolvedValue(engagement('active'))
  const user = userEvent.setup()
  render(<WorkspaceDetailPage />)
  await user.click(await screen.findByRole('button', { name: 'Reopen engagement' }))
  expect(screen.getByRole('alertdialog')).toHaveTextContent('The reopening is recorded with your account and the time.')
  await user.click(screen.getByRole('button', { name: 'Cancel' }))
  expect(mockReopen).not.toHaveBeenCalled()

  await user.click(screen.getByRole('button', { name: 'Reopen engagement' }))
  const [, confirm] = screen.getAllByRole('button', { name: 'Reopen engagement' })
  await user.click(confirm!)
  await waitFor(() => expect(screen.queryByRole('alertdialog')).not.toBeInTheDocument())
  expect(mockReopen).toHaveBeenCalledWith(7)
  expect(screen.getByText('Active')).toBeInTheDocument()
  expect(screen.queryByRole('status')).not.toBeInTheDocument()
})

it('says so when the engagement could not be reopened', async () => {
  serve('completed')
  mockReopen.mockResolvedValue(null)
  const user = userEvent.setup()
  render(<WorkspaceDetailPage />)
  await user.click(await screen.findByRole('button', { name: 'Reopen engagement' }))
  await user.click(screen.getAllByRole('button', { name: 'Reopen engagement' })[1]!)
  expect(await screen.findByRole('alert')).toHaveTextContent('was not reopened')
})
