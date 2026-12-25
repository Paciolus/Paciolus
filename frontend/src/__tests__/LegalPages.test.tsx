/**
 * Legal pages — Sprint 954. Privacy, Terms, Security Policy, Data Handling and
 * Subprocessors share one layout (components/marketing/legal). These tests pin
 * what the layout may and may not do with a document: its contents list is the
 * document's real headings and every entry lands on one; "In brief" holds only
 * the document's own lines; no version is shown where the document states none;
 * and the generated documents read word for word as their markdown.
 */
import DataHandlingPage from '@/app/(marketing)/data-handling/page'
import PrivacyPage from '@/app/(marketing)/privacy/page'
import SecurityPage from '@/app/(marketing)/security/page'
import SubprocessorsPage from '@/app/(marketing)/subprocessors/page'
import TermsPage from '@/app/(marketing)/terms/page'
import { splitPolicy } from '@/components/marketing/legal'
import { PolicyMarkdown } from '@/components/policy/PolicyMarkdown'
import { DATA_HANDLING_ARCHITECTURE_MD, SECURITY_POLICY_MD, SUBPROCESSOR_LIST_MD } from '@/content/policies.generated'
import { render } from '@/test-utils'

jest.mock('next/link', () => ({
  __esModule: true,
  default: ({ children, href, ...rest }: any) => <a href={href} {...rest}>{children}</a>,
}))

const squash = (s: string | null | undefined) => (s ?? '').replace(/\s+/g, ' ').trim()
const noSpace = (s: string | null | undefined) => (s ?? '').replace(/\s+/g, '')

const PAGES: Array<[string, () => JSX.Element]> = [
  ['privacy', PrivacyPage],
  ['terms', TermsPage],
  ['security', SecurityPage],
  ['data-handling', DataHandlingPage],
  ['subprocessors', SubprocessorsPage],
]

