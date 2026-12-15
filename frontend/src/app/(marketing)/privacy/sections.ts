import type { LegalTocItem } from '@/components/marketing/legal'

/**
 * Privacy Policy — the lines the legal layout shows around the policy (Sprint 954).
 * Both are the policy's own text; `__tests__/LegalPages.test.tsx` checks the
 * headings match the page and the ids resolve.
 */

/** The policy's own commitments (shown at the top of the policy since before Sprint 954). */
export const PRIVACY_COMMITMENTS = [
  'We do not keep your uploaded files',
  'We collect only what\u0027s necessary',
  'We never sell your personal information',
  'You can download or delete your data at any time',
]

/** The policy's section headings, in order, and the ids they carry below. */
export const PRIVACY_SECTIONS: LegalTocItem[] = [
  { id: 'section-1', label: '1. Information We Collect' },
  { id: 'section-2', label: '2. How We Use Your Information' },
  { id: 'section-3', label: '3. How We Handle Uploaded Files' },
  { id: 'section-4', label: '4. Information We Share' },
  { id: 'section-5', label: '5. Your Rights and Choices' },
  { id: 'section-6', label: '6. Data Security' },
  { id: 'section-7', label: '7. International Data Transfers' },
  { id: 'section-8', label: '8. Children\u0027s Privacy' },
  { id: 'section-9', label: '9. Changes to This Policy' },
  { id: 'section-10', label: '10. Contact Us' },
  { id: 'section-11', label: '11. GDPR-Specific Information' },
  { id: 'section-12', label: '12. CCPA-Specific Information' },
  { id: 'summary', label: 'Summary: What We Collect vs. Store' },
]
