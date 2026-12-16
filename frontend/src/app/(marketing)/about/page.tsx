import Image from 'next/image'
import Link from 'next/link'
import { CtaBand, ProductFrame, StageSection } from '@/components/marketing/stage'
import { MARKETING_IMAGES } from '@/content/marketing-images'
import { DOCUMENTATION_STATEMENT, RESPONSIBILITY_STATEMENT } from '@/content/storage-statement'
import './about.css'

/* ---------- Data ---------- */
// Sprint 948: chosen by the CEO 2026-12-13 (option 1 of 5). Facts only — "CPA" stays beside the
// name, never on the company or its services (Florida Board of Accountancy; counsel review).
const FOUNDER_PARAGRAPH =
  'Paciolus is built by Collin McGee, CPA. Before Paciolus, I spent eight years at Deloitte on federal ' +
  'financial work, including audit evaluations of defaulted pension plans, after starting my career closing ' +
  'the books as a staff accountant. The same pattern showed up everywhere: hours of manual spreadsheet checks ' +
  'before the real analysis could begin. Paciolus does that first pass in minutes, and every test names the ' +
  'rule it applies, so the judgment stays with you.'

const whatItIs = [
  'An analytical tool designed to support auditors’ analytical work',
  'A tool that surfaces analytical exceptions requiring professional evaluation',
  'PDF memos and Excel/CSV workpapers, for your review',
]
// The one place this page says uploads are not kept (Sprint 952: once per page).
const UPLOAD_ITEM = 'Built so uploaded files are processed in memory and not kept after analysis'

const whatItIsNot = [
  'Not an audit software that replaces professional judgment',
  'Not a system that provides assurance opinions',
  'Not a tool that generates audit evidence',
  'Not a workpaper archive — your firm keeps its own documentation',
]

/*
 * Sprint 952: "How Paciolus Is Different", "Built for Financial Professionals" and
 * "Where Paciolus Fits in Your Workflow" merged into one block. Every sentence is the
 * live copy; only the tile headings are new (from the approved d2 mockup).
 */
const FORMATS_SENTENCE =
  'It accepts 10 file formats: QuickBooks exports (QBO, IIF), bank feeds (OFX), Excel (.xlsx and .xls), CSV, TSV, TXT, PDF tables and Word (.docx) tables.'

const fits: { key: string; title: string; body: string; big?: string }[] = [
  {
    key: '01 · Access',
    title: 'No installation required',
    body: 'Access from any device without desktop software or plugins. Open a browser, upload a file, get documented results.',
  },
  { key: '02 · Formats', title: 'File formats', big: '10', body: FORMATS_SENTENCE },
  { key: '03 · Outputs', title: 'Files your firm keeps', body: `${RESPONSIBILITY_STATEMENT} Exports are standard PDF, XLSX and CSV files.` },
  { key: '04 · History', title: 'Every run logged', body: 'Every tool run is logged in your activity history with a timestamp, visible in your workspace.' },
  { key: '05 · Company', title: 'Paciolus LLC', body: 'Paciolus is developed and operated by Paciolus LLC, a US company.' },
  { key: '06 · Your obligations', title: 'Not a substitute', body: DOCUMENTATION_STATEMENT },
]

