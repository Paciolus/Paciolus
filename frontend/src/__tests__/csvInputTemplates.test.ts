/**
 * Sprint 942 guard: the CSV input templates are read cleanly by the browser parsers.
 *
 * SoD, Intercompany, W-2/W-3 and 1099 parse their uploads in the browser with
 * CSV-only parsers. Their templates are defined once, in the backend
 * (`backend/shared/input_templates.py`, served at `GET /templates/{slug}.csv`);
 * `scripts/generate_csv_template_fixture.py` writes each template's headers and
 * example rows to `fixtures/csv-input-templates.json`, and the backend test fails
 * if that fixture is stale.
 *
 * Here every template, filled with its example rows, goes through the tool's real
 * parser: every row is read, every example value lands in the field the template
 * says it fills, a required column's absence is refused, and an optional column is
 * actually read (renaming its header changes the result). A parser change that
 * stops recognising a template header fails here.
 */

import { parsePaymentsCsv, parseVendorsCsv } from '@/components/form1099/parseCsv'
import { parseIntercompanyCsv } from '@/components/intercompany/parseCsv'
import { parseRolesCsv, parseUsersCsv } from '@/components/sod/parseCsv'
import { parseForm941Csv, parsePayrollCsv, parseW2DraftsCsv } from '@/components/w2Reconciliation/parseCsv'
import fixture from './fixtures/csv-input-templates.json'

type Row = Record<string, unknown>

interface FixtureColumn {
  header: string
  field: string
  kind: string
  required: boolean
}

interface FixtureTemplate {
  slug: string
  tool: string
  parser: string
  headers: string[]
  columns: FixtureColumn[]
  csv: string
  rowCount: number
}

/** Each parser, returning one flat record per CSV row. */
const PARSERS: Record<string, (text: string) => Row[]> = {
  'components/sod/parseCsv#parseUsersCsv': text => parseUsersCsv(text).assignments as unknown as Row[],
  'components/sod/parseCsv#parseRolesCsv': text => parseRolesCsv(text).permissions as unknown as Row[],
  'components/intercompany/parseCsv#parseIntercompanyCsv': text =>
    parseIntercompanyCsv(text).entities.flatMap(entity =>
      entity.accounts.map(account => ({
        entity_id: entity.entity_id,
        entity_name: entity.entity_name,
        ...account,
      })),
    ),
  'components/w2Reconciliation/parseCsv#parsePayrollCsv': text => parsePayrollCsv(text) as unknown as Row[],
  'components/w2Reconciliation/parseCsv#parseW2DraftsCsv': text => parseW2DraftsCsv(text) as unknown as Row[],
  'components/w2Reconciliation/parseCsv#parseForm941Csv': text => parseForm941Csv(text) as unknown as Row[],
  'components/form1099/parseCsv#parseVendorsCsv': text => parseVendorsCsv(text) as unknown as Row[],
  'components/form1099/parseCsv#parsePaymentsCsv': text => parsePaymentsCsv(text) as unknown as Row[],
}

const templates = (fixture as { templates: FixtureTemplate[] }).templates

/** RFC 4180 enough for the fixture (quoted fields, no embedded newlines). */
function splitLine(line: string): string[] {
  const out: string[] = []
  let current = ''
  let quoted = false
  for (let i = 0; i < line.length; i++) {
    const ch = line[i]
    if (quoted) {
      if (ch === '"' && line[i + 1] === '"') {
        current += '"'
        i++
      } else if (ch === '"') {
        quoted = false
      } else {
        current += ch
      }
    } else if (ch === '"') {
      quoted = true
    } else if (ch === ',') {
      out.push(current)
      current = ''
    } else {
      current += ch
    }
  }
  out.push(current)
  return out
}

function cells(csv: string): string[][] {
  return csv
    .split(/\r?\n/)
    .filter(line => line.length > 0)
    .map(splitLine)
}

function asText(value: unknown): string {
  if (value === null || value === undefined) return ''
  if (Array.isArray(value)) return value.join('|')
  return String(value)
}

function withHeaderRenamed(csv: string, index: number): string {
  const lines = csv.split(/\r?\n/)
  const header = splitLine(lines[0] ?? '')
  header[index] = `not_a_template_column_${index}`
  lines[0] = header.join(',')
  return lines.join('\n')
}

describe('CSV input templates (Sprint 942)', () => {
  it('the fixture covers every browser-parsed tool, and every parser is wired', () => {
    expect(new Set(templates.map(t => t.tool))).toEqual(
      new Set(['sod_checker', 'intercompany_elimination', 'w2_reconciliation', 'form_1099']),
    )
    for (const t of templates) {
      expect(Object.keys(PARSERS)).toContain(t.parser)
    }
    expect(new Set(templates.map(t => t.parser))).toEqual(new Set(Object.keys(PARSERS)))
  })

  describe.each(templates.map(t => [t.slug, t] as const))('%s', (_slug, template) => {
    const parse = PARSERS[template.parser]!
    const table = cells(template.csv)

    it('the CSV header is the template header', () => {
      expect(table[0]).toEqual(template.headers)
      expect(template.columns.map(c => c.header)).toEqual(template.headers)
    })

    it('reads every example row, each value into the field the template names', () => {
      const records = parse(template.csv)
      expect(records).toHaveLength(template.rowCount)
      const dataRows = table.slice(1)
      expect(dataRows).toHaveLength(template.rowCount)
      dataRows.forEach((row, i) => {
        template.columns.forEach((column, c) => {
          const cell = row[c] ?? ''
          if (cell === '') return
          expect({ row: i + 2, column: column.header, value: asText(records[i]?.[column.field]) }).toEqual({
            row: i + 2,
            column: column.header,
            value: cell,
          })
        })
      })
    })

    it.each(template.columns.map((column, index) => [column.header, column, index] as const))(
      'column %s is recognised by the parser',
      (_header, column, index) => {
        const renamed = withHeaderRenamed(template.csv, index)
        if (column.required) {
          // A required column the parser cannot find is refused.
          expect(() => parse(renamed)).toThrow()
        } else {
          // An optional column is really read: without it, the result changes.
          expect(parse(renamed)).not.toEqual(parse(template.csv))
        }
      },
    )
  })
})
