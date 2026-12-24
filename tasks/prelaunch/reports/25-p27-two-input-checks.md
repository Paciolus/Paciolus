STATUS: needs-owner

# Order 25 · 27 · Two input checks

- **Prompt file:** `prompts/25-p27-two-input-checks.txt`
- **Branch:** `prelaunch-queue`. The working tree was clean at the start. The branch has no copy on origin. At the start it was 62 commits ahead of `origin/main`: the earlier pre-launch orders 2–24, unpushed as expected (the newest is `0b761fb3 fix: records — pre-launch order 24 …`).
- **HEAD before:** `0b761fb3`
- **HEAD after:** `e581772e`
- **Commits made:**
  - `e581772e` Sprint 1027: the exchange-rate upload reads at most the rate ceiling plus one row (pre-launch order 25, 27A)
- **Uncommitted:** only this report, as RUNNER.md asks for a `needs-owner` stop. 27B has no code changes: it stopped at the prompt's "before changing" check, before anything was edited. `tasks/todo.md` (committed with Sprint 1027) shows order 25 as in progress with 27A done.

## FINISH WITH

| Item | Outcome | Files changed | Tests added | OpenAPI difference | Needs your decision |
| --- | --- | --- | --- | --- | --- |
| 27A: the exchange-rate upload skips the shared parse limits | fixed (Sprint 1027, `e581772e`) | `backend/routes/currency.py`, `tasks/todo.md` | `backend/tests/test_rate_table_bounded_read.py` (5 tests) | none (the request and response models are unchanged) | no |
| 27B: the multi-period endpoints never apply their account model | **blocked (stopped as the prompt says)**: the current frontend sends bodies that fail `AccountEntry` | none | none | not regenerated: no model change was made | **yes, see "Needs the owner"** |

### 27A: what was found and what changed

The finding was accurate. `upload_rate_table` read the whole file (`pd.read_csv` / `pd.read_excel` with no row limit) and ran `df.to_dict(orient="records")` on every row. Only after that did `parse_rate_table` refuse a table over `MAX_RATE_TABLE_ROWS` (10,000). Failing tests before the fix: a 300,000-row CSV was read to all 300,000 rows; a 10,500-row workbook to 10,500; and the read held no parse slot.

Two parts of the finding were already handled before this run:
- **Shared upload checks.** The route already called `validate_file_size`: extension and content-type headers, the 100 MB limit, the empty-file check, file signatures, text sniffing, and the ZIP/XML bomb scan.
- **Admission.** `/audit/currency-rates` is already in `HEAVY_UPLOAD_PATHS` (Sprint 1013), so it holds a heavy admission slot from before its body is read.

The change (`routes/currency.py`):
- A new `_read_rate_rows` asks pandas for at most `MAX_RATE_TABLE_ROWS + 1` rows (`nrows=` on both the CSV read and the workbook read). It refuses a longer table before any row becomes a dictionary, with `RateValidationError("Rate table exceeds maximum of 10,000 rows. Please split it into smaller tables.")`.
- `_parse_rate_upload` runs the read and `parse_rate_table` inside `parse_concurrency.parse_slot()`, the same concurrency control the shared `parse_uploaded_file_by_format` uses.
- Unchanged: the 10,000 ceiling (the engine keeps its own check for direct callers), the accepted formats (.xlsx/.xls as workbooks, anything else as CSV), the sheet choice (marked template → data sheet; unmarked → first sheet), every validation message for a well-formed table, and the stored table's lifetime.
- One message changed: the over-ceiling refusal no longer ends "(got N)". The full count is no longer read, so it can't be reported.

I chose not to route the upload through `parse_uploaded_file_by_format`. That would have changed the accepted formats (TSV/ODS/OFX/PDF dispatch), the sheet choice (the active sheet instead of the first), the encoding fallback and the empty-table message, all of which the prompt says to keep.

### 27B: why it stopped

The prompt says: "Before changing: capture the request bodies the current frontend sends for each of the three flows and confirm they pass the model. If they don't, show me and stop."

How I captured the bodies: I uploaded small trial balances through the real `POST /audit/trial-balance` route, in the test app with a verified Professional user. I built each comparison body exactly as `useMultiPeriodComparison.extractAccounts` does: `account`, `debit || 0`, `credit || 0`, `type || 'unknown'`, and `subtype` when the file supplied one. Then I validated each body with `TypeAdapter(list[AccountEntry])`. All three flows (two-way, three-way, CSV export) send the same `extractAccounts` output for each period, so one capture covers all three.

| Trial balance | Body the frontend sends (accounts) | Against `AccountEntry` |
| --- | --- | --- |
| Plain (`Cash 1000 / Revenue 1000`, with a Type column) | `{"account":"Cash","debit":1000.0,"credit":0,"type":"asset","subtype":"Asset"}`, `{"account":"Revenue","debit":0,"credit":1000.0,"type":"revenue","subtype":"Revenue"}` | passes |
| A negative number in the Debit column (`Accumulated Depreciation,-500,0`) | `{"account":"Accumulated Depreciation","debit":-500.0,"credit":0,"type":"asset"}` … | **fails**: `debit` must be ≥ 0 (input −500.0) |
| A credit in parentheses (`Refunds,0,(200)`) | `{"account":"Refunds","debit":0,"credit":-200.0,"type":"unknown"}` … | **fails**: `credit` must be ≥ 0 (input −200.0) |
| A blank account name (`,50,0`) | the blank row is dropped from `all_accounts` | passes |
| An account name of spaces only (`   ,50,0`) | `{"account":"","debit":50.0,"credit":0,"type":"unknown"}` … | **fails**: `account` needs at least 1 character |

