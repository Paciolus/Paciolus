STATUS: done

> **Owner decision 2026-12-23:** 14D server rebuild **deferred**. It will be decided with order 20's row limit, using order 19's load test. At 250,000 rows or below every compact export fits (largest 93.8 MB), and the analysis response itself is the tighter wall above that (For the owner to read 2). 14A–14C stand as committed.

1. **Order 17 · Prompt 14 · Exports that always fit** (`prompts/17-p14-exports-that-always-fit.txt`). Run 2026-12-23, unattended.
   - Branch: `prelaunch-queue`. HEAD before: `a430edb3`. The working tree was clean at the start. The branch has no upstream on origin (never pushed), so "matches origin" doesn't apply. Before this run it was 36 commits ahead of `origin/main` (orders 2–12 and 14–16 with their records commits, `e3ef639c` to `a430edb3`; see `git log origin/main..a430edb3`).
   - Gates: Needs first: decision 17 approved 2026-12-22 (manifest). After: order 14's report is `STATUS: done`.
   - Commits I made (HEAD after: `339d55cd`; now 39 ahead of `origin/main`):
     - `dd5becbc` Sprint 1010: memo export requests carry only the fields each memo reads, sent compact; every memo unchanged (14A)
     - `905d94b6` Sprint 1011: CSV export requests carry each transaction once and only the columns the CSV writes; every CSV byte-identical (14B)
     - `339d55cd` Sprint 1012: an export request over the server's size limit is not sent; the user is told which export and why; the timeout fits the upload (14C)
   - **Why needs-owner:** item 14D found that some compact exports can still exceed the limit at 500,000 rows. As the prompt says, I've written the server-rebuild design below and stopped for your go-ahead. 14A–14C are finished and committed. The only uncommitted file is this report (RUNNER: on `needs-owner` the report stays uncommitted). `tasks/todo.md` row 17 is left "In progress" for the same reason.

   **Reproduced first.** The browser posted the whole result back for every export, as the review said. Old request sizes (fixtures below): 100,000-row AP 87.8 MB and JE 106.1 MB, both under the 115.3 MB limit (110 MiB). At 250,000 rows every flagged-entry tool was over it (AP 221 MB, JE 266 MB, revenue 320 MB, fixed assets 361 MB, inventory 394 MB, three-way match 229 MB, bank rec CSV 189 MB). The three-way-match memo request was the entire result (91 MB at 100,000 rows) for a memo that reads only counts, the first 20 unmatched documents and the variances. The bank CSV request carried the match list twice (`summary.matches` and `matches`).

   **What changed:**
   - **14A + 14B (one mechanism, two commits).** `backend/shared/export_compact.py` declares, for each export route, the fields its generator reads (a *spec*: field lists below). The browser sends only those fields. Each list of records (flags, matches, documents) goes as a table: one array per field, a single value for a field that's the same in every row, the rows missing a field, and the row count. Each flagged transaction goes once in a pool, and every flag carries its index. This is "send each transaction once and let flags refer to it". The reference is a position in the request's transaction table rather than the file row number, because AR mixes TB and sub-ledger rows whose numbers collide.
   - **Server side.** A *limit* sends the first rows in full and only counts the rest. It's used only where the memo prints the first rows and counts the others (three-way-match unmatched documents, `_MAX_UNMATCHED_ROWS` = 20). On the server, each export input model takes `CompactExportInput`, which expands a request marked `"$compact"` back to the full shape before Pydantic validates it. The routes, generators and CSV writers are untouched, and the full form is still accepted. Decoding follows the route's spec and never markers inside the data, so a user column named `n` can't be misread. It checks every index and length and refuses (422) a request that would expand to more than 2,000,000 rows (`MAX_COMPACT_ROWS`).
   - **Browser copy.** `scripts/generate_export_specs_ts.py` writes the specs for the browser (`frontend/src/utils/exportSpecs.generated.ts`) plus golden cases encoded in Python. `frontend/src/utils/exportCompaction.ts` encodes in the browser, and its test must reproduce the golden cases byte for byte.
   - **Bank rec.** The CSV body now always sends the summary totals and the match list once (`bankRecExportBody`).
   - **14C.** `GET /upload/capabilities` now serves `max_request_body_bytes`, read from `MAX_REQUEST_BODY_BYTES` (unchanged). `prepareExportRequest` compacts, serializes once and counts UTF-8 bytes. Over the limit, nothing is sent and the toast "Export too large" says: "The CSV export for these results is too large to send: the request would be 150.0 MB, and the server accepts at most 110.0 MB. These results have more flagged rows than one export request can carry." Within the limit, the same text is sent (new `jsonBody` option on `apiDownload`, so there's no second `JSON.stringify`). Used by `useTestingExport` (the seven flagged-entry tools and three-way match) and the bank rec page, for both memo and CSV.
   - **Download timeout.** It didn't suit the largest export: 60 s flat, while 110 MiB needs about 92 s at 10 Mbit/s. I fixed it rather than only reporting it: timeout = 60 s + upload time at 1 Mbit/s (`EXPORT_UPLOAD_BYTES_PER_SECOND`). That's 60 s for a small export and about 16 minutes at the limit. Say if you'd rather assume a faster connection.

   **Equality (KEEP EXACTLY AS NOW).**
   - **Baseline.** Before 14A I saved every CSV's bytes and every memo's extracted text, from the old code with old browser bodies, for all 9 tools at 1,000 rows plus the dense JE (680 same-amount lines) and transfer (300 rows each side) files: 22 exports.
   - **After each item,** with bodies compacted by the real TypeScript encoder (transpiled and run in node): all 22 identical. CSVs are byte-identical. Memo text is identical once the workpaper reference number and the generated-at minute are masked, which differ between any two runs of the old code too.
   - **Large files.** Same result at 100,000 rows for AP and JE (4 exports).
   - **Encoder agreement.** The TypeScript output was byte-identical to the Python encoder on all 22 bodies.
   - **Unchanged by construction.** Provenance fields, formula-injection protection, Decimal rounding, row order, classification and metadata all come from the unchanged generators, fed the same input. Exports are still one CSV each. The verified-user and entitlement dependencies are untouched. Nothing new is stored. `MAX_REQUEST_BODY_BYTES` is unchanged.
   - **No difference to show you.**

2. **FINISH WITH**

**Request size before → after.** MB = 10⁶ bytes unless marked KB. Limit: 115.3 MB (110 MiB). Measured through the real analysis routes; "after" is the compact request. (est.) = extrapolated linearly from the measured 100,000 and 250,000 points, because those analyses need more memory than this machine had free (fixed assets, inventory and three-way match peaked at 3.9–5.0 GB at 250,000 rows; payroll 2.3 GB at 100,000).

| Tool | Export | 1,000 rows | Dense | 100,000 | 250,000 | 500,000 | Outcome |
| --- | --- | --- | --- | --- | --- | --- | --- |
| JE | PDF memo | 634 KB → **175 KB** | 2.3 → **0.33** | 106.1 → **26.7** | 266.5 → **67.7** | 535.1 → **136.4** | **over at 500,000** |
| JE | CSV | 634 KB → **162 KB** | 2.3 → **0.26** | 106.1 → **26.3** | 266.5 → **66.7** | 535.1 → **134.4** | **over at 500,000** |
| AP | PDF memo | 887 KB → **147 KB** | — | 87.8 → **14.7** | 221.2 → **37.5** | 444.6 → **76.4** | fits |
| AP | CSV | 887 KB → **190 KB** | — | 87.8 → **18.8** | 221.2 → **47.9** | 444.6 → **97.1** | fits (84% of limit) |
| Payroll | PDF memo | 1.6 → **0.30** | — | 421.3 → **30.0** | ≥1,053 → **~75** (est.) | ≥2,107 → **~150** (est.) | **over at 500,000 (est.)** |
| Payroll | CSV | 1.6 → **0.27** | — | 421.3 → **25.8** | ≥1,053 → **~65** (est.) | ≥2,107 → **~129** (est.) | **over at 500,000 (est.)** |
| Revenue | PDF memo | 1.3 → **0.18** | — | 127.7 → **17.7** | 319.9 → **44.9** | 644.5 → **89.9** | fits |
| Revenue | CSV | 1.3 → **0.12** | — | 127.7 → **11.1** | 319.9 → **28.3** | 644.5 → **56.9** | fits |
| Fixed assets | PDF memo | 1.5 → **0.38** | — | 144.1 → **36.8** | 361.0 → **92.8** | ~722 → **~186** (est.) | **over at 500,000 (est.)** |
| Fixed assets | CSV | 1.5 → **0.38** | — | 144.1 → **36.4** | 361.0 → **91.8** | ~722 → **~184** (est.) | **over at 500,000 (est.)** |
| Inventory | PDF memo | 1.1 → **0.08** | — | 142.0 → **9.4** | 393.6 → **25.3** | ~787 → **~51** (est.) | fits |
| Inventory | CSV | 1.1 → **0.29** | — | 142.0 → **34.4** | 393.6 → **93.8** | ~787 → **~188** (est.) | **over at 500,000 (est.)** |
| AR aging | PDF memo | 11 KB → **7 KB** | — | 11 KB → **7 KB** | 11 KB → **7 KB** | 11 KB → **7 KB** | fits (see note) |
| AR aging | CSV | 11 KB → **8 KB** | — | 11 KB → **8 KB** | 11 KB → **8 KB** | 11 KB → **8 KB** | fits (see note) |
| Three-way match | PDF memo | 880 KB → **30 KB** | — | 91.1 → **2.7** | 229.2 → **6.7** | ~458 → **~13** (est.) | fits |
| Three-way match | CSV | 880 KB → **187 KB** | — | 91.1 → **19.5** | 229.2 → **49.2** | ~458 → **~98** (est.) | fits (85% of limit, est.) |
| Bank rec | PDF memo | 32 KB → **3 KB** | 256 KB → **62 KB** | 4.0 → **0.14** | 11.6 → **0.85** | 28.5 → **3.5** | fits |
| Bank rec | CSV | 713 KB → **219 KB** | 449 KB → **157 KB** | 74.3 → **24.0** | 189.3 → **61.6** | 385.2 → **126.2** | **over at 500,000** |

Notes on the table:
- **Fixtures.** Order 16's deterministic generators (outside the repo, `D:/Dev/_order17_scratch/`), plus an AR generator and the two dense files. Payroll's "before" at 250,000 and 500,000 is a lower bound, because its response grows faster than its rows (For the owner to read 3).
- **AR aging fits.** My AR fixture raises only 11 flags at any size: its tests flag customers and aggregates, not invoices. An AR file built to flag many invoices would grow like the others. Its request uses the same compact flag table.
- **Browser cost.** Compacting in the browser took 1.4–1.8 s at 100,000 rows (node, the same code).

**Field list from 14A for each memo.** "Everything else as it is" means every field outside the evidence lists is sent unchanged: scores, summaries, counts, data quality, settings disclosures, schedules and the test-level fields. The lists come from the trace (every field read on real results) plus the entry and detail names in each memo module. A test fails if a memo reads anything not listed.
- **JE memo:** each flag's test name, key, tier and severity, plus `issue`.
  - `details`: difference, holiday, partner_count, pair_group, reversal_category, pair_flags_by_severity.
  - Transaction: entry_id, entry_date, posting_date, account, description, debit, credit, posted_by, row_number.
  - Pair groups and everything else as they are. T3's per-flag `row_numbers` list (the quadratic part) isn't sent.
- **AP memo:** test name, key, tier and severity; no `issue`.
  - `details`: payment_1_date, payment_2_date, days_early, vendor_1_name/amount/date, vendor_2_name/amount/date, threshold_amount, amount_below_threshold, name_a, name_b, similarity, total_paid_a, total_paid_b.
  - Transaction: vendor_name, invoice_number, invoice_date, payment_date, amount, check_number.
- **Payroll memo:** envelope plus `issue`.
  - `details`: indicators, account_masked, names, entry_count.
  - Transaction: employee_id, employee_name, department, pay_date, gross_pay, net_pay, term_date.
- **Revenue memo:** envelope plus `issue`.
  - `details`: concentration_pct, contra_total, gross_revenue, days_from_boundary, entry_date, period_end, account, account_total.
  - Transaction: account_name, date, amount, description, reference, posted_by, row_number.
- **Fixed-asset memo:** envelope plus `issue`.
  - `details`: excess, description, cost, acquisition_date, amount.
  - Transaction: asset_id, description, category, cost, accumulated_depreciation, acquisition_date.
- **Inventory memo:** envelope only.
  - `details`: days_since_movement, value.
  - Transaction: item_id, description.
- **AR aging memo:** envelope only.
  - `details`: customer, credit_limit, total_ar, aging_days.
  - Transaction: amount, aging_days.
- **Three-way-match memo:**
  - Full and partial matches: their count only.
  - Unmatched POs, invoices and receipts: the first 20 rows (the ones printed) with po/invoice/receipt/GRN number, vendor, order/PO/invoice/receipt date, amount, total_amount, po_amount, at the top level and under `document`; the rest counted.
  - Variances: severity, variance_amount, field, po_value, invoice_value, receipt_value, vendor, po_number, invoice_number (filtered and sorted by the memo, top 15 printed).
  - Summary, config, data quality and settings as they are.
- **Bank rec memo:** each test's flagged items as a count (the memo prints "pairs among N transactions"). The summary goes without the match list. Pair groups, aging, score, thresholds and column detection as they are.

CSV field lists (14B): exactly the columns `routes/export_testing.py` writes, plus each flag's test name, key, tier, severity, issue and confidence. JE also sends `details.partner_count`/`pair_group` and the pair groups.
- Three-way match: the matches' PO/invoice/receipt numbers, vendor, totals, confidence and each variance's amount and percentage.
- Bank rec: the match list once (date, description, amount, reference, row of each side and each split piece; type, confidence, split-search flag). The summary goes as totals, and each test's flagged items as source, row and partner count.

**Files changed**
- Backend:
  - `backend/shared/export_compact.py` (new).
  - `backend/shared/export_schemas.py`: export models take `CompactExportInput`.
  - `backend/routes/bank_reconciliation.py`: `BankRecExportInput`.
  - `backend/routes/upload_capabilities.py`: `max_request_body_bytes`.
- Scripts: `scripts/generate_export_specs_ts.py` (new) and `scripts/openapi-snapshot.json`.
- Frontend:
  - `frontend/src/utils/exportCompaction.ts`, `exportSpecs.generated.ts` and `exportRequest.ts` (all new).
  - `frontend/src/utils/downloadAdapter.ts` and `transport.ts` (`jsonBody`), `constants.ts`, `fileFormats.ts`, `frontend/src/content/upload-capabilities.default.json`.
  - `frontend/src/hooks/useTestingExport.ts`, `frontend/src/app/tools/bank-rec/page.tsx` and `frontend/src/types/bankRec.ts`.
- `tasks/todo.md`.

**Tests added**
- `backend/tests/test_sprint1010_compact_exports.py` (62 tests):
  - for all 18 memo and CSV exports, the full and compact request give the same export, from a real analysis including the dense files;
  - the tracing check that every field each generator reads is in its spec;
  - the browser copy and golden cases are current, and the golden cases round-trip;
  - decoder round-trip details: absent keys, user keys named like table parts, the limit, and bool vs number constants;
  - 10 malformed requests refused, the row cap, and a route answering 422.
  - I broke it on purpose: with `posted_by` dropped from the JE memo list, 5 tests fail (equality, tracing, golden).
- `frontend/src/__tests__/exportCompaction.test.ts`: the TypeScript encoder reproduces every golden case byte for byte; routes without a spec are untouched; inherited names are ignored.
- `frontend/src/__tests__/exportRequest.test.ts`: UTF-8 byte count (including surrogates), the limit read from the capabilities, at and over the limit, no request plus the toast, the measured JSON and timeout sent, and `apiDownload` sending the text.
- Updated: `BankRecPage.test.tsx` and `linkedEngagement.test.ts`, which now read the compact JSON that is sent.

**The 14D answer: yes.** Some compact exports can still exceed the limit at 500,000 rows:
- measured: JE memo 136.4 MB, JE CSV 134.4 MB, bank rec CSV 126.2 MB;
- extrapolated: fixed-asset memo and CSV about 185 MB, inventory CSV about 188 MB, payroll memo about 150 MB and CSV about 129 MB.

AP CSV (97 MB) and three-way-match CSV (about 98 MB) fit, with little room. Everything fits at 250,000 rows (largest 93.8 MB). The per-flag cost that remains is mostly text each flag carries: `issue`, descriptions and names, which the CSV writes and the memo prints. Only a server rebuild removes it. The design is below; it needs your go-ahead.

**Proposed design: rebuild the export on the server from the re-uploaded file (not built)**
1. **Rebuild token, issued with each analysis, stored nowhere.** Each analysis response of the nine tools gains `export_rebuild_token`. It's an HMAC-SHA256 claim on the `shared/export_provenance.py` pattern (key derived from `JWT_SECRET_KEY` with its own context, `paciolus:export-rebuild:v1`). The claim covers:
   - user id, tool, engagement id;
   - the SHA-256 of each uploaded file, by form field;
   - the exact analysis settings: every form field that changes the result (column mappings, materiality, tolerances, as-of and period dates) and the saved practice-settings snapshot the run applied, carried in the claim so a settings change in between cannot alter the rebuild;
   - the build id (deploy SHA), issued-at time and expiry (2 hours).
2. **Rebuild route.** `POST /export/rebuild/{tool}/{memo|csv}`, multipart: the token, the same file(s) and the workpaper fields (filename, client name and so on, which don't affect the analysis). It keeps the same `require_verified_user`, `check_export_access` and `RATE_LIMIT_EXPORT` as the exports today. The server checks the signature, the user, the tool, the expiry, the build id (else 409 "re-run the analysis; Paciolus was updated") and each file's SHA-256 against the claim. It re-runs the analysis with the claim's settings in the worker and passes the result straight to the existing memo or CSV generator in process, so the output is identical to today's export of that result.
3. **Why it can't be an unmetered analysis.**
   - It returns only the PDF or CSV, never the result.
   - It works only for files this user already analyzed under these settings within the token's life.
   - It doesn't call `check_upload_limit` and records no upload-consuming run, so it doesn't count against the allowance, and the original analysis already did.
4. **Browser.** When `prepareExportRequest` reports "too large", the page re-sends the original files. The tool pages still hold the `File` objects (`selectedFile`, `bankFile`/`ledgerFile`, the three three-way-match files), so the user does nothing beyond waiting for the upload. The upload fits, because the same files already passed the limit at analysis time. After a reload, the user is asked to pick the file again; the hash check refuses a different file.
5. **Costs and risks.**
   - A rebuild costs as much CPU and memory as the original analysis: three-way match at 250,000 rows peaked at 5.0 GB here. So it must go through order 18's memory admission and order 19's sizing.
   - The engines must be deterministic for a given file and settings. Order 15 kept them identical, but any default taken from the current date must be pinned in the claim.
   - Complexity: about 2 sprints (token plus route plus tests; browser fallback plus tests).
6. **Alternative I didn't choose:** gzip the request body (the browser has `CompressionStream`). The compact JSON compresses well, so every export above would fit. But the server would have to cap the decompressed size, and that effectively raises the request limit the prompt asks me to keep. I'd only consider it if you decide against the rebuild.

My recommendation: approve the rebuild design. Decide together with order 20's row limit: if order 19's load test leads you to cap rows at 250,000 or below, every compact export already fits (largest measured 93.8 MB), and the rebuild can wait.

3. **Tests**
- New backend: `test_sprint1010_compact_exports.py` **62 passed**.
- The ten tests the prompt names (`test_je_testing_memo.py`, `test_ap_testing_memo.py`, `test_payroll_testing_memo.py`, `test_csv_export_helpers.py`, `test_export_pdf_contract.py`, `test_export_testing_routes.py`, `test_export_csv_serializers.py`, `test_sprint886_bank_rec_export.py`, `test_sprint886_twm_classification.py`, `test_csv_formula_guard.py`) plus the new file: **274 passed**.
- `test_sprint_890_upload_capabilities.py`: passed (the frontend default copy updated with the new field).
- **Full backend suite** (`pytest -n 6`, separate `--basetemp`): **15,574 passed, 3 failed, 9 skipped**. The 3 are the known failures from the local, git-ignored `backend/_pytest_tmp/` (`test_sprint_879_xlsx_no_disk::test_no_production_code_saves_a_workbook_another_way`, `test_sprint_986_no_sync_db_in_async` ×2), as in earlier reports.
- OpenAPI: snapshot regenerated (one new field on `UploadCapabilitiesResponse`), and `check_openapi_drift.py` reports no drift. The specs generator `--check` is current.
- Lint: ruff check and format are clean, and ESLint is clean (the commit hooks ran both). mypy adds no errors in the changed backend files. `tsc --noEmit` is clean.
- **Frontend:** `npm test` **2,683 / 2,683** (278 suites); `npm run build` passed.
- Scratch equality (outside the repo): 22 small and dense exports plus 4 large (100,000-row AP and JE) identical before and after.

## Needs the owner

1. **The go-ahead for the server-rebuild design above (14D).** Some compact exports still exceed 110 MiB at 500,000 rows (JE, bank rec CSV, and by extrapolation fixed assets, inventory CSV and payroll). Approve the design as written, change it, or defer it if order 20's row limit will be 250,000 or below. Nothing of it has been built.

## For the owner to read

1. **Download timeout (14C question).** The old timeout didn't suit the largest export that passes the check (60 s against about 92 s at 10 Mbit/s for 110 MiB). It's now 60 s plus the upload time at 1 Mbit/s, about 16 minutes at the limit. Tell me if you'd prefer a different assumed speed.
2. **The analysis response is the bigger wall.** Before any export, the browser has to receive and parse the analysis result. At 500,000 rows the responses I measured were 208 MB (bank rec), 445 MB (AP), 539 MB (JE) and 645 MB (revenue). Chrome and Node can't hold a string much over about 512 MB, so JE and revenue results at 500,000 rows (and payroll from about 125,000 rows) probably can't be read in the browser at all, so the exports never come into play. That belongs with order 19/20 (row limit) or with trimming the analysis response. The rebuild token above would also allow a smaller response. Recommendation: decide the row limit first.
3. **Payroll's response grows faster than its rows (left alone).** PR-T10 puts the whole `shared_employees` list on every flag of a shared bank account or address. With 8,333 employees in 50 shared accounts, the 100,000-row response was 423 MB (1.6 KB per row at 1,000 rows, 4.2 KB at 100,000). Neither payroll export reads that list, so the compact requests are linear. It's the same shape as JE T3's `row_numbers` (order 14's open question). Recommendation: the grouped-evidence treatment of order 14, as a separate sprint.
4. **An AR aging crash I found and left (out of scope; a real bug).** A sub-ledger with a negative invoice (a credit memo) makes `POST /audit/ar-aging` fail with a 500. Response validation refuses the AR-01b flags because their `entry` lacks the required `entry_source` (26 validation errors on my first fixture). Any sub-ledger with a credit memo hits it. Recommendation: a small fix sprint soon, since credit memos are ordinary.
5. **Fixture amounts over the supported limit.** The revenue and AR analyses return a 500, not a 400, when totals pass $999,999,999,999,999.99 (`AmountTooLargeError` while encoding the response). The message is clear, but the status says server error. That only happened with my fixtures' deliberately huge amounts. I noted it and changed nothing.
6. **Behavior notes.**
   - A malformed compact request is answered 422 with the app's usual generic validation message; the handler doesn't echo the reason.
   - The size check uses the default copy of the capabilities (110 MiB) until `GET /upload/capabilities` answers, the same rule the upload limits already follow.
   - Memo generation got faster with smaller inputs: at 100,000 AP rows, 3.0 → 1.6 s on the server.
   - Analysis memory, for order 19: at 250,000 rows, three-way match peaked at 5.0 GB, inventory 4.3 GB and fixed assets 3.9 GB in one process; at 500,000 rows, JE peaked at 4.9 GB and revenue 4.5 GB.
7. **Lesson for `tasks/lessons.md`** (not added; this report stays uncommitted with the work stopped): trace what a generator reads instead of reading its code. A dict/list proxy that records every key read, run on real results, found reads a static scan missed (revenue's `posted_by`, the three-way memo's `row.get("document", row)` fallback) and showed what was never read (three-way match's full matches). Kept as a test, it fails as soon as a generator starts reading a field the browser doesn't send.
8. **Uncommitted:** only this report, as RUNNER requires for `needs-owner`. The three sprint commits are in place. The scratch harness, fixtures and measurement logs are in `D:/Dev/_order17_scratch/` (outside the repo) if you want to re-run them.
