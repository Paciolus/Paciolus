/**
 * Busy-server handling (Sprint 1013).
 *
 * Each API worker runs one large analysis or export at a time. A request that arrives while
 * it is busy gets 503 with code SERVER_BUSY and a delay (the `Retry-After` header, and
 * `retry_after` in the body). Upload and download transports wait that long and send the
 * same request again, so the user doesn't choose the file again. While waiting they
 * announce it, and the toast system shows the message.
 */

export const SERVER_BUSY_CODE = 'SERVER_BUSY'

/** How many times one request is retried after a busy answer (about 5 minutes at 10 s). */
export const MAX_BUSY_RETRIES = 30

/** The longest single wait, whatever the server asks. */
export const MAX_BUSY_WAIT_SECONDS = 60

/** Window event raised before each busy wait; `detail.seconds` is the wait. */
export const SERVER_BUSY_EVENT = 'paciolus:server-busy'

export const SERVER_BUSY_TITLE = 'Server busy'

export function serverBusyMessage(seconds: number): string {
  const unit = seconds === 1 ? 'second' : 'seconds'
  return `The server is finishing another large analysis. Trying again in ${seconds} ${unit}. You don't need to do anything.`
}

/** True when a response body is the busy-server refusal. */
export function isServerBusyBody(status: number, body: unknown): boolean {
  return status === 503
    && !!body
    && typeof body === 'object'
    && (body as { code?: unknown }).code === SERVER_BUSY_CODE
}

/**
 * Seconds to wait: the body's `retry_after`, else the `Retry-After` header, else 10;
 * at least 1 and at most MAX_BUSY_WAIT_SECONDS.
 */
export function busyRetrySeconds(response: Pick<Response, 'headers'>, body: unknown): number {
  const fromBody = body && typeof body === 'object'
    ? Number((body as { retry_after?: unknown }).retry_after)
    : NaN
  const fromHeader = Number(response.headers?.get?.('Retry-After'))
  const seconds = Number.isFinite(fromBody) && fromBody > 0
    ? fromBody
    : Number.isFinite(fromHeader) && fromHeader > 0 ? fromHeader : 10
  return Math.min(Math.max(1, Math.ceil(seconds)), MAX_BUSY_WAIT_SECONDS)
}

/** The body of a 503, read from a copy so the caller can still read the response. */
export async function readBusyBody(response: Response): Promise<unknown> {
  if (response.status !== 503) return null
  const copy = typeof response.clone === 'function' ? response.clone() : response
  return copy.json().catch(() => null)
}

/** Tell the page the request will be retried in `seconds`. */
export function announceServerBusy(seconds: number): void {
  if (typeof window === 'undefined') return
  window.dispatchEvent(new CustomEvent(SERVER_BUSY_EVENT, { detail: { seconds } }))
}

/** Announce, then wait the stated delay. */
export async function waitForBusyServer(seconds: number): Promise<void> {
  announceServerBusy(seconds)
  await new Promise(resolve => setTimeout(resolve, seconds * 1000))
}
