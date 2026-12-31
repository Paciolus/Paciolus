/**
 * Worked examples for the financial statement builder.
 *
 * The backend suite `backend/tests/test_statement_worked_examples.py` runs the same
 * examples against `FinancialStatementBuilder`, so the page's own builder and
 * the exported statements cannot drift. Every expected figure is fixed by hand
 * from the example's bookkeeping, never computed from the builder's output.
 */
import { renderHook } from '@testing-library/react'
import { useStatementBuilder, UNCLOSED_EARNINGS_LABEL } from '@/components/financialStatements/useStatementBuilder'
import type { LeadSheetGrouping, LeadSheetSummary, LeadSheetAccount } from '@/types/leadSheet'

// Exact statement wording under review — the backend suite asserts the same string.
const EARNINGS_LABEL = 'Current-Period Earnings (Not Yet Closed)'

type Row = [letter: string, account: string, debit: number, credit: number]

/** Lead sheet grouping from (letter, account, debit, credit) rows; must balance. */
function makeGrouping(rows: Row[]): LeadSheetGrouping {
  const byLetter = new Map<string, LeadSheetSummary>()
  for (const [letter, account, debit, credit] of rows) {
    const summary = byLetter.get(letter) ?? {
      lead_sheet: letter as LeadSheetSummary['lead_sheet'],
      lead_sheet_name: letter,
      category: '',
      accounts: [] as LeadSheetAccount[],
      total_debit: 0,
      total_credit: 0,
      net_balance: 0,
      account_count: 0,
    }
    summary.accounts.push({
      account,
      debit,
      credit,
      confidence: 1,
      lead_sheet: letter as LeadSheetAccount['lead_sheet'],
      lead_sheet_name: letter,
      match_reason: 'worked example',
    })
    summary.total_debit += debit
    summary.total_credit += credit
    summary.net_balance = summary.total_debit - summary.total_credit
    summary.account_count += 1
    byLetter.set(letter, summary)
  }
  const debits = rows.reduce((sum, r) => sum + r[2], 0)
  const credits = rows.reduce((sum, r) => sum + r[3], 0)
  if (Math.abs(debits - credits) >= 0.005) throw new Error('worked example must be a balanced trial balance')
  const summaries = [...byLetter.keys()].sort().map(letter => byLetter.get(letter)!)
  return {
    summaries,
    unclassified_count: 0,
    unclassified_accounts: [],
    total_accounts: rows.length,
  }
}

function build(current: Row[], prior?: Row[]) {
  const currentGrouping = makeGrouping(current)
  const priorGrouping = prior ? makeGrouping(prior) : undefined
  return renderHook(() => useStatementBuilder(currentGrouping, priorGrouping)).result.current
}

// ===========================================================================
// TQ-01 — equity leaves out the period's earnings
// ===========================================================================

// Cash 900 Dr; Expenses 300 Dr; Accounts payable 300 Cr; Opening equity 500 Cr; Revenue 400 Cr.
const PROFIT_TB: Row[] = [
  ['A', 'Cash', 900, 0],
  ['N', 'Operating Expenses', 300, 0],
  ['G', 'Accounts Payable', 0, 300],
  ['K', 'Opening Equity', 0, 500],
  ['L', 'Revenue', 0, 400],
]

// Cash 700 Dr; Expenses 300 Dr; Accounts payable 300 Cr; Opening equity 500 Cr; Revenue 200 Cr.
const LOSS_TB: Row[] = [
  ['A', 'Cash', 700, 0],
  ['N', 'Operating Expenses', 300, 0],
  ['G', 'Accounts Payable', 0, 300],
  ['K', 'Opening Equity', 0, 500],
  ['L', 'Revenue', 0, 200],
]

