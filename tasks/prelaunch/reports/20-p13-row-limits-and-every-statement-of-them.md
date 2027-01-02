STATUS: done

1. **Order 20 · Prompt 13 · Row limits and every statement of them** (`prompts/20-p13-row-limits-and-every-statement-of-them.txt`). Run 2026-12-24, unattended.
   - **Branch:** `prelaunch-queue`. **HEAD before:** `aaaebb5f`. **HEAD after:** the records commit that adds this report (`fix: records — pre-launch order 20 …`).
   - **Working tree at start:** clean.
   - **Origin:** the branch has no upstream (never pushed), so "matches origin" doesn't apply. At the start it was 128 commits ahead of `origin/main` (earlier pre-launch orders and their records commits, `git log origin/main..aaaebb5f`).
   - **Gates:** Needs first: "LIMITS filled in 2026-12-24 from order 39 (owner approved per-tool limits)"; the prompt's LIMITS block is filled in. After 19 and 39: both reports start `STATUS: done`.
   - **Commits I made:**
     - `bda16e20` Sprint 1073: row limits per tool from one source, refused before the work (pre-launch order 20)
     - The records commit (this report and `tasks/todo.md`).

**The limits as enforced** (`backend/shared/row_limits.py`, owner approval 2026-12-24):

| Tool | Rows | Counted |
| --- | --- | --- |
| Trial balance (also preflight, population profile, expense category, accrual completeness, flux) | 50,000 | across the selected sheets |
| Journal entry testing (and JE sampling) | 50,000 | per file |
| AP payment testing | 150,000 | per file |
| Payroll testing | 150,000 | per file |
| Bank reconciliation | 75,000 | per file (bank and ledger each) |
| Three-way match | 25,000 | per file (POs, invoices, receipts each) |
| Revenue, AR aging (TB and sub-ledger each), fixed assets, inventory, statistical sampling | 25,000 (default) | per file |

Every limit is under 250,000, so order 17's deferred 14D server rebuild is not needed (a test pins this).

