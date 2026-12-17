'use client'

import { useEffect } from 'react'
import Link from 'next/link'
import { useRouter } from 'next/navigation'
import { useAuthSession } from '@/contexts/AuthSessionContext'
import {
  Callout,
  CtaBand,
  DotGridHero,
  FloatingCard,
  IntroOfferRibbon,
  PaperPage,
  ProductFrame,
  ProofBand,
  StageSection,
} from '@/components/marketing/stage'
import { HOME_TOOL_GROUPS, homeToolGroup, toolsInGroup } from '@/content/home-tool-groups'
import { MARKETING_IMAGES } from '@/content/marketing-images'
import {
  STORAGE_DETAIL_HREF,
  STORAGE_DETAIL_LABEL,
  UPLOAD_HANDLING,
  WE_DONT_KEEP,
  WHAT_WE_KEEP,
} from '@/content/storage-statement'
import { BETA_TOOL_LABEL, CANONICAL_TOOL_COUNT, TOTAL_AUTOMATED_TESTS, isBetaTool, testCountFor } from '@/content/tool-ledger'
import { TRIAL_DAYS } from '@/domain/pricing'
import { trackEvent } from '@/utils/telemetry'
import './home.css'

/**
 * Platform Homepage — Sprint 951 (Product Stage).
 *
 * Hero with the results screen staged and two finding cards floating in front;
 * How it works (3 steps, each with a real frame); the 18 tools in five groups;
 * one proof band; one "Your data" block; closing call to action.
 *
 * Copy is the live home page's (Sprint 861/865), word for word, except the
 * section headings approved in the d2 mockup. Counts come from the catalog
 * (`content/tool-ledger.ts`), storage wording from `content/storage-statement.ts`.
 * Screenshots are real frames on a sample trial balance (`MARKETING_IMAGES`).
 *
 * Sprint 475: signed-in users go to /dashboard.
 */

const SAMPLE_MEMO_HREF = '/samples/paciolus-sample-je-testing-memo.pdf'
const FINE_PRINT = `Free plan, no card. Solo: ${TRIAL_DAYS}-day trial.`

/** "We save your account, client list, … and anything you enter in an engagement." → its items. */
const SAVED_ITEMS = WHAT_WE_KEEP.replace(/^We save /, '')
  .replace(/\.$/, '')
  .split(/, | and /)
  .map((s) => s.charAt(0).toUpperCase() + s.slice(1))

const trackCta = (cta: string) => trackEvent('hero_cta_click', { cta })

function Hero() {
  return (
    <DotGridHero className="ps-home-hero" glow={{ width: 1100, height: 700, top: 460 }}>
      <div className="ps-wrap">
        <IntroOfferRibbon className="ps-home-pill" />
        <h1 className="ps-display ps-grad-text font-serif ps-home-h1">Trial balance and ledger testing for audit teams.</h1>
        <p className="ps-lead ps-home-lead">
          Upload a file. Paciolus runs the tests, flags items for you to review, and produces PDF memos and Excel
          workpapers. The conclusions are yours.
        </p>
        <div className="ps-btn-row ps-center ps-home-ctas">
          <Link href="/register" className="ps-btn ps-btn-primary ps-btn-lg" onClick={() => trackCta('start_trial')}>
            Start free
          </Link>
          <a href="#tools" className="ps-btn ps-btn-ghost ps-btn-lg" onClick={() => trackCta('see_tools')}>
            See the tools
          </a>
        </div>
        <p className="ps-home-fine">{FINE_PRINT}</p>
      </div>

      <figure className="ps-home-stage">
        <ProductFrame
          image={MARKETING_IMAGES.results}
          label="paciolus.com/tools/trial-balance"
          crop={{ view: [1160, 720], img: 1856, at: [-325, 0] }}
          mobileCrop={{ view: [350, 440], img: 840, at: [-165, 0] }}
          tilt
          fade
          priority
        />
        <Callout className="ps-home-c2">Flagged for review · sample data</Callout>
        <FloatingCard image={MARKETING_IMAGES.suspenseCard} className="ps-home-f2" />
        <Callout className="ps-home-c1">Related party · sample data</Callout>
        <FloatingCard image={MARKETING_IMAGES.relatedPartyCard} className="ps-home-f1" />
        <div className="ps-home-fade" aria-hidden="true" />
        <figcaption className="ps-home-caption">
          Trial Balance Diagnostics on a sample trial balance: accounts flagged for review.
        </figcaption>
      </figure>
    </DotGridHero>
  )
}

