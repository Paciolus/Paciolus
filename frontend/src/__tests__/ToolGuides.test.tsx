/**
 * Sprint 956 — tool reference guides and step cards.
 *
 * The guide content contract: one plain-language line per methodology rule (so a new or
 * renamed test cannot ship without its guide line), every cited code resolves to an
 * authority, and the step cards follow the page's status.
 */
import { render, screen, within } from '@testing-library/react'
import { ToolGuidance, ReadingTheResults, ToolGuidePage, activeStep } from '@/components/toolGuide'
import { authorityForCode } from '@/content/authorities'
import { METHODOLOGY_SOURCES } from '@/content/methodology-sources'
import { TOOL_CATALOG } from '@/content/tool-catalog.generated'
import { TOOL_GUIDES, getToolGuide, guideSourceCodes, toolGuideHref, toolRules } from '@/content/tool-guides'

const MARKETING_TOOLS = TOOL_CATALOG.filter(t => t.isMarketingAuditTool)

describe('tool guide content', () => {
  it('writes guides only for marketing audit tools, once each', () => {
    const keys = TOOL_GUIDES.map(g => g.toolKey)
    expect(new Set(keys).size).toBe(keys.length)
    for (const key of keys) {
      expect(MARKETING_TOOLS.map(t => t.slug)).toContain(key)
    }
  })

  it.each(TOOL_GUIDES.map(g => [g.toolKey, g] as const))('%s: one plain line per methodology rule, no extras', (toolKey, guide) => {
    const ruleTests = toolRules(toolKey).map(r => r.test)
    expect(ruleTests.length).toBeGreaterThan(0)
    expect(Object.keys(guide.checks).sort()).toEqual([...ruleTests].sort())
    for (const line of Object.values(guide.checks)) {
      expect(line.trim().length).toBeGreaterThan(10)
    }
  })

  it.each(TOOL_GUIDES.map(g => [g.toolKey, g] as const))('%s: every cited code has an authority', (_key, guide) => {
    for (const code of guideSourceCodes(guide)) {
      expect(authorityForCode(code)).toBeDefined()
    }
  })

  it.each(TOOL_GUIDES.map(g => [g.toolKey, g] as const))('%s: never claims a conclusion the auditor owns', (_key, guide) => {
    const text = JSON.stringify(guide).toLowerCase()
    for (const phrase of ['is a misstatement', 'is fraud', 'material weakness exists', 'significant deficiency exists', 'guarantee', 'certif', 'in seconds', 'instantly']) {
      expect(text).not.toContain(phrase)
    }
    expect(text).not.toMatch(/\bpara(graph)?\.? ?\d/)
    expect(guide.limits.join(' ')).toMatch(/not stored|not kept/)
  })

  it('links each guide from its tool page href', () => {
    expect(toolGuideHref('journal_entry_testing')).toBe('/tools/journal-entry-testing/guide')
    expect(toolGuideHref('not_a_tool')).toBeNull()
  })

  it('has a guide for every marketing audit tool, in catalog order', () => {
    expect(TOOL_GUIDES.map(g => g.toolKey)).toEqual(MARKETING_TOOLS.map(t => t.slug))
  })

  it('has methodology for every marketing tool, so each can get a guide', () => {
    for (const tool of MARKETING_TOOLS) {
      expect(METHODOLOGY_SOURCES.find(m => m.toolKey === tool.slug)).toBeDefined()
    }
  })
})

describe('step cards', () => {
  it('maps the page status to the current step', () => {
    expect(activeStep('idle')).toBe(1)
    expect(activeStep('error')).toBe(1)
    expect(activeStep('loading')).toBe(2)
    expect(activeStep('success')).toBe(3)
  })

  it('marks Load as current before upload and links the guide', () => {
    render(<ToolGuidance toolKey="journal_entry_testing" status="idle" />)
    const steps = within(screen.getByTestId('tool-guidance')).getAllByRole('listitem')
    expect(steps).toHaveLength(3)
    expect(steps[0]).toHaveAttribute('aria-current', 'step')
    expect(steps[0]).toHaveTextContent('Load')
    expect(steps[1]).toHaveAttribute('data-state', 'upcoming')
    expect(screen.getByRole('link', { name: /reference guide/i })).toHaveAttribute('href', '/tools/journal-entry-testing/guide')
  })

  it('marks Interpret as current on results, earlier steps done', () => {
    render(<ToolGuidance toolKey="journal_entry_testing" status="success" />)
    const steps = within(screen.getByTestId('tool-guidance')).getAllByRole('listitem')
    expect(steps[0]).toHaveAttribute('data-state', 'done')
    expect(steps[1]).toHaveAttribute('data-state', 'done')
    expect(steps[2]).toHaveAttribute('aria-current', 'step')
    expect(steps[2]).toHaveTextContent('Interpret')
  })

  it('renders nothing for a tool without a guide', () => {
    const { container } = render(<ToolGuidance toolKey="not_a_tool" status="idle" />)
    expect(container).toBeEmptyDOMElement()
  })

  it('shows the three reading lines above results with a link to section 5', () => {
    render(<ReadingTheResults toolKey="journal_entry_testing" />)
    const box = screen.getByTestId('reading-the-results')
    expect(within(box).getAllByRole('listitem')).toHaveLength(3)
    expect(within(box).getByRole('link')).toHaveAttribute('href', '/tools/journal-entry-testing/guide#reading-results')
  })
})

describe('guide page', () => {
  it.each(TOOL_GUIDES.map(g => [g.toolKey] as const))('%s: renders all eight sections, every check and every source', toolKey => {
    render(<ToolGuidePage toolKey={toolKey} />)
    for (const heading of ['What it does', 'Why it matters in an audit', 'What you need', 'What it checks', 'How to read the results', 'What to do next', 'What it does not do', 'Sources']) {
      expect(screen.getByRole('heading', { level: 2, name: new RegExp(`${heading}$`) })).toBeInTheDocument()
    }
    const checks = document.getElementById('checks')!
    for (const rule of toolRules(toolKey)) {
      expect(within(checks).getByText(rule.test)).toBeInTheDocument()
    }
    const sources = document.getElementById('sources')!
    for (const code of guideSourceCodes(getToolGuide(toolKey)!)) {
      expect(within(sources).getByText(code)).toBeInTheDocument()
    }
  })
})
