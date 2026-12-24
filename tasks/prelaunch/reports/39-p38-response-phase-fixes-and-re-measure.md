STATUS: done

1. **Order 39 · Prompt 38 · Response-phase fixes and re-measure** (`prompts/39-p38-response-phase-fixes-and-re-measure.txt`). Run 2026-12-24, unattended.
   - **Branch:** `prelaunch-queue`. **HEAD before:** `5e09d430`. **HEAD after:** the records commit that adds this report (`fix: records — pre-launch order 39 …`).
   - **Working tree at start:** clean.
   - **Origin:** the branch has no upstream (never pushed), so "matches origin" doesn't apply. At the start it was 86 commits ahead of `origin/main` (earlier pre-launch orders and their records commits, `git log origin/main..5e09d430`); it is now 94 ahead with this order's commits.
   - **Gates:** Needs first: empty. After 19: its report starts `STATUS: done`.
   - **Commits I made:**
     - `2f7877f1` Sprint 1044: a failed or cancelled analysis uses no upload (pre-launch order 39, 39A)
     - `434cf42d` Sprint 1045: the trial-balance response is built off the event loop (pre-launch order 39, 39B)
     - `6b5f7c89` Sprint 1046: large responses are encoded once (pre-launch order 39, 39C)
     - `532c218e` Sprint 1047: a worker recycle waits for in-flight work (pre-launch order 39, 39D). It also carries a two-line import-order fix to `scripts/loadtest/measure_encode.py` from 39C: the commit hook wouldn't accept a lint-only Sprint commit without `tasks/todo.md` staged.
     - `c9b3fcc9` Sprint 1048: long text cells measured (pre-launch order 39, 39E)
     - `8da70b19` Sprint 1049: the backend .dockerignore leaves local-only files out (pre-launch order 39, 39F)
     - `c35ef87f` Sprint 1045: TB loop test compares against the old path under the same load (pre-launch order 39, 39B). Test only. The first version used a fixed 0.25 s bound, and it failed once under the parallel full suite (see 3).
     - The records commit (this report and `tasks/todo.md`).
   - **39G was measured on `c35ef87f`.** Its backend image content is the same as `8da70b19`'s: the only later change is a test file, and tests are outside the image.

2. **FINISH WITH**

| Item | Outcome | Files changed | Tests added |
| --- | --- | --- | --- |
| 39A failed or cancelled run uses an upload | **fixed** | new `shared/metered_delivery.py`; `main.py` (middleware); `shared/testing_route.py` (single-file tools and the six JSON tools); `routes/audit_pipeline.py` (TB), `ar_aging.py`, `bank_reconciliation.py`, `three_way_match.py`, `sampling.py` (design), `je_testing.py` (JE sampling), `audit_flux.py`; four guard tests updated (`test_sprint_790_upload_metering`, `test_cors_outermost`, `test_promoted_tool_engagement_wiring`, `test_sprint_986_no_sync_db_in_async`) | `tests/test_sprint1044_metered_delivery.py` (14) |
| 39B TB response built on the event loop | **fixed** | `routes/audit_pipeline.py` | `tests/test_sprint1045_tb_prebuilt_response.py` (7) |
| 39C large responses encoded twice | **fixed** | `shared/json_response_builder.py`; new `scripts/loadtest/measure_encode.py` | `tests/test_sprint1046_single_encode.py` (14) |
| 39D worker recycle kills a long analysis | **fixed** | new `shared/gunicorn_worker.py`, `shared/uvicorn_shutdown.py`; `Dockerfile`; `docs/ops/ENVIRONMENT_VARIABLES.md`; `.env.example`; `docker-compose.yml`; `scripts/loadtest/run_loadtest.py` (`recycle` command) | `tests/test_sprint1047_gunicorn_recycle.py` (8), plus the harness reproduction |
| 39E very long text cells | **measured, no change** (as the prompt says) | new `scripts/loadtest/measure_cells.py` | – |
| 39F `.dockerignore` copies a local venv | **fixed** | `backend/.dockerignore` | `tests/test_sprint1049_dockerignore.py` (2) |
| 39G re-measure | **done** | no application code | – |

**Each item was confirmed failing before the change:**
- **39A:** the new tests failed on the old code. A response-encoding error and a client disconnect both advanced the counter (3 → 4) for AP, three-way match and bank rec, and the shared-path guard listed 9 early recorders.
- **39B:** the ticker test failed on the old code: the event loop stalled 0.65 s at 25,000 rows.
- **39C:** the "encoded once" test failed on the old code: the fallback encoder was called.
- **39D:** reproduced in the harness on the old image `6b5f7c89` (below).
- **39F:** the test failed against the old `.dockerignore`.

