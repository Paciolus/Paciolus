STATUS: done

1. **Order 18 · Prompt 12 · Memory admission through the whole request** (`prompts/18-p12-memory-admission-through-the-whole-request.txt`). Run 2026-12-23, unattended.
   - Branch: `prelaunch-queue`. HEAD before: `a86eb858`. The working tree was clean at the start. The branch has no upstream on origin (it has never been pushed), so "matches origin" doesn't apply. Before this run the branch was 40 commits ahead of `origin/main`: orders 2–12 and 14–17 with their records commits, `e3ef639c` to `a86eb858` (`git log origin/main..a86eb858`).
   - Gates: Needs first: blank. After: blank.
   - Commits I made:
     - `07a396e1` Sprint 1013: one heavy analysis or export per worker, admitted before the upload is read and held until the response is sent; the rest get 503 + Retry-After at once and the browser retries
     - The records commit that adds this report and the todo SHA (`fix: records — pre-launch order 18 …`). HEAD after is that commit.

   **Confirmed before changing anything.** The code matched the review:
   - `parse_uploaded_file_by_format` (`shared/upload_pipeline.py`) and the two TB entry points in `audit/pipeline.py` carried `@limit_parse_concurrency`. The slot was a `threading.BoundedSemaphore(2)` per process, acquired inside the worker thread with a 60-second blocking wait, so a waiting request occupied a default-executor thread.
   - The slot was released when the parse returned, before `run_engine`, `to_dict()`, response validation and encoding. Examples: `shared/testing_route.py` `_process_and_record`, and the multi-file routes (`three_way_match.py`, `bank_reconciliation.py`, `ar_aging.py`, `audit_flux.py`), whose parses each took and released the slot separately.
   - `validate_file_size` copied the already-buffered multipart part into a `bytearray` in 1 MB chunks and then into `bytes`.
   - FastAPI reads the multipart body before any dependency runs, so the only place to admit "before the multipart body is parsed" is an ASGI middleware.

   **What changed:**
   - **Admission (items 1–6).** `backend/shared/heavy_admission.py` adds `HeavyAdmissionMiddleware`, registered in `main.py` just outside `ExactNumberMiddleware`. That puts it inside CORS, rate limiting, the body-size limit, CSRF and impersonation, so a request those refuse never takes the slot.
     - For a heavy POST it takes the slot with a non-blocking check before any body byte is read, then holds it through the multipart read, parse, engine, response validation and encoding, and the send. It releases in a `finally`, so success, error, client disconnect and cancellation all release.
     - The limit is `HEAVY_ADMISSION_LIMIT`, default 1. The Retry-After value is `HEAVY_ADMISSION_RETRY_AFTER_SECONDS`, default 10. Both are documented in `docs/ops/ENVIRONMENT_VARIABLES.md`.
     - The declared `Content-Length` is recorded with the slot. When a request doesn't declare one, `MAX_REQUEST_BODY_BYTES` (110 MiB) is assumed. With one operation per worker the limit counts operations; see Needs the owner / For the owner 3.
   - **Refusal.** The body is read and discarded chunk by chunk without waiting for a slot. Then the response is 503, code `SERVER_BUSY`, header `Retry-After: 10`, with `retry_after: 10` and the plain message in the body. The request never reaches the route, so there is no tool-access or quota check, no upload allowance consumed, no activity or run row, and no TB dedup reservation.
     - Why the body is read first: uvicorn stops delivering the body once a response is complete, and closes the connection on its keep-alive timer even if the client is still uploading. A browser can report that as a network error instead of the 503. I checked uvicorn's `httptools_impl` before choosing this.
   - **Memory return.** When the last admission slot in a process is released, `release_memory()` (`gc.collect` + `malloc_trim`) runs in the default executor. By then the response has been sent and the request's large objects are unreachable.
     - While a request holds an admission slot, `parse_slot` skips its own release, which used to run while the engine still held the parsed rows. This uses a `ContextVar` (`parse_concurrency.admission_held`), and `asyncio.to_thread` carries it into the worker thread.
     - Outside an admitted request the parse slot behaves exactly as before. Its settings are unchanged. `MALLOC_ARENA_MAX`, the in-memory multipart setting (`MultiPartParser.spool_max_size`) and the worker count are untouched.
   - **Item 7.** `validate_file_size` refuses on `UploadFile.size` when the parser knows it. It then does one bounded read (`MAX_FILE_SIZE_BYTES + 1`) straight into `bytes`, so the `bytearray` and the second `bytes` copy are gone. Peak for one upload drops from roughly 3× the file to 2× (the parser's buffer plus the bytes). The TB route already read with one `file.read()`.
   - **Item 8, browser.**
     - New `frontend/src/utils/serverBusy.ts`.
     - `uploadFetch`, used by every file upload (testing tools, TB, preflight, sampling, batch), waits the stated delay on a `SERVER_BUSY` 503 and sends the same `FormData` again, so the selected file is reused. It does this up to 30 times, each wait at most 60 s.
     - `apiDownload`, used by every export, does the same with the same body.
     - Before each wait, a window event makes the toast provider show "Server busy". The tool stays in its loading state throughout.
     - If the server stays busy through every retry, the user sees the server's message, not "Our server encountered an issue".
     - `Retry-After` is added to CORS `expose_headers`. Cross-origin, the browser can't read it otherwise, which is why the body also carries `retry_after`.
   - **Runbook.** `docs/runbooks/memory-pressure.md` 4c now says to confirm `HEAVY_ADMISSION_LIMIT` is 1.

2. **FINISH WITH**

**Endpoints**

| Endpoint | Covered | Why |
| --- | --- | --- |
| `POST /audit/trial-balance` | Yes | Whole file read and parsed, classification + anomaly rules |
| `POST /audit/inspect-workbook` | Yes | Reads the whole workbook (up to 100 MB) into memory |
| `POST /audit/preflight` | Yes | Parses the whole file |
| `POST /audit/preview-pdf` | Yes | Reads and parses a PDF up to 100 MB |
| `POST /audit/population-profile`, `/audit/expense-category-analytics`, `/audit/accrual-completeness` | Yes | Parse the whole file, run an engine |
| `POST /audit/journal-entries`, `/audit/journal-entries/sample`, `/audit/journal-entries/sample/preview` | Yes | Parse + engine (the review's measured case is this family) |
| `POST /audit/ap-payments`, `/audit/payroll-testing`, `/audit/revenue-testing`, `/audit/fixed-assets`, `/audit/inventory-testing` | Yes | Parse + engine + large flagged-entry response (the 1,189 MiB AP case) |
| `POST /audit/sampling/design`, `/audit/sampling/evaluate` | Yes | Parse the whole population file |
| `POST /audit/currency-rates` | Yes | Parses an uploaded rate file up to 100 MB |
| `POST /audit/ar-aging` | Yes | Multi-file (TB + optional sub-ledger) |
| `POST /audit/bank-reconciliation` | Yes | Multi-file (bank + ledger) |
| `POST /audit/three-way-match` | Yes | Multi-file (PO + invoice + receipt) |
| `POST /audit/flux` | Yes | Multi-file (current + prior TB) |
| `POST /audit/compare`, `/audit/compare-periods`, `/audit/compare-three-way` | Yes | Multi-period comparisons: two or three TBs posted as JSON |
| `POST /export/*` (every memo, report, CSV, Excel, financial statements, lead sheets) | Yes | PDF/CSV/workbook generation from a posted result |
| `POST /audit/*/export.csv\|.pdf\|.xlsx`, `POST /audit/sod/analyze.csv` | Yes | Export generation for the JSON tools |
| `POST /engagements/{id}/export/*` (package ZIP, anomaly summary, schedules, convergence CSV) | Yes | Export generation; the package renders several memos |
| `/auth/*`, `/health*`, `/settings/*`, every GET | No | Light; never wait on the limit (tested) |
| `POST /branding/logo` | No | A logo image, capped far below the file limit |
| JSON analysis tools: `/audit/sod/analyze`, `/audit/book-to-tax`, `/audit/cash-flow-projector`, `/audit/form-1099`, `/audit/intercompany-elimination`, `/audit/w2-reconciliation`, `/audit/depreciation`, `/audit/lease-accounting`, `/audit/loan-amortization`, `/audit/account-risk-heatmap`, `/audit/currency-rate`, `/composite-risk/profile`, `/benchmarks/compare`, `/diagnostics/summary`, `/settings/materiality/preview` | No | Outside the prompt's list (uploads, multi-file, multi-period, exports). Their input is typed or small JSON, not a file. Adding one is one line in `HEAVY_UPLOAD_PATHS` (see For the owner 4) |
| `POST /export-sharing/create`, `POST /export-sharing/{token}/download` | No | No generation: create stores bytes the browser already has, download serves stored bytes. Create does hold a base64 body (see For the owner 4) |
| `POST /upload/bulk` | No | Returns 501 (bulk upload unavailable) |

Two tests keep this table honest. `test_every_file_upload_route_is_covered` walks every route that takes an `UploadFile` (only `/branding/logo` is exempt), and `test_every_export_generation_route_is_covered` walks every POST export route. A new upload or export route outside the limit fails CI.

**Files changed**
- Backend: `backend/shared/heavy_admission.py` (new), `backend/main.py` (middleware + CORS `Retry-After`), `backend/shared/parse_concurrency.py` (`admission_held`, deferred release), `backend/shared/upload_pipeline.py` (bounded read).
- Frontend: `frontend/src/utils/serverBusy.ts` (new), `frontend/src/utils/uploadTransport.ts`, `frontend/src/utils/downloadAdapter.ts`, `frontend/src/utils/uploadErrors.ts`, `frontend/src/contexts/ToastContext.tsx`.
- Docs: `docs/ops/ENVIRONMENT_VARIABLES.md`, `docs/runbooks/memory-pressure.md`, `tasks/todo.md`.

**Tests added**
- `backend/tests/test_sprint1013_heavy_admission.py` (32 tests):
  - A second heavy request while the first is building its response gets 503 + `Retry-After: 10` + the message in under 2 s, then succeeds afterwards.
  - The upload-allowance counter (`uploads_used_this_period`), the quota-check call count and the activity rows are unchanged by the refusal, and the two admitted runs count 2.
  - Health checks (`/health/live`, `/health`) answer in under 2 s while a heavy request holds the slot.
  - The slot is released after an engine exception, after a client disconnect mid-upload and after a cancelled request.
  - An export is refused while an analysis runs.
  - A refused request never reaches the app; its body is read and discarded; a client that leaves gets no answer.
  - The light-endpoint list, the setting (default 1, bad values fall back), and the route-coverage walks above.
  - Memory is released after the response, not after the parse, and the parse slot still releases on its own outside an admitted request.
- `frontend/src/__tests__/serverBusyRetry.test.tsx` (7 tests):
  - `useAuditUpload` stays loading through a busy answer and then succeeds; the retried request carries the same `File`, so the file isn't chosen again.
  - `uploadFetch` waits the stated 3 s and resends the same `FormData`; a non-busy 503 isn't retried; it gives up after 30 retries with the server's message.
  - `apiDownload` retries a busy export.
  - The toast shows; the delay is read from the body, then the header, within bounds.

**What the user sees when the server is busy**
- Toast, while the browser waits and retries. Title: `Server busy`. Text: `The server is finishing another large analysis. Trying again in 10 seconds. You don't need to do anything.` (the number is the server's delay).
- From the API: `The server is finishing another large analysis. Please try again in 10 seconds.` The user sees this text only if the server is still busy after all 30 retries (about 5 minutes).

**Needs your decision.** None of these stopped the work.
- (a) Immediate 503 vs a short wait: see below. **Recommendation: a 5-second wait.**
- (b) A refused upload is sent in full before it's refused (the reason is above). For a 100 MB file on a slow link, the user uploads twice. A short wait (a) would avoid most of those. **Recommendation:** decide together with (a).
- (c) Whether any JSON analysis tool should join the limit (For the owner 4). **Recommendation:** not now. Revisit if order 19's load test shows one of them using a lot of memory.

**Busy worker while the other worker is idle.** Not measured: this machine is Windows, without Gunicorn or Docker. Order 19's load test runs 2 Gunicorn workers in a 2 GB container and can count it directly. Reasoning:
- Each Gunicorn worker accepts connections from the shared socket on its own event loop. The worker running a heavy request keeps its loop free (the work is in a thread), so it still accepts new connections. Nothing steers a heavy request to the idle worker.
- With an even split, a new heavy request arriving while exactly one worker is busy lands on the busy worker about **half the time** and is refused, while the other worker sits idle.
- The busy worker's engine thread holds the GIL much of the time, which slows its loop and probably tilts new connections toward the idle worker, so the real share is likely under half.
- Keep-alive works the other way. A browser, or Render's proxy, reusing a connection to the busy worker sends the retry straight back to it.
- Each retry is a fresh chance, so a user who hits this waits one Retry-After (10 s) about half the time, two about a quarter of the time, and so on.

**Would a wait of a few seconds serve users better than an immediate 503?** For most users, yes. A short wait (I'd use 5 s) made before the body is read holds no memory and no thread: the upload simply pauses. It helps whenever the running analysis finishes within the wait. Real trial balances are a few thousand rows and finish in seconds, so that's most of the time. It also avoids the refused upload being sent twice (b). It can't help with the case above, because a wait on the busy worker doesn't move the request to the idle one, and against a 60–90 s large analysis it only adds 5 s before the same 503. I kept the immediate 503 because the prompt asks for it. The wait would be a few lines in `HeavyAdmissionMiddleware` (poll for a free slot before refusing).

3. **Tests run**
   - Named existing tests before the change (`test_parse_concurrency.py`, `test_sprint974_tb_size_cap.py`, `test_sprint_890_event_loop_probes.py`, `test_sprint_790_upload_metering.py`, `test_preflight_cache_binding.py`): 88 passed. After: all pass in the full run.
   - New backend tests: 32 passed.
   - **Full backend suite** (`pytest -n 6`): **15,606 passed, 3 failed, 9 skipped**. The 3 failures are the local-environment ones every earlier order recorded: `test_sprint_879_xlsx_no_disk::test_no_production_code_saves_a_workbook_another_way` and `test_sprint_986_no_sync_db_in_async` ×2. Both scans stop on a `SyntaxError` in fixture copies under the stale, git-ignored `backend/_pytest_tmp/` (April 2026). Because that scan stops early, I ran the async-session check on my changed files directly: no findings in `heavy_admission.py`, `upload_pipeline.py` or `parse_concurrency.py`. Its `main.py` finding is the existing `lifespan` startup cleanup, which this change doesn't touch.
   - An earlier full run (with `-x`) caught 2 regressions from my first version of item 7: tests whose mocked `UploadFile.size` is a `MagicMock`. Fixed with an `isinstance` guard. `test_pdf_upload_integration.py` + `test_injection_regression.py`: 76 passed.
   - `ruff check`, `ruff format`: clean. `mypy` on the changed backend modules: no errors in them.
   - Frontend: `npm test`: **279 suites, 2,690 tests passed**. `npm run build`: passed. `eslint` on the changed files: clean after `--fix` of import order. `tsc --noEmit`: clean.
   - The pre-commit hook re-ran the frontend tests and lint-staged: passed.

## Needs the owner

Nothing. The work is finished. The choices under FINISH WITH (a)–(c) are open decisions with recommendations; none stopped the work.

## For the owner to read

1. **Order 19's load test will now see 503s.** `scripts/load_test_parallel_uploads.py` sends parallel uploads and passes only `UPLOAD_PARSE_CONCURRENCY` into the server's environment. With `HEAVY_ADMISSION_LIMIT=1`, parallel uploads beyond one per worker are refused at once instead of queuing. That is the intended behavior, but the load test should count 503s as refusals, not failures. It should also record how often a request is refused while the other worker is idle (the question above). I didn't change the script; order 19 owns it.
2. **Batch upload runs 3 at a time.** `contexts/BatchUploadContext.tsx` uploads 3 TBs concurrently, so with 2 workers × 1 slot the third is refused and retried (with a "Server busy" toast) every time. It works, but 2 at a time would avoid the noise. Left alone (smallest change).
3. **Content-Length and the limit.** The prompt says to admit "using the declared Content-Length … and a conservative allowance when it isn't". I record the declared size, or 110 MiB when it's absent, with each slot and in the refusal log line. The limit counts operations, because the prompt also fixes it at one operation per worker. Weighting by size would only matter with a limit above 1, and it would need a per-tool memory model that order 19 can provide.
4. **Not covered, noticed:**
   - The JSON analysis tools (table above) can receive a JSON body up to 110 MiB. FastAPI parses it fully before the route runs, so a very large body would use memory outside the limit.
   - `POST /export-sharing/create` decodes a base64 export up to the body limit in memory.
   - Neither is a file upload in the prompt's sense. Each is one line to add to the limit if order 19 shows it matters.
5. **Authentication is checked after admission.** FastAPI resolves the user dependency only after reading the body, so a signed-out request that passes CSRF and the body-size limit takes the slot while its body arrives, then gets 401. Before this change, such a request already used the same memory; now it can also make a signed-in user wait 10 s. A presence check for the access cookie in the middleware would close it. Not done (smallest change).
6. **Cancellation and worker threads.** If a request is cancelled while its engine runs in a worker thread (BaseHTTPMiddleware can cancel on client disconnect), the slot is released as the prompt requires, but Python can't stop the thread. The engine keeps running and holding its memory until it finishes, while a new heavy request may be admitted. Rare (a client disconnecting mid-analysis); worth knowing when reading order 19's numbers.
7. **The parse slot is now mostly inert.** Every caller of the guarded parse functions is a covered endpoint, so with one admission per worker the parse slot (2 per process, 60 s wait) never waits. I kept it as the prompt's KEEP section implies, and as a backstop if `HEAVY_ADMISSION_LIMIT` is raised. Order 30 (unused code) can decide whether to retire it.
8. **The multipart part is still in memory after `validate_file_size` reads it.** The upload is held twice until Starlette closes the file at the end of the request: the parser's buffer and the `bytes`. Closing the `UploadFile` right after the read would free one copy. Not done, because some routes read `file` attributes afterwards and the prompt asked for the smallest change.
9. **Local environment:** the ignored `backend/_pytest_tmp/` still makes three static-scan tests fail locally. Deleting it would make the local full suite green.
