/**
 * Tool Ledger data — Sprint 717 (expanded from Sprint 706's 12 to canonical 18).
 *
 * Canonical catalog of the 18 auditor-focused Paciolus tools, rendered
 * by `<ToolLedger>` as a bound-ledger grid on the homepage.
 *
 * Tool count history:
 *   - Sprint 706: 12 entries (original audit-tool catalog)
 *   - Sprint 689b–g: backend promoted 6 tools (SOD, Intercompany, W-2, 1099,
 *     Book-to-Tax, Cash Flow Projector) but the frontend ledger was not updated.
 *   - Sprint 717: ledger expanded 12 → 18 to match `backend/tools_registry.py`
 *     (the canonical SSOT for the catalog). Multi-Currency (689a) is a
 *     side-car panel promoted to its own page, NOT a new audit tool, and is
 *     intentionally excluded from this 18-tool ledger.
 *
 * SOURCE OF TRUTH: `backend/tools_registry.py` `MARKETING_AUDIT_TOOL_COUNT`.
 * CI test `tests/test_catalog_consistency.py` enforces equivalence — if
 * `TOOL_LEDGER` length diverges from the registry, the build fails.
 *
 * Fields:
 *   - `id`: tool ID, matches backend `enforce_tool_access` slug + command palette.
 *   - `number`: catalog order (Roman-adjacent kicker derived at render time).
 *   - `name`: short name as shown in nav.
 *   - `testCount`: number of automated tests in the engine, or null for
 *     non-test-suite tools. Read from the registry via the generated catalog
 *     (order 23) — never typed here.
 *   - `standards`: the tool's registry tuple, read from the generated catalog — never typed here.
 *   - `summary`: one-liner shown in the accordion body — describes auditor
 *     value in functional terms, not marketing copy.
 *   - `href`: canonical catalog URL.
 */

import { TOOL_CATALOG, type BatteryTest } from './tool-catalog.generated'

export interface LedgerEntry {
  id: string
  number: number
  name: string
  testCount: number | null
  standards: readonly string[]
  summary: string
  href: string
  /**
   * Sprint 904 (AE-3): the tool exports CSV only — no PDF memo. Labelled
   * `BETA_TOOL_LABEL` wherever it is listed, and kept out of lead marketing.
   */
  beta?: true
}

/** The registry's test count for a tool (generated catalog), null when it has no battery. */
function registryTestCount(id: string): number | null {
  const tool = TOOL_CATALOG.find(t => t.slug === id)
  if (!tool) throw new Error(`tool-ledger: ${id} is not in the generated tool catalog`)
  return tool.testCount
}

/** The standards a tool cites, from its registry entry (generated catalog). */
export function registryStandards(id: string): readonly string[] {
  const tool = TOOL_CATALOG.find(t => t.slug === id)
  if (!tool) throw new Error(`tool-ledger: ${id} is not in the generated tool catalog`)
  return tool.standards
}

/** A tool's battery as the engine returns it, from the registry (order 23). */
export function batteryFor(id: string): readonly BatteryTest[] {
  const battery = TOOL_CATALOG.find(t => t.slug === id)?.battery
  if (!battery || battery.length === 0) throw new Error(`tool-ledger: ${id} has no declared battery`)
  return battery
}

export const BETA_TOOL_LABEL = 'Beta — CSV export, no memo'