function HowItWorks() {
  return (
    <StageSection
      id="how"
      eyebrow="How it works"
      title="From your file to flagged items and exports."
      lede="Upload your source document. Paciolus runs the tests and gives you the items to review and the exports to keep."
      className="ps-home-how"
    >
      <ol className="ps-home-steps">
        <li className="ps-row">
          <div className="ps-row-text">
            <div className="ps-step-num">
              <b>01</b>Upload
            </div>
            <h3 className="font-serif">Upload raw trial balance data.</h3>
            <p>
              Ten formats: CSV, Excel (.xlsx/.xls), TSV, TXT, QBO, OFX, IIF, PDF and Word (.docx). The Free plan reads
              CSV, Excel, TSV and TXT. Multi-sheet workbooks supported.
            </p>
            <ul className="ps-ticks">
              <li>Before analysis: a data-readiness check and column detection on the uploaded file.</li>
            </ul>
          </div>
          <div className="ps-home-vis">
            <div className="ps-glow ps-soft ps-home-vis-glow" aria-hidden="true" />
            <ProductFrame
              image={MARKETING_IMAGES.preflight}
              label="Before analysis"
              crop={{ view: [600, 560], img: 1440, at: [-282, -285] }}
              mobileCrop={{ view: [350, 380], img: 1050, at: [-206, -230] }}
              className="ps-home-s1"
            />
          </div>
        </li>

        <li className="ps-row ps-flip">
          <div className="ps-row-text">
            <div className="ps-step-num">
              <b>02</b>Review
            </div>
            <h3 className="font-serif">Review the items Paciolus flags.</h3>
            <p>Accounts are classified by keyword rules, then each tool runs its tests and flags items for your review.</p>
            <ul className="ps-ticks">
              <li>You set materiality for each engagement.</li>
              <li>The conclusions you draw from the results are yours.</li>
            </ul>
          </div>
          <div className="ps-home-vis">
            <div className="ps-glow ps-soft ps-home-vis-glow" aria-hidden="true" />
            <ProductFrame
              image={MARKETING_IMAGES.findings}
              label="Risk Dashboard"
              crop={{ view: [560, 560], img: 1415, at: [-277, -81] }}
              mobileCrop={{ view: [350, 380], img: 1120, at: [-219, -64] }}
              className="ps-home-s2"
            />
            <FloatingCard image={MARKETING_IMAGES.relatedPartyCard} alt="" className="ps-home-f3" />
          </div>
        </li>

        <li className="ps-row">
          <div className="ps-row-text">
            <div className="ps-step-num">
              <b>03</b>Export
            </div>
            <h3 className="font-serif">Export memos and workpapers.</h3>
            <p>
              PDF memos and Excel/CSV workpapers for your review. Your firm keeps them in its own documentation system.
              Custom branding on Enterprise.
            </p>
            <p className="ps-home-memo-note">
              A Journal Entry Testing memo in its default layout (sign-off lines are optional, completed by the firm).
              Synthetic data.
            </p>
            <p className="ps-home-memo-link">
              <a href={SAMPLE_MEMO_HREF} className="ps-link">
                Download the sample memo (PDF)
              </a>
            </p>
          </div>
          <div className="ps-home-vis ps-home-papers">
            <div className="ps-glow ps-soft ps-home-vis-glow" aria-hidden="true" />
            <PaperPage
              image={MARKETING_IMAGES.memoScore}
              crop={{ view: [380, 500], img: 410, at: [-17, -40] }}
              className="ps-home-p-back"
            />
            <PaperPage
              image={MARKETING_IMAGES.jeMemo}
              crop={{ view: [450, 540], img: 501, at: [-40, -56] }}
              className="ps-home-p-front"
            />
            <Callout className="ps-home-c3">Journal Entry Testing memo · synthetic data</Callout>
          </div>
        </li>
      </ol>
    </StageSection>
  )
}

function ToolGroupCard({ groupId }: { groupId: string }) {
  const group = homeToolGroup(groupId)
  const tools = toolsInGroup(group)
  return (
    <div className="ps-card ps-home-group" data-testid={`tool-group-${group.id}`}>
      <div className="ps-home-g-top">
        <h3 className="font-serif">{group.title}</h3>
        <span className="ps-home-count font-mono">{tools.length} tools</span>
      </div>
      <ul className="ps-home-tlist">
        {tools.map((tool) => (
          <li key={tool.id} data-tool-id={tool.id}>
            <span>{tool.name}</span>
            {isBetaTool(tool.id) && <span className="ps-beta">{BETA_TOOL_LABEL}</span>}
          </li>
        ))}
      </ul>
    </div>
  )
}

