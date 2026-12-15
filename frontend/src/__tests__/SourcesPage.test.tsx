/**
 * Sprint 954 — Sources & Methodology in the Product Stage layout.
 *
 * The four-kinds bar derives its counts from the catalog (never typed), every
 * tool in METHODOLOGY_SOURCES keeps a rule table and a jump-list entry, every
 * cited authority renders, and the rule text, notes, sources and the
 * configurable marker stay verbatim from the module.
 */
import React from 'react'
import SourcesPage from '@/app/(marketing)/sources/page'
import { AUTHORITIES, authorityForCode } from '@/content/authorities'
import { METHODOLOGY_RULE_COUNT, METHODOLOGY_SOURCES, RULE_COUNT_BY_KIND } from '@/content/methodology-sources'
import { TOOL_IO } from '@/content/tool-io'
import { TOOL_LEDGER } from '@/content/tool-ledger'
import { render, screen, within } from '@/test-utils'

jest.mock('next/link', () => ({
  __esModule: true,
  default: ({ children, href, ...rest }: any) => <a href={href} {...rest}>{children}</a>,
}))

const KINDS = ['requirement', 'guidance', 'published-method', 'convention'] as const

describe('Sources page', () => {
  it('has one h1 and keeps the disclaimer verbatim', () => {
    const { container } = render(<SourcesPage />)
    expect(container.querySelectorAll('h1')).toHaveLength(1)
    expect(container.querySelector('main#main-content')).not.toBeNull()
    expect(
      screen.getByText(/Paciolus is not an accounting or auditing authority\. Our tools apply rules published by the bodies that set them/),
    ).toBeInTheDocument()
    const disc = screen.getByText('Nothing here is an audit opinion or a substitute for your professional judgment.').closest('p')!
    expect(disc.textContent).toBe(
      'Nothing here is an audit opinion or a substitute for your professional judgment. Where a standard is cited, read the standard itself; we cite at the level of the standard and do not quote paragraph numbers we have not confirmed.',
    )
  })

  it('shows the four kinds with counts derived from the catalog that sum to the rule count', () => {
    render(<SourcesPage />)
    const counted = { requirement: 0, guidance: 0, 'published-method': 0, convention: 0 }
    for (const rule of METHODOLOGY_SOURCES.flatMap(t => t.rules)) counted[rule.kind] += 1
    expect(RULE_COUNT_BY_KIND).toEqual(counted)

    const shown = KINDS.map(kind => Number(screen.getByTestId(`kind-count-${kind}`).textContent))
    expect(shown).toEqual(KINDS.map(kind => counted[kind]))
    expect(shown.reduce((a, b) => a + b, 0)).toBe(METHODOLOGY_RULE_COUNT)
    expect(screen.getByTestId('kinds-total').textContent).toBe(String(METHODOLOGY_RULE_COUNT))
    // The figures signed off for the redesign; a catalog change fails here and the copy is re-checked.
    expect(shown).toEqual([21, 16, 9, 174])
    expect(METHODOLOGY_RULE_COUNT).toBe(220)

    // The bar is proportional and has a text alternative with every value.
    const bar = screen.getByTestId('kinds-bar')
    const segments = Array.from(bar.querySelectorAll('i'))
    expect(segments.map(s => Number(s.getAttribute('data-count')))).toEqual(shown)
    expect(segments.map(s => Number((s as HTMLElement).style.flexGrow))).toEqual(shown)
    const label = bar.getAttribute('aria-label')!
    expect(label).toContain(String(METHODOLOGY_RULE_COUNT))
    for (const kind of KINDS) expect(label).toContain(String(counted[kind]))
  })

  it('keeps each kind label and definition', () => {
    render(<SourcesPage />)
    for (const kind of KINDS) {
      const block = screen.getByTestId(`kind-${kind}`)
      expect(block.querySelector('dt')!.textContent!.length).toBeGreaterThan(5)
    }
    expect(screen.getByTestId('kind-convention')).toHaveTextContent(
      'Our own choice: a threshold, weight, band or cut-off that no authority sets. These are defaults for your judgment, not rules.',
    )
    expect(screen.getByTestId('kind-requirement')).toHaveTextContent('Required by a standard or statute')
  })

  it('renders every authority with its cited codes and where to read it', () => {
    render(<SourcesPage />)
    const cited = new Map<string, Set<string>>()
    for (const code of METHODOLOGY_SOURCES.flatMap(t => t.rules).flatMap(r => r.sources)) {
      const a = authorityForCode(code)
      expect(a).toBeDefined()
      if (!cited.has(a!.key)) cited.set(a!.key, new Set())
      cited.get(a!.key)!.add(code)
    }
    // Every authority in the list is cited somewhere, so every one is shown.
    expect([...cited.keys()].sort()).toEqual(AUTHORITIES.map(a => a.key).sort())
    for (const authority of AUTHORITIES) {
      const card = screen.getByTestId(`authority-${authority.key}`)
      expect(within(card).getByRole('heading', { name: authority.name })).toBeInTheDocument()
      expect(card).toHaveTextContent(authority.description)
      expect(card).toHaveTextContent(authority.access)
      for (const code of cited.get(authority.key)!) expect(within(card).getByText(code)).toBeInTheDocument()
      if (authority.url) {
        expect(within(card).getByRole('link', { name: 'Where to read it' })).toHaveAttribute('href', authority.url)
      }
    }
  })

  it('keeps the "what each tool takes, does and gives" table', () => {
    render(<SourcesPage />)
    expect(screen.getByRole('heading', { name: 'What each tool takes, does and gives' })).toBeInTheDocument()
    for (const tool of TOOL_LEDGER) {
      const io = TOOL_IO.find(r => r.id === tool.id)!
      const row = screen.getByText(io.input).closest('tr')!
      expect(row).toHaveTextContent(tool.name)
      expect(row).toHaveTextContent(io.does)
      expect(row).toHaveTextContent(io.outputs)
    }
  })

  it('has a rule table and a jump-list entry for every tool', () => {
    render(<SourcesPage />)
    const tables = screen.getAllByTestId('tool-table')
    const links = screen.getAllByTestId('jump-link')
    expect(tables).toHaveLength(METHODOLOGY_SOURCES.length)
    expect(links).toHaveLength(METHODOLOGY_SOURCES.length)

    METHODOLOGY_SOURCES.forEach((tool, i) => {
      const table = tables[i]
      expect(within(table).getByRole('heading', { level: 3, name: tool.toolName })).toBeInTheDocument()
      expect(links[i]).toHaveAttribute('href', `#${table.id}`)
      expect(links[i]).toHaveTextContent(tool.toolName)
      expect(within(table).getAllByRole('row')).toHaveLength(tool.rules.length + 1) // + header row
    })
    expect(new Set(tables.map(t => t.id)).size).toBe(tables.length)
  })

  it('shows every rule verbatim with its basis, sources, note and configurable marker', () => {
    render(<SourcesPage />)
    const tables = screen.getAllByTestId('tool-table')
    METHODOLOGY_SOURCES.forEach((tool, i) => {
      const rows = within(tables[i]).getAllByRole('row').slice(1)
      tool.rules.forEach((rule, j) => {
        const row = rows[j]
        const header = within(row).getByRole('rowheader')
        expect(header.textContent!.replace(/\s+/g, ' ')).toBe(rule.test)
        expect(within(row).getByText(rule.rule)).toBeInTheDocument()
        if (rule.note) expect(within(row).getByText(rule.note)).toBeInTheDocument()
        if (rule.sources.length) expect(row).toHaveTextContent(rule.sources.join(' · '))
        expect(row.querySelector(`.ps-sources-kind-${rule.kind}`)).not.toBeNull()
        expect(within(row).queryByText('You can change this for a run.') !== null).toBe(Boolean(rule.configurable))
      })
    })
  })

  it('keeps the correction invitation', () => {
    render(<SourcesPage />)
    expect(screen.getByRole('link', { name: 'Tell us' })).toHaveAttribute('href', '/contact')
  })
})
