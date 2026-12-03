'use client'

/**
 * Tools Catalog Page — Sprint 579
 *
 * Browsable catalog of all diagnostic tools grouped by category.
 * Shows descriptions, ISA/PCAOB references, tier badges, and
 * favorite/pin controls. Serves as the central tool discovery page.
 *
 * Sprint 757: favorite-management consolidated onto `useUserPreferences`
 * (Sprint 751's hook). Eliminates the duplicate apiGet('/settings/preferences')
 * + optimistic-update logic that lived inline here. Both this page and
 * the dashboard now compose the same hook, sharing apiClient cache + dedup.
 */

import { useMemo } from 'react'
import Link from 'next/link'
import { motion } from 'framer-motion'
import { useAuthSession } from '@/contexts/AuthSessionContext'
import { Reveal } from '@/components/ui/Reveal'
import { useUserPreferences } from '@/hooks'
import {
  BETA_TOOL_LABEL,
  CANONICAL_TOOL_COUNT,
  TAX_YEAR_SCOPE_LABEL,
  isBetaTool,
  isTaxYearScopedTool,
  testCountFor,
} from '@/content/tool-ledger'
import { fadeUp, staggerContainerTight } from '@/lib/motion'

/* ─── Types ─────────────────────────────────────────────────────────── */

type Category = 'Core Analysis' | 'Testing Suite' | 'Advanced'

interface ToolDef {
  key: string
  label: string
  href: string
  description: string
  reference: string
  category: Category
  testCount?: number
}

/* ─── Tool Definitions ──────────────────────────────────────────────── */
// Sprint 893 (16A): test counts come from the tool ledger; hrefs and categories are checked
// against the generated catalog (__tests__/ToolsPageCatalog.test.ts).

