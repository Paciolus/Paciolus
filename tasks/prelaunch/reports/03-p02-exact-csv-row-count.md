STATUS: done

1. **Order 3 · Prompt 2 · Exact CSV row count** (`prompts/03-p02-exact-csv-row-count.txt`). Run 2026-12-22, unattended.
   - Branch: `prelaunch-queue`. HEAD before: `7b2fe312`. Working tree clean at start. The branch has no upstream on origin (never pushed). It is 4 commits ahead of `origin/main`:
     - `7b2fe312` fix: pre-launch manifest — decisions 2 and 17 approved, Docker available; orders 14, 17, 19 runnable in batch
     - `33713e93` fix: records — pre-launch order 2 (Sprint 992, 8e226440) done; report added
     - `8e226440` Sprint 992: agent instructions match the code; sprint:verify cannot report a push that didn't happen
     - `e3ef639c` fix: pre-launch prompt queue added (tasks/prelaunch)
   - HEAD after: the commit that adds this report (see `git log -1`; it follows `3ba1dbaf`).
   - `3ba1dbaf` Sprint 993: exact row counts for CSV/TSV/TXT uploads; XLSX limit counts data rows
   - The next commit: this report and the `tasks/todo.md` queue tick (`fix:` records commit).
   - **Correction to the `3ba1dbaf` message:** it says the new test file has "66" tests. It has **45** (3 marked slow). I didn't amend because the commit-msg hook only checks what is staged, so an amend would fail the todo gate.

2. **FINISH WITH**

| Item | Outcome | Files changed | Tests added | Needs your decision |
| --- | --- | --- | --- | --- |
| 2A · Delimited text files (CSV, TSV, TXT) | **Fixed.** Reproduced first. A short-first four-column file with ~4,000 short rows, then 150-character descriptions: 100,000 rows (16.9 MB) was estimated at 843,277 rows, and 500,000 rows (82.8 MiB, under the 100 MiB cap) at 4,340,166 rows (the review measured 4,368,961). Both were refused. `_estimate_csv_row_count` is removed. `_parse_csv`, `_parse_tsv` and `_parse_txt` take `max_rows` and call `pd.read_csv(..., nrows=max_rows + 1)` with the same encoding loop, delimiter and quoting as before, then refuse when more than `max_rows` records come back. The unknown-format CSV fallback gets the same bound. The byte-size guard (`validate_file_size`) is unchanged. | `backend/shared/upload_pipeline.py` | `backend/tests/test_sprint993_exact_text_row_count.py` (45 tests: 42 fast, 3 `@pytest.mark.slow`) | No |
| 2B · XLSX boundary | **Fixed.** Confirmed first: a workbook with a header plus exactly `max_rows` data rows was refused before parsing as "estimated 1,001 rows" (limit 1,000), because `ws.max_row` counts the header. It now compares `max_row - 1` (data rows). The message wording is unchanged and now gives the data-row count. | `backend/shared/upload_pipeline.py` | 2 tests in the same file (exactly at the limit is accepted; one over is refused before parsing) | No |

