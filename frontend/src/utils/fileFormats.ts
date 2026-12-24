/**
 * Upload limits and accepted file types — served by the backend.
 *
 * Sprint 890 (CEO brief 15B, review ST-05): the frontend kept its own extension
 * list, accept string, MIME list, label and a 50 MB limit, and always offered
 * ODS, while the backend enforces 100 MiB and turns ODS off by default. The
 * backend now serves its effective limits and enabled formats at
 * `GET /upload/capabilities` (backend/routes/upload_capabilities.py); file
 * pickers, client-side checks, labels and the too-large message are derived
 * from that response through `useUploadCapabilities()`.
 *
 * `DEFAULT_UPLOAD_CAPABILITIES` mirrors the backend's defaults and is used only
 * until the response arrives (or if it cannot be fetched).
 */
import defaultCapabilities from '@/content/upload-capabilities.default.json'

export interface UploadFormat {
  format: string
  label: string
  extensions: string[]
  mime_types: string[]
}

/** Pre-launch order 20: one tool's row limit, as `GET /upload/capabilities` serves it. */
export interface ToolRowLimit {
  /** tools_registry slug, e.g. `journal_entry_testing` */
  tool: string
  label: string
  max_rows: number
  /** "per file", or "across the selected sheets" for the trial balance */
  scope: string
}

export interface UploadCapabilities {
  max_file_size_bytes: number
  max_file_size_mb: number
  /** Pre-launch order 20: the row limit of every tool without its own entry in `row_limits`. */
  default_max_rows: number
  /** The trial balance's row limit, counted across the selected sheets. */
  trial_balance_max_rows: number
  row_limits: ToolRowLimit[]
  bulk_max_files: number
  /** Sprint 1012: the largest request body the server accepts; export requests are checked against it. */
  max_request_body_bytes: number
  formats: UploadFormat[]
}

/**
 * The backend's own default response, written from `upload_capabilities()`;
 * backend/tests/test_sprint_890_upload_capabilities.py fails if it drifts.
 */
export const DEFAULT_UPLOAD_CAPABILITIES: UploadCapabilities = defaultCapabilities

/* ── current capabilities (a tiny store the hook and plain functions share) ── */

let current: UploadCapabilities = DEFAULT_UPLOAD_CAPABILITIES
const listeners = new Set<() => void>()

export function getUploadCapabilities(): UploadCapabilities {
  return current
}

export function setUploadCapabilities(next: UploadCapabilities): void {
  current = next
  listeners.forEach(l => l())
}

export function subscribeUploadCapabilities(listener: () => void): () => void {
  listeners.add(listener)
  return () => {
    listeners.delete(listener)
  }
}

/* ── derived values ── */

export function acceptedExtensions(caps: UploadCapabilities = current): string[] {
  return caps.formats.flatMap(f => f.extensions)
}

/** Value for an HTML `<input accept="">` attribute. */
export function acceptString(caps: UploadCapabilities = current): string {
  return acceptedExtensions(caps).join(',')
}

/** Human-readable list of enabled formats. */
export function formatsLabel(caps: UploadCapabilities = current): string {
  const labels = caps.formats.map(f => f.label)
  if (labels.length <= 1) return labels.join('')
  return `${labels.slice(0, -1).join(', ')} or ${labels[labels.length - 1]}`
}

/** "100 MB" — the per-file limit the backend enforces. */
export function sizeLimitLabel(caps: UploadCapabilities = current): string {
  return `${caps.max_file_size_mb} MB`
}

/* ── row limits (pre-launch order 20): every statement of a limit is written from these ── */

function formatCount(n: number): string {
  return n.toLocaleString('en-US')
}

/** A tool's row limit; a tool without its own entry has the default. */
export function maxRowsFor(tool: string, caps: UploadCapabilities = current): number {
  return caps.row_limits.find(r => r.tool === tool)?.max_rows ?? caps.default_max_rows
}

/** "N rows": the limit the backend serves for `tool` (formatted with thousands separators). */
export function rowLimitLabel(tool: string, caps: UploadCapabilities = current): string {
  return `${formatCount(maxRowsFor(tool, caps))} rows`
}

/**
 * The published statement of the upload limits (pricing FAQ). Tools above or below the
 * default are named, grouped by limit, in the order the backend lists them.
 */
export function uploadLimitsSummary(caps: UploadCapabilities = current): string {
  const groups = new Map<number, string[]>()
  for (const r of caps.row_limits) {
    if (r.tool === 'trial_balance' || r.max_rows === caps.default_max_rows) continue
    groups.set(r.max_rows, [...(groups.get(r.max_rows) ?? []), r.label])
  }
  const named = Array.from(groups, ([rows, labels]) => {
    const names = labels.length <= 1 ? labels.join('') : `${labels.slice(0, -1).join(', ')} and ${labels[labels.length - 1]}`
    return `${formatCount(rows)} for ${names}`
  })
  const perFile = [...named, `${formatCount(caps.default_max_rows)} for every other tool`]
  const list = perFile.length <= 1 ? perFile.join('') : `${perFile.slice(0, -1).join(', ')} and ${perFile[perFile.length - 1]}`
  return (
    `Files can be up to ${sizeLimitLabel(caps)}. A trial balance can have up to ${formatCount(caps.trial_balance_max_rows)} rows, counted across the sheets you select. ` +
    `Other tools count rows in each file (each file separately where a tool takes more than one): ${list}.`
  )
}

export function fileTooLargeMessage(caps: UploadCapabilities = current): string {
  return `File is too large. Maximum upload size is ${sizeLimitLabel(caps)}. Try splitting your data into smaller files.`
}

export function unsupportedFormatMessage(caps: UploadCapabilities = current): string {
  return `Unsupported file format. Please upload a ${formatsLabel(caps)} file.`
}

/** Whether a file has an enabled extension (browsers often misreport MIME types, so the extension decides). */
export function isAcceptedFileType(file: File, caps: UploadCapabilities = current): boolean {
  const dot = file.name.lastIndexOf('.')
  if (dot < 0) return false
  return acceptedExtensions(caps).includes(file.name.slice(dot).toLowerCase())
}

/**
 * Sprint 924 (QE-3): why a picked or dropped file cannot be uploaded, or null when it can.
 * Checked before upload so a wrong type gets a message instead of being ignored, and a file
 * over the limit is refused before it is sent in full only to come back as a 413.
 */
export function uploadFileProblem(file: File, caps: UploadCapabilities = current): string | null {
  if (!isAcceptedFileType(file, caps)) return unsupportedFormatMessage(caps)
  if (file.size > caps.max_file_size_bytes) return fileTooLargeMessage(caps)
  return null
}

/* ── kept for existing imports: the defaults, as constants ── */

/** @deprecated Sprint 890 — use `useUploadCapabilities().accept`. */
export const ACCEPTED_FILE_EXTENSIONS_STRING = acceptString(DEFAULT_UPLOAD_CAPABILITIES)
/** @deprecated Sprint 890 — use `useUploadCapabilities()`. */
export const ACCEPTED_MIME_TYPES = DEFAULT_UPLOAD_CAPABILITIES.formats.flatMap(f => f.mime_types)