const TOOLS: ToolDef[] = [
  // Core Analysis
  { key: 'trial_balance', label: 'TB Diagnostics', href: '/tools/trial-balance', description: 'Upload a trial balance for streaming diagnostic analysis — ratio analysis, anomaly detection, benchmarks, and lead sheet generation.', reference: 'ISA 520', category: 'Core Analysis' },
  { key: 'multi_period', label: 'Multi-Period Analysis', href: '/tools/multi-period', description: 'Compare trial balances across reporting periods to identify trends, anomalies, and period-over-period changes.', reference: 'ISA 520 Trend Analysis', category: 'Core Analysis' },
  { key: 'bank_reconciliation', label: 'Bank Reconciliation', href: '/tools/bank-rec', description: 'Match bank statement entries against book records to identify reconciling items and discrepancies.', reference: 'Bank-to-book matching', category: 'Core Analysis' },
  { key: 'three_way_match', label: 'Three-Way Match', href: '/tools/three-way-match', description: 'Match purchase orders, receiving reports, and vendor invoices to detect procurement anomalies.', reference: 'ISA 240 · ISA 500', category: 'Core Analysis' },
  // Testing Suite
  { key: 'journal_entry_testing', label: 'Journal Entry Testing', href: '/tools/journal-entry-testing', description: "Upload a General Ledger extract for automated testing — Benford's Law, structural validation, and statistical anomaly detection.", reference: 'ISA 240 · AS 2401', category: 'Testing Suite', testCount: testCountFor('journal_entry_testing') },
  { key: 'ap_testing', label: 'AP Payment Testing', href: '/tools/ap-testing', description: 'Test AP payment registers for duplicate payments, vendor anomalies, and patterns associated with fraud schemes.', reference: 'ISA 240 · ISA 500', category: 'Testing Suite', testCount: testCountFor('ap_testing') },
  { key: 'revenue_testing', label: 'Revenue Testing', href: '/tools/revenue-testing', description: 'Analyze revenue GL extracts for recognition anomalies per ISA 240, ASC 606, and IFRS 15 contract standards.', reference: 'ISA 240 / ASC 606 / IFRS 15', category: 'Testing Suite', testCount: testCountFor('revenue_testing') },
  { key: 'ar_aging', label: 'AR Aging', href: '/tools/ar-aging', description: 'Analyze accounts receivable aging schedules for collectibility risks, concentration, and unusual patterns.', reference: 'ISA 540', category: 'Testing Suite', testCount: testCountFor('ar_aging') },
  { key: 'payroll_testing', label: 'Payroll Testing', href: '/tools/payroll-testing', description: 'Test payroll registers for ghost-employee indicators, rate anomalies, overtime spikes, and segregation issues.', reference: 'ISA 240 · ISA 500', category: 'Testing Suite', testCount: testCountFor('payroll_testing') },
  { key: 'fixed_asset_testing', label: 'Fixed Assets', href: '/tools/fixed-assets', description: 'Test fixed asset registers for depreciation accuracy, impairment indicators, disposals, and lease indicators.', reference: 'ISA 500 / IAS 16 / ASC 360', category: 'Testing Suite', testCount: testCountFor('fixed_asset_testing') },
  { key: 'inventory_testing', label: 'Inventory Testing', href: '/tools/inventory-testing', description: 'Analyze inventory records for valuation anomalies, obsolescence indicators, and cutoff issues.', reference: 'IAS 2 / ASC 330', category: 'Testing Suite', testCount: testCountFor('inventory_testing') },
  // Advanced
  { key: 'statistical_sampling', label: 'Statistical Sampling', href: '/tools/statistical-sampling', description: 'Design and evaluate audit samples using ISA 530 methodology — monetary unit sampling and simple random sampling.', reference: 'ISA 530 · AS 2315', category: 'Advanced' },
  { key: 'composite_risk', label: 'Composite Risk Scoring', href: '/tools/composite-risk', description: 'Record auditor-assessed inherent/control/fraud risk per account/assertion; combine with a Paciolus 4×4 convention, with optional diagnostic integration.', reference: 'ISA 315 (Revised 2019) / ISA 330', category: 'Advanced' },
  { key: 'account_risk_heatmap', label: 'Account Risk Heatmap', href: '/tools/account-risk-heatmap', description: 'Aggregate per-account signals across diagnostic engines into a ranked triage-density view with priority tiers and CSV export.', reference: 'ISA 315 / ISA 520', category: 'Advanced' },
  { key: 'flux_analysis', label: 'Flux Analysis', href: '/flux', description: 'Account-level variance analysis comparing current and prior period balances with materiality-based flagging.', reference: 'ISA 520', category: 'Advanced' },
  { key: 'loan_amortization', label: 'Loan Amortization', href: '/tools/loan-amortization', description: 'Generate period-by-period amortization schedules — standard, interest-only, and balloon loans with extra payments and book journal entry templates.', reference: 'Form input — no upload', category: 'Advanced' },
  { key: 'depreciation', label: 'Depreciation Calculator', href: '/tools/depreciation', description: 'Generate book and MACRS tax depreciation schedules — straight-line, declining balance, SYD, units of production; book vs tax timing reconciliation with deferred tax bridge.', reference: 'IRS Pub 946 / IAS 16 / ASC 360', category: 'Advanced' },
  { key: 'currency_rates', label: 'Multi-Currency Conversion', href: '/tools/multi-currency', description: 'Manage exchange-rate tables and manual rate entries for multi-currency trial balances — ISO 4217 validation, cohort-aware staleness detection, and defense-in-depth rate validation.', reference: 'IAS 21 / ASC 830', category: 'Advanced' },
  { key: 'sod_checker', label: 'Segregation of Duties', href: '/tools/sod', description: 'Analyze user-role and role-permission matrices against a hardcoded SoD rule library — per-user risk ranking with mitigating control suggestions.', reference: 'COSO 2013', category: 'Advanced' },
  { key: 'intercompany_elimination', label: 'Intercompany Elimination', href: '/tools/intercompany', description: 'Upload a multi-entity trial balance to match reciprocal intercompany balances, propose elimination journal entries, and render a consolidation worksheet with mismatch detection.', reference: 'ASC 810 / IFRS 10 / ISA 600', category: 'Advanced' },
  { key: 'w2_reconciliation', label: 'W-2 / W-3 Reconciliation', href: '/tools/w2-reconciliation', description: 'Reconcile payroll YTD to draft W-2s and Form 941 quarterlies before year-end filing. Detects box mismatches, SS wage-base overages, and 941-to-W-2 tie-out gaps.', reference: 'IRC §6051 / Form W-2 / W-3 / 941', category: 'Advanced' },
  { key: 'form_1099', label: '1099 Vendor Threshold Review', href: '/tools/form-1099', description: 'Identify vendors meeting 1099-NEC / 1099-MISC / 1099-INT thresholds. Applies IRS corporate safe-harbor, processor-reported exemptions, and flags vendors needing W-9 on file.', reference: 'IRC §6041 / §6041A / Pub 1220', category: 'Advanced' },
  { key: 'book_to_tax', label: 'Book-to-Tax Reconciliation', href: '/tools/book-to-tax', description: 'Bridge book pretax income to taxable income with a Schedule M-1 / M-3 reconciliation. Rolls deferred taxes under ASC 740 and computes a federal + state tax provision with effective-rate reconciliation.', reference: 'Form 1120 Schedule M-1 / M-3 / ASC 740', category: 'Advanced' },
  { key: 'cash_flow_projector', label: 'Cash Flow Projector', href: '/tools/cash-flow-projector', description: 'Project 90-day cash position across base / stress / best scenarios. Uses AR and AP aging plus recurring flows to flag liquidity breaches and collection / deferral priorities.', reference: 'Direct-method 90-day forecast', category: 'Advanced' },
]

const CATEGORIES: Category[] = ['Core Analysis', 'Testing Suite', 'Advanced']

/* ─── Component ─────────────────────────────────────────────────────── */

