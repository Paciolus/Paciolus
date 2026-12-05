'use client'

/**
 * Sources of a tool's built-in statutory figures for one tax year — Sprint 860.
 *
 * Reads `GET /audit/<tool>/sources`. `taxYear` null asks for the latest
 * built-in year; the response lists every built-in year for the selector.
 */

import { useEffect, useState } from 'react'
import { useAuthSession } from '@/contexts/AuthSessionContext'
import type { TaxFigureSourcesResponse, TaxFigureTool } from '@/types/taxFigureSources'
import { apiGet } from '@/utils/apiClient'

const ENDPOINTS: Record<TaxFigureTool, string> = {
  w2_reconciliation: '/audit/w2-reconciliation/sources',
  form_1099: '/audit/form-1099/sources',
}

export interface UseTaxFigureSourcesReturn {
  /** The last sources loaded (kept while another year loads, for the year list). */
  sources: TaxFigureSourcesResponse | null
  /** Set when the requested year could not be loaded. */
  error: string
  loading: boolean
}

interface Loaded {
  url: string
  sources: TaxFigureSourcesResponse | null
  error: string
}

export function useTaxFigureSources(tool: TaxFigureTool, taxYear: number | null): UseTaxFigureSourcesReturn {
  const { token } = useAuthSession()
  const url = `${ENDPOINTS[tool]}${taxYear === null ? '' : `?tax_year=${taxYear}`}`
  const [loaded, setLoaded] = useState<Loaded>({ url: '', sources: null, error: '' })

  useEffect(() => {
    let cancelled = false
    apiGet<TaxFigureSourcesResponse>(url, token ?? null).then(response => {
      if (cancelled) return
      if (response.ok && response.data && Array.isArray(response.data.figures)) {
        setLoaded({ url, sources: response.data, error: '' })
      } else {
        setLoaded(previous => ({
          url,
          sources: previous.sources,
          error: response.error || 'The sources for this tax year could not be loaded.',
        }))
      }
    })
    return () => {
      cancelled = true
    }
  }, [url, token])

  const current = loaded.url === url
  return { sources: loaded.sources, error: current ? loaded.error : '', loading: !current }
}
