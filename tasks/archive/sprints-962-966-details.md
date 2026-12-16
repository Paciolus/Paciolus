# Sprints 962–966 — the app in the "Annual Report" (E2) look, details (archived 2026-12-15)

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

