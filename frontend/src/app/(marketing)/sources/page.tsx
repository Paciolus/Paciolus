import type { Metadata } from 'next'
import Link from 'next/link'
import { Callout, DotGridHero, PaperPage, StageSection } from '@/components/marketing/stage'
import { AUTHORITIES, authorityForCode } from '@/content/authorities'
import { MARKETING_IMAGES } from '@/content/marketing-images'
import {
  METHODOLOGY_RULE_COUNT,
  METHODOLOGY_SOURCES,
  RULE_COUNT_BY_KIND,
  type MethodologyRule,
  type SourceKind,
  type ToolMethodology,
} from '@/content/methodology-sources'
import { SOURCE_CHANGE_LOG } from '@/content/source-dates.generated'
import { TOOL_IO } from '@/content/tool-io'
import { TOOL_LEDGER } from '@/content/tool-ledger'
import { OpenOnJump } from './OpenOnJump'
import './sources.css'

/**
 * Sources & Methodology — Sprint 835; Product Stage layout Sprint 954.
 *
 * Paciolus is not an accounting authority. This page shows, for every tool and
 * test, the rule applied, the authority it comes from, and which numbers are
 * Paciolus's own choices. Data: `content/methodology-sources.ts` (checked
 * against `backend/standards_registry.py` in CI), `content/authorities.ts` and
 * `content/tool-io.ts`. Every count on the page is derived from those modules.
 */

export const metadata: Metadata = {
  title: 'Sources & Methodology — Paciolus',
  description:
    'Every Paciolus test, the rule it applies, the standard or statute it comes from, and which thresholds are our own choices.',
  openGraph: {
    title: 'Sources & Methodology — Paciolus',
    description: 'Where every Paciolus rule comes from, and which numbers are ours.',
  },
}

const KIND_LABELS: Record<SourceKind, { label: string; description: string }> = {
  requirement: {
    label: 'Required by a standard or statute',
    description: 'The rule or figure is set by the cited source, such as a filing threshold in the tax code.',
  },
  guidance: {
    label: 'Described by a standard',
    description:
      'The cited source names this as an indicator or a procedure to consider, without prescribing the test or its thresholds.',
  },
  'published-method': {
    label: 'Published method',
    description: 'A statistical or forensic method from published literature, applied as published.',
  },
  convention: {
    label: 'Paciolus convention',
    description:
      'Our own choice: a threshold, weight, band or cut-off that no authority sets. These are defaults for your judgment, not rules.',
  },
}

const KIND_ORDER: SourceKind[] = ['requirement', 'guidance', 'published-method', 'convention']

/** Anchor id of a tool's rule table (jump list target). */
const toolAnchor = (toolKey: string) => `tool-${toolKey.replace(/_/g, '-')}`

/** Splits "T1 Unbalanced Entries" / "AP-T3 …" / "RT-09b …" into the test id and its name; other tests have no id. */
function splitTest(test: string): { code: string | null; name: string } {
  const space = test.indexOf(' ')
  const head = space > 0 ? test.slice(0, space) : ''
  if (/^(?:[A-Z]{1,4}-)?T?\d{1,2}[a-z]?$/.test(head)) return { code: head, name: test.slice(space + 1) }
  return { code: null, name: test }
}

function citedCodesByAuthority(): Map<string, string[]> {
  const byAuthority = new Map<string, Set<string>>()
  for (const tool of METHODOLOGY_SOURCES) {
    for (const rule of tool.rules) {
      for (const code of rule.sources) {
        const authority = authorityForCode(code)
        if (!authority) continue
        if (!byAuthority.has(authority.key)) byAuthority.set(authority.key, new Set())
        byAuthority.get(authority.key)!.add(code)
      }
    }
  }
  return new Map([...byAuthority].map(([key, codes]) => [key, [...codes].sort()]))
}

function KindBadge({ kind }: { kind: SourceKind }) {
  return <span className={`ps-sources-kind ps-sources-kind-${kind}`}>{KIND_LABELS[kind].label}</span>
}

