STATUS: done

1. **Order 16 · Prompt 23 · Large responses built off the event loop** (`prompts/16-p23-large-responses-built-off-the-event-loop.txt`). Run 2026-12-23, unattended.
   - Branch: `prelaunch-queue`. HEAD before: `65f6b1dc`. The working tree was clean at the start. The branch has no upstream on origin (it has never been pushed), so "matches origin" doesn't apply. Before this run it was 34 commits ahead of `origin/main`: order 1's PR is merged; orders 2–12, 14 and 15 with their records commits, `e3ef639c` to `65f6b1dc`, are not pushed (see `git log origin/main..65f6b1dc`).
   - Gates: Needs first and After are both blank.
   - Commits I made:
     - `87d82057` Sprint 1009: large analysis responses are validated and encoded in the worker thread, byte for byte as before
     - The next commit adds this report, ticks the queue row in `tasks/todo.md` and adds a lessons entry (a `fix:` records commit). HEAD after is that commit (see `git log -1`).

   **The code matched the description, and the stall reproduced.** The analysis ran in `asyncio.to_thread`. The route then returned a dict, and FastAPI validated it against the response model, dumped it to JSON-ready Python data (`dump_python(mode="json")`) and called `json.dumps` (`DecimalJSONResponse.render`), all on the event loop. `ExactNumberMiddleware` then rewrote the markers, also on the loop. I confirmed that `DecimalJSONResponse.render` is the path these routes take (FastAPI 0.168's direct-to-bytes path isn't used, because the app sets a default response class). At 50,000 rows the loop stopped for 2.1–3.7 s, starting within 10 ms of the engine returning (table below). One correction to the review: gzip was not part of the stall. Starlette 1.10's `GZipMiddleware` already compresses bodies over 128 KiB in a thread.

   **What changed.** There is a new shared builder, `shared/json_response_builder.prebuilt_json_response(model, produce_content)`, called inside the worker thread:
   - It calls `produce_content()` (the dict the route used to return) and validates it exactly as FastAPI does (`TypeAdapter.validate_python(..., from_attributes=True)`). A failure raises FastAPI's `ResponseValidationError`, which is still a 500. The dict's only reference goes away once validation finishes, before the body is written.
   - It writes the validated model straight to bytes with Pydantic's `dump_json`, with no second full Python copy. **Where this isn't compatible:** `dump_json` writes some floats differently from `json.dumps`. Below 1e-4 it writes `0.00001` where `json.dumps` writes `1e-05`, and its exponents aren't padded (`1e-7` against `1e-07`). I fuzzed 2.5 million floats: every float written differently contains `<digit>e-` or `0.0000`. If the body contains either sequence anywhere, the builder encodes it the old way instead (`encode_json_content`, which `DecimalJSONResponse.render` now also calls, so both paths share one encoder). None of the 54 captured responses needed that fallback.
   - It restores the exact-number markers there, so the middleware finds none and passes the body through.
   - Encoding errors (an amount above the supported limit, invalid UTF-8) used to surface after the route returned, as a 500. They're now raised as `ResponseBuildError`, which isn't a `ValueError`, so the routes' `except ValueError` blocks can't turn them into 400s.
   - Item 3: in all three routes, the parsed rows (and in three-way match the parsed documents) are deleted after the engine runs, and the engine's result objects are deleted after `to_dict()`, all before the response is built.

   **Byte equality.** Before the change I captured raw responses through the real app (fresh SQLite, verified user) for 27 cases. That's 8 endpoints × 3 fixtures (40 and 600 rows with amounts above 2^53 cents, plus 3,000 rows), plus three form-field variants (bank materiality, three-way-match tolerance and fuzzy off, JE column mapping), each with gzip and identity encoding. **After: 54 of 54 identical in body bytes, status and every header**, including content-length and the gzip `Vary`/`Content-Encoding`. The compressed bytes matched too. A field-by-field comparison with numbers decoded as exact `Decimal` found no difference, so the exact-number markers, number text, key order and omitted fields are all unchanged. At 50,000 rows the old and new bodies have identical lengths on all four measured endpoints. There was no difference to show you.

2. **FINISH WITH**