**How 39A works.**
- A route no longer records its successful run. It queues the record with `record_run_on_delivery` (or `consume_upload_on_delivery` for JE sampling).
- `MeteredDeliveryMiddleware` runs the queue at the moment the 2xx response starts, and only if the client is still connected. It is the outermost user middleware, so it reads the server's own receive channel: a BaseHTTPMiddleware layer in between swallowed the disconnect.
- It runs before the response start is passed on, so the ToolActivity row exists when the browser refreshes the dashboard (the Sprint 791 / PR #183 constraint).
- It sits outside the exact-number rewrite, which starts the response only once the whole body is built.
- What records nothing: a non-2xx answer (validation or encoding error), a disconnect, a dead worker, anything queued after the response started.
- Queuing outside a request raises, so a route can't record early.
- Delivered runs record the same `maybe_record_tool_run` call with the same arguments. Admission is unchanged: a refused request never reaches the route, so it queues nothing.
- **One exception, flux:** each proposed expectation actual carries a capture token naming the tool run, so flux still writes its tool run before the response. Its upload is counted on delivery. A cancelled flux run therefore leaves its workpaper-trail row but costs nothing.

**The re-measured pass table per tool, next to order 19's**

Letters are scenarios A B C E F (P pass, F fail, n not run because A failed, – not measured). "B peak / gap" is the cgroup `memory.peak` and the longest stretch without any HTTP answer during B. Same harness, same container (2 GiB, no swap, 1 CPU), same pass rule (85% = 1,741 MiB, probe gap 2 s), same scenarios. Fresh results file: order 19's is kept as `results-order19.jsonl`.

**JE**

| Rows | Order 19 | Order 39 |
| --- | --- | --- |
| 25,000 | – | PPPPP B 563 MiB / 0.63 s |
| 50,000 | PPPPP B 853 MiB / 1.33 s | PPPPP B 866 MiB / 1.11 s |
| 75,000 | – | PPPPP B 1,187 MiB / 1.57 s |
| 100,000 | PPFPP B 1,452 MiB / 0.60 s | PFFPP B 1,453 MiB / **2.90 s** |
| 100,000 padded | PFFFP B 2,048 / 7.89 s | PFFFP B 2,048 / 4.72 s |

**AP**

| Rows | Order 19 | Order 39 |
| --- | --- | --- |
| 25,000 | – | PPPPP B 467 MiB / 0.49 s |
| 50,000 | PPPPP B 564 MiB / 0.53 s | PPPPP B 562 MiB / 0.48 s |
| 75,000 | – | PPPPP B 647 MiB / 0.58 s |
| 100,000 | PPPPP B 739 MiB / 0.51 s | PPPPP B 722 MiB / 0.57 s |
| 150,000 | – | PPPPP B 898 MiB / 0.59 s |
| 250,000 | PPPPP B 1,236 MiB / 1.57 s | PPPPP B 1,245 MiB / 1.75 s |
| 100,000 padded | PPPPP B 1,275 MiB / 0.52 s | PPPPP B 1,280 MiB / 0.60 s |

**Payroll**

| Rows | Order 19 | Order 39 |
| --- | --- | --- |
| 25,000 | – | PPPPP B 444 MiB / 0.33 s |
| 50,000 | PPPPP B 577 MiB / 0.37 s | PPPPP B 710 MiB / 0.86 s |
| 75,000 | – | PPPPP B 771 MiB / 0.70 s |
| 100,000 | PPPPP B 845 MiB / 0.90 s | PPPPP B 814 MiB / 0.60 s |
| 150,000 | – | PPPPP B 1,361 MiB / 1.27 s |
| 250,000 | PFFPP B 1,877 MiB / 2.56 s | PFPPP B 1,875 MiB / 2.78 s |
| 100,000 padded | F (worker recycled mid-analysis and killed) | F: the analysis **completed** (926 s, 200); only the exports failed, with 401, because the harness doesn't refresh the 15-minute token |

**Three-way match**

| Rows | Order 19 | Order 39 |
| --- | --- | --- |
| 25,000 | PPPPP B 873 MiB / 1.41 s | PPPPP B 870 MiB / 1.11 s |
| 50,000 | PFFPP B 1,353 MiB / 2.38 s | PFFPP B 1,349 MiB / 3.52 s |
| 75,000 | – | PFPPP B 1,836 MiB / 5.20 s |
| 100,000 | PFFPP B 2,048 / 7.70 s (OOM) | PFFPP B 2,048 / 7.60 s (OOM) |
| 100,000 padded | F (A 1,800 MiB) | F (A 1,801 MiB) |

**Bank reconciliation**

| Rows | Order 19 | Order 39 |
| --- | --- | --- |
| 25,000 | – | PPPPP B 624 MiB / 0.92 s |
| 50,000 | PPPPP B 856 MiB / 1.24 s | PPPPP B 848 MiB / 0.89 s |
| 75,000 | – | PPPPP B 1,122 MiB / 1.38 s |
| 100,000 | PPFPP B 1,354 MiB / 1.99 s | **PPPPP** B 1,349 MiB / 1.70 s |
| 150,000 | – | PFFPP B 1,885 MiB / 4.96 s |
| 250,000 | PFFPP B 2,048 / 7.57 s | PFFFP B 2,048 / 7.48 s |
| 100,000 padded | F (CSV export request 119.7 MiB, not sendable) | F (same) |

**Trial balance** (own limit 100,000)

| Rows | Order 19 | Order 39 |
| --- | --- | --- |
| 25,000 | PPPPP B 728 MiB / 0.98 s | PPPPP B 750 MiB / 0.79 s |
| 50,000 | PFFPP B 1,096 MiB / 2.97 s | **PPPPP** B 1,100 MiB / 1.35 s |
| 75,000 | – | PPPPP B 1,434 MiB / 1.60 s |
| 100,000 | PFFPP B 1,811 MiB / 4.31 s | PFFPP B 1,797 MiB / 2.48 s |
| 100,000 padded | F (OOM, on the event loop) | F (OOM at ~347 s, now in the worker thread: `dump_json`) |

**Adverse shapes:** all 7 pass, as in order 19 (peaks 385–401 MiB; slowest is 10,000 distinct vendors at 3.2 s).

**Largest size each tool passes two at once (B, all constraints), and what binds next**

| Tool | Order 19 | Order 39 | First failing size and what binds it |
| --- | --- | --- | --- |
| Journal entries | 100,000 | **75,000** | 100,000: probe gap 2.90 s (memory 1,453 MiB fine); C also over 85% |
| AP payments | 250,000 | **250,000** (C passes too) | nothing failed up to 250,000. Order 19's 500,000 A was over 85%; not re-run, as the prompt adds only 150k/250k |
| Payroll | 100,000 | **150,000** | 250,000: memory 1,875 MiB, probe gap 2.78 s |
| Three-way match | 25,000 | **25,000** | 50,000: probe gap 3.52 s (memory 1,349 MiB fine) |
| Bank reconciliation | 100,000 | **100,000** (C now passes) | 150,000: probe gap 4.96 s, memory 1,885 MiB |
| Trial balance | 25,000 | **75,000** | 100,000: probe gap 2.48 s, memory 1,797 MiB |

**Why JE at 100,000 now fails B when order 19 passed it.**
- It is the same cause as order 19 item 6.1, not a regression. I re-ran it with py-spy (`--diag`): it failed again (3.18 s).
- Inside the gap, both workers were in `pydantic validate_python` (`shared/json_response_builder.py` `_validated`) at the same moment, then in `dump_json`. Each is one call that holds the GIL for over a second.
- Order 19's single B run happened not to overlap those phases (its C at 100,000 failed on the same 2.18 s gap). The JE code path didn't change in this order except where the run is recorded.

**My recommended row limits**
- **Single published limit: 25,000 rows per file.** It is true for every tool under the full pass rule (three-way match sets it, as before), with room on most tools. Three-way match is 25,000 documents per file.
- **Enforced per-tool limits, one step of margin below the measured maximum:** JE 50,000; AP 150,000; payroll 150,000; three-way match 25,000; bank reconciliation 75,000; TB 50,000.
  - Measured maxima: JE 75k, AP 250k, payroll 150k, three-way match 25k, bank rec 100k, TB 75k.
  - **Margin rule:** the largest size whose B probe gap is at most 1.5 s and whose B peak is at most 75% (1,536 MiB). JE 75k (1.57 s), AP 250k (1.75 s), bank rec 100k (1.70 s) and TB 75k (1.60 s) pass the 2 s rule by less than 0.5 s.
  - The test CPU is a CFS quota on a desktop, and Render's shared vCPU may be slower. A slower CPU lengthens exactly the GIL-holding calls that make the gap.
  - If you prefer no margin, the measured maxima are the limits.
- **What still binds three-way match (and JE, bank rec, TB at their next size)** is the probe gap from Pydantic validating and encoding the whole result in one GIL-holding call. 39A–39D don't touch that.
  - Possible fixes, not made: skip re-validating the engine's own dict (build the response without `validate_python`), or encode in chunks.
  - After such a fix, three-way match would move to its memory-only limit: 50,000 passes B at 1,349 MiB.
- None of these needs order 17's deferred 14D server rebuild.

**39E: time of the two long-text paths, and proposed cell-length limits**

Measured on the host (one process, not the 1-CPU container, so the container would be slower), each in a fresh subprocess, capped at 300 s. The text is padded with random words, so long values are not alike. Payroll uses one employee per 25 rows (a year of biweekly pay): 25,000 rows = 999 employees, 50,000 rows = 1,990. Results file: `%USERPROFILE%\paciolus-loadtest\cells-39e.jsonl`.

TB account names (`audit_trial_balance_streaming`; time in `_calculate_keyword_scores` / `_assign_by_keywords`):

| Name length | 25,000 rows: total (keyword scores / lead-sheet keywords) | 50,000 rows: total (keyword scores / lead-sheet keywords) |
| --- | --- | --- |
| 100 | 19.7 s (12.5 / 1.4) | 38.4 s (24.5 / 2.7) |
| 250 | 38.7 s (28.9 / 1.9) | 73.6 s (54.4 / 3.8) |
| 500 | 66.9 s (53.0 / 2.9) | 132.5 s (104.8 / 5.9) |
| 1,000 | 127.9 s (105.6 / 4.9) | 251.3 s (206.4 / 9.8) |

Payroll addresses (`shared.fuzzy_match.pairs_that_flag` over one address per employee, threshold 0.90):

| Address length | 25,000 rows (999 employees) | 50,000 rows (1,990 employees) |
| --- | --- | --- |
| 100 | 0.3 s | 0.8 s |
| 250 | 2.4 s | 8.4 s |
| 500 | 137.1 s | over 300 s |
| 1,000 | over 300 s | over 300 s |

- **TB names:** the classifier is linear in name length, about 0.4–0.5 ms per account per 100 characters on this host.
- **Payroll addresses:** time is quadratic in employees, and it jumps between 250 and 500 characters. I didn't look into the jump; see For the owner 6.

**Proposed per-column limits** (your decision; I changed nothing). Today every cell may be 100,000 characters.
- **Account names (TB, all ledgers): 256 characters.** At a 50,000-row TB, 250-character names already double the classifier time (73.6 s against 38.4 s at 100). Real account names are far shorter.
- **Addresses (payroll): 250 characters.** 250 keeps the pairwise check to seconds at 2,000 employees; 500 takes minutes.
- **Person, vendor and employee names: 250 characters.** They go through the same pairwise similarity (payroll duplicate names, AP vendor fuzzy match). I didn't time them separately.
- **Free-text descriptions and memos (JE, AP, bank): 1,000 characters.** I didn't time these as slow paths. The limit is from size: the 100 MiB padded bank file's CSV export request was 119.7 MiB (not sendable), because the match list carries the descriptions.
- **Account numbers, IDs and references: 64 characters.**

**The Gunicorn values chosen in 39D and why**
- **`--worker-class shared.gunicorn_worker.PaciolusUvicornWorker`.**
  - uvicorn's stock worker stops Gunicorn's heartbeat while a recycled worker waits for its in-flight request, so the arbiter killed it after `--timeout`. The stock worker also ignores `--graceful-timeout`.
  - The new worker keeps the heartbeat going once a second during shutdown (`HeartbeatDuringShutdownServer`) and passes `--graceful-timeout` to uvicorn as `timeout_graceful_shutdown`.
- **`GUNICORN_GRACEFUL_TIMEOUT` 30 → 180 s.** The longest analysis inside the limits measured here is TB 100,000 A at 38.7 s (bank rec 250,000 at 43.4 s; TB 75,000 at 28.7 s). 180 s is about 4×, for Render's slower CPU.
- **`GUNICORN_MAX_REQUESTS` 1,000 → 10,000, jitter 50 → 1,000.**
  - Health checks count toward it. Render doesn't publish its check interval, so I assumed one check every 5 s.
  - Over 2 workers that is about 8,640 checks per worker per day, so checks alone recycle a worker about once a day (every ~3 h at 1,000).
  - The recycle stays as the memory-leak safeguard.
- **`GUNICORN_TIMEOUT` 120 s, unchanged.** It still kills a worker whose event loop is blocked.
- **Reproduction** (`run_loadtest.py recycle`): a 100,000-row TB analysis, then health probes until its worker recycles, with `GUNICORN_MAX_REQUESTS=1` and `GUNICORN_TIMEOUT=10` so the kill shows quickly.
  - **Old image `6b5f7c89`:** the busy worker logged `Shutting down` at 07:59:15, `WORKER TIMEOUT (pid:25)` at 07:59:24, then SIGKILL. The request was lost ("Server disconnected").
  - **New image `532c218e`:** `Shutting down` at 08:04:16, and the analysis answered 200 (52 MB) 29.2 s later, well past the 10 s heartbeat timeout. No timeout and no kill; the worker logged `Finished server process`.
  - One earlier run on the new image ended before its worker reached the recycle; it was inconclusive, and I recorded it as such.
  - Results: `%USERPROFILE%\paciolus-loadtest\results-recycle.jsonl`.
- **Values documented** in `docs/ops/ENVIRONMENT_VARIABLES.md` (Gunicorn / Docker, with the reasoning), the Dockerfile header, `.env.example` and `docker-compose.yml`.

**39A in the load test.**
- In all 171 measured runs (matrix, larger sizes, padded and adverse), every scenario's upload count equals the results actually delivered.
  - E (cancelled, then a new run): +1 each time. Order 19 counted +2.
  - Three-way match 100k B with an OOM kill: +1 for 1 delivered (order 19: +2).
  - TB 100k C: +4 for 4. Bank rec 250k B, where both workers were OOM-killed: +0 for 0 delivered.
- Order 19's file has 37 runs where the count exceeded what was delivered.

**39C in numbers** (`scripts/loadtest/measure_encode.py`, old against new, each in a fresh subprocess on the host):
- **JE 250,000 (172.9 MiB body, identical bytes):** 10.9 s → 6.2 s to build. The RSS rise during the build is 1,087 → 1,073 MiB: peak memory is set by the validated model, not the second encode, because the old code freed the first body before re-encoding.
- **AP 100,000 (5.5 MiB), AP 250,000 (33.6 MiB) and JE 100,000 (63.4 MiB)** never reached the fallback, so they are unchanged (AP 100k: 6.8 MiB rise, 0.17 s both ways).
- So 39C saves time on large bodies with tiny floats but doesn't lower peaks. The load-test peaks above are within noise of order 19's.

**Anything that needs my decision:** the published row limit and the per-tool limits (order 20), and the cell-length limits (39E). Both are proposed above. The rest are in For the owner.

3. **Tests run**
   - **Backend, full suite** (`pytest tests -n 2`, own `--basetemp`), on `8da70b19`: **16,085 passed, 9 skipped, 4 failed.**
     - Three of the four fail the same way on `5e09d430` and come from this machine, not the code. A stale, git-ignored `backend/_pytest_tmp/` from April 2026 holds unparseable files, which break the repo-wide AST scans `test_sprint_879_xlsx_no_disk::test_no_production_code_saves_a_workbook_another_way` and two in `test_sprint_986_no_sync_db_in_async`. I didn't delete that directory: I didn't create it.
     - The fourth was my new TB ticker test with a fixed 0.25 s bound, which stalled 0.52 s under the parallel run. It passed three times alone. I changed it to compare new against old in the same test, and added the Sprint 1009 stand-in probe (`c35ef87f`).
     - The re-run of `test_sprint1045` + `test_sprint1009` + `test_sprint1044` with `-n 2`: 46 passed.
   - **Earlier full run, after 39A:** 16,053 passed. The 6 failures were the 4 guard tests I then updated, plus the same `_pytest_tmp` scans.
   - **Also seen when run alone:** `test_promoted_tool_engagement_wiring::test_activity_row_survives_the_session_closing` fails locally on the dev SQLite file (`no column trial_used_at`). It fails the same way on `5e09d430` and passes inside the full suite.
   - **New tests:** 1044: 14, 1045: 7, 1046: 14, 1047: 8, 1049: 2. All pass.
   - **Frontend** (project verification): `npm run build` passed. `npm test -- --maxWorkers=2`: **287 suites, 2,761 tests passed.**
   - **Lint:** `ruff check` / `ruff format` clean on every changed file (also run by the pre-commit hook). `mypy` clean on `shared/metered_delivery.py` and `routes/audit_pipeline.py`. `scripts/check_state_docs.py` passed.
   - **Load test:** 187 records in `results.jsonl`: 150 scenario runs at 25k–250k, 30 padded-file records (14 scenario runs, 16 "not run" because A failed), 7 adverse shapes. Plus 2 py-spy diagnostic re-runs (`results-diag.jsonl`), 4 recycle reproductions (`results-recycle.jsonl`), 16 cell-length measurements (`cells-39e.jsonl`) and 4 encode measurements. Containers removed afterwards (`teardown`).
   - **Data handling:** no new data flow. 39A changes when a run is recorded, not what is recorded. All load-test and measurement data is synthetic, generated and kept on this machine outside the repo, and sent only to local containers.

## Needs the owner

Nothing stopped the work.

## For the owner to read

1. **Production Gunicorn overrides.**
   - The new defaults only apply if Render doesn't set `GUNICORN_MAX_REQUESTS`, `GUNICORN_GRACEFUL_TIMEOUT` or `GUNICORN_TIMEOUT` itself.
   - I tried to list the service's environment-variable names (read-only) and auto mode blocked the lookup, so I couldn't confirm. Please check in the Render dashboard.
2. **Deploys still cut long analyses at Render's limit.**
   - `--graceful-timeout 180` fully covers a max-requests recycle.
   - On a deploy or restart, Render sends SIGTERM and SIGKILLs after its own shutdown delay: 30 s by default, configurable up to 300 s (`maxShutdownDelaySeconds`).
   - If an analysis in flight during a deploy should finish, that setting would need raising. Your call.
3. **Render's health-check interval isn't published.** I sized `max-requests` for one check every 5 s. If request logs show a faster rate, raise it in proportion.
4. **Flux records its tool run before delivery** (capture tokens name it), so a cancelled flux run leaves a workpaper-trail row. It costs no upload.
5. **`uvicorn.workers` is deprecated** in favour of the `uvicorn-worker` package. The new worker subclasses it. Moving to the package is a dependency change; I left it.
6. **The payroll address check jumps between 250 and 500 characters** (2.4 s → 137 s at 999 employees). That's far beyond the 2× length change, so something in the candidate index or difflib changes behaviour there. Not investigated; the proposed 250-character limit stays below it.
7. **The remaining probe-gap cause** is Pydantic validating and encoding the whole result in single GIL-holding calls (order 19 item 6.1). It binds three-way match at 50k and JE, bank rec and TB at their next size. Candidate fixes are in the recommendation above; not made.
8. **The padded TB** (100,000 accounts with ~1 KB names) still OOMs, now in the worker thread at `dump_json` after ~310 s in the classifier. Health probes kept answering throughout (gap 0.52 s), where order 19's died on the event loop. A name-length limit (39E) prevents the shape.
9. **Light pages during B (D).** At the recommended per-tool limits the slowest `GET /auth/me` during B was: JE 50k 0.41 s, AP 150k 0.77 s, payroll 150k 1.68 s, three-way match 25k 1.36 s, bank rec 75k 2.76 s, TB 50k 1.00 s. The pass rule doesn't bound D.
10. **Harness changes** (`scripts/`, outside the image):
    - `run_loadtest.py recycle`, and `start_app(extra_env)`.
    - `measure_encode.py` and `measure_cells.py`.
    - Order 19's limits still apply: no token refresh, which is why the padded payroll exports got 401.
11. **Result files** (not committed), in `%USERPROFILE%\paciolus-loadtest\`:
    - `results.jsonl` (order 39), `results-order19.jsonl` (order 19's run, kept; `--fresh` also left a timestamped copy)
    - `summary-order39.md`, `results-diag.jsonl` with `diag/je-100000-B.txt` and `diag/tb-100000-pad-A.txt`
    - `results-recycle.jsonl`, `cells-39e.jsonl`
12. **The stale `backend/_pytest_tmp/` directory** (git-ignored, April 2026) makes three repo-wide AST guard tests fail on this machine. Deleting it clears them; I left it because I didn't create it.
