'use client'

/**
 * W-2 / W-3 Reconciliation hook — Sprint 689d.
 */

import { describeW2Error } from '@/components/w2Reconciliation/taxYearSupport'
import type {
  W2ReconciliationRequest,
  W2ReconciliationResponse,
} from '@/types/w2Reconciliation'
import { createJsonAnalysisHook, type JsonAnalysisStatus } from './createJsonAnalysisHook'

export type W2Status = JsonAnalysisStatus

export interface UseW2ReconciliationReturn {
  status: W2Status
  result: W2ReconciliationResponse | null
  error: string
  analyze: (payload: W2ReconciliationRequest) => Promise<boolean>
  exportCsv: (payload: W2ReconciliationRequest) => Promise<boolean>
  reset: () => void
}

const useW2Analysis = createJsonAnalysisHook<W2ReconciliationRequest, W2ReconciliationResponse>({
  endpoint: '/audit/w2-reconciliation',
  exportEndpoint: '/audit/w2-reconciliation/export.csv',
  toolName: 'W-2/W-3 Reconciliation',
  analyzeErrorMessage: 'Failed to run W-2 reconciliation',
  exportFilename: payload => `w2_reconciliation_${payload.tax_year}.csv`,
  describeError: (error, payload) => describeW2Error(error, payload.tax_year),
})

export function useW2Reconciliation(): UseW2ReconciliationReturn {
  const { status, result, error, analyze, exportCsv, reset } = useW2Analysis()
  return { status, result, error, analyze, exportCsv, reset }
}
