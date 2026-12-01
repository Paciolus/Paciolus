'use client'

import { useEffect, useState } from 'react'
import { SESSION_END_MESSAGES, takeSessionEndNotice, type SessionEndNotice } from '@/lib/sessionEndNotice'

/**
 * Shows, once, why a signed-in session ended (Sprint 906, UX-2 / A1 interim).
 * Rendered on the login page and in GuestCTA on tool pages.
 */
export function SessionEndNoticeBanner() {
  const [notice, setNotice] = useState<SessionEndNotice | null>(null)

  useEffect(() => {
    // Read after mount (sessionStorage is browser-only). A second effect run
    // (React strict mode) finds nothing and leaves the notice in place.
    const taken = takeSessionEndNotice()
    if (taken) setNotice(taken)
  }, [])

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