**How it was built (2A)**
- **Why I removed the estimate instead of keeping it to pick a path:** the prompt says to use the estimate only to choose a bounded parsing path. Reading `max_rows + 1` records is always bounded, and it is exact for accepted files. Keeping the estimate would have meant a full, unbounded read whenever it under-estimates (long-first files), which is the "fully materialize an oversized file" case the prompt rules out. So it no longer had a job.
- **Identical results for accepted files:** a file with ≤ `max_rows` records is read to the end, exactly as before, so dtype inference, the UTF-8 → Latin-1 fallback (including a Latin-1 byte on the last row) and header handling don't change. The tests compare every accepted output with a plain full `pd.read_csv` passed through `_validate_and_convert_df`.
- **Logical records:** quoted fields with embedded newlines count once. Blank lines don't count, which matches pandas' `skip_blank_lines` default used by the production parser.
- **New refusal message for text files:** "The file has more than {max_rows:,} rows, the maximum. Please reduce the file size or split into smaller files." The read stops at limit + 1, so the exact count of an oversized file is never known. The old messages gave an estimate, or "contains 1,001 rows", which was only true by accident for files one row over.
- **Existing tests updated (assertions pinned to the old messages):** `test_upload_validation.py::TestRowCountProtection::test_file_exceeding_limit` and `TestTxtParsing::test_txt_row_limit` (asserted "1,001", now assert "more than 1,000 rows"). `test_sprint_892_excel_reads.py::test_sized_workbook_over_the_limit_is_refused_before_parsing_with_the_same_message` (30 data rows: "estimated 31" became "estimated 30").
- **Limits:** none changed. New code reads `max_rows` / `MAX_ROW_COUNT` / `MAX_FILE_SIZE_BYTES`. The fast tests use a local `LIMIT = 1_000` passed as `max_rows`, and the slow tests use `MAX_ROW_COUNT` and `MAX_ROW_COUNT + 1`. Nothing hard-codes 500,000.
- **Review fixtures** are generated under pytest's `tmp_path` and are not committed.

3. **Tests**
- New `tests/test_sprint993_exact_text_row_count.py`. Against the old code: **39 failed, 6 passed** (the 6 were cases the old code already handled: long-first one under and exactly at the limit, long-first row identity, a Latin-1 byte on the last row, the header-only check, and the 100k slow file, which passed before I shortened its short rows so the estimate matched the review's over-estimate). Against the fix: **45 passed**, including the 3 slow tests at the real limits.
- The suites the review named, plus the new file (`test_intake_utils`, `test_upload_validation`, `test_sprint925_utf16_text_uploads`, `test_sprint937_intake_duplicates_totals`, `test_parser_performance`, `test_sprint_892_excel_reads`): **273 passed** (baseline before the change, without the new file: 228 passed).
- Full backend suite (`pytest -n auto`, backend venv): **13,398 passed, 3 failed, 9 skipped**. The 3 failures are the same local-environment ones order 1's and order 2's reports recorded: `test_sprint_879_xlsx_no_disk::test_no_production_code_saves_a_workbook_another_way`, and `test_sprint_986_no_sync_db_in_async::test_no_async_function_does_session_work_in_its_own_body` / `test_allowlist_entries_still_exist`. I checked: the only backend `.py` files that fail `ast.parse` are under the git-ignored `backend/_pytest_tmp/`. Unrelated to this change.
- `ruff check` / `ruff format --check`: clean. `mypy shared/upload_pipeline.py`: 14 errors in other imported files both before and after the change, none in `upload_pipeline.py`.
- Frontend (no frontend files changed): `npm test` **2,620 / 2,620** (270 suites). `npm run build` passed.
- Data handling: no new data flow. Upload bytes are parsed in memory as before, and less of an oversized file is read.

## Needs the owner

Nothing.

## For the owner to read

- **Push:** `prelaunch-queue` has no upstream yet. Nothing was pushed.
- **Related, left alone: TXT delimiter detection decodes the whole file.** `_detect_delimiter` calls `decode_text(file_bytes)` and `splitlines()` on the full text (up to 100 MiB) to look at its first 20 non-empty lines. That happens before the bounded read, so an oversized TXT file is still decoded in full once as a string (not as a DataFrame). Decoding only a leading slice would bound it, but cutting the bytes needs care with multi-byte and UTF-16 boundaries. It fits order 18 (memory admission) or a small follow-up.
- **Related, left alone: XLSX files without recorded dimensions** (`ws.max_row` is None) are still fully read into a DataFrame and refused only after parsing. This was already the case and is not part of 2B. Order 18 / order 17 territory.
- **Module docstring** in `upload_pipeline.py` still lists "7. Row count ≤ 500,000". Left alone. Order 20 (row limits and every statement of them) owns the stated limits.
- **Commit-message count:** see the correction in section 1 (66 → 45 tests).
- **Local environment:** the ignored `backend/_pytest_tmp/` directory still makes three static-scan tests fail locally. Deleting it would make the local full suite green.
