import Link from 'next/link'
import { Callout, ProductFrame, StageSection } from '@/components/marketing/stage'
import { DataFlowDiagram } from '@/components/trust/DataFlowDiagram'
import { MARKETING_IMAGES } from '@/content/marketing-images'
import { RETENTION_STATEMENT, SHARE_RETENTION, STORAGE_STATEMENT, WE_DONT_KEEP, WE_KEEP } from '@/content/storage-statement'
import './approach.css'

// Sprint 861: the "Traditional SaaS vs Paciolus" comparison was unsourced.
// This table says only what happens to each kind of data. Sprint 952: the
// parenthetical in two rows is shown as a small note under the name.
const dataRows: { what: string; note?: string; where: string; howLong: string }[] = [
  { what: 'Uploaded file', where: 'Server memory', howLong: 'For the request. A previewed PDF or workbook: up to 10 minutes' },
  { what: 'Account and client list', where: 'Our database', howLong: 'While your account is open (see backups below)' },
  { what: 'Analysis summary', note: 'totals, ratios, row counts, flagged account names', where: 'Our database', howLong: 'While your account is open' },
  { what: 'What you enter in an engagement', where: 'Our database', howLong: 'While your account is open' },
  { what: 'Report you share by link', note: 'the complete file', where: 'Our storage provider', howLong: 'Up to 24 hours (Professional) or 48 hours (Enterprise), then deleted' },
  { what: 'Database backups', note: 'everything above except shared reports', where: 'A separate storage provider', howLong: '30 daily and 3 monthly copies; a deleted account stays in older backups for up to about 90 days' },
]

/**
 * Sprint 952: the store list (one source with the rest of the site,
 * content/storage-statement.ts) grouped under sub-headings. Groups pick items
 * by their text so a reworded item fails `ApproachPage.test.tsx` (every item
 * must appear exactly once) instead of silently vanishing.
 */
const pick = (...starts: string[]) =>
  starts.map(start => {
    const item = WE_KEEP.find(i => i.startsWith(start))
    return item ?? start
  })

const STORE_GROUPS: { title: string; items: string[] }[][] = [
  [
    { title: 'Account', items: pick('Your account information', 'Client metadata') },
    {
      title: 'Analyses',
      items: pick(
        'A summary of each analysis',
        'Names of accounts a tool flagged',
        'Counts of which tools you run',
        'The first characters of an uploaded file',
        'Adjusting entries you are drafting',
        'A currency rate table you load',
        'Reports you share by link',
      ),
    },
  ],
  [
    { title: 'Engagements', items: pick('What you enter in an engagement') },
    {
      title: 'Security & billing',
      items: pick('Your signed-in sessions', 'A security log of actions', 'Billing records', 'A daily backup of everything above'),
    },
    { title: 'Firms', items: pick('For firms:') },
  ],
]

const securityAdvantages = [
  'Uploaded files are not kept, so a breach of our database would not expose them',
  'The database does hold what you enter in an engagement, including misstatement amounts and analytical expectations',
  `A report you share by link is held by our storage provider for ${SHARE_RETENTION}`,
]

const tradeOffs = [
  'History keeps summaries only — to re-run a test you upload the file again',
  'Line-level detail (individual flagged entries) lives in the exports you download, not in your Paciolus history',
  'Trend views use saved summary totals, not your original files',
]

const furtherReading = [
  { href: '/privacy', title: 'Privacy Policy', body: 'Full details on data collection, usage, and your rights.' },
  { href: '/trust', title: 'Trust & Security', body: 'Security controls, what we keep, and what we do not claim.' },
  { href: '/terms', title: 'Terms of Service', body: 'Platform usage terms, limitations, and professional disclaimers.' },
]

const jumps = [
  { href: '#flow-upload', label: 'A file you upload' },
  { href: '#flow-share', label: 'A report you share' },
  { href: '#what-we-store', label: 'What we store' },
  { href: '#breach', label: 'If we were breached' },
]

const two = (n: number) => String(n).padStart(2, '0')

