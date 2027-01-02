/**
 * useMultiPeriodMemoExport hook tests.
 *
 * Pins the apiDownload payload shape (lead-sheet stripping, default
 * blank fields left out, blob filename) and the exporting state flag.
 */
import { act, renderHook } from '@testing-library/react'
import { useMultiPeriodMemoExport } from '@/hooks/useMultiPeriodMemoExport'

const mockApiDownload = jest.fn()
const mockDownloadBlob = jest.fn()

jest.mock('@/utils', () => ({
  apiDownload: (...args: unknown[]) => mockApiDownload(...args),
  downloadBlob: (...args: unknown[]) => mockDownloadBlob(...args),
}))

const sampleComparison = {
  prior_label: 'FY24',
  current_label: 'FY25',
  budget_label: null,
  total_accounts: 120,
  movements_by_type: { increased: 30, decreased: 20 },
  movements_by_significance: { material: 5 },
  significant_movements: [],
  lead_sheet_summaries: [
    {
      lead_sheet: 'A',
      lead_sheet_name: 'Cash',
      account_count: 3,
      prior_total: 1000,
      current_total: 1200,
      net_change: 200,
      // extra fields the stripper drops:
      drilldown_url: '/d/A',
      detail_anomalies: [],
    },
  ],
  dormant_accounts: [{ account: 'X' }, { account: 'Y' }],
} as any

const baseMetadata = {
  clientName: 'Meridian',
  fiscalYearEnd: '2025-12-31',
  practitioner: 'Alice',
  reviewer: 'Bob',
}

