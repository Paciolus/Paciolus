import { useMemo } from 'react'
import type { LeadSheetAccount, LeadSheetGrouping, LeadSheetSummary } from '@/types/leadSheet'
import type {
  StatementLineItem,
  CashFlowLineItem,
  CashFlowStatement,
  StatementTotals,
  MappingTraceEntry,
  MappingTraceAccount,
} from './types'

function getBalance(summaries: LeadSheetSummary[], letter: string): number {
  const summary = summaries.find(s => s.lead_sheet === letter)
  return summary?.net_balance ?? 0
}

/** Label of the balance-sheet equity line for a pre-closing TB's period result. */
export const UNCLOSED_EARNINGS_LABEL = 'Current-Period Earnings (Not Yet Closed)'

const BALANCE_TOLERANCE = 0.01
const PREPAID_LABEL = 'Prepaid Expenses & Other Current Assets'

/** The same sentence as the exported statements (financial_statement_builder.py). */
export const NO_PRIOR_PERIOD_NOTE =
  'Prior period required for working capital changes, investing and financing cash flows and the net change in ' +
  'cash. No prior-period trial balance was provided, so these are not computed.'

/**
 * Current-period earnings still open on the TB, i.e. not yet closed into equity.
 *
 * Mirrors the backend's shared rule (`ratio_engine.unclosed_earnings_adjustment`),
 * which the ratios, the Key Metrics disclosure and the exported statements use:
 * none when income-statement balances net to zero; none when the equity accounts
 * already balance the sheet without them (earnings already closed); otherwise the
 * period's net income. On a TB whose debits equal its credits, assets less
 * liabilities less the equity accounts equals open net income exactly, so a
 * balanced pre-closing TB balances once this line is added.
 */
export function unclosedEarnings(
  totalAssets: number,
  totalLiabilities: number,
  equityAccounts: number,
  netIncome: number,
): number {
  if (netIncome === 0) return 0
  const gapWithoutEarnings = totalAssets - totalLiabilities - equityAccounts
  if (Math.abs(gapWithoutEarnings) < BALANCE_TOLERANCE) return 0
  return netIncome
}