function KindsPanel() {
  const toolCount = METHODOLOGY_SOURCES.filter(t => t.toolKey !== 'composite_risk_score').length
  const summary = KIND_ORDER.map(kind => `${KIND_LABELS[kind].label}: ${RULE_COUNT_BY_KIND[kind]}`).join('; ')

  return (
    <div className="ps-card ps-sources-kinds">
      <div className="ps-sources-kinds-top">
        <p className="ps-body-l max-w-[560px]">
          <span className="font-mono">{METHODOLOGY_RULE_COUNT}</span> rules across the{' '}
          <span className="font-mono">{toolCount}</span> tools and the composite risk score, each marked with one of four
          kinds of basis.
        </p>
        <div className="ps-sources-total">
          <span className="ps-num font-mono" data-testid="kinds-total">
            {METHODOLOGY_RULE_COUNT}
          </span>
          <span className="ps-sources-total-label">Rules</span>
        </div>
      </div>

      <div
        className="ps-sources-bar"
        role="img"
        aria-label={`${METHODOLOGY_RULE_COUNT} rules by kind of basis. ${summary}.`}
        data-testid="kinds-bar"
      >
        {KIND_ORDER.map(kind => (
          <i
            key={kind}
            className={`ps-sources-swatch-${kind}`}
            style={{ flexGrow: RULE_COUNT_BY_KIND[kind] }}
            data-kind={kind}
            data-count={RULE_COUNT_BY_KIND[kind]}
          />
        ))}
      </div>

      <dl className="ps-sources-legend">
        {KIND_ORDER.map(kind => (
          <div key={kind} data-testid={`kind-${kind}`}>
            <dt>
              <span className={`ps-sources-sw ps-sources-swatch-${kind}`} aria-hidden="true" />
              {KIND_LABELS[kind].label}
            </dt>
            <dd>
              <span className="ps-num font-mono ps-sources-legend-num" data-testid={`kind-count-${kind}`}>
                {RULE_COUNT_BY_KIND[kind]}
              </span>
              <span className="ps-sources-of font-mono">of {METHODOLOGY_RULE_COUNT}</span>
              <p>{KIND_LABELS[kind].description}</p>
            </dd>
          </div>
        ))}
      </dl>
    </div>
  )
}

function AuthoritiesGrid() {
  const cited = citedCodesByAuthority()
  const listed = AUTHORITIES.filter(a => cited.has(a.key))
  const books = listed.filter(a => !a.url)
  const issuers = listed.filter(a => a.url)

  const card = (authority: (typeof AUTHORITIES)[number], wide = false) => (
    <li key={authority.key} className={`ps-card ps-sources-au${wide ? ' ps-sources-au-wide' : ''}`} data-testid={`authority-${authority.key}`}>
      <div className="ps-sources-au-text">
        <h3 className="font-serif">{authority.name}</h3>
        <p className="ps-sources-au-what">{authority.description}</p>
      </div>
      <ul className="ps-sources-codes" aria-label={`Codes cited from ${authority.name}`}>
        {cited.get(authority.key)!.map(code => (
          <li key={code} className="font-mono">
            {code}
          </li>
        ))}
      </ul>
      <p className="ps-sources-read">
        {authority.url ? (
          <a href={authority.url} target="_blank" rel="noopener noreferrer" className="ps-sources-read-link">
            Where to read it
          </a>
        ) : (
          <span className="ps-sources-read-label">Available from libraries and booksellers</span>
        )}
        <span className="ps-sources-access">{authority.access}</span>
      </p>
    </li>
  )

  return (
    <ul className="ps-sources-auth">
      {issuers.map(a => card(a))}
      {books.map(a => card(a, true))}
    </ul>
  )
}

function ToolIoTable() {
  return (
    <div className="ps-card ps-sources-io">
      <table className="ps-table ps-sources-io-table">
        <thead>
          <tr>
            <th scope="col">Tool</th>
            <th scope="col">You provide</th>
            <th scope="col">Paciolus</th>
            <th scope="col">You get</th>
          </tr>
        </thead>
        <tbody>
          {TOOL_LEDGER.map(tool => {
            const io = TOOL_IO.find(row => row.id === tool.id)
            if (!io) return null
            return (
              <tr key={tool.id}>
                <th scope="row" className="font-serif">
                  <span className="font-mono ps-sources-io-num">{tool.number}.</span> {tool.name}
                </th>
                <td data-label="You provide">{io.input}</td>
                <td data-label="Paciolus">{io.does}</td>
                <td data-label="You get">{io.outputs}</td>
              </tr>
            )
          })}
        </tbody>
      </table>
    </div>
  )
}

function RuleRow({ rule }: { rule: MethodologyRule }) {
  const { code, name } = splitTest(rule.test)
  return (
    <tr>
      <th scope="row" className="ps-sources-rule-test">
        {code && <span className="ps-sources-rule-code font-mono">{code}</span>}
        {code && ' '}
        <span className="ps-sources-rule-name">{name}</span>
      </th>
      <td className="ps-sources-rule-text">
        <p>{rule.rule}</p>
        {rule.note && <p className="ps-sources-rule-note">{rule.note}</p>}
        {rule.configurable && <p className="ps-sources-rule-cf font-mono">You can change this for a run.</p>}
      </td>
      <td className="ps-sources-rule-basis">
        <KindBadge kind={rule.kind} />
        {rule.sources.length > 0 && <p className="ps-sources-rule-src font-mono">{rule.sources.join(' · ')}</p>}
      </td>
    </tr>
  )
}

