import Link from 'next/link'
import { DotGridHero, ProductFrame, StageSection, type Crop } from '@/components/marketing/stage'
import { MARKETING_IMAGES, type MarketingImage } from '@/content/marketing-images'
import { BETA_TOOL_LABEL, CANONICAL_TOOL_COUNT, isBetaTool, TOOL_LEDGER } from '@/content/tool-ledger'
import './demo.css'

/**
 * Platform Demo Page — Sprint 953 (Product Stage).
 *
 * A three-screen tour of real product frames on the sample trial balance
 * (Upload → Flagged items → Memo), a free-trial block right under it, and the
 * full tool suite. No account required. Sprint 953 removed the mock tab
 * explorer (DemoTabExplorer).
 *
 * The tool cards are keyed by `TOOL_LEDGER` id: test counts and Beta tags come
 * from the ledger, and a tool missing here fails the build (see below), so the
 * suite stays in step with backend/tools_registry.py.
 *
 * ThemeProvider: /demo is in DARK_ROUTES — inherits the obsidian stage.
 */

interface DemoTool {
  /** `TOOL_LEDGER` id. */
  id: string
  title: string
  description: string
  cluster: 'Analyze' | 'Detect' | 'Validate' | 'Assess'
}

// Every tool is on Solo and above (all paid plans include all of them).
const TIER_LABEL = 'Solo'

const DEMO_TOOLS: DemoTool[] = [
  { id: 'trial_balance', title: 'Trial Balance Diagnostics', description: 'Anomaly detection, ratio analysis, lead sheet mapping, and financial statement generation.', cluster: 'Analyze' },
  { id: 'multi_period', title: 'Multi-Period Comparison', description: 'Compare up to three periods side-by-side with variance analysis and budget tracking.', cluster: 'Analyze' },
  { id: 'journal_entry_testing', title: 'Journal Entry Testing', description: "Benford's Law, structural validation, and statistical anomaly detection across the GL.", cluster: 'Detect' },
  { id: 'revenue_testing', title: 'Revenue Testing', description: 'Revenue analytics plus contract-aware recognition timing and cut-off analysis.', cluster: 'Detect' },
  { id: 'ap_testing', title: 'AP Payment Testing', description: 'Duplicate payments, vendor concentration, and patterns associated with fraud schemes across payables.', cluster: 'Validate' },
  { id: 'bank_reconciliation', title: 'Bank Reconciliation', description: 'Match bank transactions against the general ledger and list the reconciling items.', cluster: 'Validate' },
  { id: 'statistical_sampling', title: 'Statistical Sampling', description: 'MUS and random sampling with Stringer bounds, for your sampling procedures.', cluster: 'Analyze' },
  { id: 'payroll_testing', title: 'Payroll Testing', description: 'Ghost-employee indicators, duplicate payments, and payroll anomaly analysis.', cluster: 'Detect' },
  { id: 'three_way_match', title: 'Three-Way Match', description: 'PO-Invoice-Receipt matching with exact PO# linkage and procurement variance analysis.', cluster: 'Validate' },
  { id: 'ar_aging', title: 'AR Aging Analysis', description: 'Receivables aging with concentration risk, stale balances, and allowance adequacy.', cluster: 'Assess' },
  { id: 'fixed_asset_testing', title: 'Fixed Asset Testing', description: 'PP&E depreciation, useful life and residual value anomaly detection.', cluster: 'Assess' },
  { id: 'inventory_testing', title: 'Inventory Testing', description: 'Unit cost outliers, slow-moving detection and valuation anomalies.', cluster: 'Assess' },
  { id: 'sod_checker', title: 'Segregation of Duties', description: 'User-role and role-permission matrices checked against an SoD rule library, ranked per user.', cluster: 'Validate' },
  { id: 'intercompany_elimination', title: 'Intercompany Elimination', description: 'Reciprocal balance matching across entities, proposed elimination entries, consolidation worksheet.', cluster: 'Validate' },
  { id: 'w2_reconciliation', title: 'W-2 / W-3 Reconciliation', description: 'Payroll YTD reconciled to draft W-2s and Form 941 quarterlies before year-end filing.', cluster: 'Validate' },
  { id: 'form_1099', title: '1099 Vendor Threshold Review', description: '1099-NEC / MISC / INT threshold detection with corporate safe-harbour and processor exemptions.', cluster: 'Validate' },
  { id: 'book_to_tax', title: 'Book-to-Tax Reconciliation', description: 'Book pretax income bridged to taxable income with Schedule M-1 / M-3 and a deferred-tax roll.', cluster: 'Analyze' },
  { id: 'cash_flow_projector', title: 'Cash Flow Projector', description: '90-day cash position across base, stress and best scenarios with liquidity-breach flagging.', cluster: 'Analyze' },
]