function buildStatements(grouping: LeadSheetGrouping): {
  balanceSheet: StatementLineItem[]
  incomeStatement: StatementLineItem[]
  totals: StatementTotals
} {
  const s = grouping.summaries
  const bal = (letter: string) => getBalance(s, letter)

  // --- Balance Sheet ---
  const balanceSheet: StatementLineItem[] = []

  // ASSETS
  balanceSheet.push({ label: 'ASSETS', amount: 0, indentLevel: 0, isSubtotal: false, isTotal: false, leadSheetRef: '' })

  balanceSheet.push({ label: 'Current Assets', amount: 0, indentLevel: 0, isSubtotal: false, isTotal: false, leadSheetRef: '' })
  const cash = bal('A')
  const receivables = bal('B')
  const inventory = bal('C')
  const prepaid = bal('D')
  balanceSheet.push({ label: 'Cash and Cash Equivalents', amount: cash, indentLevel: 1, isSubtotal: false, isTotal: false, leadSheetRef: 'A' })
  balanceSheet.push({ label: 'Receivables', amount: receivables, indentLevel: 1, isSubtotal: false, isTotal: false, leadSheetRef: 'B' })
  balanceSheet.push({ label: 'Inventory', amount: inventory, indentLevel: 1, isSubtotal: false, isTotal: false, leadSheetRef: 'C' })
  balanceSheet.push({ label: PREPAID_LABEL, amount: prepaid, indentLevel: 1, isSubtotal: false, isTotal: false, leadSheetRef: 'D' })
  const totalCurrentAssets = cash + receivables + inventory + prepaid
  balanceSheet.push({ label: 'Total Current Assets', amount: totalCurrentAssets, indentLevel: 1, isSubtotal: true, isTotal: false, leadSheetRef: '' })

  balanceSheet.push({ label: 'Non-Current Assets', amount: 0, indentLevel: 0, isSubtotal: false, isTotal: false, leadSheetRef: '' })
  const ppe = bal('E')
  const intangibles = bal('F')
  balanceSheet.push({ label: 'Property, Plant & Equipment', amount: ppe, indentLevel: 1, isSubtotal: false, isTotal: false, leadSheetRef: 'E' })
  balanceSheet.push({ label: 'Other Assets & Intangibles', amount: intangibles, indentLevel: 1, isSubtotal: false, isTotal: false, leadSheetRef: 'F' })
  const totalNoncurrentAssets = ppe + intangibles
  balanceSheet.push({ label: 'Total Non-Current Assets', amount: totalNoncurrentAssets, indentLevel: 1, isSubtotal: true, isTotal: false, leadSheetRef: '' })

  const totalAssets = totalCurrentAssets + totalNoncurrentAssets
  balanceSheet.push({ label: 'TOTAL ASSETS', amount: totalAssets, indentLevel: 0, isSubtotal: false, isTotal: true, leadSheetRef: '' })

  // LIABILITIES & EQUITY
  balanceSheet.push({ label: 'LIABILITIES & EQUITY', amount: 0, indentLevel: 0, isSubtotal: false, isTotal: false, leadSheetRef: '' })

  balanceSheet.push({ label: 'Current Liabilities', amount: 0, indentLevel: 0, isSubtotal: false, isTotal: false, leadSheetRef: '' })
  const ap = -bal('G')
  const otherCl = -bal('H')
  balanceSheet.push({ label: 'AP & Accrued Liabilities', amount: ap, indentLevel: 1, isSubtotal: false, isTotal: false, leadSheetRef: 'G' })
  balanceSheet.push({ label: 'Other Current Liabilities', amount: otherCl, indentLevel: 1, isSubtotal: false, isTotal: false, leadSheetRef: 'H' })
  const totalCurrentLiabilities = ap + otherCl
  balanceSheet.push({ label: 'Total Current Liabilities', amount: totalCurrentLiabilities, indentLevel: 1, isSubtotal: true, isTotal: false, leadSheetRef: '' })

  balanceSheet.push({ label: 'Non-Current Liabilities', amount: 0, indentLevel: 0, isSubtotal: false, isTotal: false, leadSheetRef: '' })
  const ltDebt = -bal('I')
  const otherLt = -bal('J')
  balanceSheet.push({ label: 'Long-term Debt', amount: ltDebt, indentLevel: 1, isSubtotal: false, isTotal: false, leadSheetRef: 'I' })
  balanceSheet.push({ label: 'Other Long-term Liabilities', amount: otherLt, indentLevel: 1, isSubtotal: false, isTotal: false, leadSheetRef: 'J' })
  const totalNoncurrentLiabilities = ltDebt + otherLt
  balanceSheet.push({ label: 'Total Non-Current Liabilities', amount: totalNoncurrentLiabilities, indentLevel: 1, isSubtotal: true, isTotal: false, leadSheetRef: '' })

  const totalLiabilities = totalCurrentLiabilities + totalNoncurrentLiabilities
  balanceSheet.push({ label: 'Total Liabilities', amount: totalLiabilities, indentLevel: 0, isSubtotal: true, isTotal: false, leadSheetRef: '' })

  const equityAccounts = -bal('K')
  balanceSheet.push({ label: "Stockholders' Equity", amount: equityAccounts, indentLevel: 1, isSubtotal: false, isTotal: false, leadSheetRef: 'K' })

  // The period's result, when revenue and expenses are still open.
  const openNetIncome = -bal('L') - bal('M') - bal('N') - bal('O')
  const unclosed = unclosedEarnings(totalAssets, totalLiabilities, equityAccounts, openNetIncome)
  if (Math.abs(unclosed) >= BALANCE_TOLERANCE) {
    balanceSheet.push({ label: UNCLOSED_EARNINGS_LABEL, amount: unclosed, indentLevel: 1, isSubtotal: false, isTotal: false, leadSheetRef: '' })
  }
  const equity = equityAccounts + unclosed

  const totalLE = totalLiabilities + equity
  balanceSheet.push({ label: 'TOTAL LIABILITIES & EQUITY', amount: totalLE, indentLevel: 0, isSubtotal: false, isTotal: true, leadSheetRef: '' })

  // --- Income Statement ---
  const incomeStatement: StatementLineItem[] = []

  const revenue = -bal('L')
  incomeStatement.push({ label: 'Revenue', amount: revenue, indentLevel: 0, isSubtotal: false, isTotal: false, leadSheetRef: 'L' })

  const cogs = bal('M')
  incomeStatement.push({ label: 'Cost of Goods Sold', amount: cogs, indentLevel: 0, isSubtotal: false, isTotal: false, leadSheetRef: 'M' })

  const grossProfit = revenue - cogs
  incomeStatement.push({ label: 'GROSS PROFIT', amount: grossProfit, indentLevel: 0, isSubtotal: true, isTotal: false, leadSheetRef: '' })

  const opex = bal('N')
  incomeStatement.push({ label: 'Operating Expenses', amount: opex, indentLevel: 0, isSubtotal: false, isTotal: false, leadSheetRef: 'N' })

  const operatingIncome = grossProfit - opex
  incomeStatement.push({ label: 'OPERATING INCOME', amount: operatingIncome, indentLevel: 0, isSubtotal: true, isTotal: false, leadSheetRef: '' })

  const otherNet = -bal('O')
  incomeStatement.push({ label: 'Other Income / (Expense), Net', amount: otherNet, indentLevel: 0, isSubtotal: false, isTotal: false, leadSheetRef: 'O' })

  const netIncome = operatingIncome + otherNet
  incomeStatement.push({ label: 'NET INCOME', amount: netIncome, indentLevel: 0, isSubtotal: false, isTotal: true, leadSheetRef: '' })

  // Balance check
  const balanceDifference = totalAssets - (totalLiabilities + equity)
  const isBalanced = Math.abs(balanceDifference) < 0.01

  return {
    balanceSheet,
    incomeStatement,
    totals: {
      totalAssets,
      totalLiabilities,
      totalEquity: equity,
      unclosedEarnings: unclosed,
      isBalanced,
      balanceDifference,
      totalRevenue: revenue,
      grossProfit,
      operatingIncome,
      netIncome,
    },
  }
}

