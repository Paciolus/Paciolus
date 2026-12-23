/**
 * Export requests checked before they are sent — Sprint 1012 (pre-launch prompt 14C).
 *
 * The export body is compacted (Sprint 1010/1011), serialized once and measured. A
 * request over the server's limit (`max_request_body_bytes` from
 * GET /upload/capabilities, enforced by MaxBodySizeMiddleware) is not sent: the server
 * would refuse it after the whole body had been uploaded. The caller tells the user
 * which export is too large and why. A request within the limit is sent with a timeout
 * long enough for its body to upload on a slow connection.
 */

import { DOWNLOAD_TIMEOUT, EXPORT_UPLOAD_BYTES_PER_SECOND } from '@/utils/constants'
import { compactExportBody } from '@/utils/exportCompaction'
import { getUploadCapabilities } from '@/utils/fileFormats'

export type PreparedExport =
  | { ok: true; json: string; bytes: number; timeout: number }
  | { ok: false; bytes: number; limit: number }

/** The UTF-8 length of a string, without encoding it into a second buffer. */
export function utf8ByteLength(text: string): number {
  let bytes = 0
  for (let i = 0; i < text.length; i++) {
    const code = text.charCodeAt(i)
    if (code < 0x80) bytes += 1
    else if (code < 0x800) bytes += 2
    else if (code >= 0xd800 && code <= 0xdbff && i + 1 < text.length) {
      const next = text.charCodeAt(i + 1)
      if (next >= 0xdc00 && next <= 0xdfff) {
        bytes += 4
        i++
      } else {
        bytes += 3
      }
    } else bytes += 3
  }
  return bytes
}

/** How long to wait for an export whose request body is `bytes` long. */
export function exportTimeout(bytes: number): number {
  return DOWNLOAD_TIMEOUT + Math.ceil((bytes / EXPORT_UPLOAD_BYTES_PER_SECOND) * 1000)
}

/** Compact, serialize and measure an export request; refuse one the server would refuse. */
export function prepareExportRequest(
  endpoint: string,
  body: Record<string, unknown>,
  limit: number = getUploadCapabilities().max_request_body_bytes,
): PreparedExport {
  const json = JSON.stringify(compactExportBody(endpoint, body))
  const bytes = utf8ByteLength(json)
  if (bytes > limit) return { ok: false, bytes, limit }
  return { ok: true, json, bytes, timeout: exportTimeout(bytes) }
}

function megabytes(bytes: number): string {
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`
}

/** What to tell the user when `label` (e.g. "PDF memo") is too large to send. */
export function exportTooLargeMessage(label: string, bytes: number, limit: number): string {
  return (
    `The ${label} for these results is too large to send: the request would be ${megabytes(bytes)}, ` +
    `and the server accepts at most ${megabytes(limit)}. These results have more flagged rows than one ` +
    'export request can carry.'
  )
}
