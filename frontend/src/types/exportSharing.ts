/**
 * Export Sharing Types — Sprint 545c
 *
 * Interfaces for export share links (Professional+ tier).
 *
 * Sprint 1039 (pre-launch order 36B): ExportShareInfo is the backend's
 * ExportShareResponse field for field (list and create). The cross-language
 * check backend/tests/test_sprint_890_frontend_wire_types.py fails when a field
 * exists on one side only. The raw share token is never listed: the server
 * stores only its hash.
 */

export interface ExportShareInfo {
  id: number
  tool_name: string
  export_format: string
  shared_by_name: string | null
  created_at: string | null
  expires_at: string | null
  revoked_at: string | null
  access_count: number
  single_use: boolean
  has_passcode: boolean
}

/** Formats the share route accepts (CreateShareRequest.export_format). */
export type ShareFormat = 'pdf' | 'xlsx' | 'csv'

/**
 * Sprint 1038 (pre-launch order 36A): the body of POST /export-sharing/create,
 * key for key the backend's CreateShareRequest. A frontend contract test
 * compares these keys with the OpenAPI snapshot.
 */
export interface CreateShareRequestBody {
  tool_name: string
  export_format: ShareFormat
  /** Base64 of the exact export bytes. */
  export_data_b64: string
  /** The X-Paciolus-Export-Token header from the export response (15 minutes). */
  export_token: string
  passcode?: string
  single_use?: boolean
}

/**
 * POST /export-sharing/create response (ExportShareCreateResponse): the share
 * plus its raw token, shown to the user once and never stored.
 */
export interface ExportShareCreated extends ExportShareInfo {
  share_token: string
}
