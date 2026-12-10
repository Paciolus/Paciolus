/**
 * Sprint 922: after a manual column mapping is applied, the pre-flight panel
 * built before the mapping ("Debit: Not found", HIGH issues, its own
 * "Proceed to Full Analysis") must not stay above the results.
 *
 * The trial balance page renders <PreFlightSummary> only while
 * `showPreflight && preflightStatus === 'success' && preflightReport`, so the
 * hook's state is what decides whether the stale panel shows.
 */
import type { ChangeEvent } from 'react'
import { act, renderHook } from '@testing-library/react'
import type { ColumnDetectionInfo, ColumnMapping } from '@/components/mapping'
import { useTrialBalancePreflight } from '@/hooks/useTrialBalancePreflight'

const staleReport = {
  columns: [
    { role: 'account', detected_name: 'Account', confidence: 0.95, status: 'found' },
    { role: 'debit', detected_name: null, confidence: 0, status: 'missing' },
  ],
}

jest.mock('@/hooks/usePreflight', () => {
  const React = require('react')
  return {
    usePreflight: () => {
      const [status, setStatus] = React.useState('idle')
      const [report, setReport] = React.useState(null)
      return {
        status,
        report,
        error: '',
        runPreflight: async () => { setStatus('success'); setReport(staleReport) },
        reset: () => { setStatus('idle'); setReport(null) },
      }
    },
  }
})
jest.mock('@/utils', () => ({ apiFetch: jest.fn() }))

const file = new File(['a,b\n1,2'], 'tb.csv', { type: 'text/csv' })
const detection = { columns: [], requires_mapping: true } as unknown as ColumnDetectionInfo
const mapping: ColumnMapping = { account_column: 'Account', debit_column: 'Dr', credit_column: 'Cr' }

const runAudit = jest.fn().mockResolvedValue(undefined)

function makeUpload(mappingRequired: ColumnDetectionInfo | null) {
  return {
    runAudit,
    selectedFile: file,
    setSelectedFile: jest.fn(),
    setAuditStatus: jest.fn(),
    materialityThreshold: 500,
    startProgressIndicator: jest.fn(),
    stopProgressIndicator: jest.fn(),
    token: 't',
    user: { is_verified: true } as never,
    userColumnMapping: null,
    setUserColumnMapping: jest.fn(),
    selectedSheets: null,
    setSelectedSheets: jest.fn(),
    resetAudit: jest.fn(),
    mappingRequired,
    clearMappingRequired: jest.fn(),
  }
}

describe('useTrialBalancePreflight — manual column mapping', () => {
  it('clears the stale pre-flight panel once a manual mapping is applied', async () => {
    const { result, rerender } = renderHook(
      ({ mappingRequired }: { mappingRequired: ColumnDetectionInfo | null }) =>
        useTrialBalancePreflight(makeUpload(mappingRequired)),
      { initialProps: { mappingRequired: null as ColumnDetectionInfo | null } },
    )

    // Upload a file: pre-flight runs and its panel shows.
    await act(async () => {
      result.current.handleFileSelect({ target: { files: [file] } } as unknown as ChangeEvent<HTMLInputElement>)
    })
    expect(result.current.showPreflight).toBe(true)
    expect(result.current.preflightStatus).toBe('success')
    expect(result.current.preflightReport).not.toBeNull()

    // The audit asks for a mapping; the user maps the columns by hand.
    rerender({ mappingRequired: detection })
    expect(result.current.showColumnMappingModal).toBe(true)
    act(() => { result.current.handleColumnMappingConfirm(mapping) })

    // The audit reruns with the mapping, and the pre-mapping panel is gone.
    expect(runAudit).toHaveBeenCalledWith(file, 500, false, mapping, null)
    expect(result.current.columnMappingSource).toBe('manual')
    expect(result.current.showPreflight).toBe(false)
    expect(result.current.preflightReport).toBeNull()
  })
})
