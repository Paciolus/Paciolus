STATUS: done

# Order 25 · 27 · Two input checks

- **Prompt file:** `prompts/25-p27-two-input-checks.txt`
- **Branch:** `prelaunch-queue`. The working tree was clean at the start of both sessions. The branch has no copy on origin. At the first start it was 62 commits ahead of `origin/main` (the earlier pre-launch orders 2–24, unpushed as expected; the newest was `0b761fb3 fix: records — pre-launch order 24 …`).
- **Two sessions.**
  - **Session 1 (2026-12-23):** 27A was finished. 27B stopped at the prompt's "before changing" check and the report was committed at `needs-owner` (`7be17d2d`).
  - **Session 2 (2026-12-24):** resumed with the owner's answer, option A. By then other orders had landed on the branch (orders 26, 33–37, 39 and the owner-decision commit `ee5b7e85`), as expected.
- **HEAD before:** `0b761fb3` (session 1); `ee5b7e85` (session 2)
- **HEAD after:** the records commit that adds this report, on top of `6e7dabc7`
- **Commits made:**
  - `e581772e` Sprint 1027: the exchange-rate upload reads at most the rate ceiling plus one row (pre-launch order 25, 27A)
  - `7be17d2d` fix: records — pre-launch order 25 stopped for the owner at 27B (the earlier version of this report)
  - `6e7dabc7` Sprint 1070: the multi-period endpoints validate every account entry (pre-launch order 25, 27B)
  - the records commit (`fix: records — pre-launch order 25 …`): this report, the todo entry and a lesson

## FINISH WITH

| Item | Outcome | Files changed | Tests added | OpenAPI difference | Needs your decision |
| --- | --- | --- | --- | --- | --- |
| 27A: the exchange-rate upload skips the shared parse limits | fixed (Sprint 1027, `e581772e`) | `backend/routes/currency.py`, `tasks/todo.md` | `backend/tests/test_rate_table_bounded_read.py` (5) | none (request and response models unchanged) | no |
| 27B: the multi-period endpoints never apply their account model | fixed (Sprint 1070, `6e7dabc7`), with your decision of 2026-12-24 (option A) | `backend/routes/multi_period.py`, `backend/tests/qa/multi_period/drive.py` (the section 8 label), `scripts/openapi-snapshot.json`, `tasks/todo.md` | `backend/tests/test_multi_period_account_model.py` (92) | see "27B: OpenAPI difference" below | no (decided). Two items are listed for you below; neither blocks |

### 27A: what was found and what changed

The finding was accurate. `upload_rate_table` read the whole file (`pd.read_csv` / `pd.read_excel` with no row limit) and ran `df.to_dict(orient="records")` on every row. Only after that did `parse_rate_table` refuse a table over `MAX_RATE_TABLE_ROWS` (10,000). Failing tests before the fix: a 300,000-row CSV was read to all 300,000 rows; a 10,500-row workbook to 10,500; and the read held no parse slot.

Two parts of the finding were already handled before this order:
- **Shared upload checks.** The route already called `validate_file_size`: headers, the 100 MB limit, the empty-file check, file signatures, text sniffing, and the ZIP/XML bomb scan.
- **Admission.** `/audit/currency-rates` is in `HEAVY_UPLOAD_PATHS` (Sprint 1013), so it already holds a heavy admission slot from before its body is read.

The change (`routes/currency.py`):
- A new `_read_rate_rows` asks pandas for at most `MAX_RATE_TABLE_ROWS + 1` rows (`nrows=` on both the CSV and the workbook read). It refuses a longer table before any row becomes a dictionary, with `"Rate table exceeds maximum of 10,000 rows. Please split it into smaller tables."`.
- `_parse_rate_upload` runs the read and `parse_rate_table` inside `parse_concurrency.parse_slot()`, as `parse_uploaded_file_by_format` does for every other upload.
- Unchanged: the 10,000 ceiling (the engine keeps its own check), the formats (.xlsx/.xls as workbooks, anything else as CSV), the sheet choice, every validation message for a well-formed table, and the stored table's lifetime.
- One message changed: the over-ceiling refusal no longer ends "(got N)", because the full count is never read.

I chose not to route the upload through `parse_uploaded_file_by_format`. That would have changed the formats (TSV/ODS/OFX/PDF dispatch), the sheet choice (active sheet instead of first), the encoding fallback and the empty-table message.

