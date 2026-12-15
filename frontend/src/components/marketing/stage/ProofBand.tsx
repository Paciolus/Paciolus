import Link from 'next/link'
import { STANDARD_SETTERS } from '@/content/authorities'
import { METHODOLOGY_RULE_COUNT } from '@/content/methodology-sources'
import { CANONICAL_TOOL_COUNT, TOTAL_AUTOMATED_TESTS } from '@/content/tool-ledger'

/**
 * ProofBand — Sprint 950 (Product Stage).
 *
 * The one proof band: automated tests · tools · rules · standard-setters.
 * Every number is derived, never typed:
 *   - TOTAL_AUTOMATED_TESTS — sum of the tool ledger's test counts
 *     (tied to backend/tools_registry.py by test_pricing_copy_consistency.py)
 *   - CANONICAL_TOOL_COUNT — the 18-tool catalog (test_catalog_consistency.py)
 *   - METHODOLOGY_RULE_COUNT — rules on the Sources page
 *   - STANDARD_SETTERS — authorities flagged as standard-setters
 *     (tied to backend/standards_registry.py by test_pricing_copy_consistency.py)
 */
export const PROOF_ITEMS = [
  { value: TOTAL_AUTOMATED_TESTS, label: 'Automated tests', sub: 'Across the testing tools' },
  { value: CANONICAL_TOOL_COUNT, label: 'Tools', sub: 'TB · JE · AP · Revenue · Payroll + more' },
  { value: METHODOLOGY_RULE_COUNT, label: 'Rules, each naming its source', sub: 'Or marked as our convention', highlight: true },
  { value: STANDARD_SETTERS.length, label: 'Standard-setters cited', sub: STANDARD_SETTERS.join(' · ') },
] as const

export function ProofBand({
  eyebrow = 'Proof, not adjectives',
  title = 'Every test names its rule.',
}: {
  eyebrow?: string
  title?: string
}) {
  return (
    <section className="ps-proof" aria-labelledby="ps-proof-title">
      <div className="ps-top-sheen" aria-hidden="true" />
      <div className="ps-wrap">
        <div className="ps-section-head ps-center" style={{ marginBottom: 0 }}>
          <span className="ps-eyebrow">{eyebrow}</span>
          <h2 id="ps-proof-title" className="ps-h2 font-serif" style={{ marginTop: 20 }}>
            {title}
          </h2>
        </div>
        <dl className="ps-proof-grid">
          {PROOF_ITEMS.map((item) => (
            <div key={item.label} className="flex flex-col-reverse justify-end">
              <dt>
                {item.label}
                <span className="ps-proof-sub">{item.sub}</span>
              </dt>
              <dd className={`ps-num font-mono${'highlight' in item && item.highlight ? ' ps-hl' : ''}`}>{item.value}</dd>
            </div>
          ))}
        </dl>
        <div className="ps-proof-foot">
          <p>Every test names the rule it applies, or says when a threshold is our own convention.</p>
          <Link href="/sources" className="ps-btn ps-btn-ghost shrink-0">
            Sources &amp; Methodology →
          </Link>
        </div>
      </div>
    </section>
  )
}