function LedgerCard() {
  const group = homeToolGroup('ledger')
  const tools = toolsInGroup(group)
    .map((tool) => ({ tool, tests: testCountFor(tool.id) }))
    .sort((a, b) => b.tests - a.tests)
  const max = Math.max(...tools.map((t) => t.tests))
  return (
    <div className="ps-card ps-home-group ps-home-ledger" data-testid={`tool-group-${group.id}`}>
      <div className="ps-home-g-top">
        <h3 className="font-serif">{group.title}</h3>
        <span className="ps-home-count font-mono">{tools.length} tools</span>
      </div>
      <p className="ps-home-total">
        <span className="ps-num font-mono" data-testid="ledger-total">
          {TOTAL_AUTOMATED_TESTS}
        </span>
        <span className="ps-muted">automated tests across the testing tools</span>
      </p>
      <ul className="ps-home-ledger-grid">
        {tools.map(({ tool, tests }) => (
          <li key={tool.id} className="ps-home-lrow" data-tool-id={tool.id}>
            <div className="ps-home-lrow-top">
              <span className="ps-home-lname">{tool.name}</span>
              <span className="ps-home-n font-mono">
                {tests}
                <small>tests</small>
              </span>
            </div>
            <div className="ps-home-bar" aria-hidden="true">
              <i style={{ width: `${(tests / max) * 100}%` }} />
            </div>
          </li>
        ))}
        <li className="ps-home-lrow ps-home-lrow-link">
          <Link href="/sources" className="ps-link">
            See every test
          </Link>
        </li>
      </ul>
    </div>
  )
}

function Tools() {
  const nonLedger = HOME_TOOL_GROUPS.filter((g) => g.id !== 'ledger')
  return (
    <StageSection
      id="tools"
      eyebrow="The tools"
      title="Eighteen tools. One platform."
      alt
      bordered
      className="ps-home-tools"
      aside={
        <Link href="/demo" className="ps-link">
          Explore all {CANONICAL_TOOL_COUNT} tools in the interactive demo
        </Link>
      }
    >
      <div className="ps-home-bento">
        <LedgerCard />
        {nonLedger.map((g) => (
          <ToolGroupCard key={g.id} groupId={g.id} />
        ))}
        <div className="ps-card ps-home-group ps-home-cta-card">
          <div>
            <span className="ps-num font-mono ps-home-cta-num">{CANONICAL_TOOL_COUNT}</span>
            <p className="ps-h4 font-serif ps-home-cta-line">Every paid plan includes all {CANONICAL_TOOL_COUNT} tools.</p>
          </div>
          <div className="ps-btn-row">
            <Link href="/register" className="ps-btn ps-btn-primary ps-btn-sm">
              Start free
            </Link>
            <Link href="/pricing" className="ps-btn ps-btn-ghost ps-btn-sm">
              View pricing
            </Link>
          </div>
        </div>
      </div>
    </StageSection>
  )
}

function YourData() {
  return (
    <section className="ps-section ps-home-data-section" aria-labelledby="ps-home-data-title">
      <div className="ps-wrap">
        <div className="ps-card ps-home-data">
          <div className="ps-home-data-l">
            <span className="ps-eyebrow">Your data</span>
            <h2 id="ps-home-data-title" className="font-serif">
              {UPLOAD_HANDLING}
            </h2>
            <p className="ps-body-l">
              Results go to your browser; a summary is saved to your history. The file is not saved to our database or
              file storage.
            </p>
            <ol className="ps-home-flow" aria-label="What happens to a file you upload">
              <li>
                <span>Upload</span>
              </li>
              <li>
                <span>Results returned</span>
              </li>
              <li className="ps-home-flow-end">
                <span>Uploaded file discarded</span>
              </li>
            </ol>
          </div>
          <div className="ps-home-data-r">
            <h3 className="ps-home-keep-h">What we save</h3>
            <ul className="ps-home-chips">
              {SAVED_ITEMS.map((item) => (
                <li key={item} className="ps-chip">
                  {item}
                </li>
              ))}
            </ul>
            <div className="ps-hr ps-home-keep-hr" />
            <h3 className="ps-home-keep-h">What we don&rsquo;t keep</h3>
            <ul className="ps-home-chips">
              <li className="ps-chip">{WE_DONT_KEEP[0]}</li>
            </ul>
            <p className="ps-home-keep-link">
              <Link href={STORAGE_DETAIL_HREF} className="ps-link">
                {STORAGE_DETAIL_LABEL}
              </Link>
            </p>
          </div>
        </div>
      </div>
    </section>
  )
}

export default function HomePage() {
  const { isAuthenticated, isLoading } = useAuthSession()
  const router = useRouter()

  useEffect(() => {
    if (!isLoading && isAuthenticated) {
      router.push('/dashboard')
    }
  }, [isLoading, isAuthenticated, router])

  return (
    <main id="main-content" className="ps-home">
      <Hero />
      <HowItWorks />
      <Tools />
      <ProofBand />
      <YourData />
      <CtaBand
        eyebrow="Start with your next trial balance"
        title="Upload a file. Review what it flags. Keep the conclusions."
        secondary={{ label: 'View pricing', href: '/pricing' }}
        fine={FINE_PRINT}
      />
    </main>
  )
}
