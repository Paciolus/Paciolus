# Sprints 962–968 — the app in the "Annual Report" (E2) look, details (archived 2026-12-15)

> Merged 2026-12-15 as #458 (`241cf017`). The plan header, the E2 rules and Sprints 967–968 were moved here from
> `tasks/todo.md` after the merge (section at the end); the file name is kept so existing links still work.

Moved verbatim from `tasks/todo.md` when Sprint 966 completed (commit-msg archival gate). Branch
`app-annual-report-look`, one PR with Sprints 967–968; the plan header and the E2 rules stay in `tasks/todo.md`.

#### Sprint 962: Foundation — tokens, buttons, top bar, ruled primitives
**Status:** COMPLETE 2026-12-15 (commit on branch `app-annual-report-look`).
- [x] Tokens: `paper` (#FCFBF8) in `tailwind.config.js`; light-theme vars in `globals.css` — `--surface-page` → paper,
      text-secondary/tertiary darkened to pass 4.5:1 on paper, hairline/divider borders → oatmeal-300, card shadows
      removed in the light theme. `scripts/lint_design_tokens.py` accepts `paper`.
- [x] Buttons: `components/ui/Button.tsx`, `PrimaryActionButton`, `.btn-primary` / `.btn-secondary` → sage-700 filled /
      sage-700 outline, 2px corners, visible focus ring.
- [x] Top bar (`UnifiedToolbar` + `MegaDropdown` trigger): serif 900 wordmark, plain text links, active item underlined
      in sage-700, 1px obsidian bottom rule; the dropdown panel stays boxed.
- [x] New primitives in `components/ui/ledger/`: `RuledSection` (4px rule + serif heading + optional right-side link),
      `LedgerTable` styles (`.ledger-table`: header rule, hairline rows, `tfoot` single rule + double underline),
      `HeadlineFigure` (big serif count + eyebrow label), `PageMasthead` (eyebrow · serif 900 title · actions).
- [x] Tests: jest for each primitive (renders, roles, `tfoot` double-rule class); existing suites still pass.
- Notes: `lint_design_tokens.py` keeps its light reference at #F5F4F2 (darker than paper, so the gate stays strict;
  measuring on paper would have let `text-sage-500` pass). Merriweather 900 added to the font load. Wordmark is now text
  ("Paciolus", serif 900) — the logo image is no longer in the app bar. Profile avatar trigger is neutral (no green).
  New test `LedgerPrimitives.test.tsx` (5); `PrimaryActionButton.test.tsx` expects sage-700.

#### Sprint 963: Dashboard, portfolio, history, settings
**Status:** COMPLETE 2026-12-15 (commit on branch `app-annual-report-look`).
- [x] Dashboard (`app/dashboard/page.tsx`): masthead (date eyebrow, "Welcome back, …" serif 900, green "Start a new
      analysis"); stats row as `HeadlineFigure`s between a 4px rule and a hairline (links to History/Portfolio kept —
      Sprint 922 behaviour); Quick launch as a ruled list with favourites kept; Recent activity as a `LedgerTable`.
- [x] Portfolio, History, Settings: masthead + `RuledSection` + `LedgerTable` where they list rows; forms stay boxed.
- [x] Dashboard/portfolio/history tests updated for structure only (labels and hrefs unchanged).
- Notes: History is now a ledger table (one row per run: Run · Records · Debits · Credits · Threshold · Result ·
  Re-Run; the old "Records/Threshold/Debits/Credits" labels are the column headers). Portfolio clients stay expandable
  entries (workspace list, edit, delete) — a table would have changed their behaviour — so each is a ruled entry under a
  2px obsidian rule, in columns; industry chips are neutral (no green). Dashboard: "Start a new analysis" → `/tools`
  (from the approved E2 mock); the user's name is no longer green; activity rows show the count under a Rows header.

#### Sprint 964: The shared tool page frame (covers AP, payroll, fixed assets, inventory end to end)
**Status:** COMPLETE 2026-12-15 (commit on branch `app-annual-report-look`).
- [x] Tool header: `PageMasthead` with the references eyebrow, title, "Reference guide" (secondary) and export
      (primary) — one component used by every tool page.