/* ---------- Page Component ---------- */
export default function AboutPage() {
  return (
    <main id="main-content">
      {/* ===== Hero: why we built it, with the Pacioli lede ===== */}
      <section className="ps-hero ps-about-hero">
        <div className="ps-hero-grid" aria-hidden="true" />
        <div className="ps-wrap">
          <div className="ps-about-hero-row">
            <div>
              <span className="ps-eyebrow">About Paciolus</span>
              <h1 className="ps-display-m ps-grad-text font-serif" style={{ marginTop: 24 }}>
                Why we built Paciolus.
              </h1>
              <p className="ps-lead" style={{ marginTop: 28 }}>
                Audit work demands precision, professional skepticism, and thorough documentation. The tools that
                support this work should reflect the same rigor. Paciolus was designed to meet that standard &mdash;
                built for the analytical work in an audit, not adapted from general-purpose analytics tools.
              </p>
              <p className="ps-about-lede">
                In 1494, Luca Pacioli published <cite>Summa de arithmetica</cite>, the first printed description of
                double-entry bookkeeping. Paciolus is built on the same foundation Pacioli laid &mdash; rigor,
                precision, and respect for professional judgment.
              </p>
            </div>
            <div className="ps-about-vis">
              <div className="ps-glow" aria-hidden="true" />
              <ProductFrame
                image={MARKETING_IMAGES.classificationQuality}
                label="Chart of Accounts Quality"
                crop={{ view: [560, 560], img: 1415, at: [-277, -74] }}
                mobileCrop={{ view: [440, 420], img: 1112, at: [-218, -58] }}
                priority
              />
            </div>
          </div>
        </div>
      </section>

      {/* ===== Founding motivation ===== */}
      <section className="ps-about-quote">
        <div className="ps-top-sheen" aria-hidden="true" />
        <div className="ps-wrap">
          <figure>
            <span className="ps-about-quote-mark" aria-hidden="true">&ldquo;</span>
            <blockquote>
              <p>
                The moment when you need a well-documented answer shouldn&rsquo;t depend on the size of your firm. We
                built Paciolus so it doesn&rsquo;t.
              </p>
            </blockquote>
            <figcaption>Paciolus &mdash; founding motivation</figcaption>
          </figure>
        </div>
      </section>

      {/* ===== Founder — Sprint 948 (launch review SC-6: a named person behind the product). Text and photo unchanged. ===== */}
      <section className="ps-section" aria-labelledby="founder-heading">
        <div className="ps-wrap">
          <div className="ps-card ps-about-founder">
            <div className="ps-about-founder-photo">
              <Image
                src="/founder-collin-mcgee.jpg"
                alt="Collin McGee, CPA, founder of Paciolus"
                width={400}
                height={400}
                sizes="(max-width: 767px) 100vw, 380px"
              />
            </div>
            <div className="ps-about-founder-text">
              <span className="ps-eyebrow">The founder</span>
              <div className="ps-about-founder-who">
                <h2 id="founder-heading" className="font-serif">
                  Collin McGee, CPA
                </h2>
                <p className="font-mono">Founder</p>
              </div>
              <p className="ps-about-founder-para">{FOUNDER_PARAGRAPH}</p>
            </div>
          </div>
        </div>
      </section>

      {/* ===== What Paciolus is, and is not ===== */}
      <StageSection eyebrow="Scope" title="What Paciolus is — and what it is not." tight>
        <div className="ps-about-isnot">
          <div className="ps-card ps-about-is">
            <h3 className="font-serif">What Paciolus is</h3>
            <ul className="ps-ticks">
              {whatItIs.map(item => (
                <li key={item}>{item}</li>
              ))}
              <li>
                <span>
                  {UPLOAD_ITEM} &mdash; <Link href="/approach">see exactly what we keep</Link>
                </span>
              </li>
            </ul>
          </div>
          <div className="ps-card">
            <h3 className="font-serif">What Paciolus is not</h3>
            <ul className="ps-ticks ps-dash">
              {whatItIsNot.map(item => (
                <li key={item}>{item}</li>
              ))}
            </ul>
          </div>
        </div>
      </StageSection>

      {/* ===== How it fits your work (merged block) ===== */}
      <StageSection
        id="how-it-fits"
        eyebrow="How it fits your work"
        title="A standalone platform that sits beside your existing tools."
        alt
        bordered
      >
        <div className="ps-about-fits">
          {fits.map(tile => (
            <div key={tile.key}>
              <span className="ps-about-fits-k">{tile.key}</span>
              {tile.big && (
                <span className="ps-about-fits-big ps-num" aria-hidden="true">
                  {tile.big}
                </span>
              )}
              <h3 className="font-serif">{tile.title}</h3>
              <p>{tile.body}</p>
            </div>
          ))}
        </div>
      </StageSection>

      {/* ===== CTA ===== */}
      <div className="ps-about-cta-gap">
        <CtaBand
          className="ps-about-cta"
          eyebrow="Seven-day Solo trial"
          title="Try the eighteen tools for seven days."
          primary={{ label: 'Start 7-day trial', href: '/register?plan=solo&interval=monthly' }}
          secondary={{ label: 'Learn our approach', href: '/approach' }}
          fine="Seven-day Solo trial (card required). All eighteen tools."
        />
      </div>
    </main>
  )
}
