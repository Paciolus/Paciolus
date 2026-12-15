/**
 * Sprint 952 — About page in the Product Stage look.
 *
 * The cut sections stay cut, the merged "How it fits your work" block carries
 * the live sentences, the founder block (Sprint 948) is untouched, and the
 * uploads-not-kept message appears once.
 */
import React from 'react'
import AboutPage from '@/app/(marketing)/about/page'
import { DOCUMENTATION_STATEMENT, RESPONSIBILITY_STATEMENT } from '@/content/storage-statement'
import { render, screen } from '@/test-utils'

jest.mock('next/image', () => ({
  __esModule: true,
  default: ({ src, alt, width, height, className }: any) => (
    <img src={src} alt={alt} width={width} height={height} className={className} />
  ),
}))

jest.mock('next/link', () => ({
  __esModule: true,
  default: ({ children, href, ...rest }: any) => (
    <a href={href} {...rest}>
      {children}
    </a>
  ),
}))

describe('About page (Sprint 952)', () => {
  it('has one h1 and keeps the main landmark id', () => {
    const { container } = render(<AboutPage />)
    expect(screen.getAllByRole('heading', { level: 1 })).toHaveLength(1)
    expect(container.querySelector('main#main-content')).not.toBeNull()
  })

  it('drops the cut sections', () => {
    render(<AboutPage />)
    for (const cut of [/What We Keep, and What We Don/i, /How Paciolus Is Different/i, /Built for Financial Professionals/i]) {
      expect(screen.queryByRole('heading', { name: cut })).toBeNull()
    }
    expect(screen.queryByText('Designed Around How Auditors Work')).toBeNull()
    expect(screen.queryByText('Uploads Processed in Memory')).toBeNull()
  })

  it('keeps the founder block exactly as Sprint 948 approved it', () => {
    render(<AboutPage />)
    expect(screen.getByRole('heading', { level: 2, name: 'Collin McGee, CPA' })).toBeInTheDocument()
    expect(screen.getByText('Founder')).toBeInTheDocument()
    expect(screen.getByAltText('Collin McGee, CPA, founder of Paciolus')).toHaveAttribute('src', '/founder-collin-mcgee.jpg')
    expect(
      screen.getByText(
        'Paciolus is built by Collin McGee, CPA. Before Paciolus, I spent eight years at Deloitte on federal financial work, ' +
          'including audit evaluations of defaulted pension plans, after starting my career closing the books as a staff ' +
          'accountant. The same pattern showed up everywhere: hours of manual spreadsheet checks before the real analysis ' +
          'could begin. Paciolus does that first pass in minutes, and every test names the rule it applies, so the judgment ' +
          'stays with you.'
      )
    ).toBeInTheDocument()
  })

  it('merges the surviving facts into one "How it fits your work" block', () => {
    const { container } = render(<AboutPage />)
    const block = container.querySelector('#how-it-fits') as HTMLElement
    expect(block).not.toBeNull()
    const text = block.textContent ?? ''
    for (const line of [
      'Access from any device without desktop software or plugins. Open a browser, upload a file, get documented results.',
      'It accepts 10 file formats: QuickBooks exports (QBO, IIF), bank feeds (OFX), Excel (.xlsx and .xls), CSV, TSV, TXT, PDF tables and Word (.docx) tables.',
      `${RESPONSIBILITY_STATEMENT} Exports are standard PDF, XLSX and CSV files.`,
      'Every tool run is logged in your activity history with a timestamp, visible in your workspace.',
      'Paciolus is developed and operated by Paciolus LLC, a US company.',
      DOCUMENTATION_STATEMENT,
    ]) {
      expect(text).toContain(line)
    }
  })

  it('keeps the is / is-not lists and links the upload line to /approach', () => {
    render(<AboutPage />)
    expect(screen.getByText('Not a system that provides assurance opinions')).toBeInTheDocument()
    expect(screen.getByText('An analytical tool designed to support auditors’ analytical work')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'see exactly what we keep' })).toHaveAttribute('href', '/approach')
  })

  it('says uploads are processed in memory and not kept once', () => {
    const { container } = render(<AboutPage />)
    const text = container.textContent ?? ''
    expect(text.match(/not kept after analysis/g)).toHaveLength(1)
  })

  it('closes with the seven-day trial', () => {
    render(<AboutPage />)
    expect(screen.getByRole('heading', { name: 'Try the eighteen tools for seven days.' })).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Start 7-day trial' })).toHaveAttribute('href', '/register?plan=solo&interval=monthly')
  })
})
