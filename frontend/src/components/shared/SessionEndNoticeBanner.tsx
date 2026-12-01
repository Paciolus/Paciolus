'use client'

import { useEffect, useState } from 'react'
import * as AuthSession from '@/contexts/AuthSessionContext'
import { SESSION_END_MESSAGES, takeSessionEndNotice, type SessionEndNotice } from '@/lib/sessionEndNotice'

/**
 * Shows, once, why a signed-in session ended (Sprint 906, UX-2 / A1 interim).
 * Rendered on the login page and in GuestCTA on tool pages.
 */
export function SessionEndNoticeBanner() {
  const [notice, setNotice] = useState<SessionEndNotice | null>(null)
  // PR #368 review: on a reload the silent /auth/refresh queues the notice after
  // this component mounts, so read it only once that first refresh has settled.
  // Namespace access tolerates test doubles of the auth module that omit this hook;
  // whether it exists is fixed per module, so the hook order never changes.
  const isLoading = AuthSession.useAuthSessionOptional?.()?.isLoading ?? false

  useEffect(() => {
    if (isLoading) return
    // sessionStorage is browser-only, so read after mount. A second effect run
    // (React strict mode) finds nothing and leaves the notice in place.
    const taken = takeSessionEndNotice()
    if (taken) setNotice(taken)
  }, [isLoading])

  if (!notice) return null
  return (
    <div
      role="status"
      data-testid="session-end-notice"
      className="mb-6 rounded-lg border border-clay-500/30 bg-clay-500/10 px-4 py-3 text-sm font-sans text-content-primary"
    >
      {SESSION_END_MESSAGES[notice]}
    </div>
  )
}
