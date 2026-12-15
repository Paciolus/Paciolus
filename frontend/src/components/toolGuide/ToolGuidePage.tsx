import Link from 'next/link'
import { authorityForCode } from '@/content/authorities'
import {
  GUIDE_SECTIONS,
  getToolGuide,
  guideSourceCodes,
  toolDisplayName,
  toolIO,
  toolPageHref,
  toolRules,
  type BandTone,
} from '@/content/tool-guides'
import { getCitation } from '@/lib/citations'
import type { SourceKind } from '@/content/methodology-sources'

/**
 * Sprint 956 — a tool's reference guide (`/tools/<tool>/guide`). Server component:
 * plain content, no state. Derived facts (exact rules, source kinds, standards,
 * inputs and outputs) are read from the shared catalogs, never retyped here.
 */

/** Citations key PCAOB standards as 'PCAOB AS 2401'; the registry and methodology use 'AS 2401'. */
function citationFor(code: string) {
  return getCitation(code) ?? getCitation(`PCAOB ${code}`)
}

const KIND_LABEL: Record<SourceKind, string> = {
  requirement: 'Required by a standard or statute',
  guidance: 'Described in standards or guidance',
  'published-method': 'Published statistical method',
  convention: 'Paciolus convention',
}

const TONE_CLASS: Record<BandTone, string> = {
  low: 'bg-theme-success-bg border-theme-success-border text-theme-success-text',
  neutral: 'bg-surface-card-secondary border-theme text-content-primary',
  raised: 'bg-theme-error-bg border-theme-error-border text-theme-error-text',
  high: 'bg-clay-100 border-clay-300 text-clay-800',
}

function SectionCard({ id, n, title, children, emphasis = false }: { id: string; n: number; title: string; children: React.ReactNode; emphasis?: boolean }) {
  return (
    <section
      id={id}
      aria-labelledby={`${id}-heading`}
      className={`scroll-mt-28 p-6 sm:p-7 rounded-2xl bg-surface-card ${emphasis ? 'border-2 border-sage-500' : 'border border-theme'}`}
    >
      <h2 id={`${id}-heading`} className="font-serif text-xl text-content-primary mb-3">
        <span className="font-mono text-base text-content-tertiary mr-2">{n}</span>
        {title}
      </h2>
      {children}
    </section>
  )
}

