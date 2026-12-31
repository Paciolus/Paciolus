/**
 * The page behind the link that cancels an email change. Opening it changes nothing; the button does.
 */
import { render, screen, fireEvent } from '@testing-library/react'
import CancelEmailChangePage from '@/app/(auth)/cancel-email-change/page'

jest.mock('framer-motion', () => ({
  motion: { div: ({ children }: { children: React.ReactNode }) => <div>{children}</div> },
}))

const mockApiPost = jest.fn()
jest.mock('@/utils/apiClient', () => ({ apiPost: (...args: unknown[]) => mockApiPost(...args) }))

let token: string | null
jest.mock('next/navigation', () => ({ useSearchParams: () => ({ get: () => token }) }))

describe('CancelEmailChangePage', () => {
  let replaceState: jest.SpyInstance
  beforeEach(() => {
    token = 'signed.token'
    mockApiPost.mockReset()
    replaceState = jest.spyOn(window.history, 'replaceState').mockImplementation(() => {})
  })
  afterEach(() => replaceState.mockRestore())

  it('sends nothing until the button is pressed, and takes the token out of the address bar', () => {
    render(<CancelEmailChangePage />)
    expect(mockApiPost).not.toHaveBeenCalled()
    expect(replaceState).toHaveBeenCalledWith(null, '', '/cancel-email-change')
  })

  it('cancels the change and offers a new password', async () => {
    mockApiPost.mockResolvedValue({ ok: true, data: { message: 'x' } })
    render(<CancelEmailChangePage />)
    fireEvent.click(screen.getByRole('button', { name: 'Cancel the Email Change' }))
    expect(await screen.findByRole('heading', { name: 'Email Change Cancelled' })).toBeInTheDocument()
    expect(mockApiPost).toHaveBeenCalledWith('/auth/cancel-email-change', null, { token: 'signed.token' })
    expect(screen.getByRole('link', { name: 'Set a New Password' })).toHaveAttribute('href', '/forgot-password')
  })

  it('shows why the change was not cancelled', async () => {
    mockApiPost.mockResolvedValue({ ok: false, error: 'This link no longer works.' })
    render(<CancelEmailChangePage />)
    fireEvent.click(screen.getByRole('button', { name: 'Cancel the Email Change' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('This link no longer works.')
  })

  it('says the link is not valid when it carries no token', () => {
    token = null
    render(<CancelEmailChangePage />)
    expect(screen.getByRole('alert')).toHaveTextContent('This link is not valid.')
    expect(screen.queryByRole('button')).not.toBeInTheDocument()
  })
})