describe('worked examples — TQ-01 pre-closing equity', () => {
  it('uses the reviewed wording for the earnings line', () => {
    expect(UNCLOSED_EARNINGS_LABEL).toBe(EARNINGS_LABEL)
  })

  it('profit: equity includes the period result and the statement balances', () => {
    const { totals, balanceSheet } = build(PROFIT_TB)

    expect(totals.netIncome).toBe(100)
    expect(totals.totalEquity).toBe(600)
    expect(totals.totalLiabilities + totals.totalEquity).toBe(900)
    expect(totals.balanceDifference).toBe(0)
    expect(totals.isBalanced).toBe(true)

    const labels = balanceSheet.map(i => i.label)
    const earnings = balanceSheet.find(i => i.label === EARNINGS_LABEL)
    expect(earnings?.amount).toBe(100)
    expect(earnings?.leadSheetRef).toBe('')
    expect(earnings?.indentLevel).toBe(1)
    expect(balanceSheet.find(i => i.label === "Stockholders' Equity")?.amount).toBe(500)
    expect(balanceSheet.find(i => i.label === 'TOTAL LIABILITIES & EQUITY')?.amount).toBe(900)
    expect(labels.indexOf("Stockholders' Equity") + 1).toBe(labels.indexOf(EARNINGS_LABEL))
    expect(labels.indexOf(EARNINGS_LABEL) + 1).toBe(labels.indexOf('TOTAL LIABILITIES & EQUITY'))
  })

  it('loss: equity includes the period result and the statement balances', () => {
    const { totals, balanceSheet } = build(LOSS_TB)

    expect(totals.netIncome).toBe(-100)
    expect(totals.totalEquity).toBe(400)
    expect(totals.totalLiabilities + totals.totalEquity).toBe(700)
    expect(totals.balanceDifference).toBe(0)
    expect(totals.isBalanced).toBe(true)
    expect(balanceSheet.find(i => i.label === EARNINGS_LABEL)?.amount).toBe(-100)
  })

  it('closed books: no earnings line', () => {
    const { totals, balanceSheet } = build([
      ['A', 'Cash', 900, 0],
      ['G', 'Accounts Payable', 0, 300],
      ['K', 'Opening Equity', 0, 600],
    ])
    expect(balanceSheet.some(i => i.label === EARNINGS_LABEL)).toBe(false)
    expect(totals.totalEquity).toBe(600)
    expect(totals.isBalanced).toBe(true)
  })
})

// ===========================================================================
// TQ-02 — unclosed income creates a financing cash flow that didn't happen
// ===========================================================================

// Opening: cash 100, equity 100.
const OPENING_100: Row[] = [
  ['A', 'Cash', 100, 0],
  ['K', "Owner's Capital", 0, 100],
]
// In the period, services are sold for 50 cash. Revenue is not yet closed.
const SOLD_SERVICES_FOR_50: Row[] = [
  ['A', 'Cash', 150, 0],
  ['K', "Owner's Capital", 0, 100],
  ['L', 'Service Revenue', 0, 50],
]

describe('worked examples — TQ-02 unclosed income in the cash flow', () => {
  it('a cash sale is operating and nothing is financing', () => {
    const { cashFlow } = build(SOLD_SERVICES_FOR_50, OPENING_100)

    expect(cashFlow.operating.subtotal).toBe(50)
    expect(cashFlow.investing.subtotal).toBe(0)
    expect(cashFlow.financing.subtotal).toBe(0)
    expect(cashFlow.financing.items).toEqual([])
    expect(cashFlow.netChange).toBe(50)
    expect(cashFlow.beginningCash).toBe(100)
    expect(cashFlow.endingCash).toBe(150)
    expect(cashFlow.reconciliationDifference).toBe(0)
    expect(cashFlow.isReconciled).toBe(true)
  })

  it('prior-year earnings closed into equity are not financing', () => {
    // Prior year-end TB, pre-closing: equity accounts 70 + revenue 30 open.
    // Closing moved the 30 into equity, so this year's equity accounts hold 100.
    const { cashFlow } = build(SOLD_SERVICES_FOR_50, [
      ['A', 'Cash', 100, 0],
      ['K', "Owner's Capital", 0, 70],
      ['L', 'Service Revenue', 0, 30],
    ])

    expect(cashFlow.operating.subtotal).toBe(50)
    expect(cashFlow.financing.subtotal).toBe(0)
    expect(cashFlow.netChange).toBe(50)
    expect(cashFlow.endingCash).toBe(150)
    expect(cashFlow.isReconciled).toBe(true)
  })

  it('a real owner distribution is still financing', () => {
    const { cashFlow } = build(
      [
        ['A', 'Cash', 130, 0],
        ['K', "Owner's Capital", 0, 100],
        ['K', 'Owner Distributions', 20, 0],
        ['L', 'Service Revenue', 0, 50],
      ],
      OPENING_100,
    )

    expect(cashFlow.operating.subtotal).toBe(50)
    expect(cashFlow.financing.subtotal).toBe(-20)
    expect(cashFlow.financing.items.map(i => [i.label, i.amount])).toEqual([
      ['Equity Changes (excl. Retained Earnings)', -20],
    ])
    expect(cashFlow.netChange).toBe(30)
    expect(cashFlow.endingCash).toBe(130)
    expect(cashFlow.reconciliationDifference).toBe(0)
    expect(cashFlow.isReconciled).toBe(true)
  })
})

