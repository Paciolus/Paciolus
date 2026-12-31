/**
 * Period file uploads hook.
 *
 * Owns the upload state machine for the multi-period comparison tool:
 * three independent `PeriodState` slots (prior / current / optional budget),
 * the `auditFile` upload pipeline that feeds them, the `showBudget` toggle,
 * and the `reset` action. Returns a flat API the page composition root
 * destructures.
 *
 * Pattern (per ADR-016 follow-up — tool-page template):
 *   - useToolWorkflow concern: data + process orchestration (this file).
 *   - useToolUIState concern: filter/tab/view state (separate hook).
 *   - Page is a composition root — no inline state machines.
 */
'use client'

import { useCallback, useRef, useState } from 'react'
import { useOptionalMappings } from '@/contexts/MappingContext'
import { type PeriodState } from '@/components/multiPeriod'
import { uploadTrialBalance } from '@/utils/trialBalanceUpload'

const INITIAL_PERIOD: PeriodState = {
  file: null,
  status: 'idle',
  result: null,
  error: null,
}

type PeriodSlot = 'prior' | 'current' | 'budget'

export interface UsePeriodUploadsOptions {
  token: string | null
  materialityThreshold: number
  engagementId: number | null
  /** Called once before each upload starts so the consumer can clear any
   *  comparison results that a fresh file invalidates. */
  onBeforeUpload?: () => void
}

export interface UsePeriodUploadsReturn {
  prior: PeriodState
  current: PeriodState
  budget: PeriodState
  showBudget: boolean
  /** True while any of the three zones is loading. */
  anyLoading: boolean
  /** True iff prior + current (and budget if `showBudget`) are all `success`. */
  canCompare: boolean
  handlePriorFile: (file: File) => void
  handleCurrentFile: (file: File) => void
  handleBudgetFile: (file: File) => void
  toggleBudget: () => void
  reset: () => void
}

export function usePeriodUploads(options: UsePeriodUploadsOptions): UsePeriodUploadsReturn {
  const { token, materialityThreshold, engagementId, onBeforeUpload } = options

  const [prior, setPrior] = useState<PeriodState>(INITIAL_PERIOD)
  const [current, setCurrent] = useState<PeriodState>(INITIAL_PERIOD)
  const [budget, setBudget] = useState<PeriodState>(INITIAL_PERIOD)
  const [showBudget, setShowBudget] = useState(false)
  // The TB tool's Account Type mappings apply to every period.
  const getOverrides = useOptionalMappings()?.getOverridesForApi

  // The newest upload of each slot; an answer for an earlier one, or for a slot cleared since, is ignored.
  const latestUpload = useRef<Record<PeriodSlot, symbol | null>>({ prior: null, current: null, budget: null })

  const auditFile = useCallback(
    async (file: File, slot: PeriodSlot, setPeriod: React.Dispatch<React.SetStateAction<PeriodState>>) => {
      const uploadId = Symbol(slot)
      latestUpload.current[slot] = uploadId
      setPeriod(prev => ({ ...prev, file, status: 'loading', result: null, error: null }))

      const outcome = await uploadTrialBalance(
        { file, materialityThreshold, engagementId, accountTypeOverrides: getOverrides?.() ?? {} },
        token,
      )
      if (latestUpload.current[slot] !== uploadId) return

      if (outcome.kind === 'success') {
        setPeriod(prev => ({ ...prev, status: 'success', result: outcome.result }))
        return
      }
      setPeriod(prev => ({ ...prev, status: 'error', error: outcome.message }))
    },
    [token, materialityThreshold, engagementId, getOverrides],
  )

  const handlePriorFile = useCallback(
    (file: File) => {
      onBeforeUpload?.()
      void auditFile(file, 'prior', setPrior)
    },
    [auditFile, onBeforeUpload],
  )

  const handleCurrentFile = useCallback(
    (file: File) => {
      onBeforeUpload?.()
      void auditFile(file, 'current', setCurrent)
    },
    [auditFile, onBeforeUpload],
  )

  const handleBudgetFile = useCallback(
    (file: File) => {
      onBeforeUpload?.()
      void auditFile(file, 'budget', setBudget)
    },
    [auditFile, onBeforeUpload],
  )

  const toggleBudget = useCallback(() => {
    latestUpload.current.budget = null
    setShowBudget(prev => {
      // Toggling OFF clears any in-flight or successful budget upload so the
      // comparison snapshot doesn't carry stale 3rd-period data.
      if (prev) setBudget(INITIAL_PERIOD)
      return !prev
    })
  }, [])

  const reset = useCallback(() => {
    latestUpload.current = { prior: null, current: null, budget: null }
    setPrior(INITIAL_PERIOD)
    setCurrent(INITIAL_PERIOD)
    setBudget(INITIAL_PERIOD)
  }, [])

  const anyLoading =
    prior.status === 'loading' || current.status === 'loading' || budget.status === 'loading'

  const canCompare = Boolean(
    prior.status === 'success' &&
      current.status === 'success' &&
      prior.result &&
      current.result &&
      (!showBudget || (budget.status === 'success' && budget.result)),
  )

  return {
    prior,
    current,
    budget,
    showBudget,
    anyLoading,
    canCompare,
    handlePriorFile,
    handleCurrentFile,
    handleBudgetFile,
    toggleBudget,
    reset,
  }
}