- [x] Step cards (`toolGuide/ToolGuidance.tsx`) → ruled strip "I. Load · II. Generate results · III. Interpret": done
      steps green check, current step sage-700 underline + label; `aria-current`, `data-state`, test ids unchanged.
- [x] `ReadingTheResults` → ruled aside; `TestingScoreCard` → risk tier in large clay serif with the counts under it;
      `TestResultGrid` → "Schedule of flagged tests" `LedgerTable`; `FlaggedEntriesTable` → `LedgerTable` with totals;
      `DataQualityBadge`, `FileDropZone`, `GuestCTA`, `UploadHandlingNotice` restyled to the rules.
- [x] `SingleFileTestingPage` adopts all of the above. Tests: ToolGuides, SingleFileTestingPage and the four tools'
      page tests pass with structure-only updates.
- Notes: new `toolGuide/ToolMasthead` (eyebrow · title · description; settings, Reference guide, and "Download Testing
  Memo" once results exist — moved up from the action bar, which keeps Export Flagged CSV and New Test).
  `ToolGuidance` gained `showGuideLink` (default true, so its tests are unchanged). Shared CSS: `.page-container` is the
  1200px measure, `.type-tool-title` serif 900, `.type-tool-section` serif 700, `.ledger-cards` turns idle info cards
  into ruled entries (`.theme-card` untouched). Also restyled: ProofSummaryBar (ruled strip; tests now check
  `data-level`), ProofPanel (status text colours fixed — oatmeal-600/400 failed 4.5:1), ProofTraceBar, DisclaimerBox,
  CitationFooter, FileProblemNotice, TemplateDownloadLink, UnverifiedCTA. Spinners on light pages are obsidian, not sage.
  Results stay one column (the per-tool result sections do not split cleanly into E2's 2/3 + 1/3 grid).

#### Sprint 965: Core Analysis tools — TB diagnostics, multi-period, bank rec, three-way match, sampling
**Status:** COMPLETE 2026-12-15 (commit on branch `app-annual-report-look`).
- [x] Trial Balance Diagnostics (largest: preflight, column detection, results, flagged accounts, classification
      quality, lead sheets) — every screen the marketing frames show is in this sprint.
- [x] Multi-period, bank rec, three-way match, statistical sampling (design + evaluate) adopt the frame and primitives.
- [x] Page tests pass with structure-only updates.
- Notes: page heroes converted to `ToolMasthead` with one script (badge → eyebrow, h1 → title, last paragraph →
  description, settings button → leading action). TB: results now sit outside the dashed drop zone at full width; the
  status is "Balanced"/"Out of Balance" in serif 700 (sage-700 / clay-700, not large serif) over a ledger totals table
  (Difference is the double-underlined total); the Risk Dashboard and anomaly cards are ruled rows (no left borders,
  no pulse); collapsible sections, key metrics, lead sheets and SectionHeader are ruled. New `.ledger-panel` class
  replaces boxed page panels (`.theme-card` untouched; files with modals were skipped by the sweep). Sweep mapping
  (light-only components): sage text → sage-700, sage tints → oatmeal, clay-400/500/600 text → clay-700, corners 2px.
  `PercentileBar` left as it was (a chart; its colours are tested). Tests updated for the new shades only:
  TrialBalancePage (focus outline sage-700), MultiPeriodSprint917 (sage/clay-700), StatisticalSamplingPage (done dot).

#### Sprint 966: Testing + Advanced tools and the guide pages
**Status:** COMPLETE 2026-12-15 (commit on branch `app-annual-report-look`).
- [x] JE, revenue, AR aging (incl. the new Run details box), SoD, intercompany, W-2/W-3, 1099, book-to-tax, cash flow
      projector adopt the frame and primitives.
- [x] `/tools/<tool>/guide` (`ToolGuidePage`) restyled to match: masthead, ruled sections, band tables.
- [x] Page tests pass with structure-only updates.
- Notes: same masthead conversion and class sweep as 965, also over the AP / payroll / fixed-asset / inventory
  component folders that 964's shell work did not touch. Beta tools keep their "Beta — CSV export, no memo" line as an
  eyebrow above the description. Guide pages: page measure, ruled numbered sections, severity bands as a ledger
  "band table" (Range · Band · Meaning; clay only for raised/high), the caution note ruled instead of a dark box,
  standard codes in obsidian (links stay sage-700). Light-theme success surfaces are now neutral (`--color-success-bg`
  oatmeal, `--color-success-text` sage-700). Selected toggle buttons (JE sampling criteria, CoA quality tabs) are
  filled sage-700.

---

## Plan, E2 rules, Sprints 967–968 (moved from `tasks/todo.md` after the merge)

### The app in the "Annual Report" look (Sprints 962–968) — MERGED 2026-12-15 (#458, `241cf017`, live)
**CEO 2026-12-15:** dashboard and tool pages feel "clean but a little flat because of the lack of contrast"; should feel
like "financial software that is clean, professional, and… classical accounting for professionals." Picked direction
**E** ("feels like the Wall Street Journal, which is a good thing") with "(very subtle) uses of our darker greens to
make something like the buttons more distinctive" → **E2**, approved: "I like the updated version of E… so we can build
this tonight." Canvas (all five directions + E2): https://claude.ai/artifact/Afir8i6M4uBjMSdwSfgMAi — E2 is the target.
Changes made to the app carry over to the marketing screenshots (Sprint 967).
**Agents:** Designer (look), Executor (build), Guardian (contrast, claims, Zero-Storage unchanged), Critic.
**Tension:** Executor wants one global token swap (fast, every page changes at once); Critic insists on new primitives
adopted page by page (a global swap of `.theme-card` — 218 uses — also restyles modals, dropdowns and drawers that must
stay boxed). **Resolution:** both, in order — tokens and buttons change globally in 962 (safe: colours and type only);
the boxless "ruled" layout comes in through new primitives that each page adopts (963–966). `.theme-card` stays for
overlays. **Complexity score:** 7/10 (wide surface, little logic; risk is visual regressions, caught by 968's sweep).
**How it runs:** one branch `app-annual-report-look`, one commit per sprint, one PR. Vercel preview for the CEO before
merge (big visual change on production). Frontend only: no backend, API, copy, claim, price or data-handling change.
Light theme only (app routes are light; marketing routes stay dark and unchanged apart from new screenshots).

**The E2 rules (every sprint):**
- Ground: warm white page (`#FCFBF8`, new token), no boxed cards on app pages — sections are separated by a **4px
  obsidian rule** above a serif heading, rows by 1px hairlines (`oatmeal-300`); the top bar sits on a 1px obsidian rule.
- Type: page titles Merriweather 900; section headings Merriweather 700; eyebrows Lato 700 uppercase tracked. Headline
  counts on the dashboard and the risk tier use large serif (approved with E); **every amount stays `font-mono`**.
- Tables: 1px obsidian rule under the header, hairline rows, totals with a single rule above and a **double underline**.
- Green, **only** `sage-700` (#30503A): primary buttons (filled, 2px corners), secondary buttons (outline + text),
  the active nav underline, the current step, links, and "no flags / balanced" text. Nothing else turns green.
- Clay stays for flagged items and the risk tier only. No new colours beyond the `paper` ground.
- Contrast: body text obsidian; secondary text no lighter than `#4A463F`; every text pair ≥ 4.5:1 (lint + axe in 968).

> Sprints 962–966 (foundation, dashboard/portfolio/history/settings, the shared tool frame, the Core Analysis tools,
> the Testing + Advanced tools and the guide pages) are COMPLETE on the branch — details and notes in
> [`archive/sprints-962-966-details.md`](archive/sprints-962-966-details.md).

#### Sprint 967: Marketing screenshots retaken from the restyled app
**Status:** COMPLETE 2026-12-15 (commit on branch `app-annual-report-look`).
- [x] A repeatable capture script in the repo (`frontend/scripts/capture-marketing-frames.mjs`): local production
      build + local backend, synthetic sample trial balance, a local test account (never production, never a real
      password) → the frames `content/marketing-images.ts` lists: b3 preflight, c1 results, c2 findings, d1/d1b cards,
      e1 classification quality, tb-flagged-accounts, tb-upload-columns. Same sizes; WebP + PNG.
- [x] Memo PDF frames (f3 memo p4, je-memo-proof-summary) stay — the PDFs are not restyled.
- [x] Captions and alt text unchanged ("sample data", no company named); `ProductFrame` crops still frame the right
      part; `ProductStage.test.tsx` passes.
- Notes: `frontend/scripts/capture-marketing-frames.mjs` refuses a non-local base URL, signs in with CAPTURE_USER /
  CAPTURE_PASS (a local seeded account), sets materiality 25,000 as the published frames had, and logs where the key
  blocks sit in each frame. Taken from a local production build + local backend on a scratch SQLite DB with the
  synthetic `sample_tb_demo.xlsx`. All 8 frames at their listed sizes, PNG + WebP. The finding cards and
  tb-flagged-accounts are taken at viewports where the ruled rows are exactly the frame width; tb-upload-columns needs
  the 3-column grid (1024px), so that panel is taken at the frame's aspect and scaled (only scaled) to 845×395.
  ProductFrame offsets refit for the new layout on home, demo, approach and about (view sizes unchanged, so page
  layout is unchanged); captions and alt text unchanged. For the CEO: the alt text of the unused `tb-flagged-accounts`
  entry says "Two accounts flagged"; the sample shows four (the image is not on any page).

#### Sprint 968: Verification and the PR
**Status:** COMPLETE + MERGED 2026-12-15 — CEO OK after the Vercel preview; squash-merged as `241cf017` (#458).
- [x] `npm run build`, tsc, eslint, `lint_design_tokens.py`, full jest; backend guard tests that scan the frontend
      (`test_marketing_claims`, `test_storage_claims`, `test_citation_consistency`, `test_catalog_consistency`).
- [x] axe-core WCAG 2 A/AA + no sideways overflow on dashboard, portfolio, history, settings, all 18 tool pages and
      18 guides at 1440 and 390 (production build); screenshots compared with E2 on the canvas.
- [x] PR → Vercel preview → **CEO looks at the preview** → merge on the CEO's OK → Vercel production SHA = merge
      commit; live pages spot-checked; Gmail checked for failure alerts; records + memory updated.
- Results: production build, tsc, eslint, `lint_design_tokens.py`, full jest 2,569/2,569; the four frontend guard
  tests + design-token lint tests (131) + state-docs check + todo readers (16) + every tree-walking backend guard
  (75; `test_sprint_879_xlsx_no_disk` trips only on a stale ignored local `backend/_pytest_tmp`, clean in CI).
  axe WCAG 2.0/2.1 A+AA and sideways overflow on dashboard, portfolio, history, settings, 18 tool pages and 18 guides
  at 1440 and 390 (production build, signed in throughout): 0 violations, 0 overflow after the fixes —
  `LedgerTable` scroll box `relative` (History overflowed to 1091px) and focusable only while it scrolls; Book-to-Tax
  adjustment selects named; sampling template link + notices moved out of the button-role drop zone.
- Merge notes: before merging, `fe801265` fixed the two Codex review findings (financial statements "Download PDF"
  button had dark text on sage-700 → oatmeal-50; MetricCard formula tooltip back to sage-300 on obsidian) and set the
  `tb-flagged-accounts` alt text to "Four accounts flagged…" (CEO agreed). All 25 CI checks green. Vercel production
  deployment for `241cf017` succeeded; paciolus.com serves the new home-page crops and the serif wordmark on /dashboard.
  Gmail: no alert from this merge; the only alert of the day is the weekly "Tax tables fetch and check" (issue #454,
  pre-existing since 12-08: the 2025 Pub 15 figure could not be read). CEO decisions: wordmark replaces the logo in the
  app bar; tool results stay one column; "Start a new analysis" kept.
