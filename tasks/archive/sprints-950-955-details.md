# Sprints 950–955 — Product Stage marketing site, details (archived 2026-12-15)

Moved verbatim from `tasks/todo.md` after merge (`f2a22a65`, #453; live 2026-12-15 on the CEO's OK).

### Marketing site in the "Product Stage" look (Sprints 950–955) — LIVE 2026-12-15
**CEO 2026-12-14:** "I'm down to see what Product Stage looks like on our site… we can draw in different elements from
different views." Review document (all 5 directions, every page, current vs new): https://claude.ai/artifact/TSx4kZ5vfPCaK2e5YdaCfQ.
**Reference files (outside the repo, durable):** `D:/Dev/paciolus-design/site-redesign-2026-12-14/` — `d2-product/` is
the base (`*.html`, `shared.css`, `notes.md`, `*.png`); `d1-ledger/ d3-bento/ d4-workpaper/ d5-bold/` are the borrow
library; `BRIEF.md` is the content plan and claims rules every page follows; `text/*.txt` is the live copy;
`demo-frames/` holds the product screenshots.
**How it runs:** one branch `site-redesign-product-stage`, one commit per sprint, one PR. Vercel builds a preview of the
PR → the CEO looks at the preview before merge (big visual change on production). Frontend only: no backend, API, price
or claim change. Copy stays word for word from the live pages except the approved headings in the mockups.
**Rules for every sprint:** Oat & Obsidian tokens only (no generic Tailwind colours); headings `font-serif`, numbers
`font-mono`; one "processed in memory and not kept" line per page plus the footer; screenshots are real product frames
cropped in CSS, never edited, captioned "sample data" with no company name; no testimonials or logos; "CPA" only beside
Collin McGee's name; the counts stay 18 tools · 97 tests · 220 rules · 6 standard-setters (from the catalog, not typed).
**Borrow slots (CEO picks after seeing the preview; each is a small, contained swap):** Sources proportion bar
(d5 or d1), Trust vendor-review facts as tiles (d3), Approach flow track (d5), closing sign-off block (d4), legal page
with a light reading surface (d1). Name a page section + direction and it goes in as a follow-up commit on the branch.
**Defaults taken for the review's open decisions (all reversible):** sample-company name left out of captions; a legal
page shows a version only if the document has one; Trust incident wording **unchanged** ("handled by the founder…")
until the CEO says otherwise.

#### Sprint 950: Product Stage foundation — shared pieces
**Status:** MERGED 2026-12-15 (`f2a22a65`, #453; live on Vercel).
- [x] Product screenshots in `frontend/public/marketing/` (B3 preflight, C1 results, C2 findings, D1 related-party card,
      D1b suspense card, E1 classification quality, F3 memo p4; plus the 3 from `public/screenshots/`), WebP + PNG,
      registered with width/height/alt in `content/marketing-images.ts`; **not** E2/E3 or F2 (a test checks).
- [x] `components/marketing/stage/`: `stage.css` (all classes `ps-`, imported once by the marketing layout, which now
      carries `.ps`), `StageSection`, `ProductFrame` + `PaperPage` (pixel crops from the mockups → percentages, so
      they scale; separate phone crop), `FloatingCard` + `Callout`, `DotGridHero`, `ProofBand`, `CtaBand`,
      `IntroOfferRibbon` (wording from `getPromoCopy`). Counts: `TOTAL_AUTOMATED_TESTS`, `CANONICAL_TOOL_COUNT`,
      new `METHODOLOGY_RULE_COUNT` / `RULE_COUNT_BY_KIND` (`methodology-sources.ts`), new `STANDARD_SETTERS`
      (authorities flagged `standardSetter`).
- [x] `MarketingNav` (sticky, Tools/Demo/Pricing/About/Trust/Contact, drawer under 860 px with Start free kept in
      the bar, Escape closes) and `MarketingFooter` (storage paragraph → `UPLOAD_HANDLING` + "See exactly what we
      keep"; colophon and disclaimer small) restyled. Intro offer is a slim pill (used in the Home hero, 951).
- [x] Reduced motion: stage.css drops transitions; framer honours `MotionConfig reducedMotion="user"`. Sage
      focus rings on every link/control. Text tiers measured on #161616: 14.9 / 9.8 / 6.3 / 5.1 : 1 (all AA).
- [x] Tests: `MarketingNav.test.tsx` (+2), `MarketingFooter.test.tsx` (one-line storage, legal links),
      new `ProductStage.test.tsx` (ProofBand 97·18·220·6 derived, crops, WebP+PNG, captions); backend
      `test_pricing_copy_consistency.py` ties `standardSetter` flags to `standards_registry` and checks ProofBand.
- Note: marketing routes are dark-only (`lib/theme-routes.ts`), so the "dark and light" screenshots in 955 are dark.

#### Sprint 951: Home and home on a phone
**Status:** MERGED 2026-12-15 (`f2a22a65`, #453; live on Vercel).
- [x] Hero: intro-offer pill, headline, sub-line, Start free / See the tools, "Free plan, no card. Solo: 7-day trial.";
      C1 results frame tilted and fading, D1 + D1b finding cards floating, callouts "… · sample data" (ASC 850 left
      out of the callout: `test_marketing_claims.py` bans standard codes on marketing pages; the card itself shows it).
- [x] How it works: Upload (B3) · Review (C2 + D1 card) · Export (F3 page + JE memo, sample memo PDF link); step text
      is live copy where the mockup had invented lines.
- [x] Tools `#tools` in 5 groups (`content/home-tool-groups.ts`, each of the 18 ids once — tested), Ledger testing
      bento with test counts/bars from the ledger, Beta tags, "Every paid plan includes all 18 tools."
- [x] One `ProofBand`; "Your data" block (the in-memory sentence once, from `UPLOAD_HANDLING`); closing `CtaBand`.
- [x] Cut: second stats section, "What You Get", Fig. 1/Fig. 2 figures, `ToolLedger`. Deleted `BottomProof`,
      `EngravedStat`, `EvidenceBand`, `FeaturePillars`, `ProcessTimeline`, `ToolLedger`, `hero/` and their 6 tests;
      backend guards repointed (`test_pricing_copy_consistency`, `test_marketing_claims`, `test_storage_claims`,
      `test_published_formats`, `test_doc_consistency_guard` fixture).
- [x] Phone: hero, both CTAs and the product shot in the first screen; no sideways scroll (`overflow-x: clip`).
- Tests: new `HomePage.test.tsx` (11). For the CEO: the JE memo page shows the sample file name
  "Meridian_Capital_Group…" inside the screenshot (it is the live site's existing image); not a caption, left as is.

#### Sprint 952: About, Approach, Trust
**Status:** MERGED 2026-12-15 (`f2a22a65`, #453; live on Vercel).
- [x] About: hero ("Why we built Paciolus.", E1 classification screen) with the Pacioli sentence as lede, pull quote,
      founder block **unchanged** (text, photo, alt, "Collin McGee, CPA", "Founder"; `AboutFounder.test` untouched and
      green), Is / Is not lists, one "How it fits your work" block (6 live sentences), CTA. Cut: "What we keep" (the
      upload item links to /approach), "How Paciolus Is Different", "Built for Financial Professionals".
- [x] Approach: A1–A4 (dashed server-memory zone) and B1–B3 (24 h / 48 h tags from `SHARE_RETENTION`) as node
      diagrams; per-data table; store list grouped (Account, Analyses, Engagements, Security & billing, Firms — items
      verbatim from `WE_KEEP`) / `WE_DONT_KEEP`; breach; trade-offs. Cut: 5-step "How It Works".
- [x] Trust: summary + jump links + control-count panel (derived); `#transparency` is the short "Your data" card →
      /approach; 18 controls in 5 domains; "What we do and don't claim" large (no crossed-out SOC/ISO stamps — they
      would put certification names outside the claims guard's allowed sentences); vendor facts; 3 direct answers;
      incidents from `incidentStatements` unchanged ("handled by the founder…"); 7 documents.
- [x] Removed `components/trust/{ArchitectureDiagram,ModuleSection,variants}` and the now-unused `Blockquote` (+ test).
- Tests: new `AboutPage`, `ApproachPage`, `TrustPage` tests. Left for later: `architectureNodes`, `FLOW_STAGES`,
  `accentClasses` in `content/trust.ts` are unused now.

#### Sprint 953: Pricing, Contact, Demo
**Status:** MERGED 2026-12-15 (`f2a22a65`, #453; live on Vercel).
- [x] Pricing: hero "Every paid plan includes all 18 tools." (`CANONICAL_TOOL_COUNT`), monthly/annual switch
      (radiogroup, arrow keys), intro offer follows it, 3 plan cards + Free line from the single source, compact
      comparison table, FAQ in 2 columns (`<details>`, answers verbatim). Solo is the highlighted card (as in the
      mockup; Professional was before). Cut: "Plan your cost" wizard and both seat calculators (`PricingEstimator`
      deleted). Checkout hrefs/handlers unchanged; pricing tests green.
- [x] Contact: two columns (reach us · form); the reply time stated once (separate "Response Time" row removed);
      form logic, validation, presets unchanged.
- [x] Demo: "See Paciolus on a sample trial balance." + 3-screen tour (Upload → Flagged items → Memo, sample data;
      comment marks the video slot), free-trial block right under it, The Complete Tool Suite kept (counts/Beta from
      the catalog). Cut: `DemoTabExplorer` (deleted; `test_citation_consistency.py` entry removed) and the now-unused
      `components/demo` (+ `DemoSignatureMoments.test`). `demo/layout.tsx` description no longer says "interactive".
- Tests: new `ProductStagePages953.test.tsx` (14); `PricingPage.test.tsx` estimator test → "wizard is gone".
  Left for later: estimator helpers in `domain/pricing.ts` (`getRecommendedTier`, `personas`, …) are unused.

#### Sprint 954: Sources and the legal template
**Status:** MERGED 2026-12-15 (`f2a22a65`, #453; live on Vercel).
- [x] Sources: hero (F3 memo page, "Sample memo" callout) + disclaimer verbatim; four kinds of basis as a proportion
      bar 21 · 16 · 9 · 174 of 220 from `RULE_COUNT_BY_KIND` / `METHODOLOGY_RULE_COUNT` (values as text, aria-label);
      authorities grid; "What each tool takes, does and gives" kept; rule tables for all 19 sections (18 tools +
      composite score) with a sticky jump list (`#tool-<key>`), each table a `<details>` (JE open; jumping opens the
      target) — all 220 rows expanded made the page ~68,000 px. Rule text, notes, sources verbatim.
- [x] One legal layout (`components/marketing/legal/`: `LegalLayout`, `LegalToc`, `PolicyDocument`) for Privacy,
      Terms, Security Policy, Data Handling, Subprocessors: title, meta only from the document's own line (Privacy:
      effective date, no version), "In brief" only from the document's own lines (Privacy: its 4 commitments; Data
      Handling: its "In one sentence" section, moved; none on Terms/Security/Subprocessors), sticky contents from the
      real headings (`<details>` on phones), ~70ch column. `#section-8` on Terms kept (checkout and email link to it).
- [x] Policy text unchanged: page `innerText` before (2fff02f1) vs after diffed identical on all five pages apart
      from the added chrome; jest checks the 3 markdown pages read as `PolicyMarkdown` renders them.
      `PolicyMarkdown.tsx` changes are additive (`PolicyBlocks`, `policyHeadingId`).
- Tests: new `SourcesPage.test.tsx` (8), `LegalPages.test.tsx` (32).

#### Sprint 955: Verification and the PR
**Status:** MERGED 2026-12-15 (`f2a22a65`, #453) on the CEO's OK after the preview review; live on Vercel.
- [x] `next build` ✓, `tsc` ✓, `eslint src --max-warnings 0` ✓, `lint_design_tokens.py` (incl. contrast) ✓,
      jest 260 suites / 2,480 tests ✓; backend 186 passed (`test_marketing_claims`, `test_storage_claims`,
      `test_pricing_copy_consistency`, `test_citation_consistency`, `test_doc_consistency_guard`,
      `test_policy_docs_published`, `test_published_formats`, `test_catalog_consistency`, `test_methodology_sources`,
      `test_state_docs_check`, `test_session_state_consistency`); `check_state_docs.py` ✓.
- [x] Playwright screenshots of all 13 pages at 1440 and 390 from a production build, compared with the d2 mockups.
      Dark only — marketing routes have no light theme (`lib/theme-routes.ts`). Fixed: the pricing glow widened the
      page on phones (`.ps main { overflow-x: clip }` in stage.css; sticky contents and jump list still stick).
- [x] Claims grep against `BRIEF.md` (no speed/"trusted by"/certification claims; "CPA" only beside the founder's name;
      Terms' existing CPA-credential line unchanged); 107 internal links and anchors resolve; `sitemap.ts` unchanged.
- [x] No Lighthouse in the repo, so: axe-core WCAG 2 A/AA on all 13 pages × 2 widths → 0 violations after fixes
      (footer link underlined; sideways-scrolling tables focusable via `utils/scrollRegion.ts`; the app-wide toast
      container gets `role="region"` — it had an `aria-label` on a plain div, pre-existing). Home on the local
      production build: LCP ~0.2 s, CLS 0.
- [x] PR open → Vercel preview link to the CEO → merge on the CEO's OK → verify production (Vercel status on the merge
      SHA, pages return 200, Gmail alerts checked). Done 2026-12-15: CEO "This is great… make this the live version"; Vercel
      production on `f2a22a65` ✓; /, /about, /approach, /trust, /pricing, /contact, /demo, /sources → 200; live home HTML
      carries the new `ps-home-*` markup; Gmail: only the scheduled Tax tables check (#454, 2026 SS wage base not yet
      readable at IRS Topic 751; unrelated to this merge). Borrow slots stay open for follow-up PRs.
