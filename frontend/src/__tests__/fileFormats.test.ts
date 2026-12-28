/**
 * Sprint 890 (CEO brief 15B): accepted types, labels and limits are derived from the
 * backend's GET /upload/capabilities response; DEFAULT_UPLOAD_CAPABILITIES mirrors the
 * backend defaults (100 MiB, per-tool row limits, 5 bulk files, ODS off).
 */
import {
  DEFAULT_UPLOAD_CAPABILITIES,
  acceptString,
  fileTooLargeMessage,
  formatsLabel,
  getUploadCapabilities,
  isAcceptedFileType,
  maxRowsFor,
  rowLimitLabel,
  setUploadCapabilities,
  sizeLimitLabel,
  uploadLimitsSummary,
  type UploadCapabilities,
} from '@/utils/fileFormats'

const makeFile = (name: string, type = ''): File => new File([''], name, { type })

const withOds: UploadCapabilities = {
  ...DEFAULT_UPLOAD_CAPABILITIES,
  formats: [
    ...DEFAULT_UPLOAD_CAPABILITIES.formats,
    { format: 'ods', label: 'ODS (.ods)', extensions: ['.ods'], mime_types: ['application/vnd.oasis.opendocument.spreadsheet'] },
  ],
}

afterEach(() => setUploadCapabilities(DEFAULT_UPLOAD_CAPABILITIES))

describe('defaults mirror the backend', () => {
  it('100 MB, per-tool row limits, 5 bulk files', () => {
    expect(DEFAULT_UPLOAD_CAPABILITIES.max_file_size_bytes).toBe(100 * 1024 * 1024)
    expect(sizeLimitLabel(DEFAULT_UPLOAD_CAPABILITIES)).toBe('100 MB')
    // Pre-launch order 20 (owner, 2026-12-24)
    expect(DEFAULT_UPLOAD_CAPABILITIES.default_max_rows).toBe(25_000)
    expect(DEFAULT_UPLOAD_CAPABILITIES.trial_balance_max_rows).toBe(50_000)
    expect(maxRowsFor('journal_entry_testing', DEFAULT_UPLOAD_CAPABILITIES)).toBe(50_000)
    expect(maxRowsFor('ap_testing', DEFAULT_UPLOAD_CAPABILITIES)).toBe(150_000)
    expect(maxRowsFor('bank_reconciliation', DEFAULT_UPLOAD_CAPABILITIES)).toBe(75_000)
    expect(DEFAULT_UPLOAD_CAPABILITIES).not.toHaveProperty('max_rows')
    expect(DEFAULT_UPLOAD_CAPABILITIES.bulk_max_files).toBe(5)
  })

  it('ODS is off by default; DOCX is on', () => {
    const accept = acceptString(DEFAULT_UPLOAD_CAPABILITIES)
    expect(accept).not.toContain('.ods')
    expect(accept).toContain('.docx')
    expect(accept.split(',')).toHaveLength(10)
  })
})

describe('a disabled format', () => {
  it('is refused by the client-side check', () => {
    expect(isAcceptedFileType(makeFile('sheet.ods'))).toBe(false)
    expect(isAcceptedFileType(makeFile('sheet.ods'), withOds)).toBe(true)
  })

  it('is left out of the picker and the label until the backend enables it', () => {
    expect(formatsLabel()).not.toContain('ODS')
    setUploadCapabilities(withOds)
    expect(getUploadCapabilities()).toBe(withOds)
    expect(acceptString()).toContain('.ods')
    expect(formatsLabel()).toContain('ODS')
  })
})

describe('isAcceptedFileType', () => {
  it('decides by extension, whatever the browser reports as MIME type', () => {
    expect(isAcceptedFileType(makeFile('data.CSV', ''))).toBe(true)
    expect(isAcceptedFileType(makeFile('report.xlsx', 'application/octet-stream'))).toBe(true)
    expect(isAcceptedFileType(makeFile('notes.dat', 'text/plain'))).toBe(false)
    expect(isAcceptedFileType(makeFile('noextension', 'text/csv'))).toBe(false)
  })
})

describe('messages follow the served limit', () => {
  it('too-large message names the limit', () => {
    expect(fileTooLargeMessage()).toContain('100 MB')
    setUploadCapabilities({ ...DEFAULT_UPLOAD_CAPABILITIES, max_file_size_mb: 25 })
    expect(fileTooLargeMessage()).toContain('25 MB')
  })
})

describe('row limits (pre-launch order 20)', () => {
  it('a tool without its own entry has the default', () => {
    expect(maxRowsFor('revenue_testing', DEFAULT_UPLOAD_CAPABILITIES)).toBe(DEFAULT_UPLOAD_CAPABILITIES.default_max_rows)
    expect(maxRowsFor('not_listed', DEFAULT_UPLOAD_CAPABILITIES)).toBe(DEFAULT_UPLOAD_CAPABILITIES.default_max_rows)
  })

  it('labels a tool limit with thousands separators', () => {
    expect(rowLimitLabel('trial_balance', DEFAULT_UPLOAD_CAPABILITIES)).toBe('50,000 rows')
    expect(rowLimitLabel('payroll_testing', DEFAULT_UPLOAD_CAPABILITIES)).toBe('150,000 rows')
  })

  it('the published summary is written from the capabilities', () => {
    expect(uploadLimitsSummary(DEFAULT_UPLOAD_CAPABILITIES)).toBe(
      'Files can be up to 100 MB. A trial balance can have up to 50,000 rows, counted across the sheets you select. ' +
        'Other tools count rows in each file (each file separately where a tool takes more than one): ' +
        '50,000 for Journal Entry Testing, 150,000 for AP Payment Testing and Payroll Testing, ' +
        '75,000 for Bank Reconciliation and 25,000 for every other tool.',
    )
  })

  it('follows the served limits when they change', () => {
    const changed: UploadCapabilities = {
      ...DEFAULT_UPLOAD_CAPABILITIES,
      default_max_rows: 30_000,
      trial_balance_max_rows: 40_000,
      row_limits: DEFAULT_UPLOAD_CAPABILITIES.row_limits.map(r =>
        r.tool === 'trial_balance' ? { ...r, max_rows: 40_000 } : r.max_rows === 25_000 ? { ...r, max_rows: 30_000 } : r,
      ),
    }
    setUploadCapabilities(changed)
    expect(rowLimitLabel('revenue_testing')).toBe('30,000 rows')
    expect(uploadLimitsSummary()).toContain('up to 40,000 rows, counted across the sheets you select')
    expect(uploadLimitsSummary()).toContain('30,000 for every other tool')
  })
})
