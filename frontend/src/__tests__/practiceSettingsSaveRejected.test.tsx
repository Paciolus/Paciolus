/**
 * Sprint 994: when the API refuses a settings save, the screen says so.
 *
 * Uses the real useSettings hook; only the API call is mocked, returning the
 * 422 the backend now sends for a value the engines would ignore.
 */
import userEvent from '@testing-library/user-event'
import PracticeSettingsPage from '@/app/settings/practice/page'
import { ToolSettingsDrawer } from '@/components/shared/ToolSettingsDrawer'
import { render, screen, waitFor } from '@/test-utils'

const REFUSAL =
  'Journal entry testing settings were not saved. round_amount_threshold: Value "lots" must be a number, got str.'

const mockApiGet = jest.fn()
const mockApiPost = jest.fn()
const mockApiPut = jest.fn()

jest.mock('@/utils', () => ({
  ...jest.requireActual('@/utils'),
  apiGet: (...args: unknown[]) => mockApiGet(...args),
  apiPost: (...args: unknown[]) => mockApiPost(...args),
  apiPut: (...args: unknown[]) => mockApiPut(...args),
}))

jest.mock('@/contexts/AuthSessionContext', () => ({
  useAuthSession: jest.fn(() => ({
    user: { name: 'Test User', email: 'test@example.com', is_verified: true },
    token: 'test-token',
    isAuthenticated: true,
    isLoading: false,
    logout: jest.fn(),
  })),
}))

jest.mock('next/navigation', () => ({
  useRouter: () => ({ push: jest.fn() }),
}))

jest.mock('next/link', () => {
  return ({ children, href, ...rest }: any) => <a href={href} {...rest}>{children}</a>
})

jest.mock('@/components/sensitivity', () => ({
  WeightedMaterialityEditor: () => <div data-testid="weighted-materiality-editor" />,
}))

jest.mock('@/components/settings/TestingConfigSection', () => ({
  TestingConfigSection: ({ title }: any) => <div>{title}</div>,
}))

jest.mock('framer-motion', () => ({
  motion: {
    div: ({ initial, animate, exit, transition, variants, whileHover, whileInView, whileTap, viewport, layout, layoutId, children, ...rest }: any) => <div {...rest}>{children}</div>,
    span: ({ initial, animate, exit, transition, variants, whileHover, whileInView, whileTap, viewport, layout, layoutId, children, ...rest }: any) => <span {...rest}>{children}</span>,
  },
  AnimatePresence: ({ children }: any) => <>{children}</>,
  useInView: () => true,
  useReducedMotion: () => false,
}))

const SAVED = {
  default_materiality: { type: 'fixed', value: 500, min_threshold: null, max_threshold: null },
  show_immaterial_by_default: false,
  default_fiscal_year_end: '12-31',
  theme_preference: 'oat_obsidian',
  auto_save_summaries: true,
  default_export_format: 'pdf',
  weighted_materiality: {
    account_weights: { asset: 1, liability: 1.2, equity: 1.5, revenue: 1.3, expense: 0.8, unknown: 1 },
    balance_sheet_weight: 1,
    income_statement_weight: 0.9,
    enabled: false,
  },
  je_testing_config: null,
  ap_testing_config: null,
  payroll_testing_config: null,
  three_way_match_config: null,
}

describe('a refused practice settings save is reported', () => {
  beforeEach(() => {
    jest.clearAllMocks()
    mockApiGet.mockResolvedValue({ ok: true, status: 200, data: SAVED })
    mockApiPost.mockResolvedValue({ ok: true, status: 200, data: { threshold: 500, formula_display: 'Fixed $500.00', explanation: '', formula: SAVED.default_materiality } })
    mockApiPut.mockResolvedValue({ ok: false, status: 422, error: REFUSAL })
  })

  it('practice settings page: shows the refusal and not the success message', async () => {
    const user = userEvent.setup()
    render(<PracticeSettingsPage />)

    await user.click(await screen.findByRole('button', { name: 'Save All Settings' }))

    await waitFor(() => expect(mockApiPut).toHaveBeenCalledTimes(1))
    const body = mockApiPut.mock.calls[0][2] as Record<string, unknown>
    // Weighted materiality is hidden and left out of the save (the stored value is kept).
    expect(Object.keys(body)).not.toContain('weighted_materiality')
    expect(Object.keys(body)).toEqual(
      expect.arrayContaining([
        'je_testing_config',
        'ap_testing_config',
        'payroll_testing_config',
        'three_way_match_config',
      ]),
    )
    expect(await screen.findByText(REFUSAL)).toBeInTheDocument()
    expect(screen.queryByText('Settings saved successfully!')).not.toBeInTheDocument()
  })

  it('tool settings drawer: shows the refusal and not "Saved"', async () => {
    const user = userEvent.setup()
    render(<ToolSettingsDrawer toolKey="je" open={true} onClose={jest.fn()} />)

    await user.click(screen.getByRole('button', { name: 'Save Settings' }))

    await waitFor(() => expect(mockApiPut).toHaveBeenCalledTimes(1))
    expect(Object.keys(mockApiPut.mock.calls[0][2] as Record<string, unknown>)).toEqual(['je_testing_config'])
    expect(await screen.findByRole('alert')).toHaveTextContent(REFUSAL)
    expect(screen.queryByRole('button', { name: 'Saved' })).not.toBeInTheDocument()
  })
})
