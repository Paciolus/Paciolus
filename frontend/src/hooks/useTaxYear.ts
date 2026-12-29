'use client'

/**
 * The tax year of a tool page: the years it offers and the one chosen (Sprint 1134).
 *
 * The page owns this state and passes it to `TaxYearSelect`, to the request and
 * to the figure-sources panel, so all three use one year. A year that is not
 * selectable (awaiting sign-off) is never returned as `year`.
 */

import { useCallback, useEffect, useMemo, useState } from 'react'
import { useAuthSession } from '@/contexts/AuthSessionContext'
import type { TaxFigureTool } from '@/types/taxFigureSources'
import { apiGet } from '@/utils/apiClient'
import {
  builtInYearOptions,
  defaultTaxYear,
  recentYearOptions,
  type SupportedTaxYears,
  type TaxYearOption,
} from '@/utils/taxYears'

const ENDPOINTS: Record<TaxFigureTool, string> = {
  w2_reconciliation: '/audit/w2-reconciliation/supported-years',
  form_1099: '/audit/form-1099/supported-years',
}

export interface TaxYearState {
  status: 'loading' | 'ready' | 'error'
  options: TaxYearOption[]
  /** null while loading, after an error, or when no year can be run. */
  year: number | null
  setYear: (year: number) => void
  note: string
  /** Load the years again after an error. */
  retry: () => void
}

const NO_OPTIONS: TaxYearOption[] = []

function useChosenYear(options: TaxYearOption[]): Pick<TaxYearState, 'year' | 'setYear'> {
  const [chosen, setChosen] = useState<number | null>(null)
  const selectable = options.some(o => o.year === chosen && !o.disabled)
  return { year: selectable ? chosen : defaultTaxYear(options, new Date()), setYear: setChosen }
}

/** Tax years with built-in figures for a tool, from the backend (never hard-coded). */
export function useBuiltInTaxYear(tool: TaxFigureTool): TaxYearState {
  const { token } = useAuthSession()
  const [supported, setSupported] = useState<SupportedTaxYears | null>(null)
  const [status, setStatus] = useState<TaxYearState['status']>('loading')
  const [attempt, setAttempt] = useState(0)

  useEffect(() => {
    let cancelled = false
    apiGet<SupportedTaxYears>(ENDPOINTS[tool], token ?? null).then(response => {
      if (cancelled) return
      const data = response.data
      // An API that does not list the unsigned years cannot be offered safely: treat it as an error.
      if (response.ok && data && Array.isArray(data.tax_years) && Array.isArray(data.awaiting_sign_off)) {
        setSupported(data)
        setStatus('ready')
      } else {
        setStatus('error')
      }
    })
    return () => {
      cancelled = true
    }
  }, [tool, token, attempt])

  const options = useMemo(() => (supported ? builtInYearOptions(supported) : NO_OPTIONS), [supported])
  const retry = useCallback(() => {
    setStatus('loading')
    setAttempt(n => n + 1)
  }, [])
  return { status, options, ...useChosenYear(options), note: supported?.note ?? '', retry }
}

/** Recent tax years, for a tool whose year only labels the work. */
export function useRecentTaxYear(): TaxYearState {
  const [options] = useState(() => recentYearOptions(new Date()))
  const retry = useCallback(() => {}, [])
  return { status: 'ready', options, ...useChosenYear(options), note: '', retry }
}
