/**
 * The browser's export compaction gives exactly what the Python encoder
 * gives (golden cases written by scripts/generate_export_specs_ts.py), and leaves
 * routes without a spec alone.
 */
import golden from '@/__tests__/fixtures/exportCompaction.golden.json'
import { compactExportBody, compactRequest } from '@/utils/exportCompaction'
import { EXPORT_SPECS, type ExportSpecNode } from '@/utils/exportSpecs.generated'

interface GoldenCase {
  route: string
  body: Record<string, unknown>
  compact: Record<string, unknown>
}

describe('compactExportBody', () => {
  it.each((golden as GoldenCase[]).map(c => [c.route, c] as const))('%s matches the Python encoder', (_route, c) => {
    expect(compactExportBody(c.route, c.body)).toEqual(c.compact)
    // Same bytes on the wire too (key order included).
    expect(JSON.stringify(compactRequest(c.body, EXPORT_SPECS[c.route] as ExportSpecNode))).toBe(JSON.stringify(c.compact))
  })

  it('sends a route without a spec as it is', () => {
    const body = { filename: 'x', items: [{ a: 1 }] }
    expect(compactExportBody('/export/csv/sampling-selection', body)).toBe(body)
  })

  it.each(Object.keys(EXPORT_SPECS))('%s keeps the notes on how the files were read', route => {
    const quality = { data_quality: { detected_issues: ['a note'], reading_notes: ['a note'] } }
    const detection = { bank_column_detection: { detection_notes: ['a note'] } }
    expect(compactExportBody(route, { ...quality, ...detection })).toMatchObject({ ...quality, ...detection })
  })

  it('does not change the body it was given', () => {
    const c = (golden as GoldenCase[])[0]
    const before = JSON.stringify(c.body)
    compactExportBody(c.route, c.body)
    expect(JSON.stringify(c.body)).toBe(before)
  })

  it('treats inherited names as absent fields', () => {
    const spec: ExportSpecNode = { fields: { rows: { rows: { a: true }, other: false } }, other: false }
    const out = compactRequest({ rows: [{ a: 1 }, { a: 2, constructor: 'x' }] }, spec)
    expect(out.rows).toEqual({ n: 2, c: { a: [1, 2] } })
  })
})
