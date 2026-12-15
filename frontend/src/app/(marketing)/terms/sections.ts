import type { LegalTocItem } from '@/components/marketing/legal'

/**
 * Terms of Service — the section headings, in order, and the ids of the
 * sections that carry them (Sprint 954). `__tests__/LegalPages.test.tsx` checks
 * the labels match the page's headings and the ids resolve. `#section-8` is
 * linked from checkout and the order-confirmation email; keep the ids.
 */
export const TERMS_SECTIONS: LegalTocItem[] = [
  { id: 'section-1', label: '1. Service Description' },
  { id: 'section-2', label: '2. Eligibility' },
  { id: 'section-3', label: '3. Account Registration' },
  { id: 'section-4', label: '4. Acceptable Use' },
  { id: 'section-5', label: '5. How We Handle Your Data' },
  { id: 'section-6', label: '6. Intellectual Property' },
  { id: 'section-7', label: '7. User Content' },
  { id: 'section-8', label: '8. Fees and Payment' },
  { id: 'section-9', label: '9. Disclaimer of Warranties' },
  { id: 'section-10', label: '10. Limitation of Liability' },
  { id: 'section-11', label: '11. Indemnification' },
  { id: 'section-12', label: '12. Termination' },
  { id: 'section-13', label: '13. Dispute Resolution' },
  { id: 'section-14', label: '14. Modifications to Terms' },
  { id: 'section-15', label: '15. General Provisions' },
  { id: 'section-16', label: '16. Contact Information' },
]