export default function ApproachPage() {
  return (
    <main id="main-content">
      {/* 1. Hero — the page's one statement of how uploads are handled */}
      <section className="ps-hero ps-approach-hero">
        <div className="ps-hero-grid" aria-hidden="true" />
        <div className="ps-wrap">
          <div className="ps-approach-hero-row">
            <div>
              <span className="ps-eyebrow">Our approach</span>
              <h1 className="ps-display-m ps-grad-text font-serif" style={{ marginTop: 24 }}>
                How we handle your data.
              </h1>
              <p className="ps-lead" style={{ marginTop: 28 }}>
                {STORAGE_STATEMENT} Here is exactly what, and for how long.
              </p>
              <nav className="ps-approach-jumps" aria-label="On this page">
                {jumps.map(j => (
                  <a key={j.href} href={j.href} className="ps-chip">
                    {j.label}
                  </a>
                ))}
              </nav>
            </div>
            <div className="ps-approach-vis">
              <div className="ps-glow" aria-hidden="true" />
              <ProductFrame
                image={MARKETING_IMAGES.results}
                label="After analysis"
                crop={{ view: [480, 352], img: 1920, at: [-720, -110] }}
                priority
              />
              <Callout>Sample data</Callout>
            </div>
          </div>
        </div>
      </section>

      {/* 2. The two flows (Sprint 862 diagram, redrawn in Sprint 952) */}
      <StageSection id="flows" eyebrow="Two flows" title="What happens to a file, step by step." alt bordered>
        <DataFlowDiagram />
      </StageSection>

      {/* 3. Data table (Sprint 861) */}
      <StageSection id="retention" eyebrow="Retention" title="What happens to each kind of data.">
        <div className="ps-card ps-approach-table-card">
          <table className="ps-table">
            <thead>
              <tr>
                <th scope="col">What</th>
                <th scope="col">Where</th>
                <th scope="col">How long</th>
              </tr>
            </thead>
            <tbody>
              {dataRows.map(row => (
                <tr key={row.what}>
                  <td className="ps-strong">
                    {row.what}
                    {row.note && <span className="ps-approach-note">{row.note}</span>}
                  </td>
                  <td>
                    <span className="ps-approach-where">{row.where}</span>
                  </td>
                  <td>{row.howLong}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="ps-small" style={{ marginTop: 22, maxWidth: 860 }}>
          {RETENTION_STATEMENT}
        </p>
      </StageSection>

      {/* 4. What we store, and what we don't keep */}
      <StageSection id="what-we-store" eyebrow="The full list" title="What we store, and what we don’t keep." alt bordered>
        <div className="ps-approach-stores">
          <div className="ps-card ps-approach-sgroups">
            <h3 className="sr-only">What we store</h3>
            {STORE_GROUPS.map((column, c) => (
              <div key={c} className="ps-approach-scol">
                {column.map(group => (
                  <div key={group.title} className="ps-approach-sg">
                    <h4 className="font-mono">{group.title}</h4>
                    <ul>
                      {group.items.map(item => (
                        <li key={item}>{item}</li>
                      ))}
                    </ul>
                  </div>
                ))}
              </div>
            ))}
          </div>
          <div className="ps-card ps-approach-nokeep">
            <span className="ps-eyebrow">Not kept</span>
            <h3 className="font-serif">What we don&rsquo;t keep</h3>
            <ul>
              {WE_DONT_KEEP.map(item => (
                <li key={item}>{item}</li>
              ))}
            </ul>
          </div>
        </div>
      </StageSection>

      {/* 5. If we were breached */}
      <StageSection id="breach" eyebrow="Worst case" title="What this means if we were breached.">
        <ul className="ps-approach-three">
          {securityAdvantages.map((advantage, i) => (
            <li key={advantage} className="ps-card">
              <span className="ps-num" aria-hidden="true">
                {two(i + 1)}
              </span>
              <p>{advantage}</p>
            </li>
          ))}
        </ul>
      </StageSection>

      {/* 6. Trade-offs — honest disclosure */}
      <section id="trade-offs" className="ps-section ps-alt ps-bordered">
        <div className="ps-wrap">
          <div className="ps-approach-trade">
            <div>
              <span className="ps-eyebrow">Trade-offs</span>
              <h2 className="ps-h2 font-serif" style={{ marginTop: 20 }}>
                Not keeping your uploads has real trade-offs.
              </h2>
              <p className="ps-body-l" style={{ marginTop: 18 }}>
                We believe in transparency. We made this choice deliberately.
              </p>
            </div>
            <ol>
              {tradeOffs.map((tradeOff, i) => (
                <li key={tradeOff}>
                  <span aria-hidden="true">{two(i + 1)}</span>
                  {tradeOff}
                </li>
              ))}
            </ol>
          </div>
        </div>
      </section>

      {/* 7. Further reading */}
      <section className="ps-section ps-tight" aria-labelledby="further-reading">
        <div className="ps-wrap">
          <h2 id="further-reading" className="ps-eyebrow ps-approach-reading-head">
            Further reading
          </h2>
          <div className="ps-approach-reading">
            {furtherReading.map(link => (
              <Link key={link.href} href={link.href} className="ps-card">
                <h3 className="font-serif">{link.title}</h3>
                <p>{link.body}</p>
              </Link>
            ))}
          </div>
        </div>
      </section>
    </main>
  )
}