// ===========================================================================
// TQ-03 — depreciation is shown as cash from investing
// ===========================================================================

const PURCHASES_LABEL = 'Purchases of Property, Plant & Equipment'
const NOT_SEPARABLE_LABEL =
  'Net Change in Property, Plant & Equipment (Purchases and Disposals Not Separable)'

// Opening: cash 100, gross fixed assets 100, accumulated depreciation 20, equity 180.
const FIXED_ASSET_OPENING: Row[] = [
  ['A', 'Cash', 100, 0],
  ['E', 'Equipment', 100, 0],
  ['E', 'Accumulated Depreciation', 0, 20],
  ['K', "Owner's Capital", 0, 180],
]
// In the period, depreciation of 10 and nothing else.
const DEPRECIATION_ONLY: Row[] = [
  ['A', 'Cash', 100, 0],
  ['E', 'Equipment', 100, 0],
  ['E', 'Accumulated Depreciation', 0, 30],
  ['K', "Owner's Capital", 0, 180],
  ['N', 'Depreciation Expense', 10, 0],
]
// Same, plus a cash purchase of fixed assets for 20.
const DEPRECIATION_AND_PURCHASE: Row[] = [
  ['A', 'Cash', 80, 0],
  ['E', 'Equipment', 120, 0],
  ['E', 'Accumulated Depreciation', 0, 30],
  ['K', "Owner's Capital", 0, 180],
  ['N', 'Depreciation Expense', 10, 0],
]