export const TOOL_LEDGER: LedgerEntry[] = [
  // ── Core Analysis (4) ────────────────────────────────
  {
    id: 'trial_balance',
    number: 1,
    name: 'Trial Balance Diagnostics',
    testCount: registryTestCount('trial_balance'),
    standards: registryStandards('trial_balance'),
    summary: 'Ratio analysis, anomaly detection, lead-sheet mapping, and financial-statement generation from a single TB upload.',
    href: '/tools/trial-balance',
  },
  {
    id: 'multi_period',
    number: 2,
    name: 'Multi-Period Comparison',
    testCount: registryTestCount('multi_period'),
    standards: registryStandards('multi_period'),
    summary: 'Side-by-side variance analysis across up to three periods.',
    href: '/tools/multi-period',
  },
  {
    id: 'bank_reconciliation',
    number: 3,
    name: 'Bank Reconciliation',
    testCount: registryTestCount('bank_reconciliation'),
    standards: registryStandards('bank_reconciliation'),
    summary: 'Match bank statements against book records to surface reconciling items and unexplained discrepancies.',
    href: '/tools/bank-rec',
  },
  {
    id: 'three_way_match',
    number: 4,
    name: 'Three-Way Match',
    testCount: registryTestCount('three_way_match'),
    standards: registryStandards('three_way_match'),
    summary: 'PO / receiving report / vendor invoice reconciliation to surface procurement anomalies.',
    href: '/tools/three-way-match',
  },

  // ── Testing Suite (7) ────────────────────────────────
  {
    id: 'journal_entry_testing',
    number: 5,
    name: 'Journal Entry Testing',
    testCount: registryTestCount('journal_entry_testing'),
    standards: registryStandards('journal_entry_testing'),
    summary: `Benford's Law, structural validation, weekend/holiday posting, round-dollar, reversal-window — ${registryTestCount('journal_entry_testing')}-test battery over the GL.`,
    href: '/tools/journal-entry-testing',
  },
  {
    id: 'ap_testing',
    number: 6,
    name: 'AP Payment Testing',
    testCount: registryTestCount('ap_testing'),
    standards: registryStandards('ap_testing'),
    summary: 'Duplicate payments, vendor anomalies, ghost vendors, and invoice-without-PO flags across the AP register.',
    href: '/tools/ap-testing',
  },
  {
    id: 'revenue_testing',
    number: 7,
    name: 'Revenue Testing',
    testCount: registryTestCount('revenue_testing'),
    standards: registryStandards('revenue_testing'),
    summary: 'ASC 606 / IFRS 15 contract-aware revenue testing including cut-off, prior-period timing, and contract validity.',
    href: '/tools/revenue-testing',
  },
  {
    id: 'ar_aging',
    number: 8,
    name: 'AR Aging',
    testCount: registryTestCount('ar_aging'),
    standards: registryStandards('ar_aging'),
    summary: 'Aged receivables analysis with collectibility risk, concentration, and sign-anomaly detection.',
    href: '/tools/ar-aging',
  },
  {
    id: 'payroll_testing',
    number: 9,
    name: 'Payroll Testing',
    testCount: registryTestCount('payroll_testing'),
    standards: registryStandards('payroll_testing'),
    summary: 'Ghost-employee indicators, rate anomalies, overtime spikes, gross-to-net reconciliation across the payroll register.',
    href: '/tools/payroll-testing',
  },
  {
    id: 'fixed_asset_testing',
    number: 10,
    name: 'Fixed Assets',
    testCount: registryTestCount('fixed_asset_testing'),
    standards: registryStandards('fixed_asset_testing'),
    summary: 'Depreciation recalc, disposals, and lease-classification flags against the FA register.',
    href: '/tools/fixed-assets',
  },
  {
    id: 'inventory_testing',
    number: 11,
    name: 'Inventory Testing',
    testCount: registryTestCount('inventory_testing'),
    standards: registryStandards('inventory_testing'),
    summary: 'Valuation anomalies, LCM/NRV, obsolescence indicators, and cutoff issues across inventory records.',
    href: '/tools/inventory-testing',
  },

  // ── Advanced — Original (1) ──────────────────────────
  {
    id: 'statistical_sampling',
    number: 12,
    name: 'Statistical Sampling',
    testCount: registryTestCount('statistical_sampling'),
    standards: registryStandards('statistical_sampling'),
    summary: 'Monetary unit sampling (Stringer bound) and simple random sampling per ISA 530, with stratification, projection and evaluation.',
    href: '/tools/statistical-sampling',
  },

  // ── Advanced — Promoted in 689b–g (6) ────────────────
  {
    id: 'sod_checker',
    number: 13,
    name: 'Segregation of Duties',
    testCount: registryTestCount('sod_checker'),
    standards: registryStandards('sod_checker'),
    summary: 'User-role × role-permission matrix analysis against an SoD rule library — per-user risk ranking with mitigating-control suggestions.',
    href: '/tools/sod',
    beta: true,
  },
  {
    id: 'intercompany_elimination',
    number: 14,
    name: 'Intercompany Elimination',
    testCount: registryTestCount('intercompany_elimination'),
    standards: registryStandards('intercompany_elimination'),
    summary: 'Multi-entity TB upload to match reciprocal intercompany balances, propose elimination journal entries, and render a consolidation worksheet.',
    href: '/tools/intercompany',
    beta: true,
  },
  {
    id: 'w2_reconciliation',
    number: 15,
    name: 'W-2 / W-3 Reconciliation',
    testCount: registryTestCount('w2_reconciliation'),
    standards: registryStandards('w2_reconciliation'),
    summary: 'Reconcile payroll YTD to draft W-2s and Form 941 quarterlies before year-end — box mismatches, SS wage-base overages, 941-to-payroll-YTD tie-out gaps.',
    href: '/tools/w2-reconciliation',
    beta: true,
  },
  {
    id: 'form_1099',
    number: 16,
    name: '1099 Vendor Threshold Review',
    testCount: registryTestCount('form_1099'),
    standards: registryStandards('form_1099'),
    summary: 'Identify vendors meeting 1099-NEC / 1099-MISC / 1099-INT thresholds — corporate safe-harbor, processor exemptions, W-9-on-file flags.',
    href: '/tools/form-1099',
    beta: true,
  },
  {
    id: 'book_to_tax',
    number: 17,
    name: 'Book-to-Tax Reconciliation',
    testCount: registryTestCount('book_to_tax'),
    standards: registryStandards('book_to_tax'),
    summary: 'Bridge book pretax income to taxable income via Schedule M-1 / M-3 reconciliation; ASC 740 deferred-tax roll with effective-rate reconciliation.',
    href: '/tools/book-to-tax',
    beta: true,
  },
  {
    id: 'cash_flow_projector',
    number: 18,
    name: 'Cash Flow Projector',
    testCount: registryTestCount('cash_flow_projector'),
    standards: registryStandards('cash_flow_projector'),
    summary: 'Direct-method 90-day cash projection across base / stress / best scenarios — AR/AP aging plus recurring flows for liquidity-breach flagging.',
    href: '/tools/cash-flow-projector',
    beta: true,
  },
]

