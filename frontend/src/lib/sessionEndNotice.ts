/**
 * One-time notice when a signed-in session ends without the user signing out
 * (Sprint 906 — launch review UX-2 and A1 interim).
 *
 * Paciolus keeps no uploaded files or results, so a session that ends mid-task
 * silently loses the user's work. This module remembers *that* a session was
 * active (a timestamp and a flag — never results or user data) so the next
 * signed-out screen can say what happened:
 *
 * - `signed_out`: the session ended (expired or revoked).
 * - `cookie_blocked`: sign-in succeeded moments ago and the very first refresh
 *   failed — the browser is refusing our sign-in cookie (Safari/iOS blocks it
 *   while the API is on a different site; fixed by Phase 4.3, `api.paciolus.com`).
 *
 * An explicit sign-out clears the marker, so it never shows a notice.
 */

const MARKER_KEY = 'paciolus_session_marker'
const NOTICE_KEY = 'paciolus_session_notice'

/** A refresh failing this soon after sign-in, with none succeeding, reads as a blocked cookie. */
export const COOKIE_BLOCK_WINDOW_MS = 10 * 60 * 1000

export type SessionEndNotice = 'signed_out' | 'cookie_blocked'

export const SESSION_END_MESSAGES: Record<SessionEndNotice, string> = {
  signed_out:
    "You were signed out. Paciolus doesn't keep your files or results — sign in and re-upload to continue.",
  cookie_blocked:
    'Your browser is blocking our sign-in cookie, so you were signed out right after signing in. Please use Chrome, Edge or Firefox for now.',
}

interface Marker {
  since: number
  refreshed: boolean
}

function storage(): Storage | null {
  try {
    return typeof window === 'undefined' ? null : window.sessionStorage
  } catch {
    return null
  }
}

function readMarker(): Marker | null {
  const raw = storage()?.getItem(MARKER_KEY)
  if (!raw) return null
  try {
    const parsed = JSON.parse(raw) as Partial<Marker>
    return typeof parsed.since === 'number' ? { since: parsed.since, refreshed: parsed.refreshed === true } : null
  } catch {
    return null
  }
}

/** A sign-in (login or registration) succeeded. */
export function markSignedIn(now: number = Date.now()): void {
  storage()?.setItem(MARKER_KEY, JSON.stringify({ since: now, refreshed: false }))
}

/** A silent refresh succeeded: the browser is sending the cookie. */
export function markRefreshed(now: number = Date.now()): void {
  const marker = readMarker()
  storage()?.setItem(MARKER_KEY, JSON.stringify({ since: marker?.since ?? now, refreshed: true }))
}

/** Explicit sign-out: no notice. */
export function clearSessionMarker(): void {
  storage()?.removeItem(MARKER_KEY)
}

/** A refresh was refused. If a session was active, queue the matching notice. */
export function recordSessionEnded(now: number = Date.now()): void {
  const marker = readMarker()
  if (!marker) return
  const notice: SessionEndNotice =
    !marker.refreshed && now - marker.since < COOKIE_BLOCK_WINDOW_MS ? 'cookie_blocked' : 'signed_out'
  const s = storage()
  s?.setItem(NOTICE_KEY, notice)
  s?.removeItem(MARKER_KEY)
}

/** Read and clear the queued notice (shown once). */
export function takeSessionEndNotice(): SessionEndNotice | null {
  const s = storage()
  const value = s?.getItem(NOTICE_KEY)
  s?.removeItem(NOTICE_KEY)
  return value === 'signed_out' || value === 'cookie_blocked' ? value : null
}
