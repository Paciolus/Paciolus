/**
 * useARAging Hook (Sprint 109, factory Sprint 161; Sprint 961 run options)
 *
 * Dual-file upload for AR Aging Analysis. TB file required, sub-ledger file optional.
 * data-handling: files processed on backend, results ephemeral.
 *
 * Sprint 961: the route refuses a sub-ledger run without `as_of_date` (RPT-07: aging
 * must be measured to a fixed, re-performable date), and the page never sent one, so
 * every sub-ledger run failed with a 400. The run now carries the as-of date and the
 * optional prior-period figures the DSO trend (AR-09) and roll-forward (AR-10) use.
 */

import { useCallback, useMemo, useRef } from 'react'
import type { ARAgingResult } from '@/types/arAging'
import type { UploadStatus } from '@/types/shared'
import { checkedResponse } from '@/utils/checkedResponse'
import { useAuditUpload } from './useAuditUpload'

export interface ARAgingRunOptions {
  /** YYYY-MM-DD. Required by the API when a sub-ledger is sent. */
  asOfDate?: string
  priorPeriodDso?: number
  beginningArBalance?: number
  collectionsTotal?: number
}

export interface UseARAgingReturn {
  status: UploadStatus
  result: ARAgingResult | null
  error: string
  runTests: (tbFile: File, slFile?: File, options?: ARAgingRunOptions) => Promise<void>
  reset: () => void
}

const ENDPOINT = '/audit/ar-aging'

/** The form fields a run sends besides the files. Exported for tests. */
export function arAgingFormFields(options: ARAgingRunOptions): [string, string][] {
  const fields: [string, string][] = []
  if (options.asOfDate) fields.push(['as_of_date', options.asOfDate])
  if (options.priorPeriodDso !== undefined) fields.push(['prior_period_dso', String(options.priorPeriodDso)])
  if (options.beginningArBalance !== undefined) fields.push(['beginning_ar_balance', String(options.beginningArBalance)])
  if (options.collectionsTotal !== undefined) fields.push(['collections_total', String(options.collectionsTotal)])
  return fields
}

export function useARAging(): UseARAgingReturn {
  const runOptions = useRef<ARAgingRunOptions>({})
  const uploadOptions = useMemo(() => ({
    endpoint: ENDPOINT,
    toolName: 'AR aging analysis',
    buildFormData: (tbFile: File, slFile?: File) => {
      const fd = new FormData()
      fd.append('tb_file', tbFile)
      if (slFile) fd.append('subledger_file', slFile)
      for (const [name, value] of arAgingFormFields(runOptions.current)) fd.append(name, value)
      return fd
    },
    parseResult: (data: unknown) => checkedResponse<ARAgingResult>(ENDPOINT, data),
  }), [])
  const { run, status, result, error, reset } = useAuditUpload<ARAgingResult>(uploadOptions)

  const runTests = useCallback(async (tbFile: File, slFile?: File, options: ARAgingRunOptions = {}) => {
    runOptions.current = options
    await (slFile ? run(tbFile, slFile) : run(tbFile))
  }, [run])

  return { status, result, error, runTests, reset }
}
