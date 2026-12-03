'use client'

/**
 * 1099 Vendor Threshold Review hook — Sprint 689e.
 */

import { useEffect, useState } from 'react'
import { useAuthSession } from '@/contexts/AuthSessionContext'
import type { Form1099Request, Form1099Response } from '@/types/form1099'
import { apiGet } from '@/utils/apiClient'
import { createJsonAnalysisHook, type JsonAnalysisStatus } from './createJsonAnalysisHook'

export interface Form1099SupportedYears {
  tax_years: number[]
  note: string
}

/** Sprint 912: tax years the 1099 review runs, read from the backend (never hard-coded). */
export function useForm1099SupportedYears(): { supported: Form1099SupportedYears | null; loaded: boolean } {
  const { token } = useAuthSession()
  const [supported, setSupported] = useState<Form1099SupportedYears | null>(null)
  const [loaded, setLoaded] = useState(false)
  useEffect(() => {
    let cancelled = false
    apiGet<Form1099SupportedYears>('/audit/form-1099/supported-years', token ?? null).then(response => {
      if (cancelled) return
      if (response.ok && response.data && Array.isArray(response.data.tax_years)) setSupported(response.data)
      setLoaded(true)
    })
    return () => { cancelled = true }
  }, [token])
  return { supported, loaded }
}

export type Form1099Status = JsonAnalysisStatus

export interface UseForm1099Return {
  status: Form1099Status
  result: Form1099Response | null
  error: string
  analyze: (payload: Form1099Request) => Promise<boolean>
  exportCsv: (payload: Form1099Request) => Promise<boolean>
  reset: () => void
}

const useForm1099Analysis = createJsonAnalysisHook<Form1099Request, Form1099Response>({
  endpoint: '/audit/form-1099',
  exportEndpoint: '/audit/form-1099/export.csv',
  toolName: '1099 Vendor Threshold Review',
  analyzeErrorMessage: 'Failed to prepare 1099 candidates',
  exportFilename: payload => `form_1099_candidates_${payload.tax_year}.csv`,
})

export function useForm1099(): UseForm1099Return {
  const { status, result, error, analyze, exportCsv, reset } = useForm1099Analysis()
  return { status, result, error, analyze, exportCsv, reset }
}