const CHANGE_THRESHOLD = 0.005

// Mirrors backend `DEPRECIATION_KEYWORDS` /
// `DEPRECIATION_SCAN_ORDER` / `_extract_depreciation`, so the page's cash flow
// adds back the same depreciation the PDF/Excel export does.
const DEPRECIATION_KEYWORDS = [
  'depreciation', 'amortization', 'deprec', 'amort', 'depr exp',
  'accum deprec', 'accumulated depreciation', 'depreciation expense', 'amortization expense',
]
const DEPRECIATION_SCAN_ORDER: string[][] = [['M', 'N', 'O'], ['E', 'F']]
// Accumulated depreciation / amortization accounts sit on the asset lead sheets.
const ACCUMULATED_MARKER = 'accum'

const accountNet = (a: LeadSheetAccount) => (a.debit ?? 0) - (a.credit ?? 0)

// Mirrors the backend's `_is_borrowing`, `_is_dividend_payable`, `_is_short_term_investment` and `_is_deferred_tax`:
// borrowings are financing whatever lead sheet they are on, short-term investments are investing, and deferred
// taxes and other long-term operating liabilities are operating (ASC 230-10-45).
const BORROWING_NAME =
  /\bloans?\b|\bnotes? payable|\blines? of credit|\bcredit (?:line|facility)|\bdebts?\b|\bmortgages?\b|\bbonds?\b|\bborrowings?\b|\boverdraft|\brevolver|\bdebentures?\b|\bfinance lease|\bcapital lease/
const isBorrowing = (name: string) => BORROWING_NAME.test(name) && !name.includes('interest')
const isDividendPayable = (name: string) => /\b(?:dividends?|distributions?) payable/.test(name)
const isShortTermInvestment = (name: string) =>
  /\binvestments?\b|\bsecurities\b|\bcertificates? of deposit|\btreasury bill|\bcommercial paper/.test(name)
const isDeferredTax = (name: string) => name.includes('deferred') && name.includes('tax')
// Mirrors the backend's loan and write-down rules: loans made to others are investing (ASC 230-10-45-12, 45-13);
// trade and employee receivables are operating; an impairment or write-down is a non-cash charge, not a receipt.
const RELATED_PARTY =
  '\\b(?:officers?|shareholders?|stockholders?|members?|partners?|owners?|directors?|affiliates?|' +
  'subsidiar(?:y|ies)|related part(?:y|ies))\\b'
const LOAN_TO_OTHERS_NAME = new RegExp(
  `\\bloans?\\b|${RELATED_PARTY}.*\\bnotes? receivable|\\bnotes? receivable\\b.*${RELATED_PARTY}`,
)
const NOT_LOAN_PRINCIPAL =
  /\binterest\b|\bfees?\b|\bcosts?\b|\btrade\b|\bheld for (?:re)?sale|\bescrow|\bdeposits?\b|\bprepaid/
const LOSS_ALLOWANCE = /\ballowance|\breserve|\bprovision|\bimpair|\bloss(?:es)?\b/
const WRITE_DOWN_NAME = /\bimpair(?:ments?|ed)?\b|\bwrit(?:e|ten)[- ]?(?:downs?|offs?)\b/
const NOT_AN_ASSET_WRITE_DOWN =
  /receivable|\bdebts?\b|\bcredit loss|\bloans?\b|\bnotes?\b|\bpayable|\bfinancing|\btax|\bprepaid|\bdisposal|\bsales?\b/