Why: the TB engine reads cells with `parse_amount`, which keeps the sign, so `all_accounts` carries negative debits and credits whenever a file has them. A name made only of spaces is stripped to `""` and kept as an account. As things stand, enforcing `AccountEntry` would make these comparisons return 422 where they now succeed.

**Does the account list have a size bound today?** No. All three request models declare `list[dict]` with no `max_length`, so the only bound is `MaxBodySizeMiddleware`'s request body limit, `MAX_REQUEST_BODY_BYTES` = 110 MB. `/audit/compare-periods` and `/audit/compare-three-way` also hold a heavy admission slot (`HEAVY_COMPARISON_PATHS`), and `/export/csv/movements` matches the `^/export/` heavy pattern. These limit how many comparisons run at once, not how big each list can be.

## Tests run

- `tests/test_rate_table_bounded_read.py` before the fix: 3 failed (300,000 and 10,500 rows read; no parse slot), 2 passed (at the ceiling accepted; one over refused, with the old message).
- After the fix, one run with `-n 2`: `test_rate_table_bounded_read.py`, `test_currency_routes.py`, `test_currency_engine.py`, `test_input_templates.py`, `test_xls_reader.py`, `test_sprint_986_no_sync_db_in_async.py`, `test_parse_concurrency.py`, `test_sprint_821_concurrency_guards.py`: **363 passed, 2 failed**.
  - The 2 failures (`test_no_async_function_does_session_work_in_its_own_body`, `test_allowlist_entries_still_exist`) are not caused by this change. They fail the same way with the change stashed. Their AST scan walks into `backend/_pytest_tmp/`, a git-ignored leftover from an earlier session's pytest run, whose copies of `shared/entitlements.py` don't parse (`share_ttl_hours = 24`, a SyntaxError). I didn't create that folder and left it alone.
- `ruff check` / `ruff format --check` clean on both files. `mypy routes/currency.py` reports no errors in that file.
- 27B: no tests written, because no change was made. The capture above was a throwaway script, deleted after the run.
- Frontend: not run (no frontend change).

## Needs the owner

1. **27B: which bodies should the account model accept?** The current frontend sends entries that `AccountEntry` refuses, for files that contain (a) a negative number in the Debit or Credit column, or a parenthesised amount, and (b) an account name made only of spaces. Choose one of these before 27B can go ahead:
   - **(A) Recommended: loosen the model to match the data the TB engine produces, then enforce it.** Allow signed `debit`/`credit` (drop `ge=0`, keep `allow_inf_nan=False` so non-finite numbers are still refused). Refuse `null`, missing and malformed entries and non-numeric amounts. For names: either strip and refuse an empty name with a clear message, or accept `""`, as the comparison engine does now. This keeps every comparison that works today working, and still adds every check the prompt lists except "negative values where the model forbids them" (the model would no longer forbid them). Reason: the TB tool accepts these files, so the next tool in the workflow shouldn't refuse its output.
   - **(B) Keep `ge=0` and normalize in the frontend.** `extractAccounts` would move a negative debit to the credit side and the reverse before sending. That changes what the comparison receives for such accounts (the net is the same, the gross debit and credit columns differ), so it is a methodology question for you.
   - **(C) Keep `ge=0` and refuse such files.** Comparisons of trial balances with negative cells would stop working. Not recommended.
2. Separately, for the empty-name case: should a trial balance row whose account name is only spaces produce an account named `""`? That is a TB-ingestion question (the stripped name is kept, while a truly blank cell is dropped). I've only listed it here, not changed it.

## For the owner to read

- **Not fixed, related to 27A:** the rate-table route doesn't apply the shared post-parse checks in `_validate_and_convert_df` (column count ≤ 1,000, cell length ≤ 100,000 characters). With at most 10,001 rows and a 100 MB file limit the exposure is small. The prompt asked for the smallest change, so I've left it.
- **Not fixed, related to 27B:** `backend/tests/qa/multi_period/drive.py` section 8 ("the route takes list[dict], AccountEntry is unused") already probes negative, string, NaN, Infinity, `1e400`, missing-account, non-dict and null-account bodies against the live route. Whichever option you choose, that script's comment and expectations need updating with 27B.
- **Not fixed, related to 27B:** `AccountEntry.subtype` allows 200 characters and `account` allows 500. The TB upload allows cells up to 100,000 characters, so a file with a longer subtype or name would also fail the model as written. I didn't test this with real data; listed only.
- **Environment:** `backend/_pytest_tmp/` (git-ignored, from an earlier session) breaks two AST-scan tests in `test_sprint_986_no_sync_db_in_async.py` on this machine. Deleting the folder should clear them. I didn't delete it because this run didn't create it.
