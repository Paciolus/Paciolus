'use client'

/**
 * useTrialBalanceUpload — Core upload lifecycle, progress, materiality, debounced recalc
 */

import { useState, useCallback, useEffect, useRef } from 'react'
import { useAuthSession } from '@/contexts/AuthSessionContext'
import { useOptionalEngagementContext } from '@/contexts/EngagementContext'
import { useMappings } from '@/contexts/MappingContext'
import { useToast } from '@/contexts/ToastContext'
import type { ColumnDetectionInfo, ColumnMapping } from '@/components/mapping'
import type { DisplayMode } from '@/components/sensitivity'
import { useSettings } from '@/hooks/useSettings'
import type { AuditResult, AuditResultResponse } from '@/types/diagnostic'
import type { UploadStatus } from '@/types/shared'
import { uploadTrialBalance, type MaterialityOrigin } from '@/utils/trialBalanceUpload'
import { apiPost } from '@/utils'
import { useUnexportedResultsGuard } from '@/lib/unexportedResults'

export interface UseTrialBalanceUploadReturn {
  // Auth (forwarded for consumer convenience)
  user: ReturnType<typeof useAuthSession>['user']
  isAuthenticated: boolean
  token: string | null
  isVerified: boolean
  // Audit state
  auditStatus: UploadStatus
  auditResult: AuditResult | null
  auditError: string
  /** The last run was refused as an identical re-run within 5 minutes. */
  isDuplicate: boolean
  /** The last run hit a plan limit that an upgrade lifts. */
  showPlansLink: boolean
  selectedFile: File | null
  isRecalculating: boolean
  /** Whole seconds since the run started — real time, not an invented row count. */
  elapsedSeconds: number
  // Materiality
  materialityThreshold: number
  setMaterialityThreshold: (v: number) => void
  displayMode: DisplayMode
  handleDisplayModeChange: (mode: DisplayMode) => void
  // Actions
  /** Drop the file, its results and everything chosen for it, and ignore any run still in progress. */
  resetAudit: () => void
  /**
   * Run the same file again with the current settings. `overrides` replaces the account types
   * held in state, for a caller that has just changed them.
   */
  handleRerunAudit: (overrides?: Record<string, string>) => void
  /** Account types were changed after the run that produced the results on screen. */
  typeChangesPending: boolean
  /** Re-run the refused request anyway (sends force_resubmit). */
  forceRerunAudit: () => void
  /** Set when the last upload needs the user to map its columns; the page shows the mapping modal. */
  mappingRequired: ColumnDetectionInfo | null
  clearMappingRequired: () => void
  // Internal controls (exposed for preflight hook)
  runAudit: (
    file: File,
    threshold: number,
    isRecalc?: boolean,
    columnMapping?: ColumnMapping | null,
    sheets?: string[] | null,
    preflightToken?: string | null,
    forceResubmit?: boolean,
    overrides?: Record<string, string>,
  ) => Promise<void>
  setSelectedFile: (file: File | null) => void
  setAuditStatus: (status: UploadStatus) => void
  startProgressIndicator: () => void
  stopProgressIndicator: () => void
  // For debounce coordination
  userColumnMapping: ColumnMapping | null
  setUserColumnMapping: (m: ColumnMapping | null) => void
  selectedSheets: string[] | null
  setSelectedSheets: (s: string[] | null) => void
}

/** What a run was sent with. */
interface RunInputs {
  file: File
  threshold: number
  columnMapping: ColumnMapping | null
  sheets: string[] | null
  overrides: Record<string, string>
}

/** The settings that re-run the analysis on their own when they change. */
function settingsKey({ threshold, columnMapping, sheets }: Pick<RunInputs, 'threshold' | 'columnMapping' | 'sheets'>): string {
  return JSON.stringify([threshold, columnMapping, sheets ? [...sheets].sort() : null])
}

function overridesKey(overrides: Record<string, string>): string {
  return JSON.stringify(Object.entries(overrides).sort(([a], [b]) => (a < b ? -1 : 1)))
}

/** Everything that makes a run different from the last one: the settings and the account types. */
function runKey(inputs: Omit<RunInputs, 'file'>): string {
  return settingsKey(inputs) + overridesKey(inputs.overrides)
}