describe('useMultiPeriodMemoExport', () => {
  beforeEach(() => {
    jest.clearAllMocks()
  })

  it('starts with exporting=false', () => {
    const { result } = renderHook(() => useMultiPeriodMemoExport('test-token'))
    expect(result.current.exporting).toBe(false)
  })

  it('no-ops if token is null', async () => {
    const { result } = renderHook(() => useMultiPeriodMemoExport(null))
    await act(async () => {
      await result.current.exportMemo(sampleComparison, baseMetadata)
    })
    expect(mockApiDownload).not.toHaveBeenCalled()
    expect(mockDownloadBlob).not.toHaveBeenCalled()
  })

  it('strips extra lead-sheet fields and forwards the canonical payload', async () => {
    mockApiDownload.mockResolvedValue({
      ok: true,
      blob: new Blob(),
      filename: 'MultiPeriod_Memo.pdf',
    })

    const { result } = renderHook(() => useMultiPeriodMemoExport('test-token'))
    await act(async () => {
      await result.current.exportMemo(sampleComparison, baseMetadata)
    })

    expect(mockApiDownload).toHaveBeenCalledTimes(1)
    const [endpoint, token, options] = mockApiDownload.mock.calls[0]
    expect(endpoint).toBe('/export/multi-period-memo')
    expect(token).toBe('test-token')
    expect(options.method).toBe('POST')
    expect(options.body.lead_sheet_summaries).toEqual([
      {
        lead_sheet: 'A',
        lead_sheet_name: 'Cash',
        account_count: 3,
        prior_total: 1000,
        current_total: 1200,
        net_change: 200,
        // The economic basis, when the comparison carries it.
        display_net_change: null,
      },
    ])
    // MP-1 ratio trends and MP-8 period balances go to the memo.
    expect(options.body.ratio_trends).toBeNull()
    expect(options.body.period_balances).toEqual([])
    expect(options.body.client_name).toBe('Meridian')
    expect(options.body.dormant_account_count).toBe(2)
    // The dormant names the screen lists, not only their count.
    expect(options.body.dormant_accounts).toEqual([{ account: 'X' }, { account: 'Y' }])
  })

  it('forwards the engine ratio trends and period balances', async () => {
    mockApiDownload.mockResolvedValue({ ok: true, blob: new Blob(), filename: 'memo.pdf' })
    const ratioTrends = {
      basis: 'Every account',
      prior: { net_sales: 8755000, cost_of_goods_sold: 5811800, gross_margin_percent: 33.6 },
      current: { net_sales: 9711500, cost_of_goods_sold: 6501800, gross_margin_percent: 33.1 },
    }
    const periodBalances = [
      { period: 'current', label: 'FY25', total_debits: 10, total_credits: 5, difference: 5, balanced: false },
    ]
    const { result } = renderHook(() => useMultiPeriodMemoExport('test-token'))
    await act(async () => {
      await result.current.exportMemo(
        { ...sampleComparison, ratio_trends: ratioTrends, period_balances: periodBalances },
        baseMetadata,
      )
    })
    const body = mockApiDownload.mock.calls[0][2].body
    expect(body.ratio_trends).toEqual(ratioTrends)
    expect(body.period_balances).toEqual(periodBalances)
  })

  it('leaves blank metadata out, so the server fills it from the engagement or the cover shows a dash', async () => {
    mockApiDownload.mockResolvedValue({
      ok: true,
      blob: new Blob(),
      filename: 'memo.pdf',
    })

    const { result } = renderHook(() => useMultiPeriodMemoExport('test-token'))
    await act(async () => {
      await result.current.exportMemo(sampleComparison, {
        clientName: '',
        fiscalYearEnd: '',
        practitioner: '',
        reviewer: '',
      })
    })

    const body = mockApiDownload.mock.calls[0][2].body
    for (const field of ['client_name', 'period_tested', 'prepared_by', 'reviewed_by']) {
      expect(body).not.toHaveProperty(field)
    }
  })

  it('triggers downloadBlob with the server-provided filename when ok', async () => {
    const blob = new Blob(['memo'])
    mockApiDownload.mockResolvedValue({
      ok: true,
      blob,
      filename: 'CustomName.pdf',
    })

    const { result } = renderHook(() => useMultiPeriodMemoExport('test-token'))
    await act(async () => {
      await result.current.exportMemo(sampleComparison, baseMetadata)
    })

    expect(mockDownloadBlob).toHaveBeenCalledWith(blob, 'CustomName.pdf')
  })

  it('falls back to default filename when server omits it', async () => {
    mockApiDownload.mockResolvedValue({ ok: true, blob: new Blob() })

    const { result } = renderHook(() => useMultiPeriodMemoExport('test-token'))
    await act(async () => {
      await result.current.exportMemo(sampleComparison, baseMetadata)
    })

    expect(mockDownloadBlob).toHaveBeenCalledWith(expect.any(Blob), 'MultiPeriod_Memo.pdf')
  })

  it('skips downloadBlob when apiDownload returns ok=false', async () => {
    mockApiDownload.mockResolvedValue({ ok: false })

    const { result } = renderHook(() => useMultiPeriodMemoExport('test-token'))
    await act(async () => {
      await result.current.exportMemo(sampleComparison, baseMetadata)
    })

    expect(mockDownloadBlob).not.toHaveBeenCalled()
  })

  it('resets exporting flag after a thrown error', async () => {
    mockApiDownload.mockRejectedValue(new Error('network'))

    const { result } = renderHook(() => useMultiPeriodMemoExport('test-token'))
    await act(async () => {
      await result.current.exportMemo(sampleComparison, baseMetadata)
    })

    expect(result.current.exporting).toBe(false)
    expect(mockDownloadBlob).not.toHaveBeenCalled()
  })
  it('sends the thresholds the comparison applied', async () => {
    mockApiDownload.mockResolvedValue({ ok: true, blob: new Blob(), filename: 'm.pdf' })
    const thresholds = {
      significant_variance_percent: 10,
      significant_variance_amount: 10000,
      materiality_threshold: 25000,
    }
    const { result } = renderHook(() => useMultiPeriodMemoExport('test-token'))
    await act(async () => {
      await result.current.exportMemo({ ...sampleComparison, active_thresholds: thresholds }, baseMetadata)
    })
    expect(mockApiDownload.mock.calls[0][2].body.active_thresholds).toEqual(thresholds)
  })

  it('forwards the accounts reclassified between periods', async () => {
    mockApiDownload.mockResolvedValue({ ok: true, blob: new Blob(), filename: 'memo.pdf' })
    const { result } = renderHook(() => useMultiPeriodMemoExport('test-token'))
    await act(async () => {
      await result.current.exportMemo(
        { ...sampleComparison, reclassified_accounts: ['Customer Deposits'], reclassified_account_count: 1 },
        baseMetadata,
      )
    })
    const body = mockApiDownload.mock.calls[0][2].body
    expect(body.reclassified_accounts).toEqual(['Customer Deposits'])
    expect(body.reclassified_account_count).toBe(1)
  })

  it('forwards the lines that were added together', async () => {
    mockApiDownload.mockResolvedValue({ ok: true, blob: new Blob(), filename: 'memo.pdf' })
    const { result } = renderHook(() => useMultiPeriodMemoExport('test-token'))
    const combined = { period: 'budget' as const, original_accounts: ['RENT', 'Rent'], line_count: 2 }
    await act(async () => {
      await result.current.exportMemo({ ...sampleComparison, duplicate_account_warnings: [combined] }, baseMetadata)
    })
    const body = mockApiDownload.mock.calls[0][2].body
    expect(body.duplicate_account_warnings).toEqual([combined])
    expect(body.combined_account_count).toBe(1)
  })

  it('sends an empty reclassified list when the comparison has none', async () => {
    mockApiDownload.mockResolvedValue({ ok: true, blob: new Blob(), filename: 'memo.pdf' })
    const { result } = renderHook(() => useMultiPeriodMemoExport('test-token'))
    await act(async () => {
      await result.current.exportMemo(sampleComparison, baseMetadata)
    })
    const body = mockApiDownload.mock.calls[0][2].body
    expect(body.reclassified_accounts).toEqual([])
    expect(body.reclassified_account_count).toBe(0)
  })
})