### 27B: the check before changing, the decision, and the change

**Check before changing (session 1).** I uploaded real trial balances through `POST /audit/trial-balance` and built each body exactly as `useMultiPeriodComparison.extractAccounts` does; all three flows send that same output. Three bodies failed the model as it was written then (`debit`/`credit` `ge=0`, `account` `min_length=1`):

| Trial balance | Body the frontend sends | Old `AccountEntry` | `AccountEntry` now |
| --- | --- | --- | --- |
| Plain, with subtypes | `{"account":"Cash","debit":1000.0,"credit":0,"type":"asset","subtype":"Asset"}` … | passes | accepted |
| A negative Debit cell (`-500`) | `{"account":"Accumulated Depreciation","debit":-500.0,…}` | refused | accepted |
| A parenthesised credit (`(200)`) | `{"account":"Refunds","debit":0,"credit":-200.0,…}` | refused | accepted |
| A blank name cell | the row is dropped from `all_accounts` | passes | accepted |
| A name of spaces only | `{"account":"","debit":50.0,…}` | refused | accepted |

**Your decision (2026-12-24, option A):**
- Signed debit and credit; non-finite numbers still refused.
- Null, missing and malformed entries and non-numeric amounts refused.
- An empty account name accepted.
- The trial-balance question about names of spaces only stays listed and unchanged.

**The change (`routes/multi_period.py`):**
- `AccountEntry`:
  - `account`: required, a string (not null, not a number), at most 500 characters; `""` is accepted.
  - `debit` / `credit`: required; `strict=True`, so only JSON numbers count (no strings, no booleans); `allow_inf_nan=False`, so `NaN`, `Infinity`, `-Infinity` and `1e400`, which Python's JSON reader turns into infinity, are refused; signed.
  - `type`: a string, default `"unknown"`.
  - `subtype`: an optional string of at most 200 characters.
  - Extra keys are ignored, as before.
- `ComparePeriodAccountsRequest`, `ThreeWayComparisonRequest` and `MovementExportRequest` now take `list[AccountEntry]` (budget: `Optional[list[AccountEntry]]`).
- `_engine_accounts` turns the validated entries into the dictionaries the engines read (`model_dump()`), at each of the six engine calls. The engines are unchanged.
- Monetary representation is unchanged: JSON numbers in, floats in the dictionaries, `safe_decimal` in the engine. An integer amount now arrives as `1000.0` instead of `1000`; the engine reads both as the same Decimal value.
- History went into a code comment and the docstring is one line, because the docstring becomes the public schema description.

**Refusal message.** Every bad case is a 422 with the app's single validation message, "The request could not be processed. Please check your input." That comes from the global `RequestValidationError` handler in `main.py`, which deliberately names no field and echoes no submitted value (Sprints 872/879). I kept that convention instead of adding per-field messages for these three routes. The frontend never sends these shapes; they only reach the API from a hand-made request.

**Does the account list have a size bound today?** No, and this order did not add one. The lists have no `max_length`; the only bound is `MaxBodySizeMiddleware`'s request body limit, `MAX_REQUEST_BODY_BYTES` = 110 MB. The two comparison routes hold a heavy admission slot (`HEAVY_COMPARISON_PATHS`), and `/export/csv/movements` matches the `^/export/` heavy pattern. That limits how many comparisons run at once, not how large each list can be.

### 27B: OpenAPI difference

Regenerated with `scripts/generate_openapi_snapshot.py`; `scripts/check_openapi_drift.py` reports no drift. `scripts/generate_response_required_keys.py` (the only generated frontend type file) produced no content change, so `frontend/src/types/generated/responseRequiredKeys.ts` is not in the commit. In `scripts/openapi-snapshot.json` (+50 / −16):

- **Added:** schema `AccountEntry`:
  - `description`: "One trial-balance account. Debit and credit are finite JSON numbers and may be negative."
  - properties: `account` (string, maxLength 500), `debit` (number), `credit` (number), `type` (string, default "unknown"), `subtype` (string maxLength 200, or null)
  - `required`: `account`, `debit`, `credit`
