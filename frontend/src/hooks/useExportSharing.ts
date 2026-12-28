/**
 * Export Sharing Hook — Sprint 545c
 *
 * Manage share links for exports (Professional+ tier).
 *
 * Sprint 1038 (pre-launch order 36A): createShare sends the backend's field
 * names (tool_name, export_format, export_data_b64, export_token) and returns
 * the share with its share_token. The token, blob and passcode live only in
 * memory for the length of the call: nothing here writes browser storage.
 * Sprint 1040 (36C): revoke by share ID.
 */

'use client'

import { useState, useCallback } from 'react'
import { useAuthSession } from '@/contexts/AuthSessionContext'
import type { CreateShareRequestBody, ExportShareCreated, ExportShareInfo, ShareFormat } from '@/types/exportSharing'
import { apiGet, apiPost, apiDelete } from '@/utils/apiClient'

interface ExportSharingState {
  shares: ExportShareInfo[]
  isLoading: boolean
  error: string | null
}

export interface CreateShareOptions {
  passcode?: string
  singleUse?: boolean
}

/** Base64 of a blob's bytes (no data: prefix). */
export function blobToBase64(blob: Blob): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader()
    reader.onload = () => {
      const url = String(reader.result ?? '')
      resolve(url.slice(url.indexOf(',') + 1))
    }
    reader.onerror = () => reject(reader.error ?? new Error('Could not read the export'))
    reader.readAsDataURL(blob)
  })
}

/** The create body, key for key CreateShareRequest. Optional keys only when set. */
export function buildCreateShareBody(
  toolName: string,
  format: ShareFormat,
  exportDataB64: string,
  exportToken: string,
  options?: CreateShareOptions,
): CreateShareRequestBody {
  return {
    tool_name: toolName,
    export_format: format,
    export_data_b64: exportDataB64,
    export_token: exportToken,
    ...(options?.passcode ? { passcode: options.passcode } : {}),
    ...(options?.singleUse ? { single_use: true } : {}),
  }
}

export function useExportSharing() {
  const { token } = useAuthSession()
  const [state, setState] = useState<ExportSharingState>({
    shares: [],
    isLoading: false,
    error: null,
  })

  const listShares = useCallback(async () => {
    setState(prev => ({ ...prev, isLoading: true, error: null }))
    const { data, ok, error: apiError } = await apiGet<ExportShareInfo[]>('/export-sharing/', token)
    if (ok && data) {
      setState(prev => ({ ...prev, shares: data, isLoading: false }))
      return data
    }
    setState(prev => ({ ...prev, error: apiError ?? 'Failed to fetch shares', isLoading: false }))
    return null
  }, [token])

  const createShare = useCallback(async (
    toolName: string,
    format: ShareFormat,
    blob: Blob,
    exportToken: string,
    options?: CreateShareOptions,
  ): Promise<ExportShareCreated | null> => {
    setState(prev => ({ ...prev, isLoading: true, error: null }))
    let b64: string
    try {
      b64 = await blobToBase64(blob)
    } catch {
      setState(prev => ({ ...prev, error: 'Could not read the export. Please try again.', isLoading: false }))
      return null
    }
    const { data, ok, error: apiError } = await apiPost<ExportShareCreated>(
      '/export-sharing/create',
      token,
      buildCreateShareBody(toolName, format, b64, exportToken, options),
    )
    if (ok && data) {
      // The list keeps the share without its raw token.
      const { share_token: _shown_once, ...listed } = data
      void _shown_once
      setState(prev => ({
        ...prev,
        shares: [listed, ...prev.shares],
        isLoading: false,
      }))
      return data
    }
    setState(prev => ({ ...prev, error: apiError ?? 'Failed to create share', isLoading: false }))
    return null
  }, [token])

  // Sprint 1040 (pre-launch order 36C): revoke by share ID, the only handle the
  // list returns (the server keeps just the token's hash). The row leaves the
  // list only when the server confirms the revoke.
  const revokeShare = useCallback(async (shareId: number): Promise<boolean> => {
    setState(prev => ({ ...prev, error: null }))
    const { ok, error: apiError } = await apiDelete(`/export-sharing/shares/${shareId}`, token)
    if (ok) {
      setState(prev => ({
        ...prev,
        shares: prev.shares.filter(s => s.id !== shareId),
      }))
      return true
    }
    setState(prev => ({ ...prev, error: apiError ?? 'Failed to revoke share' }))
    return false
  }, [token])

  return {
    ...state,
    listShares,
    createShare,
    revokeShare,
  }
}
