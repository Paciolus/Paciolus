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
