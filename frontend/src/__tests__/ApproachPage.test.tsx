/**
 * Sprint 952 — "How we handle your data" (/approach) in the Product Stage look.
 *
 * Both flows (A1–A4, B1–B3) are drawn, every store / don't-keep item from
 * content/storage-statement.ts appears exactly once (grouped, verbatim), the
 * 5-step "How It Works" is gone, and the in-memory sentence appears once.
 */
import React from 'react'
import ApproachPage from '@/app/(marketing)/approach/page'
import { SHARE_RETENTION_TAGS } from '@/components/trust/DataFlowDiagram'
import { RETENTION_STATEMENT, UPLOAD_HANDLING, WE_DONT_KEEP, WE_KEEP } from '@/content/storage-statement'
import { render, screen, within } from '@/test-utils'

jest.mock('next/link', () => ({
  __esModule: true,
  default: ({ children, href, ...rest }: any) => (
    <a href={href} {...rest}>
      {children}
    </a>
  ),
}))

describe('Approach page (Sprint 952)', () => {
  it('has one h1, the page title', () => {
    render(<ApproachPage />)
    const h1s = screen.getAllByRole('heading', { level: 1 })
    expect(h1s).toHaveLength(1)
    expect(h1s[0]).toHaveTextContent('How we handle your data')
  })

  it('draws flow A (A1–A4) and flow B (B1–B3) in order', () => {
    const { container } = render(<ApproachPage />)
    const upload = container.querySelector('#flow-upload') as HTMLElement
    const share = container.querySelector('#flow-share') as HTMLElement
    const refs = (el: HTMLElement) => within(el).getAllByRole('listitem').map(li => li.querySelector('.ps-approach-node-ic')?.textContent)
    expect(refs(upload)).toEqual(['A1', 'A2', 'A3', 'A4'])
    expect(refs(share)).toEqual(['B1', 'B2', 'B3'])
    expect(within(upload).getByText('Uploaded file discarded')).toBeInTheDocument()
    expect(within(share).getByText('The file is deleted when the link expires.')).toBeInTheDocument()
  })

  it('tags B2 with the per-plan retention taken from SHARE_RETENTION', () => {
    expect(SHARE_RETENTION_TAGS).toEqual(['Professional · 24 h', 'Enterprise · 48 h'])
    const { container } = render(<ApproachPage />)
    const share = container.querySelector('#flow-share') as HTMLElement
    for (const tag of SHARE_RETENTION_TAGS) expect(within(share).getByText(tag)).toBeInTheDocument()
  })

  it('shows every WE_KEEP and WE_DONT_KEEP item exactly once, verbatim', () => {
    render(<ApproachPage />)
    for (const item of [...WE_KEEP, ...WE_DONT_KEEP]) {
      expect(screen.getAllByText(item, { selector: 'li' })).toHaveLength(1)
    }
  })

  it('groups the store list under the five sub-headings', () => {
    render(<ApproachPage />)
    for (const group of ['Account', 'Analyses', 'Engagements', 'Security & billing', 'Firms']) {
      expect(screen.getByRole('heading', { level: 4, name: group })).toBeInTheDocument()
    }
  })

  it('keeps the data table, breach points, trade-offs and retention note', () => {
    render(<ApproachPage />)
    expect(screen.getByRole('table')).toBeInTheDocument()
    expect(screen.getAllByRole('row')).toHaveLength(7)
    expect(screen.getByText('Uploaded files are not kept, so a breach of our database would not expose them')).toBeInTheDocument()
    expect(screen.getByText('Trend views use saved summary totals, not your original files')).toBeInTheDocument()
    expect(screen.getByText(RETENTION_STATEMENT)).toBeInTheDocument()
  })

  it('drops the 5-step "How It Works"', () => {
    render(<ApproachPage />)
    expect(screen.queryByRole('heading', { name: /How It Works/i })).toBeNull()
    expect(screen.queryByText('Our server reads the file into memory')).toBeNull()
  })

  it('states the in-memory sentence once', () => {
    const { container } = render(<ApproachPage />)
    const text = container.textContent ?? ''
    expect(text.split(UPLOAD_HANDLING)).toHaveLength(2)
  })
})