describe('worked examples — TQ-03 depreciation is not investing cash', () => {
  it('depreciation alone moves no cash', () => {
    const { cashFlow } = build(DEPRECIATION_ONLY, FIXED_ASSET_OPENING)

    expect(cashFlow.operating.items.filter(i => i.label === 'Depreciation & Amortization').map(i => i.amount)).toEqual([10])
    expect(cashFlow.operating.subtotal).toBe(0)
    expect(cashFlow.investing.subtotal).toBe(0)
    expect(cashFlow.investing.items).toEqual([])
    expect(cashFlow.financing.subtotal).toBe(0)
    expect(cashFlow.netChange).toBe(0)
    expect(cashFlow.endingCash).toBe(100)
    expect(cashFlow.reconciliationDifference).toBe(0)
    expect(cashFlow.isReconciled).toBe(true)
  })

  it('a cash purchase is the only investing flow', () => {
    const { cashFlow } = build(DEPRECIATION_AND_PURCHASE, FIXED_ASSET_OPENING)

    expect(cashFlow.operating.subtotal).toBe(0)
    expect(cashFlow.investing.items.map(i => [i.label, i.amount])).toEqual([[PURCHASES_LABEL, -20]])
    expect(cashFlow.investing.subtotal).toBe(-20)
    expect(cashFlow.financing.subtotal).toBe(0)
    expect(cashFlow.netChange).toBe(-20)
    expect(cashFlow.endingCash).toBe(80)
    expect(cashFlow.reconciliationDifference).toBe(0)
    expect(cashFlow.isReconciled).toBe(true)
  })

  it('a disposal is reported as a limitation, not a capital expenditure', () => {
    // Equipment costing 30 with 15 accumulated depreciation is sold for 15 cash
    // (no gain or loss); depreciation of 10 is charged. Gross PPE 100 -> 70,
    // accumulated depreciation 20 + 10 - 15 = 15. Cash 100 + 15 = 115.
    const { cashFlow } = build(
      [
        ['A', 'Cash', 115, 0],
        ['E', 'Equipment', 70, 0],
        ['E', 'Accumulated Depreciation', 0, 15],
        ['K', "Owner's Capital", 0, 180],
        ['N', 'Depreciation Expense', 10, 0],
      ],
      FIXED_ASSET_OPENING,
    )

    expect(cashFlow.investing.items.map(i => [i.label, i.amount])).toEqual([[NOT_SEPARABLE_LABEL, 15]])
    expect(cashFlow.notes.some(n => n.includes('cannot be told apart'))).toBe(true)
    expect(cashFlow.operating.subtotal).toBe(0)
    expect(cashFlow.netChange).toBe(15)
    expect(cashFlow.endingCash).toBe(115)
    expect(cashFlow.isReconciled).toBe(true)
  })

  it('no line is labelled capital expenditures', () => {
    for (const current of [DEPRECIATION_ONLY, DEPRECIATION_AND_PURCHASE]) {
      const { cashFlow } = build(current, FIXED_ASSET_OPENING)
      expect(cashFlow.investing.items.some(i => i.label.includes('Capital Expenditures'))).toBe(false)
    }
  })
})

// Net income 200 - 40 - 20 - 90 = 50. Non-cash depreciation 40 (in cost of sales) + 20 = 60. Accounts
// payable +3, deferred tax asset -3 and deferred tax liability +6 are operating: 50 + 60 + 3 + 3 + 6 = 122.
// Short-term investments bought for 25. Credit line +20, current portion of debt +3, long-term debt -10;
// dividends of 12 declared, of which 2 more is still owed: 20 + 3 - 10 - 12 + 2 = 3. Cash 100 + 122 - 25 + 3 = 200.
const SECTIONS_OPENING: Row[] = [
  ['A', 'Cash', 100, 0],
  ['D', 'Prepaid Insurance', 5, 0],
  ['E', 'Equipment', 300, 0],
  ['E', 'Accumulated Depreciation', 0, 60],
  ['F', 'Deferred Tax Asset', 8, 0],
  ['G', 'Accounts Payable', 0, 9],
  ['H', 'Line of Credit', 0, 10],
  ['H', 'Dividends Payable', 0, 4],
  ['H', 'Current Portion of Long-Term Debt', 0, 5],
  ['I', 'Long-Term Debt', 0, 50],
  ['J', 'Deferred Tax Liability', 0, 10],
  ['K', 'Common Stock', 0, 265],
]
const SECTIONS_CLOSING: Row[] = [
  ['A', 'Cash', 200, 0],
  ['D', 'Prepaid Insurance', 5, 0],
  ['D', 'Short-term Investments', 25, 0],
  ['E', 'Equipment', 300, 0],
  ['E', 'Accumulated Depreciation', 0, 120],
  ['F', 'Deferred Tax Asset', 5, 0],
  ['G', 'Accounts Payable', 0, 12],
  ['H', 'Line of Credit', 0, 30],
  ['H', 'Dividends Payable', 0, 6],
  ['H', 'Current Portion of Long-Term Debt', 0, 8],
  ['I', 'Long-Term Debt', 0, 40],
  ['J', 'Deferred Tax Liability', 0, 16],
  ['K', 'Common Stock', 0, 265],
  ['K', 'Dividends Declared', 12, 0],
  ['L', 'Sales', 0, 200],
  ['M', 'Depreciation - Factory', 40, 0],
  ['N', 'Depreciation - Office', 20, 0],
  ['N', 'Salaries', 90, 0],
]

