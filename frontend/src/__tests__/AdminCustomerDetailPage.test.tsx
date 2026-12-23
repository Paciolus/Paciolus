/**
 * Sprint 1001 (pre-launch prompt 22): the admin customer page says what its
 * billing actions do.
 *
 * - Cancellation changes access in Paciolus only. The page says billing
 *   continues until the subscription is cancelled in Stripe, and the submit
 *   button names which local change it records.
 * - Plan override changes the plan in Paciolus at once, says Stripe billing is
 *   unchanged, and sends no timing option.
 * - The success toast shows the server's own message.
 */
import CustomerDetailPage from '@/app/internal/admin/customers/[orgId]/page'
import { render, screen, fireEvent, waitFor } from '@/test-utils'

const mockForceCancel = jest.fn()
const mockPlanOverride = jest.fn()
const mockFetchCustomerDetail = jest.fn()
const mockSuccess = jest.fn()
const mockToastError = jest.fn()

jest.mock('next/navigation', () => ({
  useParams: () => ({ orgId: '42' }),
  useRouter: () => ({ push: jest.fn() }),
}))

jest.mock('@/contexts/AuthSessionContext', () => ({
  useAuthSession: () => ({ isAuthenticated: true, isLoading: false, token: 'admin-tok' }),
}))

jest.mock('@/contexts/ToastContext', () => ({
  useToast: () => ({ success: mockSuccess, error: mockToastError }),
}))

jest.mock('@/components/ui/Reveal', () => ({
  Reveal: ({ children }: { children: React.ReactNode }) => <>{children}</>,
}))

jest.mock('@/lib/impersonationState', () => ({ startImpersonation: jest.fn() }))

const DETAIL = {
  org_id: 42,
  org_name: 'Client Firm LLP',
  owner_name: 'Owner',
  owner_email: 'owner@client-firm.test',
  user_id: 7,
  is_verified: true,
  signup_date: '2026-11-01T00:00:00Z',
  last_login: null,
  members: [],
  subscription: { tier: 'professional', status: 'active' },
  billing_events: [],
  recent_activity: [],
  usage_stats: {},
  active_session_count: 0,
}

jest.mock('@/hooks/useInternalAdmin', () => ({
  useInternalAdmin: () => ({
    customerDetail: DETAIL,
    isLoading: false,
    error: null,
    fetchCustomerDetail: mockFetchCustomerDetail,
    planOverride: mockPlanOverride,
    extendTrial: jest.fn(),
    issueCredit: jest.fn(),
    issueRefund: jest.fn(),
    forceCancel: mockForceCancel,
    impersonate: jest.fn(),
    revokeSessions: jest.fn(),
  }),
}))

const BILLING_CONTINUES = 'Billing continues until the subscription is cancelled in Stripe.'

beforeEach(() => {
  jest.clearAllMocks()
})

describe('Admin customer page: cancellation is Paciolus-only and says so', () => {
  it('labels the action as a Paciolus change and states that billing continues', () => {
    render(<CustomerDetailPage />)
    expect(screen.queryByRole('button', { name: 'Cancel Subscription' })).not.toBeInTheDocument()

    fireEvent.click(screen.getByRole('button', { name: 'Cancel in Paciolus' }))

    expect(screen.getByRole('heading', { name: 'Cancel in Paciolus' })).toBeInTheDocument()
    expect(screen.getByText(`This changes access in Paciolus only. ${BILLING_CONTINUES}`)).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Record end-of-period cancellation in Paciolus' })).toBeInTheDocument()

    fireEvent.click(screen.getByLabelText(/Revoke access in Paciolus now/))
    expect(screen.getByRole('button', { name: 'Revoke access in Paciolus' })).toBeInTheDocument()
  })

  it('sends the local action and shows the server message', async () => {
    const message = `Access revoked in Paciolus. ${BILLING_CONTINUES}`
    mockForceCancel.mockResolvedValue({ success: true, message, audit_log_id: 1 })
    render(<CustomerDetailPage />)

    fireEvent.click(screen.getByRole('button', { name: 'Cancel in Paciolus' }))
    fireEvent.change(screen.getByLabelText('Reason'), { target: { value: 'Fraud' } })
    fireEvent.click(screen.getByLabelText(/Revoke access in Paciolus now/))
    fireEvent.click(screen.getByRole('button', { name: 'Revoke access in Paciolus' }))

    await waitFor(() => expect(mockForceCancel).toHaveBeenCalledWith(42, { reason: 'Fraud', immediate: true, target_user_id: 7 }))
    await waitFor(() => expect(mockSuccess).toHaveBeenCalledWith('Action completed', message))
  })
})

describe('Admin customer page: plan override', () => {
  it('says Stripe billing is unchanged and sends no timing option', async () => {
    mockPlanOverride.mockResolvedValue({ success: true, message: 'ok', audit_log_id: 2 })
    render(<CustomerDetailPage />)

    fireEvent.click(screen.getByRole('button', { name: 'Override Plan' }))
    expect(screen.getByText(/This does not change what Stripe bills\./)).toBeInTheDocument()

    fireEvent.change(screen.getByLabelText('New Plan'), { target: { value: 'enterprise' } })
    fireEvent.change(screen.getByLabelText('Reason'), { target: { value: 'VIP' } })
    const submit = screen.getAllByRole('button', { name: 'Override Plan' }).at(-1)!
    fireEvent.click(submit)

    await waitFor(() => expect(mockPlanOverride).toHaveBeenCalledTimes(1))
    const body = mockPlanOverride.mock.calls[0][1]
    expect(body).toEqual({ new_plan: 'enterprise', reason: 'VIP', target_user_id: 7 })
    expect(body).not.toHaveProperty('effective_immediately')
  })
})
