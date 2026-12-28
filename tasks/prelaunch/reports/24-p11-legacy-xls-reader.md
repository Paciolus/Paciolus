STATUS: done

# Order 24 · 11 · Legacy .xls reader

- **Prompt file:** `prompts/24-p11-legacy-xls-reader.txt`
- **Branch:** `prelaunch-queue`. The working tree was clean at the start. The branch is not on origin, and it was 56 commits ahead of `origin/main` at the start. Those are the earlier pre-launch orders, unpushed as expected.
- **HEAD before:** `6efb5162` (fix: records — pre-launch order 23 …)
- **HEAD after:** the records commit that adds this report, on top of `eeb7a2d0`
- **Commits made:**
  - `ed9f8f84` Sprint 1022: genuine .xls test workbooks from a committed generator (pre-launch order 24, 11C)
  - `c3b3e479` Sprint 1023: a pinned .xls reader, named explicitly at every read (pre-launch order 24, 11A)
  - `df8adf3b` Sprint 1024: an oversized .xls is refused from its sheet dimensions before rows are built (pre-launch order 24, 11B)
  - `ff3735d5` Sprint 1025: .xls gets the same results, checks and messages as .xlsx (pre-launch order 24, 11D)
  - `eeb7a2d0` Sprint 1026: .xls code and text say what the reader does (pre-launch order 24, 11E)
  - the records commit (`fix: records — pre-launch order 24 …`) adds this report, the todo entry and a lesson

Order of work: 11C (the generator) came first, as the prompt asks, and the rest followed. Before each change, I confirmed the problem with a real .xls: a probe through the routes, and then tests that failed before the fix. The generator round-trip test ("output parses to the expected content when re-run") belongs to 11C, but it is in the 11A commit (`tests/test_xls_reader.py`), because no reader was installed until 11A.

## FINISH WITH

