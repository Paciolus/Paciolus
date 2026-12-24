/**
 * Sprint 1039 (pre-launch order 36B): the shares page renders the list API's real shape.
 *
 * The list route answers ExportShareResponse rows ({ id, tool_name, export_format, ... }).
 * The page used to read share.tool / share.format / share.token, which the API never sends.
 */
import ExportSharingPage from '@/app/settings/shares/page'
import { render, screen, waitFor } from '@/test-utils'

jest.mock('next/navigation', () => ({
  useRouter: () => ({ push: jest.fn() }),
}))

const mockUser = { tier: 'professional', is_verified: true }
jest.mock('@/contexts/AuthSessionContext', () => ({
  useAuthSession: () => ({ user: mockUser, token: 'tok', isAuthenticated: true, isLoading: false }),
}))

const mockApiGet = jest.fn()
const mockApiPost = jest.fn()
const mockApiDelete = jest.fn()
jest.mock('@/utils/apiClient', () => ({
  apiGet: (...args: unknown[]) => mockApiGet(...args),
  apiPost: (...args: unknown[]) => mockApiPost(...args),
  apiDelete: (...args: unknown[]) => mockApiDelete(...args),
}))

const inOneHour = () => new Date(Date.now() + 60 * 60 * 1000).toISOString()

function row(id: number, tool_name: string, export_format: string) {
  return {
    id,
    tool_name,
    export_format,
    shared_by_name: 'Pat Doe',
    created_at: new Date().toISOString(),
    expires_at: inOneHour(),
    revoked_at: null,
    access_count: id,
    single_use: false,
    has_passcode: false,
  }
}

describe('Export sharing page with the real list response', () => {
  beforeEach(() => {
    jest.clearAllMocks()
  })

  it('shows the tool and format of each row', async () => {
    mockApiGet.mockResolvedValue({ ok: true, data: [row(1, 'ap_testing', 'pdf'), row(2, 'payroll_testing', 'csv')] })
    render(<ExportSharingPage />)

    await waitFor(() => expect(screen.getByText('ap_testing')).toBeInTheDocument())
    expect(screen.getByText('payroll_testing')).toBeInTheDocument()
    expect(screen.getByText('pdf')).toBeInTheDocument()
    expect(screen.getByText('csv')).toBeInTheDocument()
    expect(screen.getAllByRole('button', { name: 'Revoke' })).toHaveLength(2)
  })

  it('keys rows by id: no duplicate-key warning', async () => {
    const errorSpy = jest.spyOn(console, 'error').mockImplementation(() => {})
    mockApiGet.mockResolvedValue({ ok: true, data: [row(1, 'ap_testing', 'pdf'), row(2, 'ap_testing', 'pdf')] })
    render(<ExportSharingPage />)

    await waitFor(() => expect(screen.getAllByText('ap_testing')).toHaveLength(2))
    const keyWarnings = errorSpy.mock.calls.filter(call => String(call[0]).includes('same key'))
    expect(keyWarnings).toHaveLength(0)
    errorSpy.mockRestore()
  })
})