export default function ToolsCatalogPage() {
  const { token } = useAuthSession()
  const { favorites, toggleFavorite } = useUserPreferences(token, {
    onError: msg => {
      // Sprint 693: preference load failures were swallowed silently;
      // log as a warning so regressions surface in the console + Sentry
      // breadcrumbs without breaking the page.
      console.warn('[tools] %s', msg)
    },
  })

  // Sprint 757: precompute favorites Set so the per-card inclusion check
  // is O(1) instead of O(favorites.length) × N tools per render.
  const favoritesSet = useMemo(() => new Set(favorites), [favorites])

  return (
    <main id="main-content" className="min-h-screen bg-surface-page">
      <div className="h-[2px] bg-gradient-to-r from-transparent via-sage-500/20 to-transparent" />

      <div className="max-w-6xl mx-auto px-6 pt-8 pb-16">
        <Reveal>
          <div className="mb-8">
            <h1 className="text-3xl md:text-4xl font-serif font-bold text-content-primary">
              Diagnostic Tools
            </h1>
            <p className="text-sm font-sans text-content-secondary mt-1.5">
              {/* Sprint 906 (UX-7): TOOLS also lists utilities, so its length (24) contradicted "eighteen tools". */}
              {CANONICAL_TOOL_COUNT} diagnostic tools plus {TOOLS.length - CANONICAL_TOOL_COUNT} utilities. Pin your favorites for quick access on the dashboard.
            </p>
          </div>
        </Reveal>

        {CATEGORIES.map((category, catIdx) => {
          const categoryTools = TOOLS.filter(t => t.category === category)
          return (
            <Reveal key={category} delay={0.05 * (catIdx + 1)}>
              <div className="mb-10">
                <h2 className="font-serif text-lg font-bold text-content-primary mb-4">{category}</h2>
                <motion.div
                  variants={staggerContainerTight}
                  initial="hidden"
                  animate="visible"
                  className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4"
                >
                  {categoryTools.map(tool => (
                    <motion.div key={tool.key} variants={fadeUp} className="relative group">
                      <Link
                        href={tool.href}
                        className="theme-card p-5 flex flex-col h-full hover:shadow-theme-card-hover transition-all block"
                      >
                        <div className="flex items-center justify-between mb-2">
                          <h3 className="font-serif font-bold text-sm text-content-primary">{tool.label}</h3>
                        </div>
                        {isBetaTool(tool.key) && (
                          <p className="text-[10px] font-sans text-content-tertiary uppercase tracking-wider mb-2">{BETA_TOOL_LABEL}</p>
                        )}
                        {isTaxYearScopedTool(tool.key) && (
                          <p className="text-[10px] font-sans text-content-tertiary uppercase tracking-wider mb-2">{TAX_YEAR_SCOPE_LABEL}</p>
                        )}
                        <p className="text-xs font-sans text-content-secondary flex-1 mb-3">{tool.description}</p>
                        <div className="flex items-center justify-between">
                          <span className="text-[10px] font-sans text-content-tertiary uppercase tracking-wider">
                            {tool.reference}
                          </span>
                          {tool.testCount && (
                            <span className="text-[10px] font-mono text-sage-600 bg-sage-50 px-1.5 py-0.5 rounded border border-sage-200">
                              {tool.testCount} tests
                            </span>
                          )}
                        </div>
                      </Link>
                      <button
                        onClick={(e) => { e.preventDefault(); toggleFavorite(tool.key) }}
                        className="absolute top-3 right-3 w-7 h-7 flex items-center justify-center rounded-lg opacity-0 group-hover:opacity-100 focus-visible:opacity-100 transition-opacity hover:bg-oatmeal-100"
                        aria-label={favoritesSet.has(tool.key) ? 'Remove from favorites' : 'Pin to dashboard'}
                        title={favoritesSet.has(tool.key) ? 'Remove from favorites' : 'Pin to dashboard'}
                      >
                        <svg
                          className={`w-4 h-4 ${favoritesSet.has(tool.key) ? 'text-sage-600 fill-sage-600' : 'text-content-tertiary'}`}
                          fill={favoritesSet.has(tool.key) ? 'currentColor' : 'none'}
                          stroke="currentColor"
                          viewBox="0 0 24 24"
                        >
                          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M11.48 3.499a.562.562 0 011.04 0l2.125 5.111a.563.563 0 00.475.345l5.518.442c.499.04.701.663.321.988l-4.204 3.602a.563.563 0 00-.182.557l1.285 5.385a.562.562 0 01-.84.61l-4.725-2.885a.563.563 0 00-.586 0L6.982 20.54a.562.562 0 01-.84-.61l1.285-5.386a.562.562 0 00-.182-.557l-4.204-3.602a.563.563 0 01.321-.988l5.518-.442a.563.563 0 00.475-.345L11.48 3.5z" />
                        </svg>
                      </button>
                    </motion.div>
                  ))}
                </motion.div>
              </div>
            </Reveal>
          )
        })}
      </div>
    </main>
  )
}
