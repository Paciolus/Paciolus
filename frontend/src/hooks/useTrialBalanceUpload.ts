'use client'

/**
 * useTrialBalanceUpload — Core upload lifecycle, progress, materiality, debounced recalc
 * Sprint 519 Phase 2: Extracted from useTrialBalanceAudit
 */

import { useState, useCallback, useEffect, useRef } from 'react'
import { useAuthSession } from '@/contexts/AuthSessionContext'
import { useOptionalEngagementContext } from '@/contexts/EngagementContext'
import { useMappings } from '@/contexts/MappingContext'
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
  /** Sprint 872: the last run was refused as an identical re-run within 5 minutes. */
  isDuplicate: boolean
  /** Sprint 903 (A8): the last run hit a plan limit that an upgrade lifts. */
  showPlansLink: boolean
  selectedFile: File | null
  isRecalculating: boolean
  /** Sprint 906 (UX-3): whole seconds since the run started — real time, not an invented row count. */
  elapsedSeconds: number
  // Materiality
  materialityThreshold: number
  setMaterialityThreshold: (v: number) => void
  displayMode: DisplayMode
  handleDisplayModeChange: (mode: DisplayMode) => void
  // Actions
  resetAudit: () => void
  handleRerunAudit: () => void
  /** Sprint 872: re-run the refused request anyway (sends force_resubmit). */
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

function computeAuditInputHash(
  threshold: number,
  mapping: ColumnMapping | null,
  sheets: string[] | null,
): string {
  const inputState = {
    t: threshold,
    m: mapping ? JSON.stringify(mapping) : null,
    s: sheets ? [...sheets].sort().join('|') : null,
  }
  const str = JSON.stringify(inputState)
  let hash = 0
  for (let i = 0; i < str.length; i++) {
    const char = str.charCodeAt(i)
    hash = ((hash << 5) - hash) + char
    hash = hash & hash
  }
  return hash.toString(36)
}

export function useTrialBalanceUpload(): UseTrialBalanceUploadReturn {
  const mappingContext = useMappings()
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
  // Sprint 872: the arguments of the last run, so a refused duplicate can be re-run as-is.
  const lastRunRef = useRef<{
    file: File
    threshold: number
    isRecalc: boolean
    columnMapping: ColumnMapping | null
    sheets: string[] | null
  } | null>(null)
  const [selectedFile, setSelectedFile] = useState<File | null>(null)
  const [isRecalculating, setIsRecalculating] = useState(false)

  // Materiality threshold state
  const [materialityThreshold, setThresholdValue] = useState(500)
  // Sprint 886 (OUT-16): how the threshold was set, so exports can name its origin.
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

  // Previous state refs for deep comparison
  const prevThresholdRef = useRef<number>(materialityThreshold)
  const prevColumnMappingRef = useRef<ColumnMapping | null>(null)
  const prevSelectedSheetsRef = useRef<string[] | null>(null)
  const prevInputHashRef = useRef<string>('')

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

  // Sprint 310: Pre-fill materiality from engagement cascade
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
    // Sprint 906 (UX-3): this used to show "Scanning rows: 14,327" from a random
    // setInterval. The browser cannot see the server's progress, so it shows
    // honest elapsed time instead.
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
  ) => {
    // Record the inputs of this run so the debounced recalculation below only
    // fires for inputs that differ from it. Without this, confirming a column
    // mapping (which runs the audit and sets the mapping) ran it a second time.
    prevThresholdRef.current = threshold
    prevColumnMappingRef.current = columnMapping ?? null
    prevSelectedSheetsRef.current = sheets ?? null
    prevInputHashRef.current = computeAuditInputHash(threshold, columnMapping ?? null, sheets ?? null)
    lastRunRef.current = {
      file,
      threshold,
      isRecalc,
      columnMapping: columnMapping ?? null,
      sheets: sheets ?? null,
    }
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
          accountTypeOverrides: mappingContext.getOverridesForApi(),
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

      if (outcome.kind === 'mapping_required') {
        // Sprint 519 moved the modal out of this hook but nothing opened it again,
        // so the mapping step was unreachable from 2026-03-09 to 2026-11-25.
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
          // Sprint 693: telemetry is best-effort — don't break the
          // upload flow if it fails. Logging surfaces regressions in
          // the telemetry pipeline without blocking the user.
          console.warn('[trial-balance] telemetry post failed', err)
        })
      }
    } catch {
      setAuditStatus('error')
      setAuditError('Unable to connect to server. Please try again.')
    } finally {
      setIsRecalculating(false)
      stopProgressIndicator()
    }
  }, [startProgressIndicator, stopProgressIndicator, mappingContext, isAuthenticated, token, engagement])

  // Debounced recalculation effect
  useEffect(() => {
    if (!selectedFile || auditStatus === 'loading') return
    // Sprint 979: only re-run a file that has already been run. Picking a file starts
    // pre-flight; without this, a materiality default applied before the pick (firm
    // setting or engagement) read as a threshold change and started the audit 300 ms
    // later, racing pre-flight. runAudit records the inputs it ran with, so the first
    // change after a run is still compared against that run.
    if (lastRunRef.current?.file !== selectedFile) return

    const currentHash = computeAuditInputHash(materialityThreshold, userColumnMapping, selectedSheets)
    if (prevInputHashRef.current === currentHash) return

    const thresholdChanged = prevThresholdRef.current !== materialityThreshold
    const columnMappingChanged = JSON.stringify(prevColumnMappingRef.current) !== JSON.stringify(userColumnMapping)
    const sheetsChanged = JSON.stringify(prevSelectedSheetsRef.current) !== JSON.stringify(selectedSheets)

    if (!thresholdChanged && !columnMappingChanged && !sheetsChanged) {
      prevInputHashRef.current = currentHash
      return
    }

    prevThresholdRef.current = materialityThreshold
    prevColumnMappingRef.current = userColumnMapping
    prevSelectedSheetsRef.current = selectedSheets
    prevInputHashRef.current = currentHash

    if (debounceTimerRef.current) {
      clearTimeout(debounceTimerRef.current)
    }

    debounceTimerRef.current = setTimeout(() => {
      runAudit(selectedFile, materialityThreshold, true, userColumnMapping, selectedSheets)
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
    setAuditStatus('idle')
    setAuditResult(null)
    setAuditError('')
    setSelectedFile(null)
    setMappingRequired(null)
  }, [])

  const forceRerunAudit = useCallback(() => {
    const last = lastRunRef.current
    if (!last) return
    // The preflight token is single-use, so it is not resent; the file is still in memory.
    runAudit(last.file, last.threshold, false, last.columnMapping, last.sheets, null, true)
  }, [runAudit])

  const handleRerunAudit = useCallback(() => {
    if (selectedFile) {
      runAudit(selectedFile, materialityThreshold, true, userColumnMapping)
    }
  }, [selectedFile, materialityThreshold, userColumnMapping, runAudit])

  return {
    user, isAuthenticated, token, isVerified,
    auditStatus, auditResult, auditError, isDuplicate, showPlansLink,
    selectedFile, isRecalculating, elapsedSeconds,
    materialityThreshold, setMaterialityThreshold,
    displayMode, handleDisplayModeChange,
    resetAudit, handleRerunAudit, forceRerunAudit,
    mappingRequired, clearMappingRequired,
    // Internal controls
    runAudit, setSelectedFile, setAuditStatus,
    startProgressIndicator, stopProgressIndicator,
    userColumnMapping, setUserColumnMapping,
    selectedSheets, setSelectedSheets,
  }
}