export function useTrialBalanceUpload(): UseTrialBalanceUploadReturn {
  const mappingContext = useMappings()
  const toast = useToast()
  const { user, isAuthenticated, token } = useAuthSession()
  const engagement = useOptionalEngagementContext()
  const { practiceSettings, isLoading: settingsLoading } = useSettings()

  const isVerified = user?.is_verified !== false

  // Audit zone state
  const [auditStatus, setAuditStatus] = useState<UploadStatus>('idle')
  const [auditResult, setAuditResult] = useState<AuditResult | null>(null)
  const [auditError, setAuditError] = useState('')
  useUnexportedResultsGuard(auditResult)
  const [isDuplicate, setIsDuplicate] = useState(false)
  const [showPlansLink, setShowPlansLink] = useState(false)
  const [mappingRequired, setMappingRequired] = useState<ColumnDetectionInfo | null>(null)
  const clearMappingRequired = useCallback(() => setMappingRequired(null), [])
  // The inputs of the last run started, so a refused duplicate can be re-run as-is
  // and a change can be told from a repeat.
  const lastRunRef = useRef<RunInputs | null>(null)
  // Only the newest run may write state; a reset or a new file makes every earlier one stale.
  const runIdRef = useRef(0)
  // The account types behind the results on screen (see overridesKey).
  const [appliedOverrides, setAppliedOverrides] = useState<string | null>(null)
  const [selectedFile, setSelectedFile] = useState<File | null>(null)
  const [isRecalculating, setIsRecalculating] = useState(false)

  // Materiality threshold state
  const [materialityThreshold, setThresholdValue] = useState(500)
  // How the threshold was set, so exports can name its origin.
  const materialityOriginRef = useRef<MaterialityOrigin>('default')
  /** The user's own entry. Pre-fills below set the value without changing the origin. */
  const setMaterialityThreshold = useCallback((v: number) => {
    materialityOriginRef.current = 'entered'
    setThresholdValue(v)
  }, [])
  const [showImmaterial, setShowImmaterial] = useState(false)
  const [thresholdInitialized, setThresholdInitialized] = useState(false)
  const [displayMode, setDisplayMode] = useState<DisplayMode>('strict')

  // Progress indicator state
  const [elapsedSeconds, setElapsedSeconds] = useState(0)
  const progressIntervalRef = useRef<NodeJS.Timeout | null>(null)
  const debounceTimerRef = useRef<NodeJS.Timeout | null>(null)

  // Column mapping + sheet state (owned here for debounce coordination)
  const [userColumnMapping, setUserColumnMapping] = useState<ColumnMapping | null>(null)
  const [selectedSheets, setSelectedSheets] = useState<string[] | null>(null)

  // Prepopulate threshold from user practice settings
  useEffect(() => {
    if (practiceSettings && !thresholdInitialized && !settingsLoading) {
      const formula = practiceSettings.default_materiality
      if (formula) {
        if (formula.type === 'fixed' && formula.value > 0) {
          materialityOriginRef.current = 'default'
          setThresholdValue(formula.value)
        }
        if (practiceSettings.show_immaterial_by_default !== undefined) {
          setShowImmaterial(practiceSettings.show_immaterial_by_default)
          setDisplayMode(practiceSettings.show_immaterial_by_default ? 'lenient' : 'strict')
        }
      }
      setThresholdInitialized(true)
    }
  }, [practiceSettings, thresholdInitialized, settingsLoading])

  // Pre-fill materiality from engagement cascade
  useEffect(() => {
    const pm = engagement?.materiality?.performance_materiality
    if (pm && pm > 0) {
      materialityOriginRef.current = 'engagement'
      setThresholdValue(pm)
    }
  }, [engagement?.materiality?.performance_materiality])

  const handleDisplayModeChange = useCallback((mode: DisplayMode) => {
    setDisplayMode(mode)
    setShowImmaterial(mode === 'lenient' || mode === 'all')
  }, [])

  const startProgressIndicator = useCallback(() => {
    if (progressIntervalRef.current) clearInterval(progressIntervalRef.current)
    // The browser cannot see the server's progress, so it shows honest elapsed time instead of an
    // invented row count.
    setElapsedSeconds(0)
    const startedAt = Date.now()
    progressIntervalRef.current = setInterval(() => {
      setElapsedSeconds(Math.floor((Date.now() - startedAt) / 1000))
    }, 1000)
  }, [])

  const stopProgressIndicator = useCallback(() => {
    if (progressIntervalRef.current) {
      clearInterval(progressIntervalRef.current)
      progressIntervalRef.current = null
    }
  }, [])

  const runAudit = useCallback(async (
    file: File,
    threshold: number,
    isRecalc: boolean = false,
    columnMapping?: ColumnMapping | null,
    sheets?: string[] | null,
    preflightToken?: string | null,
    forceResubmit: boolean = false,
    overrides: Record<string, string> = mappingContext.getOverridesForApi(),
  ) => {
    // Record the inputs of this run so the debounced recalculation below only
    // fires for inputs that differ from it. Without this, confirming a column
    // mapping (which runs the audit and sets the mapping) ran it a second time.
    lastRunRef.current = {
      file,
      threshold,
      columnMapping: columnMapping ?? null,
      sheets: sheets ?? null,
      overrides,
    }
    if (debounceTimerRef.current) clearTimeout(debounceTimerRef.current)
    const runId = ++runIdRef.current
    const isStale = () => runId !== runIdRef.current
    setIsDuplicate(false)
    setShowPlansLink(false)
    if (isRecalc) {
      setIsRecalculating(true)
    } else {
      setAuditStatus('loading')
      setAuditResult(null)
      setAuditError('')
      setShowImmaterial(false)
      startProgressIndicator()
    }

    try {
      const outcome = await uploadTrialBalance(
        {
          file,
          materialityThreshold: threshold,
          accountTypeOverrides: overrides,
          columnMapping: columnMapping ?? null,
          selectedSheets: sheets ?? null,
          engagementId: engagement?.engagementId ?? null,
          preflightToken: preflightToken ?? null,
          materialityOrigin: materialityOriginRef.current,
          forceResubmit,
          promptForMapping: true,
        },
        token ?? null,
      )

      // A newer run, a reset or a new file has replaced this run while it was in progress.
      if (isStale()) return

      if (outcome.kind === 'mapping_required') {
        // This opens the mapping modal. Nothing else does, so without it the mapping step is
        // unreachable.
        setMappingRequired(outcome.detection)
        setAuditStatus('idle')
        return
      }

      if (outcome.kind !== 'success') {
        setAuditStatus('error')
        setAuditError(outcome.message)
        setIsDuplicate(outcome.kind === 'duplicate')
        setShowPlansLink(outcome.kind === 'tier_limit' && outcome.showPlans)
        return
      }

      const success: AuditResultResponse = outcome.result

      setAuditStatus('success')
      setAuditResult(success as AuditResult)
      setAppliedOverrides(overridesKey(overrides))

      if (engagement?.engagementId) {
        engagement.refreshToolRuns()
        engagement.triggerLinkToast('TB Diagnostics')
      }

      if (success.abnormal_balances) {
        mappingContext.initializeFromAudit(success.abnormal_balances)
      }

      if (!isRecalc && isAuthenticated && token) {
        apiPost('/activity/log', token, {
          filename: file.name,
          record_count: success.row_count,
          total_debits: success.total_debits,
          total_credits: success.total_credits,
          materiality_threshold: threshold,
          was_balanced: success.balanced,
          anomaly_count: success.abnormal_balances?.length || 0,
          material_count: success.material_count || 0,
          immaterial_count: success.immaterial_count || 0,
          is_consolidated: success.is_consolidated || false,
          sheet_count: success.sheet_count || null,
        }).catch(err => {
          // Telemetry is best-effort — don't break the upload flow if it fails. Logging surfaces
          // regressions in the telemetry pipeline without blocking the user.
          console.warn('[trial-balance] telemetry post failed', err)
        })
      }
    } catch {
      if (isStale()) return
      setAuditStatus('error')
      setAuditError('Unable to connect to server. Please try again.')
    } finally {
      if (!isStale()) {
        setIsRecalculating(false)
        stopProgressIndicator()
      }
    }
  }, [startProgressIndicator, stopProgressIndicator, mappingContext, isAuthenticated, token, engagement])

  // Debounced recalculation effect
  useEffect(() => {
    if (!selectedFile || auditStatus === 'loading') return
    // Only re-run a file that has already been run. Picking a file starts pre-flight; without this,
    // a materiality default applied before the pick (firm setting or engagement) would read as a
    // threshold change and start the audit 300 ms later, racing pre-flight. runAudit records the
    // inputs it ran with, so the first change after a run is still compared against that run.
    const last = lastRunRef.current
    if (last?.file !== selectedFile) return

    const current = { threshold: materialityThreshold, columnMapping: userColumnMapping, sheets: selectedSheets }
    if (settingsKey(last) === settingsKey(current)) return

    // The user changed a setting, so this is not an accidental repeat: going back to a value used
    // a minute ago (500, 1,000, 500) must run, not be refused as a duplicate of the earlier run.
    debounceTimerRef.current = setTimeout(() => {
      runAudit(selectedFile, materialityThreshold, true, userColumnMapping, selectedSheets, null, true)
    }, 300)

    return () => {
      if (debounceTimerRef.current) {
        clearTimeout(debounceTimerRef.current)
      }
    }
  }, [materialityThreshold, selectedFile, auditStatus, runAudit, userColumnMapping, selectedSheets])

  // Cleanup progress interval on unmount
  useEffect(() => {
    return () => {
      if (progressIntervalRef.current) {
        clearInterval(progressIntervalRef.current)
      }
    }
  }, [])

  const resetAudit = useCallback(() => {
    runIdRef.current++
    lastRunRef.current = null
    if (debounceTimerRef.current) clearTimeout(debounceTimerRef.current)
    stopProgressIndicator()
    setAuditStatus('idle')
    setAuditResult(null)
    setAppliedOverrides(null)
    setAuditError('')
    setIsDuplicate(false)
    setShowPlansLink(false)
    setIsRecalculating(false)
    setSelectedFile(null)
    setMappingRequired(null)
    setUserColumnMapping(null)
    setSelectedSheets(null)
    // Account types belong to this file's accounts. The next file may be another client's.
    if (mappingContext.manualMappingCount > 0) {
      toast.info(
        'Account type changes cleared',
        'They belonged to the previous file. To keep a set for later, use Export in the mappings bar before you change files.',
      )
    }
    mappingContext.resetMappings()
  }, [mappingContext, stopProgressIndicator, toast])

  const forceRerunAudit = useCallback(() => {
    const last = lastRunRef.current
    if (!last) return
    // The preflight token is single-use, so it is not resent; the file is still in memory.
    runAudit(last.file, last.threshold, false, last.columnMapping, last.sheets, null, true, last.overrides)
  }, [runAudit])

  const handleRerunAudit = useCallback((overrides: Record<string, string> = mappingContext.getOverridesForApi()) => {
    if (!selectedFile) return
    const inputs = { threshold: materialityThreshold, columnMapping: userColumnMapping, sheets: selectedSheets, overrides }
    // Nothing changed since the last run, so its results already stand.
    if (lastRunRef.current?.file === selectedFile && runKey(lastRunRef.current) === runKey(inputs)) return
    runAudit(selectedFile, materialityThreshold, true, userColumnMapping, selectedSheets, null, true, overrides)
  }, [selectedFile, materialityThreshold, userColumnMapping, selectedSheets, runAudit, mappingContext])

  const typeChangesPending =
    auditResult !== null && appliedOverrides !== null && appliedOverrides !== overridesKey(mappingContext.getOverridesForApi())

  return {
    user, isAuthenticated, token, isVerified,
    auditStatus, auditResult, auditError, isDuplicate, showPlansLink,
    selectedFile, isRecalculating, elapsedSeconds,
    materialityThreshold, setMaterialityThreshold,
    displayMode, handleDisplayModeChange,
    resetAudit, handleRerunAudit, forceRerunAudit, typeChangesPending,
    mappingRequired, clearMappingRequired,
    // Internal controls
    runAudit, setSelectedFile, setAuditStatus,
    startProgressIndicator, stopProgressIndicator,
    userColumnMapping, setUserColumnMapping,
    selectedSheets, setSelectedSheets,
  }
}
