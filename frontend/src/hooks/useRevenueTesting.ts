/**
 * useRevenueTesting Hook
 *
 * Revenue GL extract upload for Revenue Testing.
 * data-handling: file processed on backend, results ephemeral.
 *
 * The route accepts a prior-period revenue total (RT-07 trend variance) and the period dates
 * (cut-off tests). The run carries them when the user enters them; without the total, RT-07 does
 * not run.
 */

import { useCallback, useMemo, useRef } from 'react'
import type { RevenueTestingResult } from '@/types/revenueTesting'
import type { UploadStatus } from '@/types/shared'
import { checkedResponse } from '@/utils/checkedResponse'
import { useAuditUpload } from './useAuditUpload'

export interface RevenueRunOptions {
  priorPeriodTotal?: number
  /** YYYY-MM-DD */
  periodStart?: string
  /** YYYY-MM-DD */
  periodEnd?: string
}

export interface UseRevenueTestingReturn {
  status: UploadStatus
  result: RevenueTestingResult | null
  error: string
  runTests: (file: File, options?: RevenueRunOptions) => Promise<void>
  reset: () => void
}

const ENDPOINT = '/audit/revenue-testing'

/** The form fields a run sends besides the file. Exported for tests. */
export function revenueFormFields(options: RevenueRunOptions): [string, string][] {
  const fields: [string, string][] = []
  if (options.priorPeriodTotal !== undefined) fields.push(['prior_period_total', String(options.priorPeriodTotal)])
  if (options.periodStart) fields.push(['period_start', options.periodStart])
  if (options.periodEnd) fields.push(['period_end', options.periodEnd])
  return fields
}

export function useRevenueTesting(): UseRevenueTestingReturn {
  const runOptions = useRef<RevenueRunOptions>({})
  const uploadOptions = useMemo(() => ({
    endpoint: ENDPOINT,
    toolName: 'Revenue tests',
    buildFormData: (file: File) => {
      const fd = new FormData()
      fd.append('file', file)
      for (const [name, value] of revenueFormFields(runOptions.current)) fd.append(name, value)
      return fd
    },
    parseResult: (data: unknown) => checkedResponse<RevenueTestingResult>(ENDPOINT, data),
  }), [])
  const { run, status, result, error, reset } = useAuditUpload<RevenueTestingResult>(uploadOptions)

  const runTests = useCallback(async (file: File, options: RevenueRunOptions = {}) => {
    runOptions.current = options
    await run(file)
  }, [run])

  return { status, result, error, runTests, reset }
}
