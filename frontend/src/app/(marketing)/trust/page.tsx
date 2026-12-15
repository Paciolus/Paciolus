import type { ReactNode } from 'react'
import Link from 'next/link'
import { StageSection } from '@/components/marketing/stage'
import { CONTROL_DOMAINS, ControlMatrix } from '@/components/trust/ControlMatrix'
import { SHARE_RETENTION, STORAGE_DETAIL_LABEL, UPLOAD_HANDLING, WHAT_WE_KEEP } from '@/content/storage-statement'
import { downloadableArtifacts, incidentStatements, policyDocuments, securityControls, trustFaq, vendorFacts } from '@/content/trust'
import './trust.css'

const CONTROL_COUNT = securityControls.length
const DOMAIN_COUNT = CONTROL_DOMAINS.length
const LARGEST_DOMAIN = Math.max(...CONTROL_DOMAINS.map(d => d.controls.length))

const jumps = [
  { label: 'Your data', href: '#transparency' },
  { label: 'Controls', href: '#controls' },
  { label: 'What we don’t claim', href: '#certifications' },
  { label: 'Vendor review', href: '#vendor-review' },
  { label: 'Questions', href: '#questions' },
  { label: 'Incidents', href: '#playbook' },
  { label: 'Documents', href: '#artifacts' },
]

const documents = [
  ...policyDocuments.map(doc => ({ label: doc.label, href: doc.href, description: doc.description, type: 'Policy' })),
  ...downloadableArtifacts.map(doc => ({ label: doc.label, href: doc.href, description: doc.description, type: doc.type })),
]

const SECURITY_CONTACT = vendorFacts.find(f => f.term === 'Security contact')?.detail

/** Links "Subprocessor List" inside a vendor-review fact. */
function factDetail(detail: string): ReactNode {
  const name = 'Subprocessor List'
  const at = detail.indexOf(name)
  if (at < 0) return detail
  return (
    <>
      {detail.slice(0, at)}
      <Link href="/subprocessors">{name}</Link>
      {detail.slice(at + name.length)}
    </>
  )
}

/** An answer starting "No. …" → a "No." label and the rest of the answer, unchanged. */
function splitAnswer(answer: string): { label?: string; rest: string } {
  return answer.startsWith('No. ') ? { label: 'No.', rest: answer.slice(4) } : { rest: answer }
}

/**
 * Trust Center — Sprint 820 server component, redrawn in the Product Stage look
 * in Sprint 952. Data lives in `content/trust.ts` and
 * `content/storage-statement.ts`; the full store / don't-keep lists live on
 * /approach, and the short "Your data" card here (the `#transparency` anchor
 * that "See exactly what we keep" links to) points there.
 */
