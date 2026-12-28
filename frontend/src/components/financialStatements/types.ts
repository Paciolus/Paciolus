import type { EngagementMetadata } from '@/components/diagnostic/EngagementDetailsPanel'
import type { LeadSheetGrouping } from '@/types/leadSheet'
import type { MethodologyRecord } from '@/types/testingShared'

export interface StatementLineItem {
  label: string
  amount: number
  indentLevel: number   // 0=section header, 1=line item
  isSubtotal: boolean
  isTotal: boolean
  leadSheetRef: string  // "A", "B", etc.
}

export interface CashFlowLineItem {
  label: string
  amount: number
  source: string
  indentLevel: number
}

export interface CashFlowSection {
  label: string
  items: CashFlowLineItem[]
  subtotal: number
}

export interface CashFlowStatement {
  operating: CashFlowSection
  investing: CashFlowSection
  financing: CashFlowSection
  netChange: number
  beginningCash: number
  endingCash: number
  isReconciled: boolean
  reconciliationDifference: number
  hasPriorPeriod: boolean
  notes: string[]
}

export interface StatementTotals {
  totalAssets: number
  totalLiabilities: number
  totalEquity: number
  /** Sprint 867: current-period earnings presented in equity (0 when books are closed). */
  unclosedEarnings: number
  isBalanced: boolean
  balanceDifference: number
  totalRevenue: number
  grossProfit: number
  operatingIncome: number
  netIncome: number
}

export interface FinancialStatementsPreviewProps {
  leadSheetGrouping: LeadSheetGrouping
  priorLeadSheetGrouping?: LeadSheetGrouping | null
  filename: string
  token: string | null
  disabled?: boolean
  /** Sprint 983: Engagement Details printed on the PDF cover (blank → "—"). */
  engagementMetadata?: EngagementMetadata | null
  /** Order 22: the record of the analysis the statements come from. */
  methodology?: MethodologyRecord | null
}

export interface MappingTraceAccount {
  accountName: string
  debit: number
  credit: number
  netBalance: number
  confidence: number
  matchedKeywords: string[]
}

export interface MappingTraceEntry {
  statement: string
  lineLabel: string
  leadSheetRef: string
  leadSheetName: string
  statementAmount: number
  accountCount: number
  accounts: MappingTraceAccount[]
  isTied: boolean
  tieDifference: number
  rawAggregate: number
  signCorrectionApplied: boolean
}

export type StatementTab = 'balance-sheet' | 'income-statement' | 'cash-flow' | 'mapping-trace'
export type ExportFormat = 'pdf' | 'excel'
