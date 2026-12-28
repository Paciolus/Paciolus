/**
 * Product screenshots used on the marketing pages (Sprint 950, Product Stage).
 *
 * Every image is a real frame from a local build run on the synthetic sample
 * trial balance. They are cropped in CSS (`ProductFrame`), never edited.
 * The two memo pages (`f3-memo-p4`, `je-memo-proof-summary`) are drawn from the committed sample
 * PDFs by `backend/generate_sample_reports.py --images`; a backend test fails when they are old.
 * Each file is served as WebP with a PNG fallback from `public/marketing/`.
 *
 * Not here on purpose: the lead-sheet frames (E2/E2b), the financial
 * statements (E3/E3b/E3c) and the PDF cover (F2) — they show display defects
 * that Sprint 949 fixes. Captions say "sample data" and name no company.
 */

export interface MarketingImage {
  /** File name without extension under `/marketing/`. */
  file: string
  width: number
  height: number
  /** Describes what the screen shows. */
  alt: string
}

const image = (file: string, width: number, height: number, alt: string): MarketingImage => ({ file, width, height, alt })

export const MARKETING_IMAGES = {
  preflight: image('b3-preflight', 1920, 1080, 'Before analysis: a data-readiness check and column detection on the uploaded file (sample data)'),
  results: image('c1-results', 1920, 1080, 'Trial Balance Diagnostics results on a sample trial balance'),
  findings: image('c2-findings', 1920, 1080, 'Accounts flagged for review on a sample trial balance'),
  relatedPartyCard: image('d1-related-party-card', 448, 136, 'A flagged account: related party balance that needs a disclosure assessment (sample data)'),
  suspenseCard: image('d1b-suspense-card', 448, 152, 'A flagged account: suspense or clearing account with an outstanding balance (sample data)'),
  classificationQuality: image('e1-classification-quality', 1920, 1080, 'Classification quality for the accounts in a sample trial balance'),
  memoScore: image('f3-memo-p4', 1600, 2071, 'A page of the diagnostic memo PDF (sample data)'),
  jeMemo: image('je-memo-proof-summary', 980, 1268, 'A Journal Entry Testing memo in its default layout (sample data)'),
  flaggedAccounts: image('tb-flagged-accounts', 722, 564, 'Four accounts flagged for review on a sample trial balance'),
  uploadColumns: image('tb-upload-columns', 845, 395, 'Column detection on an uploaded trial balance (sample data)'),
} as const satisfies Record<string, MarketingImage>

export type MarketingImageKey = keyof typeof MARKETING_IMAGES

export const imageSrc = (img: MarketingImage, ext: 'webp' | 'png') => `/marketing/${img.file}.${ext}`
