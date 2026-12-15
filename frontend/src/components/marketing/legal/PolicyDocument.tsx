import { Fragment } from 'react'
import { PolicyBlocks, parseBlocks, policyHeadingId, renderInline, type Block } from '@/components/policy/PolicyMarkdown'
import { LegalLayout, type LegalBrief, type LegalHref } from './LegalLayout'
import type { LegalTocItem } from './LegalToc'

/**
 * PolicyDocument — Sprint 954. Puts a published compliance document (markdown
 * from `content/policies.generated.ts`) into the legal layout without changing a
 * word: the document's `# Title` becomes the page title, its own
 * "**Version:** … · **Effective:** …" line becomes the meta row (every segment,
 * verbatim), and its `##` headings become the contents list. If `briefHeading`
 * names one of the document's own sections (Data Handling's "In one sentence"),
 * that section is shown in the summary box, in its place in the document.
 */

const META_LINE = /^\*\*(Version|Effective|Last updated):\*\*/

export interface PolicyParts {
  title: string
  meta: string[]
  preamble: Block[]
  brief?: { heading: string; blocks: Block[] }
  body: Block[]
  toc: LegalTocItem[]
}

export function splitPolicy(markdown: string, briefHeading?: string): PolicyParts {
  const blocks = parseBlocks(markdown)
  let title = ''
  let meta: string[] = []
  const preamble: Block[] = []
  const body: Block[] = []
  let brief: PolicyParts['brief']
  let inBrief = false
  let seenH2 = false

  for (const block of blocks) {
    if (block.kind === 'heading' && block.level === 1 && !title) { title = block.text; continue }
    if (!seenH2 && !meta.length && block.kind === 'paragraph' && META_LINE.test(block.text)) {
      meta = block.text.split(' · ')
      continue
    }
    if (block.kind === 'heading' && block.level === 2) {
      seenH2 = true
      inBrief = block.text === briefHeading
      if (inBrief) { brief = { heading: block.text, blocks: [] }; continue }
    }
    if (!seenH2) preamble.push(block)
    else if (inBrief && brief) brief.blocks.push(block)
    else body.push(block)
  }

  const toc = blocks
    .filter((b): b is Extract<Block, { kind: 'heading' }> => b.kind === 'heading' && b.level === 2)
    .map(b => ({ id: policyHeadingId(b.text), label: b.text.replace(/[`*]/g, '') }))
  return { title, meta, preamble, brief, body, toc }
}

const PROSE = 'ps-legal-md'

export function PolicyDocument({ href, markdown, briefHeading }: { href: LegalHref; markdown: string; briefHeading?: string }) {
  const parts = splitPolicy(markdown, briefHeading)
  const brief: LegalBrief | undefined = parts.brief && {
    label: parts.brief.heading,
    headingId: policyHeadingId(parts.brief.heading),
    items: parts.brief.blocks.map((b, i) =>
      b.kind === 'paragraph' ? <Fragment key={i}>{renderInline(b.text, `brief-${i}`)}</Fragment> : <PolicyBlocks key={i} blocks={[b]} className={PROSE} />,
    ),
  }
  return (
    <LegalLayout
      href={href}
      title={parts.title}
      meta={parts.meta.map((segment, i) => <Fragment key={i}>{renderInline(segment, `meta-${i}`)}</Fragment>)}
      preamble={parts.preamble.length ? <PolicyBlocks blocks={parts.preamble} className={PROSE} /> : undefined}
      brief={brief}
      toc={parts.toc}
    >
      <PolicyBlocks blocks={parts.body} headingIds className={PROSE} />
    </LegalLayout>
  )
}