| Endpoint | Changed or left | Serialization time (engine end → body), 50,000 rows | Peak memory during serialization (traced) | Process RSS peak after the engine | Longest event-loop gap (10 ms ticker) | Longest gap between `GET /health/live` polls (every 250 ms) |
| --- | --- | --- | --- | --- | --- | --- |
| `POST /audit/three-way-match` | **Changed** | 3.89 → 3.22 s | 514 → 342 MiB | 784 → 722 MiB | **3.71 → 0.84 s** | 3.71 → 1.15 s |
| `POST /audit/bank-reconciliation` | **Changed** | 2.58 → 1.78 s | 291 → 155 MiB | 438 → 426 MiB | **2.10 → 0.42 s** | 2.11 → 0.73 s |
| `POST /audit/journal-entries` | **Changed** (shared testing route) | 3.96 → 2.89 s | 526 → 319 MiB | 677 → 625 MiB | **2.96 → 0.88 s** | 3.11 → 1.44 s |
| `POST /audit/ap-payments` | **Changed** (shared testing route) | 3.38 → 2.39 s | 545 → 254 MiB | 595 → 557 MiB | **2.36 → 0.69 s** | 2.66 → 1.46 s |
| `POST /audit/payroll-testing`, `/audit/revenue-testing`, `/audit/fixed-assets`, `/audit/inventory-testing` | **Changed** (shared testing route) | not measured at 50,000 (the prompt asks for four endpoints) | — | — | — | — |
| `POST /audit/ar-aging` | Left | — | — | — | — | — |
| `POST /audit/trial-balance` | Left | — | — | — | — | — |
| `POST /audit/compare-periods`, `/audit/compare-three-way`, `/audit/compare` | Left | — | — | — | — | — |
| `POST /audit/flux` | Left | — | — | — | — | — |
| `POST /audit/sampling/design`, `/audit/sampling/evaluate`, `/audit/journal-entries/sample`, `/sample/preview` | Left | — | — | — | — | — |
| `POST /audit/preflight`, `/population-profile`, `/expense-category-analytics`, `/accrual-completeness` | Left | — | — | — | — | — |
| JSON-body tools: `/audit/sod/analyze`, `/w2-reconciliation`, `/form-1099`, `/intercompany-elimination`, `/book-to-tax`, `/cash-flow-projector`, `/depreciation`, `/lease-accounting`, `/account-risk-heatmap` | Left | — | — | — | — | — |

How these were measured:
- **Serialization time** runs from the engine function returning to the finished body, in the same process. Before is FastAPI's path (`to_dict`, validate, JSON-mode dump, `json.dumps`, marker rewrite). After is `to_dict` + `prebuilt_json_response`. Both include the run recording that sits in that span (testing route and bank rec).
- **Peak memory** is tracemalloc's peak of allocations from the engine's return onward. The RSS column is the process working set sampled every 20 ms in a separate, untraced run.
- **Event-loop gap** is the longest gap between ticks of a 10 ms `asyncio.sleep` loop while the request ran. The health-poll column is the longest gap between completed polls of a loop that polls, then sleeps 250 ms.
- Every endpoint ran once per configuration in a fresh process (16-core machine), on the generators in my scratch harness (`D:/Dev/_order16_scratch/`, outside the repo).

**Why the gap isn't zero.** The work now runs in the thread pool, but CPython's GIL still blocks the loop thread while one long native call holds it. For JE at 50,000 rows, the instrumented run showed the remaining stalls are the single Pydantic `validate_python` call (0.85 s) and freeing the validated model afterwards (0.77 s). Neither call yields the GIL. See "For the owner to read" 2.

**Files changed:**
- `backend/shared/json_response_builder.py` (new)
- `backend/main.py` (`DecimalJSONResponse.render` calls the shared encoder; `_DecimalEncoder` moved)
- `backend/shared/testing_route.py` (`run_single_file_testing` takes `response_model` and returns the prebuilt response; rows and result released; `result_extras` merged in the thread)
- the six testing routes (`ap_testing`, `payroll_testing`, `je_testing`, `revenue_testing`, `fixed_asset_testing`, `inventory_testing`: pass `response_model`, return `Response`)
- `backend/routes/three_way_match.py`, `backend/routes/bank_reconciliation.py`

The decorators' `response_model` values are unchanged. `scripts/check_openapi_drift.py` reports no drift, and regenerating the snapshot leaves the file unchanged.

**Tests added:** `backend/tests/test_sprint1009_prebuilt_responses.py` (25 tests):
- the builder against the old encoding (exact amounts above 2^53 cents, an excluded field, non-ASCII and control characters, 5 floats Pydantic writes differently, a string that looks like one, 300 random documents);
- validation errors and encoding errors;
- the content dict released before the body is written;
- 10 endpoint cases (all 8 endpoints, plus form variants for three-way match and bank rec), each compared byte for byte, with status and headers, against the same route with the builder swapped for the old path (the route hands its dict to FastAPI again), with gzip and identity;
- the exact digits of a three-way-match total;
- three event-loop probes (testing route, three-way match, bank rec).

I broke the code on purpose twice. With the float fallback switched off, 6 tests fail. With the testing route building the response on the loop instead of in the thread, the probe fails. Dropping `result_extras` is caught by the existing `test_sprint_836_saved_thresholds.py` (6 failures), not by the new file, because both sides of the endpoint comparison share the route.

Also changed: `backend/tests/test_sprint_814_upload_error_handling.py` calls `run_single_file_testing` directly and now passes the new `response_model` argument.

**Needs your decision:** one difference in an error path (For the owner to read 1). No work stopped.