describe('worked examples: each change is in the section ASC 230 puts it in', () => {
  it('borrowings are financing, deferred taxes operating and short-term investments investing', () => {
    const { cashFlow, totals } = build(SECTIONS_CLOSING, SECTIONS_OPENING)

    expect(totals.isBalanced).toBe(true)
    expect(cashFlow.operating.items.map(i => [i.label, i.amount])).toEqual([['Net Income', 50], ['Depreciation & Amortization', 60], ['Change in Accounts Payable', 3], ['Change in Deferred Tax Assets', 3], ['Change in Other Long-Term Liabilities', 6]])
    expect(cashFlow.investing.items.map(i => [i.label, i.amount])).toEqual([['Change in Short-Term Investments', -25]])
    expect(cashFlow.financing.items.map(i => [i.label, i.amount])).toEqual([['Change in Long-Term Debt', -10], ['Change in Short-Term Debt', 23], ['Change in Dividends Payable', 2], ['Equity Changes (excl. Retained Earnings)', -12]])
    expect([cashFlow.operating.subtotal, cashFlow.investing.subtotal, cashFlow.financing.subtotal]).toEqual([122, -25, 3])
    expect(cashFlow.netChange).toBe(100)
    expect(cashFlow.isReconciled).toBe(true)
  })
})

// ===========================================================================
// Loans made to others, impairments and write-downs in the cash flow statement
// ===========================================================================