**The list I made before changing anything** (every definition and statement of a limit; the review's paths checked):

- Definitions: `backend/shared/upload_pipeline.py:64` `MAX_ROW_COUNT = 500_000` and `:69` `TB_MAX_ROW_COUNT = 100_000` (the review's 62-64 and `audit/pipeline.py` 87-91 leads: the TB cap is called there, defined here). Copies: `scripts/loadtest/run_loadtest.py:88` `TB_LIMIT = 100_000`; `frontend/src/content/upload-capabilities.default.json` `"max_rows": 500000`.
- Served: `backend/routes/upload_capabilities.py` `max_rows=MAX_ROW_COUNT` (one 500,000 figure; no trial-balance figure).
- Enforced with the general 500,000: every `parse_uploaded_file` call (shared testing route: AP, payroll, JE, revenue, fixed assets, inventory; JE sampling; AR aging; bank rec; three-way match; statistical sampling) **and the four TB analyses in `routes/audit_diagnostics.py` (preflight, population profile, expense category, accrual completeness)**: confirmed 13B, the preflight accepted 5x the trial balance's limit.
- Enforced with 100,000: the TB pipeline (`audit/pipeline.py` per chunk and the .xls dimension check, `security_utils.process_tb_chunked` .xls branch). Not enforced at all: flux's CSV/XLSX path (`services/audit/flux_service.py` reads `process_tb_chunked`, which capped only .xls and the non-tabular formats).
- Not bounded (13C): the TB CSV path refused only after a chunk pushed the count over (earlier chunks had reached the auditor); the TB `.xlsx` path read the whole sheet (`pd.read_excel`, no `nrows`) before any check; the multi-sheet `.xlsx` path read each whole sheet; the ledger `.xlsx` path read the whole sheet when the workbook had no recorded dimension; OFX and IIF built every transaction dictionary before the DataFrame check.
- Messages (four wordings): "The file has more than N rows, the maximum…" (text, .xls read), "File appears to exceed the maximum row limit of N rows (estimated M rows)…" (.xlsx/.xls dimension), "The file contains M rows, which exceeds the maximum of N…" (post-parse), "The file has more than N rows, the limit for a trial balance…" (TB).
- Customer-facing statements: pricing FAQ `frontend/src/domain/pricing.ts:390`; user guide `docs/07-user-facing/USER_GUIDE.md:125`, `:1335`, `:1391`. Legal/policy text: `docs/04-compliance/SECURITY_POLICY.md:70`, `docs/04-compliance/DATA_HANDLING_ARCHITECTURE.md:19` (both published through `frontend/src/content/policies.generated.ts`). Terms, Privacy and DPA: no row limit (checked). README, ARCHITECTURE, CLAUDE.md, AGENTS.md, the email templates and the tool guides: none.
- Internal docs: `docs/runbooks/parser-xlsx.md:20-21` (old message and `TB_MAX_ROW_COUNT`). Historical, left alone: `docs/02-technical/rfc-multi-currency.md:85` ("Must handle 500K-row TBs", an RFC).
- Tests pinning the old numbers: `test_sprint_890_upload_capabilities.py:32` (500,000), `test_refactor_2026_04_20.py:90` (500,000), `test_sprint974_tb_size_cap.py:84` (100,000), `test_pricing_copy_consistency.py:84` ("100 MB and 500,000 rows"), `frontend/src/__tests__/fileFormats.test.ts:34` (500,000).
- Other caps found and left alone (not file row limits; see "For the owner to read"): the six JSON tools' request-schema caps, the exchange-rate table's 10,000 rows, the speed claim's `ANALYSIS_MAX_ROWS = 10_000`.

2. **FINISH WITH**

**Every passage that changed, old beside new**

| Where | Old | New |
| --- | --- | --- |
| `backend/shared/upload_pipeline.py` constants | `MAX_ROW_COUNT = 500_000`; `TB_MAX_ROW_COUNT = 100_000` | removed; `backend/shared/row_limits.py`: `DEFAULT_MAX_ROWS = 25_000`, `MAX_ROWS_BY_TOOL` (table above), `max_rows_for(tool)` (an unknown tool raises, so a typo can't get the default), `row_limit_message`, `UPLOAD_TOOLS` |
| `upload_pipeline.py` module docstring | "7. Row count ≤ 500,000" | "7. Row count ≤ the tool's limit (shared/row_limits.py), counted on a bounded read" |
| Ledger refusal, delimited text and .xls read | "The file has more than N rows, the maximum. Please reduce the file size or split into smaller files." | "The file has more than N rows, the limit for <Tool>. Please split the file into smaller files or export a shorter period." (e.g. "…the limit for Revenue Testing.") |
| Ledger refusal, .xlsx/.xls recorded dimension | "File appears to exceed the maximum row limit of N rows (estimated M rows). Please reduce the file size." | the same one message as the row above |
| Ledger refusal, after parse | "The file contains M rows, which exceeds the maximum of N. Please reduce the file size or split into smaller files." | the same one message |
| Trial-balance refusal (TB, preflight, the other TB analyses, flux) | "The file has more than 100,000 rows, the limit for a trial balance. A trial balance lists each account once; …" (preflight: the ledger message at 500,000) | "The file has more than 50,000 rows, the limit for a trial balance. A trial balance lists each account once; if this is a general ledger or journal export, use Journal Entry Testing, or summarize it to account balances first." in every place |
| Refusal with no tool (tests only; every route passes `tool=`) | — | "The file has more than N rows, the maximum. Please reduce the file size or split into smaller files." |
| `GET /upload/capabilities` | `"max_rows": 500000` | `"default_max_rows": 25000`, `"trial_balance_max_rows": 50000` (distinct, 13B), `"row_limits": [{tool, label, max_rows, scope}]` for the 11 upload tools |
| `frontend/src/content/upload-capabilities.default.json` | `"max_rows": 500000` | rewritten from the backend response (the existing drift test compares them) |
| Pricing FAQ "Are there file size or row limits?" (`frontend/src/domain/pricing.ts`) | "Files can be up to 100 MB and 500,000 rows. The platform reads…" | `uploadLimitsSummary(DEFAULT_UPLOAD_CAPABILITIES)`: "Files can be up to 100 MB. A trial balance can have up to 50,000 rows, counted across the sheets you select. Other tools count rows in each file (each file separately where a tool takes more than one): 50,000 for Journal Entry Testing, 150,000 for AP Payment Testing and Payroll Testing, 75,000 for Bank Reconciliation and 25,000 for every other tool." then the unchanged file-type sentences |
| User guide §2.2 | "**Maximum file size:** 100 MB and 500,000 rows per upload" | "**Limits:** <the same sentence as the FAQ, between `row-limits` markers> A file over its tool's row limit is refused before the analysis starts, with a message that states the limit." |
| User guide, "File Too Large" | "Maximum file size is 100 MB (500,000 rows). Remove unnecessary columns or split into smaller files." | "Files can be up to 100 MB, and each tool has a row limit (Section 2.2). The message states the limit the file is over. Remove unnecessary columns, export a shorter period, or split the file into smaller files." |
| User guide FAQ "What is the maximum file size?" | "100 MB and 500,000 rows per upload, across all formats." | "100 MB per file, across all formats. Row limits depend on the tool; Section 2.2 lists them." |
| Upload boxes: TB, JE, revenue, AR aging, and the shared testing page (AP, payroll, fixed assets, inventory) | "CSV, TSV, TXT, or Excel — up to 100 MB" | "CSV, TSV, TXT, or Excel — up to 100 MB and <N> rows" (AR: "… rows per file"), N from `useUploadCapabilities().rowLimitLabel(tool)` |
| `docs/runbooks/parser-xlsx.md` (two rows) | the "appears to exceed … (estimated M rows)" message; "over `TB_MAX_ROW_COUNT`" | the one ledger message, with where the limits live and the bounded read; the TB row now names the TB analyses and `row_limits.py` |
| `backend/security_utils.py` comment | "parse_uploaded_file_by_format enforces MAX_ROW_COUNT" | "refuses them past the trial-balance limit" |
| `scripts/loadtest/run_loadtest.py` | `TB_LIMIT = 100_000  # … TB_MAX_ROW_COUNT` | `TB_LIMIT = max_rows_for(TRIAL_BALANCE)` |

**What 13B and 13C changed in behaviour**

- The preflight and the three other TB analyses parse with the trial-balance limit and message (`tool=TRIAL_BALANCE`), so the preflight and the audit refuse the same file with the same words; the capabilities endpoint advertises the trial-balance limit as its own field.
- `process_tb_chunked` (TB and flux) reads every format bounded to limit + 1 rows and refuses before the first chunk reaches the auditor: CSV (`read_csv(nrows=limit+1)`, then chunked from that frame), `.xlsx` (`read_excel(nrows=…)`), `.xls` (dimension check as before), other formats (the ledger parser with `tool=TRIAL_BALANCE`). Flux had no CSV/XLSX cap before.
- Multi-sheet TB: each sheet is read with at most the rows the limit has left + 1 and refused on that count before any of its rows is processed (`.xls` is still checked up front from all selected sheets' dimensions).
- Ledger `.xlsx`: the read is bounded with `islice` to limit + 1 data rows even when the workbook has no recorded dimension, and refused on that count before any row becomes a dictionary. OFX refuses on the transaction-element count, IIF one row past the limit, both before building more dictionaries.
- Every route's `parse_uploaded_file` call passes `tool=` (a test walks the source with `ast` and fails on a call without it).

**Legal passages that need your approval** (not edited)

| Document (published at) | Passage now | Proposed wording |
| --- | --- | --- |
| `docs/04-compliance/SECURITY_POLICY.md` "Uploads." (`/security`, via `policies.generated.ts`) | "**Uploads.** Size (100 MB), row (500,000), column (1,000) and cell-length (100,000 characters) limits; file-signature checks; …" | "**Uploads.** Size (100 MB per file), row (set per tool, from 25,000 to 150,000 rows per file, and 50,000 rows for a trial balance across its selected sheets; the current figures are in the user guide and at `GET /upload/capabilities`), column (1,000) and cell-length (100,000 characters) limits; file-signature checks; …" |
| `docs/04-compliance/DATA_HANDLING_ARCHITECTURE.md` "The life of an upload", step 1 (`/data-handling`) | "1. **Receive.** The file arrives in the request body (capped at 110 MB; files at 100 MB / 500,000 rows)." | "1. **Receive.** The file arrives in the request body (capped at 110 MB; files at 100 MB, and at the tool's row limit: 25,000 to 150,000 rows per file, 50,000 for a trial balance)." |

After approval: edit the two Markdown files, run `python scripts/sync_policy_docs.py`, and delete the two `policies.generated.ts` entries from `ALLOWED` in `backend/tests/test_prelaunch20_no_hardcoded_row_limits.py` (that test fails on an allowed entry it no longer finds, so it will say so). The Terms, Privacy Policy and DPA state no row limit.

**Files changed**

- Backend: new `shared/row_limits.py`; `shared/upload_pipeline.py`, `shared/ofx_parser.py`, `shared/iif_parser.py`, `security_utils.py`, `audit/pipeline.py`, `routes/upload_capabilities.py`, `routes/audit_diagnostics.py`, `routes/je_testing.py`, `routes/ar_aging.py`, `routes/bank_reconciliation.py`, `routes/three_way_match.py`, `sampling_engine.py`, `shared/testing_route.py`.
- Frontend: `src/utils/fileFormats.ts` (`ToolRowLimit`, `maxRowsFor`, `rowLimitLabel`, `uploadLimitsSummary`), `src/hooks/useUploadCapabilities.ts` (`rowLimitLabel`), `src/content/upload-capabilities.default.json`, `src/domain/pricing.ts`, `src/app/tools/{trial-balance,journal-entry-testing,revenue-testing,ar-aging}/page.tsx`, `src/components/shared/testing/SingleFileTestingPage.tsx`.
- Docs and scripts: `docs/07-user-facing/USER_GUIDE.md`, `docs/runbooks/parser-xlsx.md`, `scripts/openapi-snapshot.json` (regenerated; drift check clean), `scripts/loadtest/run_loadtest.py`, `tasks/lessons.md`, `tasks/todo.md`.
- Tests updated for the new limits and the one message: `test_sprint_890_upload_capabilities.py`, `test_refactor_2026_04_20.py`, `test_sprint974_tb_size_cap.py`, `test_pricing_copy_consistency.py`, `test_parser_resource_guards.py`, `test_sprint993_exact_text_row_count.py` (slow tests now use AP's 150,000), `test_sprint_892_excel_reads.py`, `test_xls_bounded_reads.py` (the second sheet's read is now bounded to the rows left + 1), `frontend/src/__tests__/fileFormats.test.ts`.

**Tests added**

- `backend/tests/test_prelaunch20_row_limits.py` (35): the approved limits; all under 250,000; an unknown tool raises; the old constants are gone; every route parse names its tool (ast walk). Ledger tool, CSV / .xlsx / .xlsx without a recorded dimension: at the limit accepted, one over refused before any row becomes a dictionary (`DataFrame.to_dict` patched to raise), the read stops at limit + 1 rows, one message for every format, and the route (`/audit/revenue-testing`) refuses before the engine and runs it at the limit. Trial balance, the same three formats: at the limit accepted, one over refused before any row reaches the auditor (`StreamingAuditor.process_chunk` patched to raise); multi-sheet over together refused before the second sheet is processed; the preflight parse and the audit refuse the same file with the same message (CSV and .xlsx); `/audit/preflight` and `/audit/trial-balance` give the same 400 detail; population profile, expense category and accrual completeness use the TB limit. The real limits on CSV (25,000 / 25,001 for revenue; 50,000 / 50,001 for the TB read). `GET /upload/capabilities` returns the new limits.
- `backend/tests/test_prelaunch20_no_hardcoded_row_limits.py` (2): fails when a customer-facing source (frontend application source, user-facing docs, email templates) states a row limit of its own (a number next to "rows", `MAX_…_ROWS = <n>`, "row (<n>)", "rows … up to / maximum <n>"); the user guide's marked block is allowed (checked against `published_limits_summary()` by the pricing copy test); seven allowed entries carry a reason, and the test fails if one is no longer found. A second test proves the patterns catch the old statements.
- `frontend/src/__tests__/fileFormats.test.ts` (+4): the defaults carry the new limits; a tool without an entry gets the default; `rowLimitLabel`; the FAQ sentence; the helpers follow changed capabilities.

**Anything that needs your decision:** only the two policy passages above. Nothing stopped the work.

3. **Tests run**

- **Full backend suite** (`pytest -n 2`, backend venv, before the commit): **16,428 passed, 5 failed, 9 skipped** (33 min). Three failures are the local-environment ones every report since order 1 records: `test_sprint_879_xlsx_no_disk::test_no_production_code_saves_a_workbook_another_way` and `test_sprint_986_no_sync_db_in_async` (two tests) walk `backend/**/*.py` and trip on the ignored `backend/_pytest_tmp/` scratch from 2026-04-23 (unparsable copies of `entitlements.py`); this run's own basetemp was also under `_pytest_tmp/`, and those were removed afterwards. The other two were mine: `test_sprint_888_plan_facts` read the limits FAQ answer as a single-quoted string; its reader now also takes a template literal. Re-run after the fix: `test_sprint_888_plan_facts.py`, both new files, `test_pricing_copy_consistency.py`, `test_sprint_890_upload_capabilities.py`: **62 passed**.
- Affected suites before the full run (upload pipeline, parsers, capabilities, TB cap, xls/xlsx bounded reads, OFX, IIF): 397 passed after the updates.
- New: `test_prelaunch20_row_limits.py` 35 passed, `test_prelaunch20_no_hardcoded_row_limits.py` 2 passed.
- **Frontend:** `npx jest --maxWorkers=2`: **289 suites, 2,773 tests passed** (`fileFormats.test.ts` 10 of them). `npx tsc --noEmit` clean; ESLint clean on the changed files; `npm run build` passed. The commit hook's Jest gate passed.
- `ruff check` / `ruff format` clean on every changed Python file; mypy on the changed modules: 198 errors, the same count as before the change (one new lambda-inference error fixed).
- `scripts/check_openapi_drift.py`: no drift after regenerating the snapshot. `scripts/check_state_docs.py`: passed.

4. ## Needs the owner

Nothing. (The two policy passages are listed for approval as the prompt asks; the work did not stop for them.)

5. ## For the owner to read

- **The JSON tools keep their own caps** (they don't upload a file: the browser parses it and posts entries, so the request schema caps them): Segregation of Duties 10,000 user assignments / 2,000 role permissions (the frontend parser mirrors both), intercompany 5,000 accounts (`routes/intercompany_elimination.py`) **but the browser parser allows 250,000 rows** (`frontend/src/components/intercompany/parseCsv.ts`), so a 5,001 to 250,000-row file passes the browser check and then gets a 422; W-2 10,000 employees and 10,000 drafts; 1099 5,000 vendors / 50,000 payments. Multi-period comparison's account lists have no cap (they come from TB results, so the TB limit and the 110 MB body bound them). The exchange-rate table keeps its 10,000 rows (order 25). Recommendation: serve the JSON tools' caps through the capabilities endpoint in a later prompt and set the intercompany browser cap to the backend's 5,000. Their frontend constants are allowed by the new check with that reason.
- **PDF, Word and ODS** are refused on the parsed table's row count before any row becomes a dictionary, but each parser builds its whole table first (PDF stops at 500 pages; ODS at 50 MB uncompressed). Not bounded mid-parse.
- **Multi-sheet .xlsx trial balance:** a sheet that pushes the total over is refused before its rows are processed, but earlier sheets (within the limit) have been ingested by then. .xls is refused up front from all selected sheets' dimensions. Summing the .xlsx sheets' recorded dimensions first would close this for workbooks that record them.
- **An .xlsx with trailing empty rows inside its recorded dimension** can count differently in the preflight (openpyxl yields those rows) and in the trial-balance read (pandas drops trailing empty rows). This predates the order; at the limit's edge the preflight could refuse a file the audit accepts. The same-message tests use clean files.
- **Not added:** a warning in the workbook inspector when the selected sheets' rows exceed the trial-balance limit (the server refuses with the message); upload hints on the bank reconciliation and three-way match pages, which had no size hint to extend.
- `scripts/migrate_helpers_imports.py` (Sprint 724 codemod) still maps `MAX_ROW_COUNT` to `shared.upload_pipeline`; left for order 30 (unused code).
- `docs/02-technical/rfc-multi-currency.md` says "Must handle 500K-row TBs": a historical RFC, left alone.
- Commits ahead of `origin/main` before this order: 128 (orders 2–12, 14–19, 21, 23–26, 28, 29, 32–37, 39 and their records commits), none pushed.
