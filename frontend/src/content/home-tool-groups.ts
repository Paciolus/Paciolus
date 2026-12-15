import { TOOL_LEDGER, type LedgerEntry } from '@/content/tool-ledger'

/**
 * The home page's tool groups — Sprint 951 (Product Stage).
 *
 * The 18 tools are shown in five groups instead of an 18-row table. Membership
 * is by tool id; names, test counts and Beta flags come from `TOOL_LEDGER`.
 * `HomePage.test.tsx` checks that every ledger id sits in exactly one group,
 * so a tool added to the catalog cannot silently drop off the home page.
 */
export interface HomeToolGroup {
  id: string
  title: string
  toolIds: readonly string[]
}

export const HOME_TOOL_GROUPS: readonly HomeToolGroup[] = [
  {
    id: 'ledger',
    title: 'Ledger testing',
    toolIds: [
      'journal_entry_testing',
      'ap_testing',
      'revenue_testing',
      'ar_aging',
      'payroll_testing',
      'fixed_asset_testing',
      'inventory_testing',
    ],
  },
  { id: 'core', title: 'Core analysis', toolIds: ['trial_balance', 'multi_period', 'statistical_sampling'] },
  { id: 'matching', title: 'Matching', toolIds: ['bank_reconciliation', 'three_way_match'] },
  { id: 'tax', title: 'Tax & compliance', toolIds: ['w2_reconciliation', 'form_1099', 'book_to_tax'] },
  { id: 'other', title: 'Other', toolIds: ['sod_checker', 'intercompany_elimination', 'cash_flow_projector'] },
]

/** The ledger entries of a group, in the group's order. Throws on an unknown id. */
export function toolsInGroup(group: HomeToolGroup): LedgerEntry[] {
  return group.toolIds.map((id) => {
    const entry = TOOL_LEDGER.find((t) => t.id === id)
    if (!entry) throw new Error(`home-tool-groups: unknown tool id ${id}`)
    return entry
  })
}

export function homeToolGroup(id: string): HomeToolGroup {
  const group = HOME_TOOL_GROUPS.find((g) => g.id === id)
  if (!group) throw new Error(`home-tool-groups: unknown group ${id}`)
  return group
}
