# Sprints 939–946 and 948 — details (archived 2026-12-14)

Moved verbatim from `tasks/todo.md` after merge; status lines updated with merge SHAs.

### Sprint 939: Contact-form acknowledgment email (CEO 2026-12-12)
**Status:** COMPLETE — merged 2026-12-13 (`5f4d7399`, #433), verified on production 2026-12-13. **Priority:** P2 (visitor reassurance; replaces the Gmail auto-reply that cannot work on a forwarded domain — see lessons 2026-12-12).
**Agents:** Executor, Guardian, Designer. Branch `sprint-939-contact-ack`. Backend only, no migration.
- [x] After the team copy is sent, the visitor gets "We received your message" from noreply@ with Reply-To contact@
      (`send_contact_form_and_acknowledgment` in `email_service.py`; route `routes/contact.py`). No acknowledgment when
      the team copy failed, so nobody is told we received a message we did not; an acknowledgment failure is logged.
- [x] Fixed wording only (CEO-approved draft 2026-12-12, with the logo in the header): nothing the visitor typed is echoed,
      so the public form cannot send chosen text from our domain to an arbitrary address. Only the inquiry type
      (allowlisted) is shown. "Within two business days" matches the form's own "1–2 business days".
- [x] Templates `templates/contact_ack_email.html` / `.txt` (verification-email layout, Oat & Obsidian; logo from
      `{FRONTEND_URL}/PaciolusLogo_DarkBG.png`, live at paciolus.com).
- [x] Tests: `test_contact_acknowledgment.py` (8) — content, reply-to, allowlist, no visitor text, send order, team
      failure, ack failure, route wiring, honeypot. Contact + Resend suites: 28 passed.
- [x] Merged 2026-12-13 (`5f4d7399`, #433); Render live on it. Production test 2026-12-13 00:15 UTC: team copy and
      acknowledgment both in the Gmail inbox (not spam), logo header, inquiry type shown, wording as approved.

### Sprint 940: The main button on every tool page stands out; homepage eyebrows removed (CEO 2026-12-12)
**Status:** COMPLETE — merged 2026-12-13 (`72fe3fd9`, #435). **Priority:** P2 (pre-Stripe polish). **Agents:** Designer, Executor, Critic. Frontend only.
**Why:** on Multi-Period, "Compare Periods" was sage green only once both files were in; before that it was a grey,
outlined pill that looked like the optional "+ Add Budget/Forecast" and "Reset" controls beside it. On Loan
Amortization the green download buttons outranked the dark "Generate Schedule".
- [x] Shared `components/shared/PrimaryActionButton.tsx`: solid sage-600, bold white text, larger than optional
      controls; not-ready state stays sage (tinted, dashed sage outline — never grey) with a one-line hint of what is
      missing, linked by `aria-describedby`; busy state keeps the solid style with `aria-busy`.
- [x] Applied to every tool with a run button (15): Multi-Period, Three-Way Match, Bank Rec, Account Risk Heatmap,
      Composite Risk, Book-to-Tax, Cash Flow Projector, 1099, Intercompany, SoD, W-2/W-3, Sampling (design +
      evaluation), Loan Amortization (downloads now secondary), Depreciation (was obsidian). Tools that run on file
      drop (TB, JE, AP, Payroll, Revenue, AR, FA, Inventory) have no run button; Multi-Currency's "Add Rate" is a
      small side-panel action and stays as is.
- [x] Homepage eyebrows removed: "Catalog", "Why Paciolus", "How It Works", "Platform Credentials" (+ its two sage
      rules) and "Sources" (+ its two sage rules). Checked on a local production build: five headlines, no eyebrows.
- [x] Contrast: white on sage-600 (#3D6649) ≈ 6.3:1; sage-700 text on sage-50 ≈ 8.8:1 (AA).
- [x] Tests: `PrimaryActionButton.test.tsx` (4 new); 4 eyebrow tests now assert the label is gone; BankRec and
      ThreeWayMatch page mocks use the real button. Frontend: 2,353 passed; `tsc`, eslint and `npm run build` clean.
- [x] Cut-off text sweep (2026-12-13): automated clipping scan of production — 25 tool/workspace pages signed in at
      1272px (clean, empty state) and 15 public pages at 1280/768/390px (Playwright). Fixed: /demo tool descriptions
      were clamped to two lines at every width (cut mid-sentence); /data-handling scrolled sideways on phones (long
      inline file path; policy `<code>` now wraps); /demo tab row gets an edge fade on phones so the hidden "Sample
      Reports" tab reads as scrollable. Policy/pricing tables scroll sideways on phones by design (left as is).
      Not covered: results views after an upload, and signed-in pages at phone width — the CEO's own examples welcome.
- [ ] CEO merges; spot-check Multi-Period before and after uploading both files.

### Sprint 941: Excel input templates — trial balance + five most-used testing tools (CEO 2026-12-12)
**Status:** COMPLETE — merged 2026-12-13 (`db72d303`, #436). 
**Priority:** P2 (pre-Stripe; minor service to users, fewer unreadable uploads).
**Agents:** Executor, Accounting Expert, Designer, Guardian. Backend + frontend.
**Decided shape (recommendation accepted for planning 2026-12-12):** a formatting guide first, not the main way in — most
inputs are exports from accounting software, so the template shows the columns we expect; it is most useful for data
kept by hand (fixed assets, inventory counts, intercompany, W-2/1099 lists).
- [x] Templates generated from the same column definitions the tools read with (`backend/column_detector.py` and each
      engine's `detect_columns`), not hand-made, so they cannot drift. `backend/shared/input_templates.py`: each
      column names its detector field; built in memory per request (`xlsx_in_memory`), nothing stored.
- [x] Guard test: every template, filled with its example rows, uploads into its own tool and is read without a column
      warning. A tool change that breaks its template fails CI. `backend/tests/test_input_templates.py` (64 tests):
      tool detectors + the real routes (`/audit/trial-balance`, `/audit/inspect-workbook`, JE, AP, Revenue, FA,
      AR Aging with TB + sub-ledger), incl. the file saved with the Example tab open and the data sheet moved last.
- [x] File: plain .xlsx, no macros. Data sheet (styled, frozen header, Oat & Obsidian, dropdowns for fixed-choice
      columns) left empty; separate Instructions and Example tabs so example figures never reach a real analysis.
      Check the parser reads only the data sheet of a template file. **How:** the template is marked (hidden defined
      name + custom property `PaciolusTemplate`, sheet-scoped `PaciolusGuideSheet` on each guide tab —
      `backend/shared/template_marker.py`); the readers skip guide tabs only in a marked workbook: `_parse_excel`
      (testing tools; active guide tab → data sheet), `process_tb_chunked` (TB), `workbook_inspector` (no sheet
      picker), multi-sheet TB (guide tabs dropped; only guide tabs selected → 400). Unmarked workbooks unchanged.
- [x] Endpoint: `GET /templates/{tool}.xlsx` (public, 30/minute, 404 unknown) — `trial_balance` (alias
      `multi_period`), `journal_entry_testing`, `ap_testing`, `revenue_testing`, `ar_aging` (the sub-ledger; AR's
      TB file uses the TB template), `fixed_asset_testing`. `backend/routes/input_templates.py`; OpenAPI snapshot
      regenerated.
- [x] "Download the Excel template" link beside the upload box (`components/shared/TemplateDownloadLink.tsx`,
      `${API_URL}/templates/<tool>.xlsx`, plain GET, no sign-in): Trial Balance, JE, AP, Revenue, Fixed Assets, and
      AR Aging (two links: trial balance + sub-ledger). Sits directly above the file-problem notice, so it shows next
      to any "columns not recognised" message. Multi-Period: one trial balance template link under the drop zones.
      Frontend tests 2,352 passed (+3 `TemplateDownloadLink.test.tsx`); tsc, eslint, build clean.
- [x] Scope: trial balance (TB diagnostics, multi-period) + the five most-used testing tools (default JE, AP,
      Revenue, AR Aging, Fixed Assets — usage data not pulled).
- Checks: 602 passed (template guard + nearby upload/multi-sheet/CSRF/contact tests); guard fails (21) with the
  marker disabled; ruff clean; no new mypy errors in new files.

### Sprint 942: Excel input templates — remaining tools (CEO 2026-12-12)
**Status:** COMPLETE — merged 2026-12-14 UTC (`e46d3a61`, #438). 
- [x] Page links (2026-12-13): `TemplateDownloadLink` gains `format: 'csv'` (header-row CSV + "instructions" link to the
      .xlsx guide). Payroll, Inventory, Bank Rec (bank + ledger), Three-Way Match (PO/invoice/receipt), Sampling
      (design + evaluation), the currency-rate panel, and the CSV tools SoD (2), Intercompany, W-2 (3), 1099 (2).
      Frontend 2,428 passed; tsc, eslint, build clean.
**Agents:** Executor, Accounting Expert, Guardian. Backend + frontend test only (no page/component edits).
- [x] Investigated every remaining tool. **Form-only (no file, skipped):** Book-to-Tax, Cash Flow Projector.
      **Backend-parsed (.xlsx/.csv upload):** Payroll, Inventory, Bank Rec (2 files), Three-Way Match (3), Statistical
      Sampling (Design population; Evaluate results), Multi-Currency rate table. **Browser-parsed, CSV only**
      (`components/*/parseCsv.ts`, `accept=".csv,.tsv,.txt"`): SoD (2), Intercompany (1), W-2/W-3 (3), 1099 (2).
- [x] 18 new templates in `backend/shared/input_templates.py` (one slug per file; `tool` = catalog slug), backend ones
      from each tool's detector configs. Currency has no detector — headers are `currency_engine.RATE_TABLE_REQUIRED_COLUMNS`
      (now a named constant, same set), date column text-formatted (the reader needs `YYYY-MM-DD` text).
- [x] Currency upload reads a marked template's data sheet (`routes/currency.py`, `template_marker`); unmarked
      workbooks unchanged (first sheet).
- [x] CSV-input tools: `GET /templates/{slug}.csv` (header row only — the file to fill in and upload; 404 for Excel
      tools) plus the same `.xlsx` guide (Instructions say save the data tab as CSV UTF-8). Headers are the parsers'
      canonical names. Chosen because the parsers read CSV text only; an .xlsx would be refused by the upload box.
      `/templates/{tool}.csv` added to `APP_EXEMPT` (public, no user data). OpenAPI snapshot regenerated.
- [x] Single source of truth for CSV headers: `scripts/generate_csv_template_fixture.py` writes headers + example rows
      (fixed year 2025) to `frontend/src/__tests__/fixtures/csv-input-templates.json`; backend test runs `--check`.
      Jest guard `frontend/src/__tests__/csvInputTemplates.test.ts` (71 tests) feeds each through the real parser:
      every row read, every example value in the named field, a required column's absence refused, an optional
      column really read (renaming its header changes the result). Fails when a header is renamed (checked).
- [x] Backend guard `backend/tests/test_input_templates.py` (212 tests): detectors recognise every header; filled
      templates through `/audit/payroll-testing`, `/audit/inventory-testing`, `/audit/bank-reconciliation`,
      `/audit/three-way-match`, `/audit/sampling/design` + `/evaluate`, `/audit/currency-rates` (also with the
      Example tab active); CSV examples validate against the request models and run through `/audit/sod/analyze`,
      `/audit/intercompany-elimination`, `/audit/w2-reconciliation`, `/audit/form-1099`.
      Not in the response schema (detector test covers them): payroll `hire_date_column`, inventory `selling_price_column`.
- [ ] **Page links (someone else, after the page PR):** `${API_URL}/templates/<slug>.<ext>` beside each upload box —
      `TemplateDownloadLink` builds `.xlsx` only, so the CSV links need a `.csv` variant:
      | Page / upload box | Link |
      |---|---|
      | Payroll Testing — payroll register | `payroll_testing.xlsx` |
      | Inventory Testing — inventory register | `inventory_testing.xlsx` |
      | Bank Rec — bank statement / general ledger | `bank_rec_bank.xlsx` / `bank_rec_ledger.xlsx` |
      | Three-Way Match — POs / invoices / receipts | `three_way_match_po.xlsx` / `three_way_match_invoice.xlsx` / `three_way_match_receipt.xlsx` |
      | Statistical Sampling — Design population / Evaluate results | `sampling_population.xlsx` / `sampling_results.xlsx` |
      | Multi-Currency (rate panel, also on TB page) — rate table | `currency_rates.xlsx` |
      | SoD — users / roles | `sod_users.csv` / `sod_roles.csv` (guide: same slug `.xlsx`) |
      | Intercompany — entity balances | `intercompany_elimination.csv` (guide `.xlsx`) |
      | W-2/W-3 — payroll YTD / W-2 drafts / Form 941 | `w2_payroll.csv` / `w2_drafts.csv` / `w2_form_941.csv` (guides `.xlsx`) |
      | 1099 — vendors / payments | `form_1099_vendors.csv` / `form_1099_payments.csv` (guides `.xlsx`) |
- Checks: 858 passed (template guard + batch2 export gate + route wiring/rendering/inventory, rate-limit coverage,
  CSRF, currency, sampling, bank rec, TWM, inventory, payroll, multi-sheet, catalog, state-doc tests); jest 71 passed;
  ruff clean; eslint + tsc clean; no new mypy errors; OpenAPI drift, route wiring and state-doc checks pass.

### Sprint 943: Trial balance subtotal rows no longer add to the totals (deferred item c21)
**Status:** COMPLETE — merged 2026-12-14 UTC (`23751da9`, #439). **Priority:** P2 (wrong totals with no warning). **Agents:** Executor, Critic.
Backend only, no migration, no response-schema change (`data_quality` is a free dict; OpenAPI drift check clean).
- [x] Rule (`shared/intake_utils.py`): a row whose identifier cells read "Subtotal" / "Sub-total" / "Sub total" [text] or
      "Total[s] <words>" ("Total Current Assets", "Total - Liabilities", "Total: Revenue"; grand-totals labels excluded),
      with no account number and a non-zero amount, is dropped only when its amounts equal the detail rows from a
      section start (top of file/sheet, a header or spacer row, a subtotal already dropped) to the row above it, within
      0.01 — gross first, then net when the subtotal shows one figure. Nested subtotals work; never on the label alone.
      `SubtotalDetector`: prefix sums + hash sets, O(1) per row.
- [x] Streaming auditor drops them before aggregation (state carries across chunks; same result at chunk sizes 1-7);
      multi-sheet per sheet; preflight applies the same rule (notes name the row) before the totals-row rule.
- [x] Disclosed: `data_quality.subtotal_rows_excluded` + `subtotal_rows` ([{label, debit, credit}], `sheet` on
      multi-sheet; first 200 named); multi-sheet now also reports `totals_rows_excluded`. PDF Data Intake Summary counts
      them in Rows Rejected / Skipped and reads "N subtotal rows were left out of the totals because each restates the
      sum of the detail rows above it: "Total Current Assets" $100,000.00 debit; ...".
- [x] Tests: `test_sprint943_subtotal_rows.py` (48); intake, preflight, pipeline, multi-sheet, export/PDF, totals-row and
      Sprint 884-938 suites (1,293) pass.
- [ ] Not caught (by design): c21 as written puts "Total Current Assets" after every account, so it restates no run
      directly above it and stays; suffix labels ("Current Assets Total") are not recognised.
- [ ] CEO merges; post-merge: upload a sectioned TB with subtotals → totals equal the detail, PDF names the rows.

### Sprint 944: Multi-sheet files report duplicate account numbers (Sprint 937 follow-up)
**Status:** COMPLETE — merged 2026-12-13 (`56489fda`, #437). **Priority:** P2. **Agents:** Executor, Critic.
Backend only, no migration, no response-schema change (`data_quality` is a free dict; OpenAPI drift check clean).
- [x] One account-key state (`AccountKeyState`, `audit/streaming_auditor.py`) shared by every sheet's auditor in
      `audit_trial_balance_multi_sheet`: the same number + same name (case/spacing ignored) on several sheets is the
      same account, consolidated, not reported; a different name under a number, on one sheet or across sheets,
      is its own account ("1000 (2) — Rent Expense"), as Sprint 937 does for one sheet. Before, "1000 Cash" on one
      sheet and "1000 Rent Expense" on another were summed into one account named after the last sheet.
      `clear()` now lets go of the state instead of emptying it (it may be shared).
- [x] Disclosure: `data_quality.duplicate_accounts` / `duplicate_account_codes` as single-sheet, plus
      `duplicate_account_sheets` ({number: [{account, name, sheets}]}); reported when any sheet has an Account Name
      column (none: keys absent, PDF "Not checked"; a numbers-only sheet joins the number's first named account).
      PDF intake: `Yes: 1000 (2 names: "Cash" [sheet Entity A], "Rent Expense" [sheet Entity B]). Each name is
      analysed as a separate account`. Single-sheet output unchanged.
- [x] Tests: `test_sprint944_multisheet_duplicate_numbers.py` (13, incl. the real multi-sheet route). Sprint 937,
      multi-sheet, streaming auditor, diagnostic PDF/export, parse-concurrency and Sprint 9xx tests (964) pass locally.
- [ ] CEO merges; post-merge: a two-sheet workbook with 1000 Cash / 1000 Rent Expense → two accounts, PDF names the sheets.

### Sprint 945: Multi-Period follows the TB classifier (CEO 2026-12-13)
**Status:** COMPLETE — merged 2026-12-14 UTC (`73e71ba9`, #440). **Priority:** P2. **Agents:** Accounting Expert,
Executor, Critic, Guardian. Backend + frontend. Plan: [`reports/multi-period-classifier-plan-2026-12-13.md`](../reports/multi-period-classifier-plan-2026-12-13.md)
(was the Deferred Item "Multi-period comparison groups accounts by name keywords only", a Sprint 938 follow-up).
**CEO decisions 2026-12-13 (all three recommendations approved):**
1. An account typed differently in two periods is placed by the current period's type (the budget's when it is only in
   the budget), its prior balance in the same lead sheet, flagged "reclassified between periods" — comparatives on the
   current basis (IAS 1.41 / ASC 205). Never split across sheets.
2. Accounts the classifier leaves unknown go to lead sheet Z (Unclassified), as the statements do.
3. The TB tool's Account Type mappings apply to every period upload.
- [x] One code path: `assign_lead_sheet_following_classifier(name, category, subtype, override)` in
      `lead_sheet_mapping.py`; `group_by_lead_sheet(follow_classifier=True)` and multi-period's `_get_lead_sheet_info`
      both call it (Sprint 938 and lead-sheet tests unchanged).
- [x] `AccountMovement`: `prior_type`, `current_type`, `classification_changed`; summaries (two- and three-way):
      `reclassified_accounts` (first 200 names) + `reclassified_account_count`. Response schemas, memo input, OpenAPI
      snapshot; CSV: Prior Type / Current Type / Reclassified columns + a summary count; memo: scope line + one short
      paragraph listing the accounts. Budget-only lines placed by the budget's type and subtype.
- [x] Memo: procedure category from the movement's type / lead sheet (A → cash, M → COGS, unknown → general
      procedure); cash note only on lead sheet A. `_ACCOUNT_TYPE_KEYWORDS` / `_CASH_KEYWORDS` deleted.
- [x] Frontend: `extractAccounts` sends each account's `subtype` (from `account_subtypes`; backend `AccountEntry`
      gains `subtype`); `MappingProvider` moved up to the tools layout (a nested provider shares the outer one), and
      `usePeriodUploads` sends `accountTypeOverrides` with every period upload; the table tags "(reclassified between
      periods)" and the summary line counts them.
- [x] Tests: `backend/tests/test_sprint945_multi_period_follows_classifier.py` (unknown → Z, typed Deferred Revenue
      never L, non-current subtype → F, reclassified placed by current type + flagged + listed, closed → prior type,
      budget-only → budget type, parity with `group_by_lead_sheet(follow_classifier=True)`, memo cases); frontend
      subtype + overrides pass-through.
- [ ] CEO merges; post-merge on production: compare two TBs where one account changes type → one row, tagged, prior
      balance in the current sheet; an unmapped account shows under Z.

### Sprint 946: Dependency updates (CEO 2026-12-13)
**Status:** COMPLETE — merged 2026-12-14 UTC (`47d39461`, #442). **Priority:** P2. **Agents:** Executor, Guardian, Critic.
Supersedes Dependabot #351 (gunicorn 27) — close it once this merges. Not in scope: stripe (Sprint 947), sentry-sdk 3,
pandas, pydantic, reportlab, eslint 10, typescript 7, framer-motion 15, jest-dom 8.
- [x] Backend pins: fastapi 0.162.0 → 0.168.0 (resolves starlette 1.10.0; fastapi needs `starlette>=1.6.0`),
      uvicorn[standard] 0.55.0 → 0.56.0, sqlalchemy 2.1.9 → 2.1.10, gunicorn 23.0.0 → 27.0.1. Floors: pypdf >=7.3.1,
      redis >=8.2.0. `opentelemetry-api>=1.45.3,<1.46.0` kept (fastapi 0.168 only needs >=1.44.0). requirements-dev.txt
      unchanged (all `>=` floors).
- [x] gunicorn 24–27 changelog read. Unaffected: eventlet removed (26.0) — we run `uvicorn.workers.UvicornWorker`; the
      HTTP-parsing strictness (25.3–27.0) is in gunicorn's own WSGI/ASGI workers — our requests are parsed by uvicorn
      (httptools/h11), gunicorn is only the process manager; every Dockerfile flag (`--bind --workers --worker-class
      --timeout --graceful-timeout --keep-alive --max-requests --max-requests-jitter --error-logfile --capture-output`)
      parses under 27.0.1's config parser; strict `forwarded_allow_ips` CIDR validation (24.1.1) — `FORWARDED_ALLOW_IPS`
      is not set on Render (default `127.0.0.1,::1`). New in 25.1: a control socket (`$HOME/.gunicorn/gunicorn.ctl`,
      mode 0600; failure only logs a warning) — left at default.
- [x] OpenAPI snapshot regenerated: fastapi 0.168 adds `"format": "binary"` to the 28 `UploadFile` request-body fields
      (alongside the existing `contentMediaType`). Request bodies only; `responseRequiredKeys.ts` regenerates unchanged.
- [x] Frontend: next 16.5.0 → 16.5.1, @sentry/nextjs 11.23.0 → 11.27.0, @typescript-eslint/eslint-plugin + parser
      8.74.0 → 8.75.0, @playwright/test 1.65.2 → 1.66.0, postcss 8.5.32 → 8.5.35 (dependency + override), @types/node
      22.20.7 → 22.20.8, @testing-library/user-event 14.6.14 → 14.6.15, lint-staged 17.6.3 → 17.7.0,
      eslint-import-resolver-typescript 4.4.5 → 4.4.6. recharts 3.11.3 and @types/react 19.3.3 were already current;
      eslint-config-next is not a dependency.
- [x] Verification (local, Windows, Python 3.12 / Node 22): backend `pytest tests/ -m "not slow"` 12,888 passed,
      8 skipped, 7 deselected; OpenAPI drift check clean after regeneration; `import main` OK; doc-consistency guard
      passed; `pip-audit -r requirements.txt` and gunicorn 27.0.1 alone: no known vulnerabilities. Frontend:
      `tsc --noEmit` clean, `npm run lint` 0 warnings, jest 258 suites / 2,356 tests passed, `npm run build` OK,
      `npm audit --omit=dev` 0 vulnerabilities. `check_state_docs.py` passed. gunicorn cannot run on Windows
      (fcntl); the Dockerfile CLI was parsed with 27.0.1's own config parser instead, and CI's Docker job runs
      `gunicorn --version` in the image.
- [ ] CEO merges; post-merge: Render deploy SHA == `main`, `/health/ready` healthy, the boot log shows gunicorn 27.0.1
      with 2 UvicornWorker workers; then close #351.

### Sprint 948: Founder paragraph and photo on /about (CEO 2026-12-13)
**Status:** COMPLETE — merged 2026-12-14 UTC (`60cbfcd9`, #441). **Priority:** P2 (launch review SC-6 — "nobody is named behind the product"). **Agents:** Designer, Critic. Frontend only.
- [x] CEO chose option 1 of five drafts; facts from the CEO's résumé (Florida CPA, eight years at Deloitte on federal financial work, staff accountant before that). Pension-plan work worded as "audit evaluations" (advisory), never attest audit; no client names.
- [x] Photo supplied by the CEO, metadata stripped, served from `/founder-collin-mcgee.jpg` via `next/image`.
- [x] "CPA" stays beside the name only, never on the company or its services (Florida Board of Accountancy) — counsel review item.
- [x] Test `AboutFounder.test.tsx`; tsc, lint, build; screenshots at 1280 and 390 px.
- Sprint 947 is reserved for stripe 16 → 17 (CEO 2026-12-13, before Stripe live).