function ToolTable({ tool, open }: { tool: ToolMethodology; open: boolean }) {
  const testCount = TOOL_LEDGER.find(t => t.id === tool.toolKey)?.testCount ?? null
  const headingId = `${toolAnchor(tool.toolKey)}-heading`
  return (
    <section id={toolAnchor(tool.toolKey)} className="ps-card ps-sources-tool" aria-labelledby={headingId} data-testid="tool-table">
      <div className="ps-sources-tool-hd">
        <h3 id={headingId} className="font-serif">
          {tool.toolName}
        </h3>
        <div className="ps-sources-tool-meta">
          <span className="ps-chip font-mono">{tool.rules.length} rules</span>
          {testCount !== null && <span className="ps-chip font-mono">{testCount} tests</span>}
        </div>
      </div>
      <details className="ps-sources-tool-body" open={open}>
        <summary className="ps-sources-tool-toggle">
          <span className="ps-sources-when-closed">Show the {tool.rules.length} rules</span>
          <span className="ps-sources-when-open">Hide the rules</span>
        </summary>
        <table className="ps-sources-rules">
          <caption className="sr-only">Rules applied by {tool.toolName}</caption>
          <colgroup>
            <col className="ps-sources-col-test" />
            <col />
            <col className="ps-sources-col-basis" />
          </colgroup>
          <thead className="sr-only">
            <tr>
              <th scope="col">Test</th>
              <th scope="col">What it does</th>
              <th scope="col">Basis</th>
            </tr>
          </thead>
          <tbody>
            {tool.rules.map(rule => (
              <RuleRow key={rule.test} rule={rule} />
            ))}
          </tbody>
        </table>
      </details>
    </section>
  )
}

export default function SourcesPage() {
  return (
    <main id="main-content">
      <DotGridHero className="ps-sources-hero" glow={false}>
        <div className="ps-wrap">
          <div className="ps-sources-hero-row">
            <div>
              <span className="ps-eyebrow">Sources &amp; Methodology</span>
              <h1 className="ps-display-m ps-grad-text font-serif ps-sources-h1">Every rule, and where it comes from.</h1>
              <p className="ps-lead ps-sources-lead">
                Paciolus is not an accounting or auditing authority. Our tools apply rules published by the bodies that
                set them, and present the results conveniently. This page lists, for every test, the rule it applies, the
                source it comes from, and which numbers are our own choices, so you can check our work against the
                original.
              </p>
              <p className="ps-sources-disc">
                <b>Nothing here is an audit opinion or a substitute for your professional judgment.</b> Where a standard
                is cited, read the standard itself; we cite at the level of the standard and do not quote paragraph
                numbers we have not confirmed.
              </p>
            </div>
            <div className="ps-sources-vis">
              <div className="ps-glow" aria-hidden="true" />
              <PaperPage
                image={MARKETING_IMAGES.memoScore}
                crop={{ view: [560, 480], img: 672, at: [-48, -128] }}
                className="ps-sources-paper"
              />
              <Callout className="ps-sources-callout">
                Sample memo · &ldquo;Paciolus conventions, not measures prescribed by any standard&rdquo;
              </Callout>
            </div>
          </div>
        </div>
      </DotGridHero>

      <StageSection id="kinds" eyebrow="How to read each rule" title="Four kinds of basis." alt bordered>
        <KindsPanel />
      </StageSection>

      <StageSection id="authorities" eyebrow="The authorities we cite" title="Read the source yourself.">
        <AuthoritiesGrid />
      </StageSection>

      <StageSection
        id="inputs-outputs"
        title="What each tool takes, does and gives"
        lede="What you provide, what Paciolus computes, and the files you get back. The conclusions are yours."
        alt
        bordered
      >
        <ToolIoTable />
      </StageSection>

      <StageSection
        id="tools"
        eyebrow="Tool by tool"
        title="Open a tool to see each test."
        lede="Thresholds marked as Paciolus conventions are starting points; where a tool lets you change one for a run, the rule says so."
        bordered
      >
        <OpenOnJump />
        <div className="ps-sources-tt">
          <nav className="ps-card ps-sources-index" aria-label="Jump to a tool">
            <p className="ps-sources-index-hd font-mono">
              {METHODOLOGY_SOURCES.length} sections · {METHODOLOGY_RULE_COUNT} rules
            </p>
            <ul>
              {METHODOLOGY_SOURCES.map(tool => (
                <li key={tool.toolKey}>
                  <a href={`#${toolAnchor(tool.toolKey)}`} data-testid="jump-link">
                    {tool.toolName}
                    <span className="font-mono">{tool.rules.length}</span>
                  </a>
                </li>
              ))}
            </ul>
          </nav>
          <div className="ps-sources-tools">
            {METHODOLOGY_SOURCES.map((tool, i) => (
              <ToolTable key={tool.toolKey} tool={tool} open={i === 0} />
            ))}
          </div>
        </div>

        <p className="ps-small ps-sources-tell">
          Think a citation here is wrong or out of date?{' '}
          <Link href="/contact" className="ps-link ps-no-arrow underline">
            Tell us
          </Link>{' '}
          and we will check it against the source and correct it.
        </p>
      </StageSection>

      {/* Sprint 975: one dated line per change users can see, from backend/source_currency.py CHANGE_LOG. */}
      <StageSection id="changes" title="Change log" lede="One dated line per change you can see, newest first." alt>
        <ol className="ps-card ps-sources-log" data-testid="source-change-log">
          {SOURCE_CHANGE_LOG.map(entry => (
            <li key={`${entry.on}-${entry.text}`}>
              <time dateTime={entry.on} className="font-mono">
                {entry.on}
              </time>
              <span>{entry.text}</span>
            </li>
          ))}
        </ol>
      </StageSection>
    </main>
  )
}
