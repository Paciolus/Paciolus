/**
 * Sprint 904 (AE-3): the six tools promoted in Sprint 689b–g export CSV only —
 * no PDF memo — so they are labelled Beta wherever they are listed.
 */
import { BETA_TOOL_LABEL, isBetaTool, TOOL_LEDGER } from '@/content/tool-ledger'

const CSV_ONLY = [
  'sod_checker',
  'intercompany_elimination',
  'w2_reconciliation',
  'form_1099',
  'book_to_tax',
  'cash_flow_projector',
]

describe('Beta tools', () => {
  it('are exactly the CSV-only tools', () => {
    expect(TOOL_LEDGER.filter(t => t.beta).map(t => t.id).sort()).toEqual([...CSV_ONLY].sort())
  })

  it('carry the label that says what they lack', () => {
    expect(BETA_TOOL_LABEL).toBe('Beta — CSV export, no memo')
    expect(isBetaTool('sod_checker')).toBe(true)
    expect(isBetaTool('journal_entry_testing')).toBe(false)
  })
})