describe.each(PAGES)('/%s in the legal layout', (_route, Page) => {
  it('renders one h1 inside main#main-content with the layout', () => {
    const { container } = render(<Page />)
    const main = container.querySelector('main#main-content.ps-legal')
    expect(main).not.toBeNull()
    expect(container.querySelectorAll('h1')).toHaveLength(1)
  })

  it('lists the document\'s section headings in its contents, each linking to an existing id', () => {
    const { container } = render(<Page />)
    const toc = container.querySelector('[data-legal-toc]')
    expect(toc).not.toBeNull()
    const links = Array.from(toc!.querySelectorAll('a'))
    const headings = Array.from(container.querySelectorAll('.ps-legal-doc h2'))
    expect(links.length).toBeGreaterThan(2)
    expect(links.map(a => squash(a.textContent))).toEqual(headings.map(h => squash(h.textContent)))

    for (const link of links) {
      const href = link.getAttribute('href') ?? ''
      expect(href).toMatch(/^#[a-z0-9-]+$/)
      const target = container.querySelector(`[id="${href.slice(1)}"]`)
      expect(target).not.toBeNull()
      const heading = target!.matches('h2') ? target : target!.querySelector('h2')
      expect(squash(heading?.textContent)).toBe(squash(link.textContent))
    }
    const ids = Array.from(container.querySelectorAll('[id]')).map(el => el.id)
    expect(new Set(ids).size).toBe(ids.length)
  })

  it('shows a section count that matches the contents', () => {
    const { container } = render(<Page />)
    const count = container.querySelector('.ps-legal-meta-count')
    const links = container.querySelectorAll('[data-legal-toc] a')
    expect(squash(count?.textContent)).toBe(`SECTIONS${links.length}`)
  })
})

describe('Privacy Policy', () => {
  it('shows its effective date and no version (the policy states none)', () => {
    const { container } = render(<PrivacyPage />)
    const meta = squash(container.querySelector('.ps-legal-meta')?.textContent)
    expect(meta).toContain('Effective Date: December 24, 2026')
    expect(meta).not.toMatch(/version|\bv\d/i)
    expect(squash(container.querySelector('main')?.textContent)).not.toMatch(/\bversion\b|\bv\d+\.\d/i)
  })

  it('"In brief" is the policy\'s own four commitments, word for word, and nothing added', () => {
    const { container } = render(<PrivacyPage />)
    const items = Array.from(container.querySelectorAll('[data-legal-brief-item]')).map(li => squash(li.textContent))
    // The lines the live policy has opened with since before Sprint 954.
    expect(items).toEqual([
      'We do not keep your uploaded files',
      'We collect only what\'s necessary',
      'We never sell your personal information',
      'You can download or delete your data at any time',
    ])
  })
})

describe('Terms of Service', () => {
  it('keeps #section-8, which checkout and the confirmation email link to', () => {
    const { container } = render(<TermsPage />)
    expect(squash(container.querySelector('#section-8 h2')?.textContent)).toBe('8. Fees and Payment')
  })

  it('has no "In brief" box (the Terms have no summary lines) and no version', () => {
    const { container } = render(<TermsPage />)
    expect(container.querySelector('.ps-legal-brief')).toBeNull()
    expect(squash(container.querySelector('.ps-legal-meta')?.textContent)).not.toMatch(/version/i)
  })
})

const MARKDOWN_PAGES: Array<[string, () => JSX.Element, string]> = [
  ['security', SecurityPage, SECURITY_POLICY_MD],
  ['data-handling', DataHandlingPage, DATA_HANDLING_ARCHITECTURE_MD],
  ['subprocessors', SubprocessorsPage, SUBPROCESSOR_LIST_MD],
]

describe.each(MARKDOWN_PAGES)('/%s (generated policy)', (_route, Page, markdown) => {
  it('reads word for word as the markdown, in the same order', () => {
    const reference = render(<PolicyMarkdown markdown={markdown} />).container.textContent
    const { container } = render(<Page />)
    const page = [
      container.querySelector('h1')?.textContent,
      container.querySelector('.ps-legal-meta')?.textContent?.replace(/SECTIONS\d+$/, ''),
      container.querySelector('.ps-legal-doc')?.textContent,
    ].join('')
    expect(noSpace(page)).toBe(noSpace(reference))
  })

  it('"In brief" quotes only the document\'s own lines', () => {
    const { container } = render(<Page />)
    const reference = squash(render(<PolicyMarkdown markdown={markdown} />).container.textContent)
    for (const item of Array.from(container.querySelectorAll('[data-legal-brief-item]'))) {
      expect(reference).toContain(squash(item.textContent))
    }
  })

  it('shows the version and date only from the document\'s own line', () => {
    const { meta } = splitPolicy(markdown)
    expect(meta[0]).toMatch(/^\*\*Version:\*\* \d+\.\d+$/)
    const { container } = render(<Page />)
    const shown = squash(container.querySelector('.ps-legal-meta')?.textContent)
    expect(shown).toContain(`Version: ${meta[0]!.replace(/^\*\*Version:\*\* /, '')}`)
  })
})

describe('splitPolicy', () => {
  it('moves Data Handling\'s own "In one sentence" section into the summary box', () => {
    const parts = splitPolicy(DATA_HANDLING_ARCHITECTURE_MD, 'In one sentence')
    expect(parts.brief?.heading).toBe('In one sentence')
    expect(parts.toc[0]).toEqual({ id: 'in-one-sentence', label: 'In one sentence' })
    expect(parts.body.some(b => b.kind === 'heading' && b.text === 'In one sentence')).toBe(false)
  })

  it('takes the title and meta line out of the body', () => {
    const parts = splitPolicy(SUBPROCESSOR_LIST_MD)
    expect(parts.title).toBe('Subprocessor List')
    expect(parts.meta.some(s => s.startsWith('**Last updated:**'))).toBe(true)
    expect(parts.preamble.length).toBeGreaterThan(0)
  })
})