// The suite must list exactly the ledger's tools.
const missing = TOOL_LEDGER.filter(t => !DEMO_TOOLS.some(d => d.id === t.id)).map(t => t.id)
if (missing.length > 0 || DEMO_TOOLS.length !== CANONICAL_TOOL_COUNT) {
  throw new Error(`demo page: tool suite out of step with TOOL_LEDGER (missing: ${missing.join(', ') || 'none'})`)
}

const testCount = (id: string): number | null => TOOL_LEDGER.find(t => t.id === id)?.testCount ?? null

interface TourStep {
  title: string
  caption: string
  label: string
  image: MarketingImage
  crop: Crop
}

// M-5 (Council 2026-12-15; CEO 2026-12-16): five headline memos to download, all made by
// Paciolus from synthetic data for the fictional Example Company, Inc. (Sprint 972 L-11).
// The page counts are checked against the files by backend/tests/test_demo_sample_memos.py.
interface SampleMemo {
  title: string
  href: string
  pages: number
}

const SAMPLE_MEMOS: SampleMemo[] = [
  { title: 'Trial Balance Diagnostic', href: '/samples/paciolus-sample-trial-balance-diagnostic.pdf', pages: 17 },
  { title: 'Journal Entry Testing', href: '/samples/paciolus-sample-je-testing-memo.pdf', pages: 14 },
  { title: 'AP Payment Testing', href: '/samples/paciolus-sample-ap-payment-testing.pdf', pages: 11 },
  { title: 'Revenue Testing', href: '/samples/paciolus-sample-revenue-testing.pdf', pages: 11 },
  { title: 'Bank Reconciliation', href: '/samples/paciolus-sample-bank-reconciliation.pdf', pages: 8 },
]

// Crops: 397 x 300 viewports (d2-product/src/demo.html); the screenshot offsets were refit in Sprint 967
// for the frames retaken in the E2 app look (scripts/capture-marketing-frames.mjs logs the block positions).
const TOUR: TourStep[] = [
  {
    title: 'Upload',
    caption: 'A data-readiness check and column detection on the uploaded file. Sample data.',
    label: 'Upload',
    image: MARKETING_IMAGES.preflight,
    crop: { view: [397, 300], img: 1270, at: [-249, -291] },
  },
  {
    title: 'Flagged items',
    caption: 'Trial Balance Diagnostics on a sample trial balance: accounts flagged for review.',
    label: 'Flagged items',
    image: MARKETING_IMAGES.findings,
    crop: { view: [397, 300], img: 1361, at: [-267, -85] },
  },
  {
    title: 'Memo',
    caption: 'A Journal Entry Testing memo in its default layout. Sample data.',
    label: 'Memo',
    image: MARKETING_IMAGES.jeMemo,
    crop: { view: [397, 300], img: 470, at: [-28, -200] },
  },
]