describe('worked examples — loans to others and write-downs', () => {
  const cashFlow = (current: Row[], prior: Row[]) => {
    const { cashFlow: cf } = build(current, prior)
    expect(cf.isReconciled).toBe(true)
    const lines = (items: { label: string; amount: number }[]) => Object.fromEntries(items.map(i => [i.label, i.amount]))
    return { cf, operating: lines(cf.operating.items), investing: lines(cf.investing.items) }
  }

  // In the period: 400 of revenue received, 80 of equipment bought, 50 lent to an officer, depreciation 30 and
  // a goodwill impairment of 120. Cash 100 + 400 - 80 - 50 = 370. Net income 400 - 30 - 120 = 250.
  const BEFORE_IMPAIRMENT: Row[] = [
    ['A', 'Cash', 100, 0],
    ['E', 'Equipment', 300, 0],
    ['E', 'Accumulated Depreciation', 0, 60],
    ['F', 'Goodwill', 500, 0],
    ['K', 'Common Stock', 0, 840],
  ]
  const impaired = (charge: string, goodwill: Row[]): Row[] => [
    ['A', 'Cash', 370, 0],
    ['B', 'Loan Receivable - Officer', 50, 0],
    ['E', 'Equipment', 380, 0],
    ['E', 'Accumulated Depreciation', 0, 90],
    ...goodwill,
    ['K', 'Common Stock', 0, 840],
    ['L', 'Service Revenue', 0, 400],
    ['N', 'Depreciation Expense', 30, 0],
    ['N', charge, 120, 0],
  ]
  const DIRECT: Row[] = [['F', 'Goodwill', 380, 0]]
  const THROUGH_ACCUMULATED: Row[] = [['F', 'Goodwill', 500, 0], ['F', 'Accumulated Impairment - Goodwill', 0, 120]]

  it.each([
    ['Goodwill Impairment', DIRECT],
    ['Goodwill Impairment', THROUGH_ACCUMULATED],
    ['Impairment Loss', DIRECT],
  ])('%s is added back and is not an investing receipt', (charge, goodwill) => {
    const { cf, operating, investing } = cashFlow(impaired(charge, goodwill), BEFORE_IMPAIRMENT)
    expect(operating).toEqual({ 'Net Income': 250, 'Depreciation & Amortization': 30, 'Impairments & Write-Downs': 120 })
    expect(investing).toEqual({ 'Purchases of Property, Plant & Equipment': -80, 'Change in Loans to Others': -50 })
    expect(cf.netChange).toBe(270)
  })

  // Equipment 300 + 80 bought; an impairment of 40; depreciation 30. Cash 100 - 80 = 20.
  it.each([
    ['the asset', 340, 90],
    ['the accumulated account', 380, 130],
  ])('an equipment impairment credited to %s leaves purchases at cost', (_where, cost, accumulated) => {
    const { operating, investing } = cashFlow(
      [
        ['A', 'Cash', 20, 0],
        ['E', 'Equipment', cost, 0],
        ['E', 'Accumulated Depreciation', 0, accumulated],
        ['F', 'Goodwill', 500, 0],
        ['K', 'Common Stock', 0, 840],
        ['N', 'Depreciation Expense', 30, 0],
        ['N', 'Impairment of Equipment', 40, 0],
      ],
      BEFORE_IMPAIRMENT,
    )
    expect(operating['Impairments & Write-Downs']).toBe(40)
    expect(investing).toEqual({ 'Purchases of Property, Plant & Equipment': -80 })
  })

  it('an inventory write-down is not a sale of inventory', () => {
    // 90 of inventory bought and 40 written down: 200 + 90 - 40 = 250.
    const { operating, investing } = cashFlow(
      [['A', 'Cash', 10, 0], ['C', 'Inventory', 250, 0], ['K', 'Common Stock', 0, 300], ['M', 'Inventory Write-down', 40, 0]],
      [['A', 'Cash', 100, 0], ['C', 'Inventory', 200, 0], ['K', 'Common Stock', 0, 300]],
    )
    expect(operating).toEqual({ 'Net Income': -40, 'Impairments & Write-Downs': 40, 'Change in Inventory': -90 })
    expect(investing).toEqual({})
  })

  it('only principal collected on loans is an investing receipt', () => {
    // Loans 200: 50 collected, 20 written off against the allowance. The allowance is 10 + 30 - 20 = 20.
    const { cf, investing } = cashFlow(
      [
        ['A', 'Cash', 150, 0],
        ['B', 'Loans Receivable', 130, 0],
        ['B', 'Allowance for Loan Losses', 0, 20],
        ['K', 'Common Stock', 0, 290],
        ['N', 'Provision for Loan Losses', 30, 0],
      ],
      [
        ['A', 'Cash', 100, 0],
        ['B', 'Loans Receivable', 200, 0],
        ['B', 'Allowance for Loan Losses', 0, 10],
        ['K', 'Common Stock', 0, 290],
      ],
    )
    expect(cf.operating.subtotal).toBe(0)
    expect(investing).toEqual({ 'Change in Loans to Others': 50 })
  })

  it('trade and employee receivables stay in operating activities', () => {
    // Trade 20, employees 10, loan interest 5 and notes 15 = 50 of revenue not yet received.
    const { cf, operating, investing } = cashFlow(
      [
        ['A', 'Cash', 100, 0],
        ['B', 'Accounts Receivable', 20, 0],
        ['B', 'Employee Receivables', 10, 0],
        ['B', 'Loan Interest Receivable', 5, 0],
        ['B', 'Notes Receivable', 15, 0],
        ['K', 'Common Stock', 0, 100],
        ['L', 'Service Revenue', 0, 50],
      ],
      [['A', 'Cash', 100, 0], ['K', 'Common Stock', 0, 100]],
    )
    expect(operating).toEqual({ 'Net Income': 50, 'Change in Accounts Receivable': -50 })
    expect(investing).toEqual({})
    expect(cf.notes.some(n => n.startsWith('Notes receivable are shown in operating activities'))).toBe(true)
  })

  it('a receivable written off has no separate add-back', () => {
    // Receivables 100 less 30 written off: the fall in receivables already offsets the charge.
    const { operating } = cashFlow(
      [['A', 'Cash', 100, 0], ['B', 'Accounts Receivable', 70, 0], ['K', 'Common Stock', 0, 200], ['N', 'Bad Debt Write-off', 30, 0]],
      [['A', 'Cash', 100, 0], ['B', 'Accounts Receivable', 100, 0], ['K', 'Common Stock', 0, 200]],
    )
    expect(operating).toEqual({ 'Net Income': -30, 'Change in Accounts Receivable': 30 })
  })
})