| Item | Outcome | Files changed | Tests added |
| --- | --- | --- | --- |
| 11A reader not installed | fixed | `backend/requirements.txt` (`xlrd==2.0.2`), new `backend/shared/xls_reader.py` (`XLS_ENGINE`, helpers), `backend/security_utils.py` (`excel_engine_for`, `engine=` on `read_excel_secure` / `read_excel_chunked` / `read_excel_multi_sheet_chunked`, `process_tb_chunked`, `process_tb_in_memory`), `backend/shared/upload_pipeline.py`, `backend/workbook_inspector.py`, `backend/routes/currency.py`, `docs/compliance/DEPENDENCY_DECISIONS.md` | `tests/test_xls_reader.py`: the pin (`==`, one line, matches the installed version); an AST guard that fails if any pandas `read_excel` / `ExcelFile` call in application code has no `engine=`, plus a check that the guard still finds the known read sites; xlrd imported only by `shared/xls_reader.py`; a real .xls parsed through `parse_uploaded_file`, `inspect_workbook`, `process_tb_chunked`, `read_excel_multi_sheet_chunked`, `process_tb_in_memory` / `read_excel_secure` and `POST /audit/currency-rates`; the generator round trip |
| 11B oversized .xls built before refusal | fixed | `shared/upload_pipeline.py` (`_parse_xls`, one shared `_refuse_recorded_rows_past_limit` helper for .xlsx and .xls), `security_utils.py` (`read_xls_chunked`), `audit/pipeline.py` (the multi-sheet pre-check summed over the selected sheets), `workbook_inspector.py` (on-demand open, one sheet at a time), `shared/xls_reader.py` | `tests/test_xls_bounded_reads.py` (16): ledger at the limit accepted, one over refused before any row is read (`xls_reader.read_sheet` and pandas' `XlrdReader.get_sheet_data` patched to fail), same message as .xlsx, the read asks for limit + 1 rows; TB single sheet at/over; multi-sheet selected sheets over together refused before rows are read; only the selected sheets are read; the TB route for all four cases; inspection builds no DataFrame |
| 11C no real .xls files | fixed | `scripts/generate_xls_fixtures.py`, `backend/tests/fixtures/xls/` (9 `.xls` + README), `backend/requirements-dev.txt` (`xlwt==1.3.0`), `.gitignore` (an exception for that folder only) | `tests/test_xls_fixtures.py`: `--check` (byte-reproducible), every case committed, OLE/ZIP signatures, over-limit files written at test time, xlwt never imported by application code and only in the dev requirements |
| 11D same checks and messages as .xlsx | fixed (two refusals differ by necessity; see below) | `shared/upload_pipeline.py` (ledger reads `dtype=object` + `infer_objects`; "no header row" for an empty workbook; upload-time `_validate_xls_container`, `XLS_CONTAINER_INVALID_MESSAGE`), `workbook_inspector.py` (`has_data` uses the .xlsx rule), `shared/xls_reader.py` (`XlsReadError` messages), `shared/error_messages.py` (pattern), generator (.xlsx writer keeps "=..." as text), `tests/test_upload_validation.py` | `tests/test_xls_route_parity.py` (40), table-driven by route × case: every fixture posted as .xls and as .xlsx to inspect-workbook, trial-balance and journal entry testing; the multi-sheet TB selection; leading zeros; ledger rows equal to the .xlsx rows; formula text kept as text and escaped by `safe_csv_writer`; cached formula value; a missing reader gives a logged 500 on all three routes; the error-pattern unit tests. `test_upload_validation.py`: `test_xls_extension_accepted` now uses a real workbook, and the fake signature is asserted refused |
| 11E dead or misleading code and text | fixed | `shared/upload_pipeline.py` (docstring; the unreachable UNKNOWN .xlsx/.xls branch deleted), `shared/xls_reader.py` (logs an import failure), `docs/runbooks/parser-xlsx.md` | `tests/test_xls_reader.py::TestNoUnknownExcelBranch` (Excel names always resolve by extension; a missing reader is logged) |

### The reader: xlrd 2.0.2 (python-calamine rejected)

- **Pin:** `xlrd==2.0.2` in `backend/requirements.txt`, under the PINNING RULE (it parses uploads).
- **pip-audit** (`pip-audit -r` on a one-line requirements file, 2026-12-23):
  - `xlrd==2.0.2`: `No known vulnerabilities found`
  - `python-calamine==0.11.0`: `No known vulnerabilities found`
  - `xlwt==1.3.0` (the dev-only writer): `No known vulnerabilities found`
- **Wheels:** python-calamine 0.11.0 has `cp312-manylinux2014_x86_64` and `cp312-win_amd64` wheels (both downloaded with `pip download --only-binary`). xlrd 2.0.2 is pure Python (`py2.py3-none-any`), so it installs on both.
- **Formulas:** both readers return the cached value and never evaluate. The fixture's cell `C2+C3` caches 1234.5 (evaluating it would give 100), and both readers returned 1234.5. xlrd 2.x has no formula evaluator, no macros and no external links.
- **Memory**: full BIFF8 sheet, 65,536 rows including the header, 20 columns, 14.7 MB file. Fresh process, Windows, peak working set above the process baseline, two runs each:

  | Read | xlrd 2.0.2 | python-calamine 0.11.0 |
  | --- | --- | --- |
  | `pd.read_excel` whole sheet | 102.7 / 103.1 MB (2.1 s) | 172.7 / 172.2 MB (0.7 s) |
  | sheet dimensions only | 64.2 / 63.3 MB (on-demand open, one sheet) | 145.3 / 145.5 MB |

  calamine fails the "no more peak memory than xlrd" condition, so I chose xlrd, as the prompt directs. It is recorded in `docs/compliance/DEPENDENCY_DECISIONS.md` with maintenance status (2.0.0/2.0.1 on 2020-12-11, 2.0.2 on 2025-06-14; low frequency; BSD), advisory status, pandas 3.1.2's deprecation of its xlrd engine, and revisit conditions. The one pandas deprecation warning is silenced in `xls_reader.read_sheet` only. Other `pd.read_excel(engine="xlrd")` calls (the currency route, `read_excel_secure`) still emit it.

### What a user saw on a real .xls before the change

Measured with the committed fixtures through the real routes, before any reader was installed (backend venv had neither xlrd nor calamine, matching `requirements.txt`):

| Route | File | Before |
| --- | --- | --- |
| `POST /audit/inspect-workbook` | `multi_sheet.xls` | **500** `{"code":"INTERNAL_ERROR","message":"Internal server error"}` |
| `POST /audit/trial-balance` | `trial_balance.xls` | **500** Internal server error |
| `POST /audit/trial-balance` (selected sheets) | `multi_sheet.xls` | **500** Internal server error |
| `POST /audit/journal-entries` | `journal_entries.xls` | **500** Internal server error |

The prompt's guess (an "invalid .xlsx or .xls file" 400 through the `xlrd` error pattern) was wrong. pandas' `ImportError` was not caught by any route, so every genuine .xls ended as an unhandled 500. Users never saw an invalid-file message.

After the change, all four return 200 with the same body as the same data in .xlsx, apart from `format`, `filename` and `preflight_token`.

### Peak memory before and after (11B)

Full 65,536-row, 20-column .xls, peak working set above the process baseline. "Before" is the pre-11B path: the whole sheet is read, then refused.

| Path | Limit | Before | After |
| --- | --- | --- | --- |
| Ledger (`parse_uploaded_file`) | 500,000 (accepted) | 106.6 MB | 108.8 MB |
| Ledger | 50,000 (refused, 400) | 103.6 MB | **65.2 MB** |
| Trial balance (`process_tb_chunked` + cap) | 100,000 (accepted) | 149.5 MB | 150.9 MB |
| Trial balance | 50,000 (refused, 400) | 149.0 MB | **64.9 MB** |

Today's limits are above BIFF8's 65,536-row maximum, so a single full sheet is still accepted and costs about the same. The saving shows when order 20 sets a limit below a sheet's size, and on multi-sheet workbooks, which are now counted one sheet at a time and refused before any rows are read. The ~65 MB that remains is xlrd parsing the sheet's cells to learn its dimensions. BIFF has no cheaper reliable row count. My first version parsed the sheet twice (+16 MB on the accepted case); the single-sheet paths now keep the sheet loaded between the check and the read.

`MAX_COL_COUNT` (1,000) and `MAX_CELL_LENGTH` apply to .xls exactly as to .xlsx (`_validate_and_convert_df`). A BIFF8 sheet holds at most 256 columns, so the column limit can't be reached by a .xls. I hard-coded no limit values; tests patch `TB_MAX_ROW_COUNT` or pass `max_rows`.

### Items for order 30 (from 11E)

- `security_utils.process_tb_in_memory` and `security_utils.read_excel_secure`: only `tests/test_account_identifier.py` calls them (plus the new `tests/test_xls_reader.py::test_in_memory_reads`, which only proves the explicit engine). Both now pass `engine=`. They are not deleted.
- `read_excel_chunked`'s unknown-extension fallback (try CSV, then Excel) in `process_tb_chunked` is still there. It now names the engine by OLE signature.

### Anything that needs your decision

Nothing stopped the work. Three wording points need your read:
1. **Broken .xls container message.** A truncated `.xls`, or an OLE file with no Workbook stream, is now refused at upload with "The .xls file is not a valid Excel 97-2003 workbook. Please verify the file is a valid Excel workbook." The .xlsx counterpart says "The .xlsx file is not a valid ZIP archive. …". The wording can't match word for word because the containers differ. "Excel 97-2003 workbook" is Excel's own name for the format. Change the constant `XLS_CONTAINER_INVALID_MESSAGE` if you prefer other words.
2. **.xlsx-side inconsistency (not fixed; .xlsx behaviour is to stay as is).** An .xlsx that is a valid ZIP with no workbook part gets "Failed to process the uploaded file. Please verify the file format and try again." on inspect-workbook and trial-balance, but "The Excel file could not be read. Please verify it is a valid .xlsx file." on the ledger tools. The .xls equivalent is refused at upload with the one message above.
3. **.xlsx quirk not copied.** For a workbook with no cells, inspect-workbook reports the .xlsx sheet as `column_count: 1, has_data: true` (openpyxl's dimension of an empty sheet), and the .xls as `column_count: 0, has_data: false`. Status and row counts match. The parity test lists this case explicitly.

## Tests run

- New and changed: `test_xls_fixtures.py` 6, `test_xls_reader.py` 31, `test_xls_bounded_reads.py` 16, `test_xls_route_parity.py` 40, `test_upload_validation.py` (+1). All pass (92 in the final run of the four `test_xls_*` files, plus `test_upload_validation.py` + `test_file_formats.py` 202 passed).
- Related suites during the work (64 files: upload, workbook, sheets, Excel, parsing, templates, file formats, currency, multi-period, streaming, preflight; `-n 2`): 1,787 passed, 1 skipped; 1 failure, explained below.
- **Full backend suite** (`pytest -n 2`, own `--basetemp`): **15,850 passed, 9 skipped, 3 failed** (24 min). All three failures are environmental and not caused by this order. `tests/test_sprint_879_xlsx_no_disk.py::test_no_production_code_saves_a_workbook_another_way` and `tests/test_sprint_986_no_sync_db_in_async.py::{test_no_async_function_does_session_work_in_its_own_body, test_allowlist_entries_still_exist}` walk `backend/` with `rglob("*.py")`. They hit `backend/_pytest_tmp/…/backend/shared/entitlements.py`, a git-ignored scratch copy dated 2026-04-23 that is a deliberately broken fixture file (`SyntaxError` at `share_ttl_hours = 24`). It is not in git and CI never sees it. I didn't create it, so I left it.
- `scripts/check_state_docs.py`: passed.
- ruff check/format clean on every changed Python file. mypy on `shared/xls_reader.py`, `security_utils.py` and `workbook_inspector.py`: no new errors (14 before and after, all pre-existing in other modules plus two existing `read_csv_secure` dtype notes).
- Frontend: not run. No frontend file changed.

## Needs the owner

Nothing.

## For the owner to read

- The three wording points above.
- **Local environment:** `backend/_pytest_tmp/` (ignored, from April) makes three `rglob` guard tests fail on this machine. Deleting it, or making those guards scan `git ls-files` as the new tests do, would clear them. I left both alone.
- **Backend venv:** I installed `xlrd==2.0.2` (now required) and `xlwt==1.3.0` (dev) into `backend/venv`. `python-calamine` was installed only for the measurement and then uninstalled.
- **`.gitignore`:** the zero-storage `*.xls` rule had silently kept the fixtures out of the first commit. I added `!backend/tests/fixtures/xls/*.xls` (synthetic files only) and amended my own unpushed Sprint 1022 commit before going on.
- **Duplicate or blank headers:** for a .xls with duplicate header names, pandas renames them ("Debit.1"); the .xlsx path keeps duplicates. Blank headers become "Unnamed: N" for .xls and `None` for .xlsx. This only affects workbooks with broken headers, so I left it.
- **Multi-sheet TB reads** (`read_excel_multi_sheet_chunked`, both formats) don't use `dtype=str`, unlike the single-sheet TB path. Leading-zero numeric account codes on a multi-sheet trial balance would therefore lose their zeros in both formats. This is pre-existing and not .xls-specific.
- **Currency route:** order 25's report is not done, so I tested only that a `.xls` rate table is read with the explicit engine (201, two rates).
- `logs/dev-log.md` already says ".xls via xlrd", which is now true. Unchanged.