3. **Tests**
   - New: `test_sprint1009_prebuilt_responses.py`: **25 passed**.
   - The five named in the prompt plus the new file: `test_sprint884_exact_amounts.py`, `test_api_contracts.py`, `test_sprint_890_response_required_keys.py`, `test_sprint_890_tb_wire_format.py`, `test_sprint_890_event_loop_probes.py`: **200 passed** in total.
   - Also: `test_sprint_836_saved_thresholds.py` **52 passed**; `test_sprint_814_upload_error_handling.py` **39 passed** (after the one-argument fix).
   - **Full backend suite** (`pytest -n 6`, separate `--basetemp`): **15,510 passed, 5 failed, 9 skipped**.
     - The 3 known failures earlier orders recorded, caused by the local git-ignored `backend/_pytest_tmp/`: `test_sprint_879_xlsx_no_disk::test_no_production_code_saves_a_workbook_another_way` and `test_sprint_986_no_sync_db_in_async` ×2.
     - `test_sprint_814…::test_testing_route_maps_arithmetic_error_to_400_at_warning`: the missing new argument, fixed and passing.
     - `test_alembic_models_parity::test_alembic_head_matches_base_metadata_foreign_keys`: it passed when re-run alone and with `-n 6` (5/5). The change touches no model or migration, so I treat it as a flake under the full parallel run.
   - OpenAPI: `scripts/check_openapi_drift.py`: no drift (224 paths, 504 schemas).
   - Lint: ruff check and format are clean (the commit hook ran both). mypy adds no errors in the changed files (I annotated `result_dict` so the testing route's return stays typed); the errors it still reports in those files are pre-existing import/annotation ones on unchanged lines.
   - Frontend (nothing changed there; run because CLAUDE.md requires it): `npm run build` passed; `npm test` **2,655 / 2,655** (276 suites).

## Needs the owner

Nothing stopped the work. One decision is listed below (For the owner to read 1); it doesn't block the next order.

## For the owner to read

**1. One remaining difference, in an error path (your decision).** If a response ever contained a float NaN or infinity, the old path refused it in `json.dumps` and the request was a 500. Pydantic's `dump_json` writes `null` instead. Keeping the 500 would mean setting `ser_json_inf_nan` on every response model (83 classes in `testing_response_schemas.py` alone, with no shared base), or walking the whole result in Python, which costs about as much as the saving. No fixture produces such a value, and the upload parsers reject non-finite numbers. My recommendation: accept `null`. If you'd rather keep the 500, a shared base class for the response schemas with `ser_json_inf_nan="constants"` and the builder's fallback extended to `NaN`/`Infinity` would restore it, as a separate small sprint.

**2. What's left of the stall, and the options.** The longest remaining gap at 50,000 rows is 0.4–0.9 s. That's the GIL held by one Pydantic validation call and by freeing the validated model. A thread can't avoid it. Options, from smallest to largest:
- (a) Validate in pieces (for example, each list of flagged entries separately) so the GIL can switch between pieces. Same checks, more code.
- (b) Skip re-validating dicts the engines build themselves. That changes "the existing Pydantic response validation", which the prompt asked me to keep.
- (c) Run the analysis and serialization in a process pool.
- (d) Free-threaded CPython, later.

My recommendation: decide after the order 19 load test, which will show whether a sub-second stall matters with two workers in 2 GB.

**3. Precision loss I noticed and left (out of scope; the response didn't change).** Several amount fields reach the response as floats, so an amount above 2^53 cents loses its last cent before serialization: AP entry `amount`, bank transaction `amount`, three-way-match document `total_amount` and variance values. With 90,071,992,547,409.93 in the input, they read …409.94, both before and after this change. The ExactMoney totals (for example `summary.total_po_amount`, `payroll_register_total`, revenue `total_revenue`) keep the exact digits. This belongs with the Sprint 884 exact-amount work, not this prompt.

**4. Endpoints left and why.** The prompt names the shared testing route, three-way match and bank rec. The others listed in the table follow the same "return a dict" pattern. AR aging is the closest candidate (dual file, a flag per invoice). Trial balance and the multi-period comparisons are per account, so they're smaller. The JSON-body tools are bounded by their request size. Each would need one `prebuilt_json_response` call. I'd do them only if the order 19 load test shows them stalling.

**5. Behavior notes.**
- **A response that fails validation** is still a 500 (FastAPI's `ResponseValidationError`, now raised in the worker thread). The run is recorded as successful first, as before.
- **The bank route** now records the run and builds the response in a single thread hop instead of two. The order of the work is unchanged.
- **Wall time.** The end-to-end request time didn't fall the way serialization time did. What remains after the engine is mostly gzip at level 9 (about 1 s for 53 MB, already in a thread), the test client decompressing, and the two GIL holds above.

**6. Local environment notes (not product issues).** `backend/_pytest_tmp/` still causes the 3 known full-suite failures (as in earlier reports). The capture and benchmark scripts are in `D:/Dev/_order16_scratch/` (outside the repo) if you want to re-run them.