export function ToolGuidePage({ toolKey }: { toolKey: string }) {
  const guide = getToolGuide(toolKey)
  if (!guide) return null
  const name = toolDisplayName(toolKey)
  const pageHref = toolPageHref(toolKey)
  const io = toolIO(toolKey)
  const rules = toolRules(toolKey)
  const sourceCodes = guideSourceCodes(guide)
  const title = (id: (typeof GUIDE_SECTIONS)[number]['id']) => GUIDE_SECTIONS.find(s => s.id === id)!.title

  return (
    <main id="main-content" className="min-h-screen bg-surface-page">
      <div className="pt-24 pb-16 px-6 max-w-6xl mx-auto">
        {pageHref && (
          <p className="font-sans text-sm mb-3">
            <Link href={pageHref} className="text-sage-700 underline underline-offset-2 hover:text-sage-600">
              ← Back to {name}
            </Link>
          </p>
        )}
        <h1 className="type-tool-title">{name}</h1>
        <p className="font-sans text-lg text-content-secondary mt-2">
          Reference guide — what it does, why it matters, and how to read what it tells you.
        </p>

        <div className="flex flex-wrap gap-10 mt-8 items-start">
          <nav aria-label="On this page" className="flex-[1_1_220px] max-w-[260px] font-sans text-sm">
            <p className="text-xs font-bold uppercase tracking-wider text-content-tertiary mb-2">On this page</p>
            <ol className="list-decimal pl-5 space-y-1.5">
              {GUIDE_SECTIONS.map(s => (
                <li key={s.id}>
                  <a href={`#${s.id}`} className="text-sage-700 underline-offset-2 hover:underline">
                    {s.title}
                  </a>
                </li>
              ))}
            </ol>
            <div className="mt-5 p-4 rounded-xl bg-surface-card border border-theme">
              <p className="font-bold text-content-primary mb-1">In a hurry?</p>
              <p className="text-content-secondary leading-relaxed">
                Read <a href="#reading-results" className="text-sage-700 underline underline-offset-2">section 5</a>: what the
                score, the tiers and the flags mean.
              </p>
            </div>
          </nav>

          <article className="flex-[999_1_560px] min-w-0 space-y-4 font-sans text-base leading-relaxed text-content-secondary">
            <SectionCard id="what-it-does" n={1} title={title('what-it-does')}>
              {guide.whatItDoes.map(p => (
                <p key={p} className="mt-3 first:mt-0">{p}</p>
              ))}
              {io && (
                <p className="mt-3">
                  <span className="font-bold text-content-primary">You get: </span>
                  {io.outputs}
                </p>
              )}
            </SectionCard>

            <SectionCard id="why-it-matters" n={2} title={title('why-it-matters')}>
              <p className="mb-4">{guide.whyItMatters.intro}</p>
              <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                {guide.whyItMatters.standards.map(s => {
                  const citation = citationFor(s.code)
                  const authority = authorityForCode(s.code)
                  return (
                    <div key={s.code} className="p-4 rounded-xl bg-surface-card-secondary">
                      <p className="font-mono text-sm text-sage-700">{s.code}</p>
                      <p className="font-bold text-sm text-content-primary leading-snug mt-1">
                        {citation?.fullName ?? authority?.name ?? s.code}
                      </p>
                      <p className="text-sm leading-relaxed mt-1.5">{s.why}</p>
                    </div>
                  )
                })}
              </div>
              <p className="text-sm text-content-tertiary mt-3">
                Standards are cited at the level of the standard. Read them in full at the links under Sources.
              </p>
            </SectionCard>

            <SectionCard id="what-you-need" n={3} title={title('what-you-need')}>
              {io && <p className="mb-4">{io.input}</p>}
              <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
                <div>
                  <p className="font-bold text-content-primary mb-1.5">Required</p>
                  <ul className="list-disc pl-5 space-y-1">
                    {guide.whatYouNeed.required.map(r => <li key={r}>{r}</li>)}
                  </ul>
                </div>
                {guide.whatYouNeed.optional && guide.whatYouNeed.optional.length > 0 && (
                  <div>
                    <p className="font-bold text-content-primary mb-1.5">Optional — unlocks more checks</p>
                    <ul className="list-disc pl-5 space-y-1">
                      {guide.whatYouNeed.optional.map(o => (
                        <li key={o.column}><span className="text-content-primary">{o.column}</span> — {o.unlocks}</li>
                      ))}
                    </ul>
                  </div>
                )}
              </div>
              {guide.whatYouNeed.notes?.map(n => <p key={n} className="mt-3 text-sm">{n}</p>)}
              {pageHref && (
                <p className="mt-3 text-sm">
                  Unsure about your columns? The tool page offers a template to start from.{' '}
                  <Link href={pageHref} className="text-sage-700 underline underline-offset-2">Open {name}</Link>
                </p>
              )}
            </SectionCard>

            <SectionCard id="checks" n={4} title={title('checks')}>
              <p className="mb-3 text-sm">Open a row for the exact rule, its severity bands and the source behind it.</p>
              <ul className="divide-y divide-oatmeal-200 border-y border-oatmeal-200 list-none p-0 m-0">
                {rules.map(rule => (
                  <li key={rule.test} className="py-2.5">
                    <details className="group">
                      <summary className="cursor-pointer list-none flex gap-3 items-baseline [&::-webkit-details-marker]:hidden">
                        <span className="font-mono text-xs text-content-tertiary w-4 flex-none group-open:rotate-90 transition-transform" aria-hidden="true">›</span>
                        <span className="min-w-0">
                          <span className="font-bold text-content-primary">{rule.test}</span>
                          <span className="block text-sm">{guide.checks[rule.test]}</span>
                        </span>
                      </summary>
                      <div className="ml-7 mt-2 p-3 rounded-lg bg-surface-card-secondary text-sm space-y-1.5">
                        <p><span className="font-bold text-content-primary">Exact rule: </span>{rule.rule}</p>
                        <p>
                          <span className="font-bold text-content-primary">Basis: </span>
                          {KIND_LABEL[rule.kind]}
                          {rule.sources.length > 0 && <> — <span className="font-mono">{rule.sources.join(', ')}</span></>}
                        </p>
                        {rule.note && <p className="text-content-tertiary">{rule.note}</p>}
                      </div>
                    </details>
                  </li>
                ))}
              </ul>
            </SectionCard>

            <SectionCard id="reading-results" n={5} title={title('reading-results')} emphasis>
              <ol className="list-decimal pl-5 space-y-1 mb-5">
                {guide.reading.quick.map(q => <li key={q}>{q}</li>)}
              </ol>
              {guide.reading.sections.map(section => (
                <div key={section.heading} className="mt-5">
                  <h3 className="font-serif text-base text-content-primary mb-1.5">{section.heading}</h3>
                  {section.body && <p>{section.body}</p>}
                  {section.bands && (
                    <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-2.5 mt-3">
                      {section.bands.map(b => (
                        <div key={b.label} className={`p-3.5 rounded-xl border ${TONE_CLASS[b.tone]}`}>
                          <p className="font-mono text-xs">{b.range}</p>
                          <p className="font-bold mt-0.5">{b.label}</p>
                          <p className="text-sm leading-snug mt-1 text-content-primary">{b.meaning}</p>
                        </div>
                      ))}
                    </div>
                  )}
                  {section.footnote && <p className="text-sm text-content-tertiary mt-2">{section.footnote}</p>}
                </div>
              ))}
              <div className="mt-6 p-4 rounded-xl bg-obsidian-800 text-oatmeal-50">
                <p className="font-bold">{guide.reading.caution.title}</p>
                <p className="text-sm leading-relaxed mt-1 text-oatmeal-200">{guide.reading.caution.body}</p>
              </div>
            </SectionCard>

            <SectionCard id="next-steps" n={6} title={title('next-steps')}>
              <p className="mb-3">Suggested procedures, in the same words the testing memo uses. Which to perform is your judgment.</p>
              <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                {guide.nextSteps.map(s => (
                  <div key={s.title} className="p-4 rounded-xl bg-surface-card-secondary text-sm leading-relaxed">
                    <p className="font-bold text-content-primary mb-1">{s.title}</p>
                    <p>{s.body}</p>
                  </div>
                ))}
              </div>
            </SectionCard>

            <SectionCard id="limits" n={7} title={title('limits')}>
              <ul className="list-disc pl-5 space-y-1">
                {guide.limits.map(l => <li key={l}>{l}</li>)}
              </ul>
            </SectionCard>

            <SectionCard id="sources" n={8} title={title('sources')}>
              <ul className="list-none p-0 m-0 space-y-2.5 text-sm">
                {sourceCodes.map(code => {
                  const citation = citationFor(code)
                  const authority = authorityForCode(code)
                  const url = citation?.officialUrl ?? authority?.url
                  return (
                    <li key={code} className="flex gap-3 items-baseline">
                      <span className="font-mono text-sage-700 flex-none min-w-[7.5rem]">{code}</span>
                      <span>
                        {citation?.fullName ?? authority?.name}
                        {url && (
                          <>
                            {' '}·{' '}
                            <a href={url} target="_blank" rel="noopener noreferrer" className="text-sage-700 underline underline-offset-2">
                              {citation?.officialNote ?? 'Where to read it'}
                            </a>
                          </>
                        )}
                      </span>
                    </li>
                  )
                })}
                {guide.furtherReading?.map(r => <li key={r}>{r}</li>)}
              </ul>
              <p className="mt-4 text-sm text-content-tertiary">
                Every source Paciolus cites, for every tool, is listed on the{' '}
                <Link href="/sources" className="text-sage-700 underline underline-offset-2">Sources</Link> page.
              </p>
            </SectionCard>
          </article>
        </div>
      </div>
    </main>
  )
}
