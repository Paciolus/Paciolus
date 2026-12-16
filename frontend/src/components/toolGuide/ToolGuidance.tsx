import Link from 'next/link'
import { getToolGuide, toolGuideHref } from '@/content/tool-guides'

/**
 * Sprint 956 — the three step cards (Load · Generate results · Interpret) and the
 * "Reference guide" link, shown under every tool's hero. CEO 2026-12-15 picked the
 * card style. The active card follows the page's own status.
 */

export type ToolFlowStatus = 'idle' | 'loading' | 'success' | 'error'

const CHECK_PATH = 'm5 12 5 5L20 7'
const BOOK_PATH = 'M4 5.5A2.5 2.5 0 0 1 6.5 3H20v15H6.5A2.5 2.5 0 0 0 4 20.5zM4 20.5A2.5 2.5 0 0 0 6.5 23H20v-5M9 8h7M9 11.5h5'

/** Which step is current: idle and error → 1 (load again), loading → 2, success → 3. */
export function activeStep(status: ToolFlowStatus): 1 | 2 | 3 {
  if (status === 'loading') return 2
  if (status === 'success') return 3
  return 1
}

export function ToolGuideLink({ toolKey, className = '' }: { toolKey: string; className?: string }) {
  const href = toolGuideHref(toolKey)
  if (!href) return null
  return (
    <Link
      href={href}
      className={`inline-flex items-center gap-2 min-h-[44px] px-[18px] py-2 rounded-xs border border-sage-700 text-sage-700 font-sans font-bold text-sm no-underline hover:bg-sage-50 transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-sage-700 ${className}`}
    >
      <svg className="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={1.6} strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
        <path d={BOOK_PATH} />
      </svg>
      Reference guide
    </Link>
  )
}

const ROMAN = ['I', 'II', 'III'] as const

/**
 * Sprint 964 (E2 "Annual Report" look): a ruled strip "I. Load · II. Generate
 * results · III. Interpret" on a 4px obsidian rule. Done steps carry a sage-700
 * check, the current step a sage-700 underline and label. `aria-current`,
 * `data-state` and the test id are unchanged. The guide link moves to the
 * tool masthead on pages that have one (`showGuideLink={false}`).
 */
export function ToolGuidance({
  toolKey,
  status,
  showGuideLink = true,
}: {
  toolKey: string
  status: ToolFlowStatus
  showGuideLink?: boolean
}) {
  const guide = getToolGuide(toolKey)
  if (!guide) return null
  const current = activeStep(status)
  const steps = [
    { key: 'load' as const, n: 1, title: 'Load', text: guide.steps.load },
    { key: 'generate' as const, n: 2, title: 'Generate results', text: guide.steps.generate },
    { key: 'interpret' as const, n: 3, title: 'Interpret', text: guide.steps.interpret },
  ]
  return (
    <section aria-label="How this tool works" className="mb-8" data-testid="tool-guidance">
      <div className={showGuideLink ? 'flex items-center justify-between gap-4 flex-wrap mb-3' : 'sr-only'}>
        <h2 className={showGuideLink ? 'eyebrow m-0' : ''}>How this tool works</h2>
        {showGuideLink && <ToolGuideLink toolKey={toolKey} />}
      </div>
      <ol className="grid grid-cols-1 sm:grid-cols-3 sm:gap-x-6 list-none p-0 m-0 border-t-4 border-obsidian-800">
        {steps.map(step => {
          const state = step.n < current ? 'done' : step.n === current ? 'current' : 'upcoming'
          const rule = state === 'current' ? 'border-b-[3px] border-sage-700 pb-[10px]' : 'border-b border-oatmeal-300 pb-3'
          const titleColour = state === 'upcoming' ? 'text-obsidian-800' : 'text-sage-700'
          const label = state === 'current' ? 'You are here' : state === 'done' ? 'Done' : null
          return (
            <li
              key={step.key}
              aria-current={state === 'current' ? 'step' : undefined}
              data-state={state}
              className={`pt-3 ${rule}`}
            >
              <p className="m-0 font-sans text-sm flex items-center gap-1.5 flex-wrap">
                {state === 'done' && (
                  <svg className="w-4 h-4 text-sage-700" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2.6} strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                    <path d={CHECK_PATH} />
                  </svg>
                )}
                <span className="sr-only">Step {step.n}: </span>
                <b className={`font-bold ${titleColour}`}>
                  {ROMAN[step.n - 1]}. {step.title}
                </b>
                {label && (
                  <span className={`text-xs font-sans ${state === 'current' ? 'font-bold text-sage-700' : 'text-content-secondary'}`}>
                    · {label}
                  </span>
                )}
              </p>
              <p className="mt-1 mb-0 font-sans text-sm leading-snug text-content-secondary">{step.text}</p>
            </li>
          )
        })}
      </ol>
    </section>
  )
}

/**
 * Sprint 956 — the "How to read these results" note at the top of a tool's
 * results. Sprint 964 (E2): a ruled aside — 1px obsidian rule, serif heading,
 * the three lines, a sage-700 link. No box.
 */
export function ReadingTheResults({ toolKey }: { toolKey: string }) {
  const guide = getToolGuide(toolKey)
  const href = toolGuideHref(toolKey)
  if (!guide || !href) return null
  return (
    <section
      aria-labelledby={`reading-${toolKey}`}
      className="border-t border-obsidian-800 pt-3"
      data-testid="reading-the-results"
    >
      <h2 id={`reading-${toolKey}`} className="font-serif font-bold text-base text-content-primary mb-2">
        How to read these results
      </h2>
      <ol className="list-decimal pl-5 space-y-1 font-sans text-sm leading-relaxed text-content-primary">
        {guide.reading.quick.map(line => (
          <li key={line}>{line}</li>
        ))}
      </ol>
      <p className="mt-2 font-sans text-sm">
        <Link href={`${href}#reading-results`} className="ledger-link">
          More in the reference guide
        </Link>
      </p>
    </section>
  )
}