const WRITTEN_DOWN_ASSETS: [string, RegExp][] = [
  ['C', /inventor|obsolescen|merchandise|raw material|finished goods/],
  ['F', /goodwill|intangible|software|trademark|patent|licen[cs]e|franchise|customer (?:list|relationship)|investment|securities/],
  ['E', /right[- ]of[- ]use|\brou\b|propert|\bplant\b|equipment|building|machinery|vehicle|leasehold|furniture|\bland\b|fixed asset|construction/],
]
const isLoanToOthers = (name: string) =>
  LOAN_TO_OTHERS_NAME.test(name) && !NOT_LOAN_PRINCIPAL.test(name) && !LOSS_ALLOWANCE.test(name)
const isLoanLossAllowance = (name: string) =>
  LOAN_TO_OTHERS_NAME.test(name) && !NOT_LOAN_PRINCIPAL.test(name) && (LOSS_ALLOWANCE.test(name) || WRITE_DOWN_NAME.test(name))
const isUnspecifiedNote = (name: string) =>
  /\bnotes? receivable/.test(name) &&
  !isLoanToOthers(name) &&
  !/\btrade\b|\bcustomers?\b|\binterest\b|\ballowance/.test(name)
const LOAN_SHEETS = ['B', 'D', 'F']
const NOTES_RECEIVABLE_NOTE =
  'Notes receivable are shown in operating activities, as notes from customers. If the notes are loans made to ' +
  'others, their change belongs in investing activities.'
const isFinancingLiability = (name: string) => isBorrowing(name) || isDividendPayable(name)

/** Debit-positive total of the accounts on a lead sheet whose name matches. */
function matchedBalance(
  grouping: LeadSheetGrouping | null | undefined,
  letter: string,
  matches: (name: string) => boolean,
): number {
  const accounts = grouping?.summaries.find(s => s.lead_sheet === letter)?.accounts ?? []
  return accounts.reduce((sum, a) => sum + (matches((a.account ?? '').toLowerCase()) ? accountNet(a) : 0), 0)
}

/** Period depreciation and amortization expense (positive), 0 if none is identifiable. */
function extractDepreciation(grouping: LeadSheetGrouping): number {
  for (const letters of DEPRECIATION_SCAN_ORDER) {
    let total = 0
    for (const summary of grouping.summaries) {
      if (!letters.includes(summary.lead_sheet)) continue
      for (const acct of summary.accounts) {
        const name = (acct.account ?? '').toLowerCase()
        // Accumulated balances are contra-assets, not period expense.
        if (!name || name.includes(ACCUMULATED_MARKER)) continue
        if (DEPRECIATION_KEYWORDS.some(k => name.includes(k))) total += Math.abs(accountNet(acct))
      }
    }
    if (total > 0) return total
  }
  return 0
}

/** A lead sheet's net balance split into gross cost and accumulated (debit-positive) parts. */
function grossAndAccumulated(grouping: LeadSheetGrouping | null | undefined, letter: string): [number, number] {
  const summary = grouping?.summaries.find(s => s.lead_sheet === letter)
  if (!summary) return [0, 0]
  if (summary.accounts.length === 0) return [summary.net_balance, 0]
  let gross = 0
  let accumulated = 0
  for (const acct of summary.accounts) {
    if ((acct.account ?? '').toLowerCase().includes(ACCUMULATED_MARKER)) accumulated += accountNet(acct)
    else gross += accountNet(acct)
  }
  // The summary is the authority on the total; any difference stays with gross cost.
  gross += summary.net_balance - (gross + accumulated)
  return [gross, accumulated]
}

/** Change in other non-current assets at cost, less the deferred tax and loan balances shown elsewhere. */
function otherAssetsChange(current: LeadSheetGrouping, prior: LeadSheetGrouping): number {
  const elsewhere = (name: string) => isDeferredTax(name) || isLoanToOthers(name) || isLoanLossAllowance(name)
  const cost = (g: LeadSheetGrouping) => grossAndAccumulated(g, 'F')[0] - matchedBalance(g, 'F', elsewhere)
  return cost(current) - cost(prior)
}

