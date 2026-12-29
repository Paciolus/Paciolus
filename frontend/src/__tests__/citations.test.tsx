/**
 * Sprint 1121 (pre-launch order 45): citations print the registry's title, edition and note.
 * `backend/tests/test_citation_consistency.py` checks the generated module against the registry.
 */
import { render, screen } from '@testing-library/react'
import { CitationFooter } from '@/components/shared'
import { STANDARDS } from '@/content/standards.generated'
import { TOOL_LEDGER, registryStandards } from '@/content/tool-ledger'
import { getCitation } from '@/lib/citations'

describe('citations', () => {
  it('prints the edition with the title, and accepts a PCAOB prefix', () => {
    expect(getCitation('ISA 315')?.fullName).toBe(
      'ISA 315 (Revised 2019): Identifying and Assessing the Risks of Material Misstatement',
    )
    expect(getCitation('PCAOB AS 2401')?.fullName).toBe(getCitation('AS 2401')?.fullName)
    expect(getCitation('Not a standard')).toBeUndefined()
  })

  it.each(TOOL_LEDGER.map(t => t.id))('%s: every standard has a title and a source', id => {
    for (const code of registryStandards(id)) {
      const citation = getCitation(code)
      expect(citation?.fullName).toContain(STANDARDS[code]!.title)
      expect(citation?.officialNote).toBeTruthy()
    }
  })

  it('shows an applicability note under its own standard only', () => {
    render(<CitationFooter standards={['ISA 240', 'AS 2401', 'ISA 500']} />)
    const notes = screen.getAllByText(/earlier versions apply/)
    expect(notes).toHaveLength(1)
    expect(notes[0]!.closest('li')).toHaveTextContent('ISA 240 (Revised, July 2025)')
  })

  // Sprint 1131: ifac.org moved its PDFs to private storage, so every /system/files link answers 404.
  it('links to no ifac.org file, and to the IAASB for every ISA it links', () => {
    const urls = Object.keys(STANDARDS).flatMap(code => {
      const citation = getCitation(code)
      return [citation?.officialUrl, citation?.freeUrl].filter(Boolean).map(url => ({ code, url: url! }))
    })
    expect(urls.length).toBeGreaterThan(10)
    expect(urls.filter(({ url }) => url.includes('ifac.org/system/files'))).toEqual([])
    for (const code of ['ISA 315', 'ISA 500', 'ISA 501', 'ISA 505', 'ISA 520', 'ISA 530', 'ISA 540']) {
      expect(getCitation(code)?.officialUrl).toMatch(/^https:\/\/www\.iaasb\.org\/publications\//)
    }
  })

  it('names the publisher without a link when there is none to give', () => {
    render(<CitationFooter standards={['Nigrini 2012']} />)
    const item = screen.getByText(/Applications for Forensic Accounting, Auditing/).closest('li')
    expect(item?.querySelector('a')).toBeNull()
  })
})
