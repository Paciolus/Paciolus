/**
 * Sprint 906 (UX-2 / A1 interim): a session that ends without the user signing
 * out says so once; a refresh refused right after sign-in reads as a blocked cookie.
 */
import { render, screen } from '@testing-library/react'
import { SessionEndNoticeBanner } from '@/components/shared/SessionEndNoticeBanner'
import {
  clearSessionMarker,
  COOKIE_BLOCK_WINDOW_MS,
  markRefreshed,
  markSignedIn,
  recordSessionEnded,
  SESSION_END_MESSAGES,
  takeSessionEndNotice,
} from '@/lib/sessionEndNotice'

let mockAuthLoading = false
jest.mock('@/contexts/AuthSessionContext', () => ({
  useAuthSessionOptional: () => ({ isLoading: mockAuthLoading }),
}))

beforeEach(() => {
  sessionStorage.clear()
  mockAuthLoading = false
})

describe('session end notice', () => {
  it('reads as a blocked cookie when the first refresh after sign-in fails', () => {
    markSignedIn(1_000)
    recordSessionEnded(1_000 + 5_000)
    expect(takeSessionEndNotice()).toBe('cookie_blocked')
  })

  it('reads as signed out once a refresh has worked', () => {
    markSignedIn(1_000)
    markRefreshed(2_000)
    recordSessionEnded(3_000)
    expect(takeSessionEndNotice()).toBe('signed_out')
  })

  it('reads as signed out when the session is older than the cookie window', () => {
    markSignedIn(1_000)
    recordSessionEnded(1_000 + COOKIE_BLOCK_WINDOW_MS + 1)
    expect(takeSessionEndNotice()).toBe('signed_out')
  })

  it('says nothing after an explicit sign-out or with no session', () => {
    markSignedIn()
    clearSessionMarker()
    recordSessionEnded()
    expect(takeSessionEndNotice()).toBeNull()
  })

  it('is shown once', () => {
    markSignedIn(0)
    markRefreshed(1)
    recordSessionEnded(2)
    const { unmount } = render(<SessionEndNoticeBanner />)
    expect(screen.getByTestId('session-end-notice')).toHaveTextContent(SESSION_END_MESSAGES.signed_out)
    unmount()
    render(<SessionEndNoticeBanner />)
    expect(screen.queryByTestId('session-end-notice')).not.toBeInTheDocument()
  })

  it('waits for the initial auth refresh before reading the notice (PR #368 review)', () => {
    mockAuthLoading = true
    const { rerender } = render(<SessionEndNoticeBanner />)
    // The reload's refresh fails after mount and only then queues the notice.
    markSignedIn(0)
    markRefreshed(1)
    recordSessionEnded(2)
    expect(screen.queryByTestId('session-end-notice')).not.toBeInTheDocument()
    mockAuthLoading = false
    rerender(<SessionEndNoticeBanner />)
    expect(screen.getByTestId('session-end-notice')).toHaveTextContent(SESSION_END_MESSAGES.signed_out)
  })

  it('keeps no results — only a timestamp and a flag', () => {
    markSignedIn(42)
    expect(Object.keys(sessionStorage)).toEqual(['paciolus_session_marker'])
    expect(JSON.parse(sessionStorage.getItem('paciolus_session_marker')!)).toEqual({ since: 42, refreshed: false })
  })
})
