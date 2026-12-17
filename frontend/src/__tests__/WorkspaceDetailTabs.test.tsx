/**
 * Workspace detail page — tab semantics (Sprint 973, council D-15).
 *
 * The tab strip must be a WAI-ARIA tablist: role="tab" + aria-selected +
 * aria-controls on each tab, role="tabpanel" + aria-labelledby on the panel,
 * a roving tabindex, and Left/Right/Home/End keyboard movement.
 */
import userEvent from '@testing-library/user-event'
import WorkspaceDetailPage from '@/app/(workspace)/portfolio/[clientId]/workspace/[engagementId]/page'
import { render, screen, waitFor } from '@/test-utils'

jest.mock('next/navigation', () => ({
  useRouter: () => ({ push: jest.fn(), replace: jest.fn() }),
  useParams: () => ({ clientId: '1', engagementId: '7' }),
  usePathname: () => '/portfolio/1/workspace/7',
}))

jest.mock('@/contexts/AuthSessionContext', () => ({
  useAuthSession: () => ({ user: { id: 1 }, token: 'tok' }),
}))

jest.mock('@/contexts/ToastContext', () => ({
  useToast: () => ({ addToast: jest.fn() }),
}))

jest.mock('@/contexts/WorkspaceContext', () => ({
  useWorkspaceContext: () => ({
    clients: [{ id: 1, name: 'Acme Corp' }],
    getToolRuns: jest.fn().mockResolvedValue([]),
    getMateriality: jest.fn().mockResolvedValue(null),
    getConvergence: jest.fn().mockResolvedValue(null),
    downloadConvergenceCsv: jest.fn(),
    archiveEngagement: jest.fn(),
  }),
}))

const listHook = () => ({
  items: [],
  isLoading: false,
  fetchItems: jest.fn(),
  createItem: jest.fn(),
  updateItem: jest.fn(),
  deleteItem: jest.fn(),
  archiveItem: jest.fn(),
})

jest.mock('@/hooks/useFollowUpItems', () => ({ useFollowUpItems: () => listHook() }))
jest.mock('@/hooks/useAnalyticalExpectations', () => ({ useAnalyticalExpectations: () => listHook() }))
jest.mock('@/hooks/useUncorrectedMisstatements', () => ({
  useUncorrectedMisstatements: () => ({
    schedule: null,
    isLoading: false,
    fetchSchedule: jest.fn(),
    createItem: jest.fn(),
    updateItem: jest.fn(),
    archiveItem: jest.fn(),
  }),
}))

jest.mock('@/components/engagement', () => ({
  ToolStatusGrid: () => <div data-testid="panel-tools">tools</div>,
  FollowUpItemsTable: () => <div data-testid="panel-follow-up">follow-up</div>,
  WorkpaperIndex: () => <div data-testid="panel-workpaper">workpaper</div>,
  ConvergenceTable: () => <div data-testid="panel-convergence">convergence</div>,
  AnalyticalExpectationsPanel: () => <div data-testid="panel-expectations">expectations</div>,
  SumSchedulePanel: () => <div data-testid="panel-sum">sum</div>,
}))

jest.mock('@/utils', () => ({
  apiGet: jest.fn((url: string) =>
    Promise.resolve({
      data: url.endsWith('/workpaper-index')
        ? null
        : { id: 7, client_id: 1, status: 'active', period_start: '2025-01-01', period_end: '2025-12-31' },
    }),
  ),
  apiDownload: jest.fn(),
}))

async function renderPage() {
  render(<WorkspaceDetailPage />)
  return screen.findByRole('tablist')
}

describe('WorkspaceDetailPage tabs (D-15)', () => {
  it('renders a labelled tablist with six tabs, the first selected', async () => {
    const tablist = await renderPage()
    expect(tablist).toHaveAttribute('aria-label')
    const tabs = screen.getAllByRole('tab')
    expect(tabs).toHaveLength(6)
    expect(tabs[0]).toHaveAttribute('aria-selected', 'true')
    expect(tabs[0]).toHaveAttribute('tabindex', '0')
    for (const tab of tabs.slice(1)) {
      expect(tab).toHaveAttribute('aria-selected', 'false')
      expect(tab).toHaveAttribute('tabindex', '-1')
    }
  })

  it('wires each tab to its panel with aria-controls / aria-labelledby', async () => {
    await renderPage()
    for (const tab of screen.getAllByRole('tab')) {
      const panelId = tab.getAttribute('aria-controls')
      expect(panelId).toBeTruthy()
      const panel = document.getElementById(panelId!)
      expect(panel).toHaveAttribute('role', 'tabpanel')
      expect(panel).toHaveAttribute('aria-labelledby', tab.id)
    }
    const visible = screen.getByRole('tabpanel')
    expect(visible).toHaveAttribute('aria-labelledby', screen.getAllByRole('tab')[0]!.id)
    expect(screen.getByTestId('panel-tools')).toBeInTheDocument()
  })

  it('shows the active tab by weight and underline, not colour alone', async () => {
    await renderPage()
    const [active, inactive] = screen.getAllByRole('tab')
    expect(active!.className).toMatch(/font-bold/)
    expect(active!.className).toMatch(/border-sage-700/)
    expect(inactive!.className).toMatch(/border-transparent/)
    expect(inactive!.className).not.toMatch(/font-bold/)
  })

  it('scrolls sideways instead of wrapping on narrow screens', async () => {
    const tablist = await renderPage()
    expect(tablist.className).toMatch(/overflow-x-auto/)
    for (const tab of screen.getAllByRole('tab')) {
      expect(tab.className).toMatch(/whitespace-nowrap/)
    }
  })

  it('selects a tab on click and shows its panel', async () => {
    const user = userEvent.setup()
    await renderPage()
    await user.click(screen.getByRole('tab', { name: 'SUM' }))
    expect(screen.getByRole('tab', { name: 'SUM' })).toHaveAttribute('aria-selected', 'true')
    expect(screen.getByTestId('panel-sum')).toBeInTheDocument()
    expect(screen.queryByTestId('panel-tools')).not.toBeInTheDocument()
  })

  it('moves with ArrowRight / ArrowLeft (wrapping) and Home / End', async () => {
    const user = userEvent.setup()
    await renderPage()
    const tabs = screen.getAllByRole('tab')
    tabs[0]!.focus()

    await user.keyboard('{ArrowRight}')
    await waitFor(() => expect(tabs[1]).toHaveFocus())
    expect(tabs[1]).toHaveAttribute('aria-selected', 'true')
    expect(tabs[1]).toHaveAttribute('tabindex', '0')
    expect(tabs[0]).toHaveAttribute('tabindex', '-1')
    expect(screen.getByTestId('panel-follow-up')).toBeInTheDocument()

    await user.keyboard('{ArrowLeft}{ArrowLeft}')
    expect(tabs[5]).toHaveFocus()
    expect(tabs[5]).toHaveAttribute('aria-selected', 'true')

    await user.keyboard('{ArrowRight}')
    expect(tabs[0]).toHaveFocus()

    await user.keyboard('{End}')
    expect(tabs[5]).toHaveFocus()
    await user.keyboard('{Home}')
    expect(tabs[0]).toHaveFocus()
    expect(tabs[0]).toHaveAttribute('aria-selected', 'true')
  })
})
