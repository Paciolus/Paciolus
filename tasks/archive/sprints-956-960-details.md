# Sprints 956–960 — tool reference guides and step cards (archived 2026-12-15)

Merged 2026-12-15 as `fd417e89` (#456), live. Sprint 961 (issues the review found) stays in `tasks/todo.md`.

### Tool reference guides and step cards (Sprints 956–960) — LIVE 2026-12-15 (`fd417e89`, #456)
**CEO 2026-12-15:** "offer a reference guide for each tool that explains what the tool does, why it is relevant for
auditing with the standards laid out with cited references, and how the user should interpret the results… take all of
the guess work out" + icons "load / generate results / interpret". Demo canvas: https://claude.ai/artifact/3ueZdJKBbNajWfTaBJzQhu.
CEO picked the **card** step strip; approved the rest as proposed ("if we need revisions after the whole thing is up, we
can do so"). **Agents:** Executor, Designer, Accounting Expert (guide content), Guardian (claims).
**How it runs:** one branch `tool-reference-guides`, one commit per sprint, one PR. Frontend only.
**Rules for every guide:** derived data is never retyped — test rules, source kinds and standards come from
`content/methodology-sources.ts`, inputs/outputs from `content/tool-io.ts`, standard names and links from
`lib/citations.ts`; the guide adds plain-language text only. Standards cited at the level of the standard, never invented
paragraph numbers. "Interpret" explains what a result means and what the auditor *may consider*; it never concludes on
misstatement or classifies deficiencies (ISA 265 boundary). Every Paciolus threshold or tier is called a Paciolus
convention. No speed or outcome claims. Oat & Obsidian tokens; headings `font-serif`, figures `font-mono`.

#### Sprint 956: Foundation — guide schema, guide page, step cards, JE guide
**Status:** MERGED 2026-12-15 (`fd417e89`, #456; live).
- [x] `content/tool-guides/` schema + registry; a test that every guide's plain-language test list matches the tool's
      methodology rules one-for-one and every cited code resolves.
- [x] `ToolGuidePage` (`/tools/<tool>/guide`): What it does · Why it matters · What you need · The tests · How to read
      the results · What to do next · What it does not do · Sources.
- [x] `ToolStepStrip` (cards: Load · Generate results · Interpret; follows the page's idle/loading/success/error) and a
      "Reference guide" link beside the tool title; a "How to read these results" box above results.
- [x] Journal Entry Testing guide written and wired into its page.
- Checks: tsc, eslint, `lint_design_tokens.py`, jest `ToolGuides.test.tsx` (12) + JE page tests (17), backend
  `test_citation_consistency` (now scans `content/tool-guides` + `components/toolGuide`) + `test_methodology_sources`;
  screenshots at 1440 and 390, no sideways overflow. The dev overlay's hydration warning is pre-existing
  (`SonificationToggle` aria-label in the tools layout), not from this sprint.

#### Sprint 957: Testing Suite guides — AP, revenue, AR aging, payroll, fixed assets, inventory
**Status:** MERGED 2026-12-15 (`fd417e89`, #456; live).
- [x] Six guides written against each engine, methodology entry and `follow_up_procedures.py`; step cards + guide link
      + "How to read these results" on each page (AP, payroll, FA, inventory through `SingleFileTestingPage`).
- [x] Guides say plainly where the page cannot yet supply an input (RT-07 prior revenue; AR-09/AR-10 prior DSO,
      beginning AR, collections) — those tests show as skipped. Found issues → Sprint 961.

#### Sprint 958: Core Analysis + sampling guides — TB diagnostics, multi-period, bank rec, three-way match, sampling
**Status:** MERGED 2026-12-15 (`fd417e89`, #456; live).
- [x] Five guides; step cards + guide link + reading box. TB follows `auditStatus` (pre-flight stays on Load);
      multi-period derives a status from `isComparing`/`comparison`/`compareError`; sampling combines design + evaluate.
- [x] Methodology corrected where the code differs: multi-period new/closed/sign-change accounts are Minor below the
      clearly-trivial floor (5% of materiality or the engagement's clearly-trivial amount; `classify_significance`).

#### Sprint 959: Advanced guides — SoD, intercompany, W-2/W-3, 1099, book-to-tax, cash flow projector
**Status:** MERGED 2026-12-15 (`fd417e89`, #456; live).
- [x] Six guides; step cards + guide link + reading box. Tax guides read year-dependent figures from the tax tables
      (none hardcoded); cash flow projector states no standard prescribes the forecast method.
- [x] Methodology corrected: book-to-tax computes both layouts but the page and CSV show the M-1 layout (was "Both
      schedules are produced").
- [x] Every marketing tool has a guide, in catalog order (`ToolGuides.test.tsx`); "unlocks" (banned, Sprint 861) not
      used — the optional-inputs field is `usedFor`.

#### Sprint 960: Verification and the PR
**Status:** MERGED 2026-12-15 (`fd417e89`, #456; live)
- [x] `next build` ✓ (18 `/tools/<tool>/guide` routes), tsc ✓, eslint ✓, `lint_design_tokens.py` ✓, jest 261 suites /
      2,561 tests ✓; backend `test_citation_consistency`, `test_methodology_sources`, `test_marketing_claims`,
      `test_storage_claims`, `test_pricing_copy_consistency`, `test_catalog_consistency` (84) ✓.
- [x] axe-core WCAG 2 A/AA on all 18 guides + 18 tool pages at 1440 and 390 (production build): 0 violations, no
      sideways overflow. Screenshots reviewed (JE page + guide, sampling, TB).
- [x] PR #456 green → merged (CEO pre-approved going live, 2026-12-15) → Vercel production on `fd417e89`; all 18
      `/tools/<tool>/guide` return 200 with the guide; step cards on the live tool pages; Gmail: only the morning's
      Tax tables check (#454, unrelated). #455 closed — its records commit went in with #456.