/**
 * Canonical tool count. Must equal TOOL_LEDGER.length and must equal
 * `MARKETING_AUDIT_TOOL_COUNT` in `backend/tools_registry.py`. Both
 * invariants are enforced — TOOL_LEDGER.length by the build-time assertion
 * below, and the cross-language tie by `tests/test_catalog_consistency.py`.
 */
export const CANONICAL_TOOL_COUNT = 18

/**
 * Total automated tests across the tools that run a test battery (Sprint 842).
 * Derived, so marketing copy cannot drift from the ledger — it said "140+"
 * while the ledger summed to 97. Tied to the backend registry by
 * `tests/test_pricing_copy_consistency.py`.
 */
export const TOTAL_AUTOMATED_TESTS = TOOL_LEDGER.reduce((sum, t) => sum + (t.testCount ?? 0), 0)

/** Test count for one tool, from the ledger (Sprint 843 — pages had drifted). */
export function testCountFor(id: string): number {
  const n = TOOL_LEDGER.find(t => t.id === id)?.testCount
  if (n == null) throw new Error(`tool-ledger: ${id} has no testCount`)
  return n
}

/** Tools that run a numbered test battery (the ones with a `testCount`). */
export const TESTING_TOOL_COUNT = TOOL_LEDGER.filter(t => t.testCount !== null).length

if (TOOL_LEDGER.length !== CANONICAL_TOOL_COUNT) {
  throw new Error(
    `Tool ledger count mismatch: CANONICAL_TOOL_COUNT=${CANONICAL_TOOL_COUNT} but TOOL_LEDGER has ${TOOL_LEDGER.length} entries`,
  )
}

/** Whether a tool is labelled Beta (Sprint 904, AE-3). */
export function isBetaTool(id: string): boolean {
  return TOOL_LEDGER.some(t => t.id === id && t.beta === true)
}