- **Changed:** eight account lists, from `items: {"type": "object", "additionalProperties": true}` to `items: {"$ref": "#/components/schemas/AccountEntry"}`:
  - `ComparePeriodAccountsRequest.prior_accounts` and `.current_accounts`
  - `ThreeWayComparisonRequest.prior_accounts`, `.current_accounts` and `.budget_accounts`
  - `MovementExportRequest.prior_accounts`, `.current_accounts` and `.budget_accounts` (the last inside its `anyOf` with null)
- `strict` and `allow_inf_nan` don't appear in OpenAPI; they are enforced at validation only.

## Tests run

All backend runs used `-n 2` and their own `--basetemp`, one suite at a time.

- **27A**
  - `tests/test_rate_table_bounded_read.py` before the fix: 3 failed (300,000 and 10,500 rows read; no parse slot), 2 passed.
  - After: that file plus `test_currency_routes.py`, `test_currency_engine.py`, `test_input_templates.py`, `test_xls_reader.py`, `test_sprint_986_no_sync_db_in_async.py`, `test_parse_concurrency.py` and `test_sprint_821_concurrency_guards.py`: **363 passed, 2 failed**. The 2 failures are not caused by this order; they fail identically with the change stashed (see "For the owner to read").
- **27B**
  - `tests/test_multi_period_account_model.py` before the change: **58 failed, 34 passed**. The non-object entries and a non-list were already refused by `list[dict]`; the frontend bodies were already accepted.
  - After: **92 passed**.
  - Every test file that posts to or imports the three routes (13 files: `test_compare_periods_api.py`, `test_multi_period_api.py`, `test_multi_period_expectation_wiring.py`, `test_rate_limit_coverage.py`, `test_rate_limit_enforcement.py`, `test_sprint_879_expectation_capture.py`, `test_sprint1013_heavy_admission.py`, `test_sprint819_route_snapshots.py`, `test_sprint886_multi_period_detail.py`, `test_sprint887_multi_period_summary.py`, `test_three_way_comparison.py`, `test_variance_basis_contract.py`, the new file) plus `test_api_contracts.py`: **326 passed, 0 failed**.
- **Frontend:** `npx jest src/__tests__/useMultiPeriodComparison.test.ts --maxWorkers=2`: 11 passed. No frontend file changed, so I didn't run a full build or the whole suite.
- **Lint and types:** `ruff check` and `ruff format --check` clean on every changed Python file (and the pre-commit hook ran both). `mypy routes/currency.py`: no errors in the file. `mypy routes/multi_period.py`: 2 errors at the `propose_expectation_actuals` calls, on lines this order didn't touch; the same 2 appear with the change stashed.

## Needs the owner

Nothing. 27B's decision was supplied on 2026-12-24 (option A).

## For the owner to read

- **Still listed, unchanged as you asked:** a trial-balance row whose account name is only spaces becomes an account named `""` (a truly blank cell is dropped). The comparison now accepts that entry, as it did before this order.
- **Kept bounds that could refuse a file the TB tool accepts:** `account` is limited to 500 characters and `subtype` to 200, while the TB upload allows cells up to 100,000 characters. A trial balance with a longer name or subtype would now get a 422 from the comparison. I kept the bounds because they were in the model and option A didn't change them. If you want "no comparison that works today breaks" to cover this edge too, raise or drop them.
- **Strings are refused even when numeric:** `"100"` as an amount is now a 422. The frontend always sends JSON numbers (`acct.debit || 0` on numbers from the TB response), so this affects only hand-made requests.
- **Not fixed, related to 27A:** the rate-table route doesn't apply `_validate_and_convert_df`'s column-count (1,000) and cell-length (100,000) checks. With at most 10,001 rows and the 100 MB file limit the exposure is small.
- **QA driver:** `backend/tests/qa/multi_period/drive.py` section 8's label now says what the route does (`negative_debit` and `empty_lists` get 200; the rest 422). The script is a manual driver and wasn't run.
- **Environment:** `backend/_pytest_tmp/` (git-ignored, left by an earlier session's pytest run) holds copies of `shared/entitlements.py` that don't parse. That breaks two AST-scan tests in `test_sprint_986_no_sync_db_in_async.py` (`test_no_async_function_does_session_work_in_its_own_body`, `test_allowlist_entries_still_exist`) on this machine. Deleting the folder should clear them. I didn't delete it because these runs didn't create it.
