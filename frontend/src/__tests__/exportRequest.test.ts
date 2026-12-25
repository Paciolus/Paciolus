/**
 * Sprint 1012 (pre-launch prompt 14C): an export request is measured before it is
 * sent; one over the server's limit is not sent and the user is told which export and
 * why; one within it gets a timeout long enough to upload.
 */
import { act, renderHook } from '@testing-library/react'
import { useTestingExport } from '@/hooks/useTestingExport'
import { DOWNLOAD_TIMEOUT, EXPORT_UPLOAD_BYTES_PER_SECOND } from '@/utils/constants'
import { exportTimeout, exportTooLargeMessage, prepareExportRequest, utf8ByteLength } from '@/utils/exportRequest'
import { DEFAULT_UPLOAD_CAPABILITIES, getUploadCapabilities, setUploadCapabilities } from '@/utils/fileFormats'
import { apiDownload } from '@/utils'

const mockToast = { success: jest.fn(), error: jest.fn() }
jest.mock('@/contexts/AuthSessionContext', () => ({ useAuthSession: () => ({ token: 't' }) }))
jest.mock('@/contexts/EngagementContext', () => ({ useOptionalEngagementContext: () => null }))
jest.mock('@/contexts/ToastContext', () => ({ useToast: () => mockToast }))
jest.mock('@/hooks/useSonification', () => ({ useSonification: () => ({ playTone: jest.fn() }) }))
jest.mock('@/utils', () => ({
  apiDownload: jest.fn().mockResolvedValue({ ok: true, blob: new Blob(), filename: 'x.csv' }),
  downloadBlob: jest.fn(),
}))

afterEach(() => {
  setUploadCapabilities(DEFAULT_UPLOAD_CAPABILITIES)
  jest.clearAllMocks()
})

describe('utf8ByteLength', () => {
  it.each(['', 'abc', 'é', '€', '😀', 'a\u00e9\u20ac\ud83d\ude00', '\ud800x', 'x\udc00', '"quoted" \\ \n'])('matches the UTF-8 encoding of %j', text => {
    expect(utf8ByteLength(text)).toBe(Buffer.byteLength(text, 'utf8'))
  })
})

describe('prepareExportRequest', () => {
  it('reads the limit from the upload capabilities', () => {
    expect(getUploadCapabilities().max_request_body_bytes).toBe(110 * 1024 * 1024)
    setUploadCapabilities({ ...DEFAULT_UPLOAD_CAPABILITIES, max_request_body_bytes: 20 })
    const body = { filename: 'a long enough name' }
    const r = prepareExportRequest('/export/csv/sampling-selection', body)
    expect(r).toEqual({ ok: false, bytes: JSON.stringify(body).length, limit: 20 })
  })

  it('sends the compact JSON it measured, with a timeout for its size', () => {
    const r = prepareExportRequest('/export/three-way-match-memo', { summary: {}, full_matches: [{ po: {} }, { po: {} }], partial_matches: [] })
    expect(r.ok).toBe(true)
    if (!r.ok) return
    expect(JSON.parse(r.json)).toEqual({ summary: {}, full_matches: { n: 2 }, partial_matches: { n: 0 }, $compact: 1 })
    expect(r.bytes).toBe(utf8ByteLength(r.json))
    expect(r.timeout).toBe(exportTimeout(r.bytes))
  })

  it('accepts a request exactly at the limit', () => {
    const json = JSON.stringify({ filename: 'x' })
    expect(prepareExportRequest('/export/csv/sampling-selection', { filename: 'x' }, json.length).ok).toBe(true)
    expect(prepareExportRequest('/export/csv/sampling-selection', { filename: 'x' }, json.length - 1).ok).toBe(false)
  })
})

describe('exportTimeout', () => {
  it('adds the upload time at the assumed speed to the download timeout', () => {
    expect(exportTimeout(0)).toBe(DOWNLOAD_TIMEOUT)
    expect(exportTimeout(EXPORT_UPLOAD_BYTES_PER_SECOND * 10)).toBe(DOWNLOAD_TIMEOUT + 10_000)
    // The largest request the server accepts waits well past the old 60 seconds.
    expect(exportTimeout(110 * 1024 * 1024)).toBeGreaterThan(15 * 60_000)
  })
})

describe('useTestingExport size check', () => {
  it('does not send an export over the limit and says which one and why', async () => {
    setUploadCapabilities({ ...DEFAULT_UPLOAD_CAPABILITIES, max_request_body_bytes: 10 })
    const { result } = renderHook(() => useTestingExport('/export/ap-testing-memo', '/export/csv/ap-testing'))
    await act(async () => { await result.current.handleExportCSV({ composite_score: {}, test_results: [] }) })
    expect(apiDownload).not.toHaveBeenCalled()
    expect(mockToast.error).toHaveBeenCalledWith('Export too large', expect.stringContaining('The CSV export for these results is too large'))
    await act(async () => { await result.current.handleExportMemo({ composite_score: {} }) })
    expect(apiDownload).not.toHaveBeenCalled()
    expect(mockToast.error).toHaveBeenLastCalledWith('Export too large', expect.stringContaining('The PDF memo'))
    expect(result.current.exporting).toBeNull()
  })

  it('sends one within the limit as measured JSON with its timeout', async () => {
    const { result } = renderHook(() => useTestingExport('/export/ap-testing-memo', '/export/csv/ap-testing'))
    await act(async () => { await result.current.handleExportCSV({ composite_score: {}, test_results: [] }) })
    const opts = (apiDownload as jest.Mock).mock.calls[0][2]
    expect(opts.body).toBeUndefined()
    expect(JSON.parse(opts.jsonBody)).toEqual({ composite_score: {}, test_results: [], $compact: 1 })
    expect(opts.timeout).toBe(exportTimeout(opts.jsonBody.length))
  })
})

describe('exportTooLargeMessage', () => {
  it('names the export, both sizes and the reason', () => {
    expect(exportTooLargeMessage('CSV export', 150 * 1024 * 1024, 110 * 1024 * 1024)).toBe(
      'The CSV export for these results is too large to send: the request would be 150.0 MB, and the server ' +
        'accepts at most 110.0 MB. These results have more flagged rows than one export request can carry.',
    )
  })
})

describe('apiDownload with a serialized body', () => {
  const realFetch = global.fetch
  afterEach(() => {
    global.fetch = realFetch
  })

  it('sends the text as it is, with a JSON content type', async () => {
    const { apiDownload: realApiDownload } = jest.requireActual<typeof import('@/utils/downloadAdapter')>('@/utils/downloadAdapter')
    const fetchMock = jest.fn().mockResolvedValue({ ok: true, status: 200, headers: { get: () => null }, blob: async () => new Blob(['x']) })
    global.fetch = fetchMock as unknown as typeof fetch
    const json = '{"$compact":1,"a":[1,2]}'
    const result = await realApiDownload('/export/csv/ap-testing', null, { method: 'POST', jsonBody: json, timeout: 5000 })
    expect(result.ok).toBe(true)
    const init = fetchMock.mock.calls[0][1]
    expect(init.body).toBe(json)
    expect(init.headers['Content-Type']).toBe('application/json')
  })
})