/** Impairments and write-downs charged to income, by the lead sheet of the asset they reduced ('loans' for loans). */
function extractWriteDowns(current: LeadSheetGrouping, prior: LeadSheetGrouping | null | undefined): Record<string, number> {
  const summaries = [...current.summaries, ...(prior?.summaries ?? [])]
  const names = (letter: string) =>
    summaries.filter(s => s.lead_sheet === letter).flatMap(s => s.accounts.map(a => (a.account ?? '').toLowerCase()))
  const exists = (letter: string) =>
    names(letter).length > 0 || summaries.some(s => s.lead_sheet === letter && s.net_balance !== 0)

  const sheetOf = (name: string, amount: number): string | undefined => {
    for (const [home, pattern] of WRITTEN_DOWN_ASSETS) {
      const noun = pattern.exec(name)?.[0]
      if (!noun) continue
      const found = [home, ...['F', 'E'].filter(l => l !== home)].find(l => names(l).some(n => n.includes(noun)))
      if (found) return found
      if ((noun === 'investment' || noun === 'securities') && names('D').some(isShortTermInvestment)) return 'D'
      return exists(home) ? home : undefined
    }
    if (prior && otherAssetsChange(current, prior) <= -amount + CHANGE_THRESHOLD) return 'F'
    if (!name.includes('impair') && !name.includes('asset')) return undefined
    return ['E', 'F'].find(exists)
  }

  const charges: Record<string, number> = {}
  let loanCharge = 0
  for (const summary of current.summaries) {
    if (!['M', 'N', 'O'].includes(summary.lead_sheet)) continue
    for (const acct of summary.accounts) {
      const name = (acct.account ?? '').toLowerCase()
      const amount = accountNet(acct)
      if (isLoanLossAllowance(name)) {
        loanCharge += amount
        continue
      }
      if (!WRITE_DOWN_NAME.test(name) || NOT_AN_ASSET_WRITE_DOWN.test(name)) continue
      if (DEPRECIATION_KEYWORDS.some(k => name.includes(k))) continue
      const sheet = sheetOf(name, amount)
      if (sheet) charges[sheet] = (charges[sheet] ?? 0) + amount
    }
  }
  if (prior && LOAN_SHEETS.some(l => names(l).some(isLoanToOthers))) {
    // The allowance stays in operating activities, where it offsets the charge that built it.
    const allowanceIncrease = -LOAN_SHEETS.reduce(
      (sum, l) => sum + matchedBalance(current, l, isLoanLossAllowance) - matchedBalance(prior, l, isLoanLossAllowance), 0,
    )
    charges.loans = Math.max(loanCharge - allowanceIncrease, 0)
  }
  return charges
}

export const PURCHASES_OF_PPE_LABEL = 'Purchases of Property, Plant & Equipment'
export const PPE_NOT_SEPARABLE_LABEL =
  'Net Change in Property, Plant & Equipment (Purchases and Disposals Not Separable)'
const PPE_NOT_SEPARABLE_NOTE =
  'Purchases and disposals of property, plant and equipment cannot be told apart ' +
  'from the trial balance alone: gross cost fell, or accumulated depreciation moved ' +
  "by other than the period's depreciation. The investing line is the change in " +
  'property, plant and equipment not explained by depreciation; any gain or loss ' +
  'on disposal remains in net income under operating activities.'

