/**
 * Citations shown in tooltips, "Standards Referenced" footers and tool guides.
 *
 * Titles, editions and applicability notes come from `backend/standards_registry.py` through
 * `content/standards.generated.ts`; no title is typed here. This file adds the links: the official
 * source and, where one exists, a freely accessible alternative.
 */
import { authorityForCode } from '@/content/authorities'
import { STANDARDS } from '@/content/standards.generated'

export interface CitationData {
  code: string
  /** Edition (when the registry holds one) and official title. */
  fullName: string
  /** When the edition applies, or what replaces the standard. */
  note?: string
  officialUrl: string
  officialNote: string
  freeUrl?: string
  freeNote?: string
}

type CitationLinks = Pick<CitationData, 'officialUrl' | 'officialNote' | 'freeUrl' | 'freeNote'>

/**
 * The IAASB's page for the current handbook, for a standard with no page of its own there.
 * The ifac.org/system/files PDFs this list used before Sprint 1131 all answer 404.
 */
const IAASB_HANDBOOK =
  'https://www.iaasb.org/publications/2025-handbook-international-quality-management-auditing-review-other-assurance-and-related-services'

/** Links by registry code. A registered code without an entry links to its publisher. */
const LINKS: Record<string, CitationLinks> = {
  'ISA 240': {
    officialUrl: 'https://www.iaasb.org/publications/isa-240-revised-auditor-s-responsibilities-relating-fraud-audit-financial-statements',
    officialNote: 'IAASB',
    freeUrl: 'https://pcaobus.org/oversight/standards/auditing-standards/details/AS2401',
    freeNote: 'PCAOB AS 2401 (US equivalent, free)',
  },
  'ISA 315': {
    officialUrl: 'https://www.iaasb.org/publications/isa-315-revised-2019-identifying-and-assessing-risks-material-misstatement',
    officialNote: 'IAASB (free)',
  },
  'ISA 500': {
    officialUrl: IAASB_HANDBOOK,
    officialNote: 'IAASB handbook (free PDF)',
  },
  'ISA 501': {
    officialUrl: IAASB_HANDBOOK,
    officialNote: 'IAASB handbook (free PDF)',
  },
  'ISA 505': {
    officialUrl: IAASB_HANDBOOK,
    officialNote: 'IAASB handbook (free PDF)',
  },
  'ISA 520': {
    officialUrl: IAASB_HANDBOOK,
    officialNote: 'IAASB handbook (free PDF)',
  },
  'ISA 530': {
    officialUrl: IAASB_HANDBOOK,
    officialNote: 'IAASB handbook (free PDF)',
    freeUrl: 'https://pcaobus.org/oversight/standards/auditing-standards/details/AS2315',
    freeNote: 'PCAOB AS 2315 (US equivalent, free)',
  },
  'ISA 540': {
    officialUrl: 'https://www.iaasb.org/publications/isa-540-revised-auditing-accounting-estimates-and-related-disclosures-9',
    officialNote: 'IAASB (free)',
  },
  'AS 2315': {
    officialUrl: 'https://pcaobus.org/oversight/standards/auditing-standards/details/AS2315',
    officialNote: 'PCAOB (free)',
  },
  'AS 2401': {
    officialUrl: 'https://pcaobus.org/oversight/standards/auditing-standards/details/AS2401',
    officialNote: 'PCAOB (free)',
  },
  'ASC 606': {
    officialUrl: 'https://asc.fasb.org/606',
    officialNote: 'FASB (registration required)',
    freeUrl: 'https://www.iasplus.com/en-us/standards/fasb/revenue/asc606',
    freeNote: 'Deloitte IAS Plus summary (free)',
  },
  'IFRS 15': {
    officialUrl: 'https://www.ifrs.org/issued-standards/list-of-standards/ifrs-15-revenue-from-contracts-with-customers/',
    officialNote: 'IFRS Foundation',
    freeUrl: 'https://www.iasplus.com/en/standards/ifrs/ifrs15',
    freeNote: 'Deloitte IAS Plus summary (free)',
  },
  'IAS 2': {
    officialUrl: 'https://www.ifrs.org/issued-standards/list-of-standards/ias-2-inventories/',
    officialNote: 'IFRS Foundation',
    freeUrl: 'https://www.iasplus.com/en/standards/ias/ias2',
    freeNote: 'Deloitte IAS Plus summary (free)',
  },
  'IAS 7': {
    officialUrl: 'https://www.ifrs.org/issued-standards/list-of-standards/ias-7-statement-of-cash-flows/',
    officialNote: 'IFRS Foundation',
    freeUrl: 'https://www.iasplus.com/en/standards/ias/ias7',
    freeNote: 'Deloitte IAS Plus summary (free)',
  },
  'IAS 16': {
    officialUrl: 'https://www.ifrs.org/issued-standards/list-of-standards/ias-16-property-plant-and-equipment/',
    officialNote: 'IFRS Foundation',
    freeUrl: 'https://www.iasplus.com/en/standards/ias/ias16',
    freeNote: 'Deloitte IAS Plus summary (free)',
  },
  'ASC 230': {
    officialUrl: 'https://asc.fasb.org/230',
    officialNote: 'FASB (registration required)',
    freeUrl: 'https://www.iasplus.com/en-us/standards/fasb/broad-transactions/asc230',
    freeNote: 'Deloitte IAS Plus summary (free)',
  },
  'AS 1105': {
    officialUrl: 'https://pcaobus.org/oversight/standards/auditing-standards/details/AS1105',
    officialNote: 'PCAOB (free)',
  },
  'AS 2305': {
    officialUrl: 'https://pcaobus.org/oversight/standards/auditing-standards/details/AS2305',
    officialNote: 'PCAOB (free)',
  },
  'AS 2310': {
    officialUrl: 'https://pcaobus.org/oversight/standards/auditing-standards/details/AS2310',
    officialNote: 'PCAOB (free)',
  },
  'AS 2501': {
    officialUrl: 'https://pcaobus.org/oversight/standards/auditing-standards/details/AS2501',
    officialNote: 'PCAOB (free)',
  },
  'ASC 330': {
    officialUrl: 'https://asc.fasb.org/330',
    officialNote: 'FASB (registration required)',
  },
  'ASC 360': {
    officialUrl: 'https://asc.fasb.org/360',
    officialNote: 'FASB (registration required)',
  },
  'ASC 740': {
    officialUrl: 'https://asc.fasb.org/740',
    officialNote: 'FASB (registration required)',
  },
  'ASC 810': {
    officialUrl: 'https://asc.fasb.org/810',
    officialNote: 'FASB (registration required)',
  },
}

/**
 * Look up a citation by code. Returns undefined for a code that is not registered.
 * Pages may write PCAOB standards as "PCAOB AS nnnn"; the registry holds them as "AS nnnn".
 */
export function getCitation(code: string): CitationData | undefined {
  const key = code.replace(/^PCAOB /, '')
  const standard = STANDARDS[key]
  if (!standard) return undefined
  const authority = authorityForCode(key)
  return {
    code,
    fullName: standard.edition ? `${standard.edition}: ${standard.title}` : standard.title,
    note: standard.note,
    ...(LINKS[key] ?? { officialUrl: authority?.url ?? '', officialNote: authority?.name ?? '' }),
  }
}