export default function DemoPage() {
  return (
    <main id="main-content">
      {/* ── Hero + three-screen tour ─────────────────────────────── */}
      <DotGridHero className="ps-demo-hero" glow={{ width: 1200, height: 620, top: 520 }}>
        <div className="ps-wrap">
          <span className="ps-eyebrow ps-plain">Sample outputs on synthetic data</span>
          <h1 className="ps-display ps-grad-text font-serif">See Paciolus on a sample trial balance.</h1>
          <p className="ps-lead ps-demo-lead">
            Explore all eighteen audit diagnostic tools using synthetic data.
            Every test names the rule it applies, or says when a threshold is our own convention.
          </p>
          <p className="ps-demo-tag">
            <span className="ps-dot" aria-hidden="true" />
            No account required
          </p>
        </div>

        {/*
          Tour slot. The product video is parked (CEO 2026-12-14, Sprint 949);
          when it is recorded it replaces this <ol> — keep the free-trial block
          below directly under it.
        */}
        <ol className="ps-demo-tour" aria-label="Tour of the product on sample data">
          {TOUR.map((step, i) => (
            <li key={step.title} className="ps-demo-step">
              <div className="ps-demo-step-frame">
                <ProductFrame image={step.image} label={step.label} crop={step.crop} priority={i === 0} />
                {i < TOUR.length - 1 && (
                  <span className="ps-demo-arrow" aria-hidden="true">
                    →
                  </span>
                )}
              </div>
              <div className="ps-demo-cap">
                <b>{String(i + 1).padStart(2, '0')}</b>
                <div>
                  <h2 className="font-serif">{step.title}</h2>
                  <p>{step.caption}</p>
                </div>
              </div>
            </li>
          ))}
        </ol>

        {/* ── Sample memos (M-5), between the tour and the free trial ── */}
        <div className="ps-wrap">
          <section className="ps-demo-samples" aria-labelledby="demo-samples-title">
            <span className="ps-eyebrow">Sample memos</span>
            <h2 id="demo-samples-title" className="font-serif">
              Download the memos the tools produce.
            </h2>
            <p className="ps-body-l">
              Each PDF was made by Paciolus from synthetic data for a fictional company, Example Company, Inc.
              Names, figures and findings are invented.
            </p>
            <ul className="ps-demo-sample-list">
              {SAMPLE_MEMOS.map(memo => (
                <li key={memo.href} data-testid="demo-sample-memo">
                  <a href={memo.href} className="ps-link">
                    {memo.title}
                  </a>
                  <span className="ps-small"> — PDF, {memo.pages} pages</span>
                </li>
              ))}
            </ul>
          </section>
        </div>

        {/* ── Free trial, right under the tour ──────────────────── */}
        <div className="ps-wrap">
          <div className="ps-card ps-demo-trial">
            <div>
              <span className="ps-eyebrow">Your own trial balance</span>
              <h2 className="font-serif">Run the tools on your own trial balance.</h2>
              <p className="ps-body-l">
                Start the 7-day trial and run the tools on your own trial balance. A card is required;
                you are not charged until the trial ends, and you can cancel before then.
              </p>
            </div>
            <div className="ps-demo-trial-side">
              <div className="ps-btn-row">
                <Link href="/register" className="ps-btn ps-btn-primary ps-btn-lg">
                  Start free
                </Link>
                <Link href="/pricing" className="ps-btn ps-btn-ghost ps-btn-lg">
                  View pricing
                </Link>
              </div>
              <p className="ps-small">Free plan, no card. Solo: 7-day trial.</p>
            </div>
          </div>
        </div>
      </DotGridHero>

      {/* ── The Complete Tool Suite ───────────────────────────────── */}
      <StageSection
        eyebrow={`${CANONICAL_TOOL_COUNT} tools`}
        title="The Complete Tool Suite"
        lede="All eighteen tools included with every paid plan."
      >
        <ul className="ps-demo-suite">
          {DEMO_TOOLS.map(tool => {
            const tests = testCount(tool.id)
            return (
              <li key={tool.id} data-testid="demo-tool">
                <div className="ps-card ps-demo-tool">
                  <div className="ps-demo-tool-top">
                    <span className="ps-demo-tier">{TIER_LABEL}</span>
                    {tests !== null && (
                      <span className="ps-demo-tests font-mono">
                        <b>{tests}</b> tests
                      </span>
                    )}
                  </div>
                  <h3 className="font-serif">{tool.title}</h3>
                  <p>{tool.description}</p>
                  <div className="ps-demo-tool-foot">
                    <span className="ps-demo-cat">{tool.cluster}</span>
                    {isBetaTool(tool.id) && <span className="ps-beta">{BETA_TOOL_LABEL}</span>}
                  </div>
                </div>
              </li>
            )
          })}
        </ul>
        <p className="ps-small ps-demo-note">
          All data shown on this page is synthetic. No client information is used or stored.
        </p>
      </StageSection>
    </main>
  )
}