function buildCashFlowStatement(
  currentGrouping: LeadSheetGrouping,
  priorGrouping: LeadSheetGrouping | null | undefined,
  netIncome: number,
  totalEquity: number,
): CashFlowStatement {
  const s = currentGrouping.summaries
  const bal = (letter: string) => getBalance(s, letter)
  const priorBal = (letter: string) =>
    priorGrouping ? getBalance(priorGrouping.summaries, letter) : 0
  const change = (letter: string) =>
    priorGrouping ? bal(letter) - priorBal(letter) : 0
  const matchedChange = (letter: string, matches: (name: string) => boolean) =>
    priorGrouping
      ? matchedBalance(currentGrouping, letter, matches) - matchedBalance(priorGrouping, letter, matches)
      : 0

  const hasPrior = !!priorGrouping
  const notes: string[] = []

  // Operating
  const operatingItems: CashFlowLineItem[] = [
    { label: 'Net Income', amount: netIncome, source: 'computed', indentLevel: 1 },
  ]
  const depreciation = extractDepreciation(currentGrouping)
  if (depreciation > 0) {
    operatingItems.push({ label: 'Depreciation & Amortization', amount: depreciation, source: 'E/N', indentLevel: 1 })
  } else {
    notes.push('Depreciation not separately identified in trial balance')
  }
  const writeDowns = extractWriteDowns(currentGrouping, priorGrouping)
  const writtenDown = Object.values(writeDowns).reduce((sum, amount) => sum + amount, 0)
  if (Math.abs(writtenDown) > CHANGE_THRESHOLD) operatingItems.push({ label: 'Impairments & Write-Downs', amount: writtenDown, source: 'M/N/O', indentLevel: 1 })

  if (hasPrior) {
    const deltaB = change('B') - matchedChange('B', isLoanToOthers)
    if (Math.abs(deltaB) > CHANGE_THRESHOLD) operatingItems.push({ label: 'Change in Accounts Receivable', amount: -deltaB, source: 'B', indentLevel: 1 })
    const deltaC = change('C') + (writeDowns.C ?? 0)
    if (Math.abs(deltaC) > CHANGE_THRESHOLD) operatingItems.push({ label: 'Change in Inventory', amount: -deltaC, source: 'C', indentLevel: 1 })
    const deltaD = change('D') - matchedChange('D', n => isShortTermInvestment(n) || isLoanToOthers(n))
    if (Math.abs(deltaD) > CHANGE_THRESHOLD) operatingItems.push({ label: `Change in ${PREPAID_LABEL}`, amount: -deltaD, source: 'D', indentLevel: 1 })
    const deltaG = change('G') - matchedChange('G', isFinancingLiability)
    if (Math.abs(deltaG) > CHANGE_THRESHOLD) operatingItems.push({ label: 'Change in Accounts Payable', amount: -deltaG, source: 'G', indentLevel: 1 })
    const deltaH = change('H') - matchedChange('H', isFinancingLiability)
    if (Math.abs(deltaH) > CHANGE_THRESHOLD) operatingItems.push({ label: 'Change in Accrued Liabilities', amount: -deltaH, source: 'H', indentLevel: 1 })
    const deltaDeferredTax = matchedChange('F', isDeferredTax)
    if (Math.abs(deltaDeferredTax) > CHANGE_THRESHOLD) operatingItems.push({ label: 'Change in Deferred Tax Assets', amount: -deltaDeferredTax, source: 'F', indentLevel: 1 })
    const deltaAllowance = matchedChange('F', isLoanLossAllowance)
    if (Math.abs(deltaAllowance) > CHANGE_THRESHOLD) operatingItems.push({ label: 'Change in Allowance for Loan Losses', amount: -deltaAllowance, source: 'F', indentLevel: 1 })
    const deltaJ = change('J') - matchedChange('J', isBorrowing)
    if (Math.abs(deltaJ) > CHANGE_THRESHOLD) operatingItems.push({ label: 'Change in Other Long-Term Liabilities', amount: -deltaJ, source: 'J', indentLevel: 1 })
    if (Math.abs(matchedChange('B', isUnspecifiedNote)) > CHANGE_THRESHOLD) notes.push(NOTES_RECEIVABLE_NOTE)
  } else {
    notes.push(NO_PRIOR_PERIOD_NOTE)
  }

  const operatingSubtotal = operatingItems.reduce((sum, i) => sum + i.amount, 0)

  // Investing
  const investingItems: CashFlowLineItem[] = []
  if (priorGrouping) {
    // Investing cash from *gross* fixed assets. Lead sheet E carries accumulated depreciation, so
    // -ΔE would turn a fall in net PPE caused only by depreciation into an investing inflow. Same
    // rule as the backend `_build_investing_items`.
    const [grossE, accumE] = grossAndAccumulated(currentGrouping, 'E')
    const [priorGrossE, priorAccumE] = grossAndAccumulated(priorGrouping, 'E')
    const [, accumF] = grossAndAccumulated(currentGrouping, 'F')
    const [, priorAccumF] = grossAndAccumulated(priorGrouping, 'F')

    let grossPpeChange = grossE - priorGrossE
    // Credit-positive: how much accumulated depreciation/amortization grew.
    const accumulatedIncrease = -((accumE + accumF) - (priorAccumE + priorAccumF))
    let unexplained = accumulatedIncrease - depreciation

    // An impairment lowers an asset without a receipt. The part of the charges that explains the rest of the
    // accumulated movement was credited there; the rest was credited to the asset itself.
    let deltaF = otherAssetsChange(currentGrouping, priorGrouping)
    const ppeCharge = writeDowns.E ?? 0
    const otherCharge = writeDowns.F ?? 0
    const [ppePart, otherPart] =
      [[0, 0], [ppeCharge, otherCharge], [ppeCharge, 0], [0, otherCharge]].find(
        ([ppe, other]) => Math.abs(unexplained - ppe! - other!) < 0.01,
      ) ?? [0, deltaF <= -otherCharge + CHANGE_THRESHOLD ? 0 : otherCharge]
    unexplained -= ppePart! + otherPart!
    grossPpeChange += ppeCharge - ppePart!
    deltaF += otherCharge - otherPart!

    if (grossPpeChange >= -CHANGE_THRESHOLD && Math.abs(unexplained) < 0.01) {
      if (Math.abs(grossPpeChange) > CHANGE_THRESHOLD) investingItems.push({ label: PURCHASES_OF_PPE_LABEL, amount: -grossPpeChange, source: 'E', indentLevel: 1 })
    } else {
      const netMovement = -grossPpeChange + unexplained
      if (Math.abs(netMovement) > CHANGE_THRESHOLD) investingItems.push({ label: PPE_NOT_SEPARABLE_LABEL, amount: netMovement, source: 'E', indentLevel: 1 })
      notes.push(PPE_NOT_SEPARABLE_NOTE)
    }

    if (Math.abs(deltaF) > CHANGE_THRESHOLD) investingItems.push({ label: 'Change in Other Non-Current Assets', amount: -deltaF, source: 'F', indentLevel: 1 })
    const deltaLoans = LOAN_SHEETS.reduce((sum, l) => sum + matchedChange(l, isLoanToOthers), 0) + (writeDowns.loans ?? 0)
    if (Math.abs(deltaLoans) > CHANGE_THRESHOLD) investingItems.push({ label: 'Change in Loans to Others', amount: -deltaLoans, source: 'B/D/F', indentLevel: 1 })
    const deltaInvestments = matchedChange('D', n => isShortTermInvestment(n) && !isLoanToOthers(n)) + (writeDowns.D ?? 0)
    if (Math.abs(deltaInvestments) > CHANGE_THRESHOLD) investingItems.push({ label: 'Change in Short-Term Investments', amount: -deltaInvestments, source: 'D', indentLevel: 1 })
  }
  const investingSubtotal = investingItems.reduce((sum, i) => sum + i.amount, 0)

  // Financing
  const financingItems: CashFlowLineItem[] = []
  if (hasPrior) {
    const deltaI = change('I')
    if (Math.abs(deltaI) > CHANGE_THRESHOLD) financingItems.push({ label: 'Change in Long-Term Debt', amount: -deltaI, source: 'I', indentLevel: 1 })
    const deltaShortTermDebt = matchedChange('G', isBorrowing) + matchedChange('H', isBorrowing)
    if (Math.abs(deltaShortTermDebt) > CHANGE_THRESHOLD) financingItems.push({ label: 'Change in Short-Term Debt', amount: -deltaShortTermDebt, source: 'G/H', indentLevel: 1 })
    const deltaOtherDebt = matchedChange('J', isBorrowing)
    if (Math.abs(deltaOtherDebt) > CHANGE_THRESHOLD) financingItems.push({ label: 'Change in Other Long-Term Debt', amount: -deltaOtherDebt, source: 'J', indentLevel: 1 })
    const deltaDividends = matchedChange('G', isDividendPayable) + matchedChange('H', isDividendPayable)
    if (Math.abs(deltaDividends) > CHANGE_THRESHOLD) financingItems.push({ label: 'Change in Dividends Payable', amount: -deltaDividends, source: 'G/H', indentLevel: 1 })
    // Owner transactions = change in total equity as the balance sheets present it (each side
    // including its own unclosed earnings) less net income. Using the equity accounts (K) alone
    // would invent a distribution of exactly net income on every pre-closing TB, because those
    // earnings do not move through K.
    const priorTotalEquity = priorGrouping ? buildStatements(priorGrouping).totals.totalEquity : 0
    const financingEquityChange = (totalEquity - priorTotalEquity) - netIncome
    if (Math.abs(financingEquityChange) > CHANGE_THRESHOLD) financingItems.push({ label: 'Equity Changes (excl. Retained Earnings)', amount: financingEquityChange, source: 'K', indentLevel: 1 })
  }
  const financingSubtotal = financingItems.reduce((sum, i) => sum + i.amount, 0)

  const netChange = operatingSubtotal + investingSubtotal + financingSubtotal
  const endingCash = bal('A')
  const beginningCash = hasPrior ? priorBal('A') : 0

  let isReconciled = false
  let reconciliationDifference = 0
  if (hasPrior) {
    const expectedEnding = beginningCash + netChange
    reconciliationDifference = endingCash - expectedEnding
    isReconciled = Math.abs(reconciliationDifference) < 0.01
  }

  return {
    operating: { label: 'Cash Flows from Operating Activities', items: operatingItems, subtotal: operatingSubtotal },
    investing: { label: 'Cash Flows from Investing Activities', items: investingItems, subtotal: investingSubtotal },
    financing: { label: 'Cash Flows from Financing Activities', items: financingItems, subtotal: financingSubtotal },
    netChange,
    beginningCash,
    endingCash,
    isReconciled,
    reconciliationDifference,
    hasPriorPeriod: hasPrior,
    notes,
  }
}