export default function TrustAndSecurity() {
  return (
    <main id="main-content">
      {/* ── Hero: summary, jump links, control counts ─────────── */}
      <section className="ps-hero ps-trust-hero">
        <div className="ps-hero-grid" aria-hidden="true" />
        <div className="ps-wrap">
          <div className="ps-trust-hero-row">
            <div>
              <span className="ps-eyebrow">Trust &amp; security</span>
              <h1 className="ps-display ps-grad-text font-serif" style={{ marginTop: 24 }}>
                Trust Center
              </h1>
              <p className="ps-lead" style={{ marginTop: 26, maxWidth: 560 }}>
                How we protect your data, what we keep, and the documents you can check.
              </p>
              <nav className="ps-trust-jumps" aria-label="Page sections">
                {jumps.map(link => (
                  <a key={link.href} href={link.href}>
                    {link.label}
                  </a>
                ))}
              </nav>
            </div>
            <div className="ps-trust-panel">
              <div className="ps-glow" aria-hidden="true" />
              <div className="ps-frame">
                <div className="ps-frame-bar" aria-hidden="true">
                  <i />
                  <i />
                  <i />
                  <span className="ps-frame-url">Implemented controls</span>
                </div>
                <dl className="ps-trust-stats">
                  <div>
                    <dt>Security controls</dt>
                    <dd className="ps-num ps-hl">{CONTROL_COUNT}</dd>
                  </div>
                  <div>
                    <dt>Control domains</dt>
                    <dd className="ps-num">{DOMAIN_COUNT}</dd>
                  </div>
                </dl>
                <ul className="ps-trust-doms" aria-label="Controls per domain">
                  {CONTROL_DOMAINS.map(domain => (
                    <li key={domain.key}>
                      {domain.label}
                      <span className="ps-trust-c">{domain.controls.length}</span>
                      <span className="ps-trust-bar" aria-hidden="true">
                        <i style={{ width: `${(domain.controls.length / LARGEST_DOMAIN) * 100}%` }} />
                      </span>
                    </li>
                  ))}
                </ul>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* ── Your data: short summary; the full lists are on /approach ── */}
      <section id="transparency" className="ps-section ps-tight" style={{ paddingTop: 0 }} aria-labelledby="transparency-heading">
        <div className="ps-wrap">
          <div className="ps-card ps-trust-yourdata">
            <div>
              <span className="ps-eyebrow">Your data</span>
              <h2 id="transparency-heading" className="font-serif">
                {UPLOAD_HANDLING}
              </h2>
              <p className="ps-body-l">
                {WHAT_WE_KEEP} A report you share by link is stored with our storage provider for {SHARE_RETENTION}.
              </p>
            </div>
            <Link href="/approach" className="ps-btn ps-btn-ghost ps-btn-lg">
              {STORAGE_DETAIL_LABEL} &rarr;
            </Link>
          </div>
        </div>
      </section>

      {/* ── Control inventory ─────────────────────────────────── */}
      <StageSection
        id="controls"
        eyebrow="Implemented controls"
        title="Security control inventory."
        lede={`${CONTROL_COUNT} controls across ${DOMAIN_COUNT} domains, each with the reference it follows.`}
        alt
        bordered
      >
        <ControlMatrix />
      </StageSection>

      {/* ── What we do and don't claim (Sprint 861) ───────────── */}
      <section id="certifications" className="ps-section" aria-labelledby="certifications-heading">
        <div className="ps-wrap">
          <div className="ps-card ps-trust-claim">
            <div>
              <span className="ps-eyebrow">Certifications</span>
              <h2 id="certifications-heading" className="font-serif">
                What we do and don&rsquo;t claim.
              </h2>
              <p className="ps-trust-claim-big">Paciolus holds no SOC 1, SOC 2, ISO 27001 or other third-party certification, and does not claim one.</p>
            </div>
            <div className="ps-trust-claim-side">
              <p>
                What is in place is described in our <Link href="/security">Security Policy</Link>, our{' '}
                <Link href="/data-handling">Data Handling Architecture</Link> and our{' '}
                <Link href="/subprocessors">Subprocessor List</Link>.
              </p>
              <p>
                Our Privacy Policy explains how we handle requests under GDPR and the CCPA/CPRA, including access,
                deletion and breach notification. <Link href="/privacy">Privacy Policy &rarr;</Link>
              </p>
              <p>
                A Data Processing Addendum is available on request while counsel finalizes it.{' '}
                <Link href="/contact?inquiry_type=organization">Request the DPA &rarr;</Link>
              </p>
            </div>
          </div>
        </div>
      </section>

      {/* ── Vendor review facts (Sprint 862) ──────────────────── */}
      <StageSection id="vendor-review" eyebrow="Vendor review" title="Facts for your vendor review." alt bordered>
        <div className="ps-card ps-trust-facts-card">
          <dl className="ps-trust-facts">
            {vendorFacts.map(fact => [
              <dt key={`${fact.term}-t`}>{fact.term}</dt>,
              <dd key={`${fact.term}-d`} className={fact.term === 'Security contact' ? 'font-mono' : undefined}>
                {factDetail(fact.detail)}
              </dd>,
            ])}
          </dl>
        </div>
      </StageSection>

      {/* ── Direct answers (Sprint 862) ───────────────────────── */}
      <StageSection id="questions" eyebrow="Questions" title="Direct answers.">
        <dl className="ps-trust-qa">
          {trustFaq.map(item => {
            const { label, rest } = splitAnswer(item.answer)
            return (
              <div key={item.question} className="ps-card">
                <dt>{item.question}</dt>
                <dd>
                  {label && <span className="ps-trust-ans">{label}</span>}
                  {rest}
                </dd>
              </div>
            )
          })}
        </dl>
      </StageSection>

      {/* ── If something goes wrong (Sprint 861 wording, unchanged) ── */}
      <section id="playbook" className="ps-section ps-alt ps-bordered" aria-labelledby="playbook-heading">
        <div className="ps-wrap">
          <div className="ps-trust-incident">
            <div>
              <span className="ps-eyebrow">Incident response</span>
              <h2 id="playbook-heading" className="ps-h2 font-serif" style={{ marginTop: 20 }}>
                If something goes wrong.
              </h2>
            </div>
            <ol>
              {incidentStatements.map((line, i) => (
                <li key={line}>
                  <span aria-hidden="true">{String(i + 1).padStart(2, '0')}</span>
                  {line}
                </li>
              ))}
            </ol>
          </div>
        </div>
      </section>

      {/* ── Documents ─────────────────────────────────────────── */}
      <StageSection
        id="artifacts"
        eyebrow="Documents"
        title="Policies you can read."
        lede="Review our policies and request compliance documents for your due diligence."
      >
        <div className="ps-trust-docs">
          {documents.map(doc => {
            const isRequest = doc.href.startsWith('/contact')
            return (
              <Link key={doc.href} href={doc.href} className={`ps-card ps-trust-doc${isRequest ? ' ps-trust-doc-req' : ''}`}>
                <span className="ps-trust-doc-ty">{doc.type}</span>
                <h3 className="font-serif">{doc.label}</h3>
                <p>{doc.description}</p>
                <span className="ps-trust-doc-go" aria-hidden="true">
                  {isRequest ? 'Request' : 'Read'} &rarr;
                </span>
              </Link>
            )
          })}
          {SECURITY_CONTACT && (
            <div className="ps-card ps-trust-doc ps-trust-doc-contact">
              <span className="ps-trust-doc-ty">Security contact</span>
              <p className="font-mono">{SECURITY_CONTACT}</p>
            </div>
          )}
        </div>
      </StageSection>
    </main>
  )
}
