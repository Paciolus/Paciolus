/**
 * Sprint 981 (Sprint 949 finding): the Balance Sheet, Income Statement and Cash Flow
 * tables sit on a theme-aware card (`bg-surface-card`) but used fixed dark-theme text
 * colours (oatmeal-100/200/300 on oatmeal), so on the light theme the text was
 * near-invisible and subtotals faint. They now use the theme's content tokens, and
 * each amount cell carries exactly one text colour (a negative line item had two).
 */
import { render } from '@testing-library/react'
import { CashFlowTable } from '@/components/financialStatements/CashFlowTable'
import { StatementTable } from '@/components/financialStatements/StatementTable'
import type { CashFlowStatement, StatementLineItem } from '@/components/financialStatements/types'

const FIXED_DARK_TEXT = /\btext-oatmeal-(?:[1-6]00)\b/
const TEXT_COLOR = /^text-(?:content-[a-z]+|theme-error-text|clay-\d+|oatmeal-\d+|sage-\d+|transparent)$/

function textColors(el: Element): string[] {
  return Array.from(el.classList).filter(c => TEXT_COLOR.test(c))
}

const items: StatementLineItem[] = [
  { label: 'Current Assets', amount: 0, indentLevel: 0, isSubtotal: false, isTotal: false, leadSheetRef: '' },
  { label: 'Cash', amount: 1000, indentLevel: 1, isSubtotal: false, isTotal: false, leadSheetRef: 'A' },
  { label: 'Allowance', amount: -200, indentLevel: 1, isSubtotal: false, isTotal: false, leadSheetRef: 'B' },
  { label: 'Total Current Assets', amount: 800, indentLevel: 1, isSubtotal: true, isTotal: false, leadSheetRef: '' },
  { label: 'TOTAL ASSETS', amount: 800, indentLevel: 0, isSubtotal: false, isTotal: true, leadSheetRef: '' },
]

const section = (label: string, amount: number) => ({
  label, subtotal: amount, items: [{ label: `${label} item`, amount, source: 'A', indentLevel: 1 }],
})

const cashFlow: CashFlowStatement = {
  operating: section('Cash Flows from Operating Activities', 500),
  investing: section('Cash Flows from Investing Activities', -300),
  financing: section('Cash Flows from Financing Activities', 0),
  netChange: 200, beginningCash: 100, endingCash: 300,
  isReconciled: false, reconciliationDifference: 5, hasPriorPeriod: true,
  notes: ['A note'],
}

describe('financial statement tables follow the theme', () => {
  it('the statement table uses no fixed dark-theme text colour', () => {
    const { container } = render(<StatementTable items={items} />)
    container.querySelectorAll('*').forEach(el => expect(el.className).not.toMatch(FIXED_DARK_TEXT))
  })

  it('the cash flow table uses no fixed dark-theme text colour', () => {
    const { container } = render(<CashFlowTable cashFlow={cashFlow} />)
    container.querySelectorAll('*').forEach(el => expect(el.className).not.toMatch(FIXED_DARK_TEXT))
  })

  it('every amount cell has exactly one text colour, and a negative one reads as an error', () => {
    const { container } = render(<StatementTable items={items} />)
    const amountCells = Array.from(container.querySelectorAll('tbody td.font-mono'))
    expect(amountCells).toHaveLength(items.length)
    amountCells.forEach(td => expect(textColors(td)).toHaveLength(1))
    const negative = amountCells[2]
    expect(textColors(negative)).toEqual(['text-theme-error-text'])
    expect(textColors(amountCells[1])).toEqual(['text-content-secondary'])
    expect(textColors(amountCells[4])).toEqual(['text-content-primary'])
  })
})
