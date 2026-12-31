/**
 * uploadTransport — Shared upload fetch primitive
 *
 * Encapsulates: Authorization header, CSRF token injection,
 * and unified 401/403/5xx error semantics for FormData uploads.
 *
 * Replaces direct fetch() calls in useAuditUpload, usePreflight,
 * useTrialBalanceAudit, and BatchUploadContext.
 */

import { getCsrfToken } from '@/utils/apiClient'
import { renewSessionAfter401 } from '@/utils/authMiddleware'
import { API_URL } from '@/utils/constants'
import { MAX_BUSY_RETRIES, busyRetrySeconds, isServerBusyBody, readBusyBody, waitForBusyServer } from '@/utils/serverBusy'
import { TIER_LIMIT_CODE, tierLimitFromBody, type TierLimitNotice } from '@/utils/tierLimit'
import { parseErrorResponse } from '@/utils/transport'

export interface UploadTransportResult<T = unknown> {
  ok: boolean
  status: number
  data?: T
  error?: string
  /** Structured error code from backend (e.g., 'EMAIL_NOT_VERIFIED', 'FORBIDDEN') */
  errorCode?: string
  /** Set when the 403 is a plan limit (TIER_LIMIT_EXCEEDED). */
  tierLimit?: TierLimitNotice
}

/**
 * Perform an authenticated FormData upload to the given endpoint.
 *
 * Handles:
 * - Authorization header attachment (Bearer token)
 * - CSRF token injection (X-CSRF-Token)
 * - 401 → renew the session once and retry; still 401 → { ok: false, error: 'auth', status: 401 }
 * - 403 with EMAIL_NOT_VERIFIED code → { ok: false, errorCode: 'EMAIL_NOT_VERIFIED', status: 403 }
 * - 403 generic → { ok: false, error: 'access_denied', status: 403 }
 * - 4xx/5xx → { ok: false, error: detail string, status }
 * - Network error → { ok: false, error: message, status: 0 }
 */
export async function uploadFetch<T = unknown>(
  endpoint: string,
  formData: FormData,
  _token: string | null,
): Promise<UploadTransportResult<T>> {
  try {
    const url = endpoint.startsWith('http') ? endpoint : `${API_URL}${endpoint}`
    const post = () => {
      const csrfToken = getCsrfToken()
      const headers: Record<string, string> = {}
      // Auth via HttpOnly cookie (credentials: 'include') — no Bearer header needed
      if (csrfToken) headers['X-CSRF-Token'] = csrfToken
      return fetch(url, {
        method: 'POST',
        headers,
        body: formData,
        credentials: 'include',
      })
    }

    let response = await post()

    // The access cookie lasts 15 minutes. An upload after a pause
    // renews the session and retries once, as apiFetch does.
    if (response.status === 401 && await renewSessionAfter401()) {
      response = await post()
    }

    // The worker is finishing another large analysis. Wait the stated delay
    // and send the same FormData again; the user's selected file is still in it.
    for (let busyRetries = 0; response.status === 503 && busyRetries < MAX_BUSY_RETRIES; busyRetries++) {
      const busyBody = await readBusyBody(response)
      if (!isServerBusyBody(response.status, busyBody)) break
      await waitForBusyServer(busyRetrySeconds(response, busyBody))
      response = await post()
    }

    if (response.status === 401) {
      return { ok: false, status: 401, error: 'auth' }
    }

    if (response.status === 403) {
      const errData = await response.json().catch(() => ({}))
      const parsed = parseErrorResponse(errData, 403)
      // Check both unified `code` and legacy `detail.code` for EMAIL_NOT_VERIFIED
      const detail = errData.detail
      if (
        parsed.code === 'EMAIL_NOT_VERIFIED' ||
        (typeof detail === 'object' && detail?.code === 'EMAIL_NOT_VERIFIED')
      ) {
        return { ok: false, status: 403, error: 'email_not_verified', errorCode: 'EMAIL_NOT_VERIFIED' }
      }
      const tierLimit = tierLimitFromBody(errData)
      if (tierLimit) {
        return { ok: false, status: 403, error: tierLimit.message, errorCode: TIER_LIMIT_CODE, tierLimit }
      }
      // Only propagate errorCode when the backend explicitly provided one
      const explicitCode = (errData.code ?? errData.error_code) as string | undefined
      return { ok: false, status: 403, error: 'access_denied', errorCode: explicitCode }
    }

    const data = await response.json()

    if (response.ok) {
      return { ok: true, status: response.status, data: data as T }
    }

    // 4xx/5xx with body — use unified parser
    const parsed = parseErrorResponse(data, response.status)
    const errorMessage = parsed.message
      || (typeof parsed.detail === 'string' ? parsed.detail : '')
      || `Request failed (${response.status})`
    // A refusal's own code is in `detail.code`; the envelope's `code` only names the status.
    const detailCode = (parsed.detail as { code?: unknown } | null | undefined)?.code
    const errorCode = typeof detailCode === 'string' ? detailCode : parsed.code
    return { ok: false, status: response.status, error: errorMessage, errorCode }
  } catch {
    return { ok: false, status: 0, error: 'Unable to connect to server. Please try again.' }
  }
}
