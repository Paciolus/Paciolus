/**
 * Tool reference guides — Sprint 956 (CEO 2026-12-15).
 *
 * One guide per marketing audit tool: what it does, why it matters in an audit,
 * what the user needs, every check in plain words, how to read the results,
 * what the auditor may consider next, and what the tool does not do.
 *
 * Contract (enforced by `__tests__/ToolGuides.test.tsx` and
 * `backend/tests/test_citation_consistency.py`):
 *  - a guide never retypes derived facts. Each check's exact rule, source kind and
 *    cited standards come from `METHODOLOGY_SOURCES`; inputs and outputs from
 *    `TOOL_IO`; standard titles and links from `lib/citations.ts` and
 *    `content/authorities.ts`. The guide adds the plain-language layer only;
 *  - `checks` has exactly one entry per methodology rule of the tool, keyed by the
 *    rule's `test` string, so a new or renamed test fails the build until its
 *    guide line is written;
 *  - every code in `whyItMatters` is registered in `backend/standards_registry.py`.
 *    Standards are cited at the level of the standard: never paragraph numbers;
 *  - "Interpret" explains what a result means and what the auditor *may consider*.
 *    It never concludes that a misstatement, fraud or control deficiency exists.
 */

export interface GuideStandard {
  /** Code registered in backend/standards_registry.py, e.g. 'ISA 240'. */
  code: string
  /** One or two sentences: why this standard makes the tool relevant. */
  why: string
}

export type BandTone = 'low' | 'neutral' | 'raised' | 'high'

export interface GuideBand {
  /** e.g. '0–10' or 'below 0.006'. Shown in mono. */
  range: string
  label: string
  meaning: string
  tone: BandTone
}

export interface GuideReadingSection {
  heading: string
  body?: string
  bands?: GuideBand[]
  /** Shown under the bands: e.g. "Band boundaries are Paciolus conventions." */
  footnote?: string
}

export interface ToolGuide {
  /** Registry slug in backend/tools_registry.py. */
  toolKey: string
  /** One line per step card on the tool page. */
  steps: { load: string; generate: string; interpret: string }
  /** Section 1 — plain paragraphs. */
  whatItDoes: string[]
  /** Section 2. */
  whyItMatters: { intro: string; standards: GuideStandard[] }
  /** Section 3. The file description itself comes from TOOL_IO. */
  whatYouNeed: {
    required: string[]
    optional?: { column: string; usedFor: string }[]
    notes?: string[]
  }
  /** Section 4 — one plain sentence per methodology rule, keyed by its `test` string. */
  checks: Record<string, string>
  /** Section 5. `quick` is also the "How to read these results" box on the tool page. */
  reading: {
    quick: [string, string, string]
    sections: GuideReadingSection[]
    caution: { title: string; body: string }
  }
  /** Section 6. Wording follows the memos: "The auditor may consider…". */
  nextSteps: { title: string; body: string }[]
  /** Section 7. */
  limits: string[]
  /** Non-standard publications the guide relies on (books, guides), shown under Sources. */
  furtherReading?: string[]
}