const SIGN_CORRECTED_LETTERS = new Set(['G', 'H', 'I', 'J', 'K', 'L', 'O'])

const STATEMENT_LINE_MAP: [string, string, string][] = [
  ['Balance Sheet', 'Cash and Cash Equivalents', 'A'],
  ['Balance Sheet', 'Receivables', 'B'],
  ['Balance Sheet', 'Inventory', 'C'],
  ['Balance Sheet', PREPAID_LABEL, 'D'],
  ['Balance Sheet', 'Property, Plant & Equipment', 'E'],
  ['Balance Sheet', 'Other Assets & Intangibles', 'F'],
  ['Balance Sheet', 'AP & Accrued Liabilities', 'G'],
  ['Balance Sheet', 'Other Current Liabilities', 'H'],
  ['Balance Sheet', 'Long-term Debt', 'I'],
  ['Balance Sheet', 'Other Long-term Liabilities', 'J'],
  ['Balance Sheet', "Stockholders' Equity", 'K'],
  ['Income Statement', 'Revenue', 'L'],
  ['Income Statement', 'Cost of Goods Sold', 'M'],
  ['Income Statement', 'Operating Expenses', 'N'],
  ['Income Statement', 'Other Income / (Expense), Net', 'O'],
]

function buildMappingTrace(
  grouping: LeadSheetGrouping,
  balanceSheet: StatementLineItem[],
  incomeStatement: StatementLineItem[],
): MappingTraceEntry[] {
  // Index summaries by lead sheet letter
  const summaryIndex = new Map<string, LeadSheetSummary>()
  for (const summary of grouping.summaries) {
    summaryIndex.set(summary.lead_sheet, summary)
  }

  // Index statement amounts by lead sheet ref
  const stmtAmounts = new Map<string, number>()
  for (const item of balanceSheet) {
    if (item.leadSheetRef) stmtAmounts.set(item.leadSheetRef, item.amount)
  }
  for (const item of incomeStatement) {
    if (item.leadSheetRef) stmtAmounts.set(item.leadSheetRef, item.amount)
  }

  return STATEMENT_LINE_MAP.map(([stmtName, lineLabel, ref]) => {
    const summary = summaryIndex.get(ref)
    const statementAmount = stmtAmounts.get(ref) ?? 0

    if (!summary) {
      return {
        statement: stmtName,
        lineLabel,
        leadSheetRef: ref,
        leadSheetName: lineLabel,
        statementAmount,
        accountCount: 0,
        accounts: [],
        isTied: true,
        tieDifference: 0,
        rawAggregate: 0,
        signCorrectionApplied: SIGN_CORRECTED_LETTERS.has(ref),
      }
    }

    const accounts: MappingTraceAccount[] = []
    let rawSum = 0

    for (const acct of summary.accounts) {
      const debit = acct.debit ?? 0
      const credit = acct.credit ?? 0
      const net = debit - credit
      rawSum += net
      accounts.push({
        accountName: acct.account,
        debit,
        credit,
        netBalance: net,
        confidence: acct.confidence ?? 1,
        matchedKeywords: [],
      })
    }

    const tieDiff = Math.abs(rawSum - summary.net_balance)
    return {
      statement: stmtName,
      lineLabel,
      leadSheetRef: ref,
      leadSheetName: summary.lead_sheet_name,
      statementAmount,
      accountCount: accounts.length,
      accounts,
      isTied: tieDiff < 0.01,
      tieDifference: tieDiff,
      rawAggregate: rawSum,
      signCorrectionApplied: SIGN_CORRECTED_LETTERS.has(ref),
    }
  })
}

export interface UseStatementBuilderReturn {
  balanceSheet: StatementLineItem[];
  incomeStatement: StatementLineItem[];
  totals: StatementTotals;
  cashFlow: CashFlowStatement;
  mappingTrace: MappingTraceEntry[];
}

export function useStatementBuilder(
  leadSheetGrouping: LeadSheetGrouping,
  priorLeadSheetGrouping?: LeadSheetGrouping | null,
): UseStatementBuilderReturn {
  const { balanceSheet, incomeStatement, totals } = useMemo(
    () => buildStatements(leadSheetGrouping),
    [leadSheetGrouping]
  )

  const cashFlow = useMemo(
    () => buildCashFlowStatement(leadSheetGrouping, priorLeadSheetGrouping, totals.netIncome, totals.totalEquity),
    [leadSheetGrouping, priorLeadSheetGrouping, totals.netIncome, totals.totalEquity]
  )

  const mappingTrace = useMemo(
    () => buildMappingTrace(leadSheetGrouping, balanceSheet, incomeStatement),
    [leadSheetGrouping, balanceSheet, incomeStatement]
  )

  return { balanceSheet, incomeStatement, totals, cashFlow, mappingTrace }
}
