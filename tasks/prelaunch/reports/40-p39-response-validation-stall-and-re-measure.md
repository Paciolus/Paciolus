STATUS: done

1. **Order 40 · Prompt 39 · Response validation stall and re-measure** (`prompts/40-p39-response-validation-stall-and-re-measure.txt`). Run 2026-12-24, unattended.
   - **Branch:** `prelaunch-queue`. **HEAD before:** `7e05194a`. **HEAD after:** the records commit that adds this report (`fix: records — pre-launch order 40 …`).
   - **Working tree at start:** clean.
   - **Origin:** the branch has no upstream (never pushed), so "matches origin" doesn't apply. At the start it was 130 commits ahead of `origin/main` (earlier pre-launch orders and their records commits, `git log origin/main..7e05194a`).
   - **Gates:** Needs first: "Owner approved 2026-12-24". After 39: its report starts `STATUS: done`.
   - **Commits I made:**
     - `e7953caa` Sprint 1074: large responses are validated and encoded in pieces (pre-launch order 40, 40A)
     - Sprint 1075: the load test covers every ledger tool, and sizes above the row limits (pre-launch order 40, 40B). Hash: `e0627eea`
     - The records commit (this report).

2. **FINISH WITH**

| Item | Outcome | Files changed | Tests added |
| --- | --- | --- | --- |
| 40A validation that doesn't hold the GIL for the whole result | **fixed** (option 1; option 2 wasn't needed) | new `backend/shared/json_pieces.py`; `backend/shared/json_response_builder.py`; new `scripts/loadtest/measure_pieces.py` | `backend/tests/test_sprint1074_piecewise_responses.py` (32) |
| 40B re-measure every ledger tool | **done** | harness only: `scripts/loadtest/run_loadtest.py`, `scripts/loadtest/gen_data.py` | – |

**In short**
- The stall is gone. No failure in the re-run happened while a response was being validated or encoded.
- Three-way match now passes two at once at 100,000 rows (25,000 before) and journal entries at 150,000 (75,000 before).
- I recommend raising three limits: journal entries, three-way match, and the default that covers the five tools measured for the first time.

**How 40A works**
- A result of more than 5,000 values is cut into parts: some of a list's items, some of a dict's entries, some of a model's fields. Each part goes through the same validate and encode calls as before. The interpreter can switch threads between parts.
- Every value is still validated and serialized by its place in the response model. Only the size of each call changes.
- A model that has validators, aliases or other special settings is never cut. None of the nine response models that use this code has any at its top level, and a test pins that.
- If any part fails, the parts are thrown away and the whole result goes through the original single calls, so a malformed result raises exactly the error it did. That failing request still stalls as before.
- Smaller results take the original path unchanged.

**40A in numbers** (`measure_pieces.py`: real engine results from synthetic 100,000-row files, on this machine)

| Tool | Body | Longest GIL wait, one build: before → after | Two builds at once: before → after | Time for two builds: before → after | Bytes equal |
| --- | --- | --- | --- | --- | --- |
| Three-way match | 91.6 MiB | 1.70 → 0.10 s | 1.76 → 0.14 s | 8.94 → 8.97 s | yes |
| Journal entries | 63.4 MiB | 1.05 → 0.07 s | 1.09 → 0.10 s | 5.57 → 5.58 s | yes |
| Bank reconciliation | 39.9 MiB | 0.59 → 0.08 s | 0.62 → 0.12 s | 3.58 → 3.56 s | yes |
| Payroll | 17.8 MiB | 0.29 → 0.02 s | 0.30 → 0.06 s | 1.57 → 1.69 s | yes |
| AP | 5.5 MiB | 0.10 → 0.02 s | 0.13 → 0.08 s | 0.42 → 0.46 s | yes |

- **Confirmed failing first:** the two-at-once ticker test stalled 1.09 s on the old code with two 60,000-match results. The committed test uses 90,000 matches and requires under 1 s.
- **Byte equality:** also tested on every Sprint 1009 route fixture, the dense JE and bank files and a 2,000-row trial balance, each cut at three different sizes, and on 480 random documents cut at four sizes.
- **Errors:** eight kinds of malformed JE result raise the same error list, in the same order, as the single call.
- **Lower memory:** the whole validated copy of the result no longer exists at once. In the load test, two three-way matches at 100,000 peaked at 1,356 MiB; order 39's run at that size was killed for memory.

**The pass table per tool, next to order 39's**

Letters are scenarios A B C E F (P pass, F fail, n not run because A failed, – not measured). "B peak / gap" is the memory peak and the longest stretch without an HTTP answer with two analyses at once. Same container (2 GiB, no swap, 1 CPU), pass rule (85% = 1,741 MiB, gap 2 s) and scenarios as order 39. Fresh results file.

**One difference in the setup:** order 20's row limits now refuse the sizes above them. The container was given a copy of `shared/row_limits.py` with the numbers raised. Everything else is the image built from `e7953caa`.

**Journal entries**

| Rows | Order 39 | Order 40 |
| --- | --- | --- |
| 50,000 | PPPPP B 866 MiB / 1.11 s | PPPPP B 714 MiB / 0.43 s |
| 75,000 | PPPPP B 1,187 MiB / 1.57 s | PPPPP B 942 MiB / 0.57 s |
| 100,000 | PFFPP B 1,453 MiB / 2.90 s | **PPPPP** B 1,155 MiB / 0.53 s |
| 150,000 | – | PPFPP B 1,371 MiB / 0.58 s |
| 250,000 | – | PFFPP B 2,048 MiB / 0.74 s |
| 100,000 padded | PFFFP B 2,048 MiB / 4.72 s | PFFPP B 2,048 MiB / 0.61 s |

**AP payments**

| Rows | Order 39 | Order 40 |
| --- | --- | --- |
| 150,000 | PPPPP B 898 MiB / 0.59 s | PPPPP B 922 MiB / 0.71 s |
| 250,000 | PPPPP B 1,245 MiB / 1.75 s | PPPPP B 1,263 MiB / 0.53 s |
| 500,000 | – | PFFFP B 2,048 MiB / 1.10 s |
| 100,000 padded | PPPPP B 1,280 MiB / 0.60 s | PPPPP B 1,289 MiB / 0.64 s |

**Payroll**

| Rows | Order 39 | Order 40 |
| --- | --- | --- |
| 150,000 | PPPPP B 1,361 MiB / 1.27 s | PPPPP B 1,005 MiB / 0.62 s |
| 250,000 | PFPPP B 1,875 MiB / 2.78 s | **PPPPP** B 1,393 MiB / 0.62 s |
| 500,000 | – | PFFFP B 2,048 MiB / 0.58 s |
| 100,000 padded | Fnnnn (A 936 MiB) | Fnnnn (A 941 MiB) |

**Three-way match**

| Rows | Order 39 | Order 40 |
| --- | --- | --- |
| 25,000 | PPPPP B 870 MiB / 1.11 s | PPPPP B 625 MiB / 0.54 s |
| 50,000 | PFFPP B 1,349 MiB / 3.52 s | **PPPPP** B 876 MiB / 0.71 s |
| 75,000 | PFPPP B 1,836 MiB / 5.20 s | **PPPPP** B 1,117 MiB / 0.87 s |
| 100,000 | PFFPP B 2,048 MiB / 7.60 s | **PPPPP** B 1,356 MiB / 1.60 s |
| 150,000 | – | PFFPP B 1,839 MiB / 2.43 s |
| 100,000 padded | Fnnnn (A 1,801 MiB) | PFFPP B 2,005 MiB / 0.84 s |

**Bank reconciliation**

| Rows | Order 39 | Order 40 |
| --- | --- | --- |
| 75,000 | PPPPP B 1,122 MiB / 1.38 s | PPPPP B 927 MiB / 1.01 s |
| 100,000 | PPPPP B 1,349 MiB / 1.70 s | PPPPP B 1,172 MiB / 1.91 s |
| 150,000 | PFFPP B 1,885 MiB / 4.96 s | PPFPP B 1,506 MiB / 1.81 s (repeat with py-spy: 2.18 s, fail) |
| 100,000 padded | Fnnnn (A 1,372 MiB) | Fnnnn (A 1,038 MiB) |

**Trial balance**

| Rows | Order 39 | Order 40 |
| --- | --- | --- |
| 50,000 | PPPPP B 1,100 MiB / 1.35 s | PPPPP B 1,101 MiB / 1.15 s |
| 75,000 | PPPPP B 1,434 MiB / 1.60 s | PPPPP B 1,434 MiB / 1.90 s |
| 100,000 | PFFPP B 1,797 MiB / 2.48 s | PFFPP B 1,829 MiB / 2.02 s |
| 100,000 padded | Fnnnn (A 2,048 MiB, killed) | Fnnnn (A 2,048 MiB, killed) |

**Tools measured for the first time** (all five scenarios pass at every size; cells are B peak / gap)

| Rows | Revenue | AR aging | Fixed assets | Inventory | Statistical sampling |
| --- | --- | --- | --- | --- | --- |
| 10,000 | 457 / 0.50 s | 419 / 0.39 s | 425 / 0.47 s | 416 / 0.53 s | 400 / 0.61 s |
| 25,000 | 512 / 0.59 s | 473 / 0.41 s | 485 / 0.45 s | 483 / 0.54 s | 416 / 0.68 s |
| 50,000 | 643 / 0.49 s | 564 / 0.72 s | 592 / 0.49 s | 581 / 0.50 s | 449 / 0.64 s |
| 75,000 | 770 / 0.57 s | 650 / 0.57 s | 699 / 0.50 s | 689 / 0.58 s | 483 / 0.60 s |
| 100,000 | 897 / 0.96 s | 744 / 0.49 s | 811 / 0.57 s | 773 / 0.51 s | 517 / 0.70 s |

**Adverse shapes:** all 7 pass (peaks 385–402 MiB; slowest run 4.4 s end to end, 10,000 distinct vendors).

**Padded files that failed at A, as in order 39:** payroll (the analysis finished in about 15 minutes, then the exports got 401 because the harness doesn't refresh its sign-in token), bank reconciliation (the CSV export request is over the size the browser may send), and trial balance (killed for memory).

**Which tools I measured, from `tools_registry.py`**
- **Included:** every tool that reads an uploaded file on the server (`UPLOAD_TOOLS`): trial balance, JE, AP, payroll, bank reconciliation, three-way match, revenue, AR aging, fixed assets, inventory, statistical sampling (the design step, which takes the whole population).
- **AR aging** had a sub-ledger and a trial balance of the full size each, because the limit applies to each file.
- **Not included:**
  - The six JSON tools (segregation of duties, intercompany, W-2, 1099, book-to-tax, cash-flow projector) and multi-period comparison: they post entries, not files, and have their own caps or none.
  - The trial-balance side analyses (preflight, population profile, expense category, accrual completeness), flux (two trial balances at once) and JE sampling: they're not registry tools. They take the trial-balance or JE limit but weren't measured separately.

**Largest size each tool passes two at once, and what binds it next**

| Tool | Order 39 | Order 40 | What fails next |
| --- | --- | --- | --- |
| Journal entries | 75,000 | **150,000** (four at once fails there on memory, 1,822 MiB) | 250,000: memory. A worker was killed, and a CSV export was lost |
| AP payments | 250,000 | **250,000** | 500,000: memory, during the analysis (py-spy: the AP test battery) |
| Payroll | 150,000 | **250,000** | 500,000: memory, during the analysis (py-spy: parsing payroll entries) |
| Three-way match | 25,000 | **100,000** | 150,000: memory 1,839 MiB, and a 2.43 s gap while both CSV exports were running |
| Bank reconciliation | 100,000 | **100,000** | 150,000 passed once (1.81 s) and failed once (2.18 s), so I don't count it. py-spy: both workers were expanding CSV export requests |
| Trial balance | 75,000 | **75,000** | 100,000: memory 1,829 MiB, and a 2.02 s gap. py-spy: both workers were parsing export requests |
| Revenue, AR aging, fixed assets, inventory, sampling | not measured | **100,000** (largest tried) | nothing failed |

**The new stall is in the export request, not the analysis response.**
- When two large exports arrive together, each worker parses the JSON body (`json.loads` in Starlette's `request.json`) and expands it (`shared/export_compact.py` `_decode`) on its main thread, the one that answers every other request.
- It sets the gap for trial balance and bank reconciliation. For three-way match at 100,000 and 150,000 the gap also falls while both CSV exports are running, but I have no stack dump of those runs.
- A fix would move that parsing into a worker thread, in pieces. I didn't make it: 40B says no application changes.

**My recommended per-tool limits** (one step below each measured maximum)

| Tool | Order 20's limit | Measured maximum | Recommended | Change |
| --- | --- | --- | --- | --- |
| Journal entries | 50,000 | 150,000 | **100,000** | **raise** |
| Three-way match (each file) | 25,000 | 100,000 | **75,000** | **raise** |
| Revenue, AR aging, fixed assets, inventory, sampling (the default) | 25,000 | 100,000 or more | **75,000** | **raise** |
| AP payments | 150,000 | 250,000 | 150,000 | keep |
| Payroll | 150,000 | 250,000 | 150,000 | keep |
| Bank reconciliation (each file) | 75,000 | 100,000 | 75,000 | keep |
| Trial balance | 50,000 | 75,000 | 50,000 | keep |

- Every recommended size passed all five scenarios. The worst two-at-once gap among them is 1.15 s (trial balance) and the highest peak 1,155 MiB, so they also meet order 39's margin rule (1.5 s, 1,536 MiB).
- All stay under 250,000, so order 17's deferred server rebuild (14D) still isn't needed.
- **Main risk of raising:** a file near 100 MB with very long text cells can still run a worker out of memory at any row limit. Two padded 100,000-row JE files at once did. The cell-length limits proposed in order 39 (39E) are what prevent that shape, and I'd set them before or with the raise.

**Anything that needs your decision:** whether to raise the three limits. I changed none.

3. **Tests run**
   - **Backend, full suite** (`pytest tests -n 2`, own `--basetemp`), on the code committed as `e7953caa`: **16,461 passed, 9 skipped, 4 failed.**
     - Three are the repo-wide file scans that order 39 also reported failing on this machine: `test_sprint_879_xlsx_no_disk::test_no_production_code_saves_a_workbook_another_way` and two in `test_sprint_986_no_sync_db_in_async`. Order 39 traced them to the stale, git-ignored `backend/_pytest_tmp/`. I didn't re-trace them.
     - The fourth is `test_sprint1045…::test_building_a_large_tb_response_leaves_the_loop_free`, which compares two stalls: 0.61 s against a required half of 1.17 s. It passed all three times alone and again in a four-file run on two workers. Alone, the stall is about 0.14 s, nearly all of it one Python garbage-collection pause, and is the same with and without this change. A pause like that grows with the test process's memory, which is my explanation for the full-suite failure; I didn't confirm it there. I left the test as it is.
   - **New tests:** 32 passed. Sprint 1045, 1046, 1047 and 1074 files together after the harness change: 61 passed.
   - **Frontend** (project verification; no frontend change): `npm test -- --maxWorkers=2`: **289 suites, 2,773 tests passed.** `npm run build` passed.
   - **Lint and types:** `ruff` clean on the backend files. `mypy` reports nothing in the two files I changed, and two errors in `shared/exact_json.py`, which I didn't touch.
   - **Load test:** 272 records in `results.jsonl`: 260 scenario runs and 12 "not run" because A failed. Plus py-spy re-runs of the failures and repeats of one cancelled run (`results-diag.jsonl`). Containers removed afterwards.
   - **Data handling:** no new data flow. The validated parts exist in memory only. All test data is synthetic, kept on this machine outside the repo and sent only to local containers.

## Needs the owner

Nothing stopped the work.

## For the owner to read

1. **Decision: raise the row limits?** JE 50,000 → 100,000, three-way match 25,000 → 75,000, the default 25,000 → 75,000. The numbers live in `backend/shared/row_limits.py`; the published statements of them (user guide, pricing FAQ, policy passages) would need the same update.
2. **Decision still open from order 39: cell-length limits.** They matter more if the row limits go up.
3. **Next fix, if you want trial balance and bank reconciliation higher:** parse and expand export requests off the main thread. Trial balance also runs out of memory at 100,000, so it needs more than that.
4. **One cancelled run was counted as an upload.** In the padded AP cancel scenario, the cancelled analysis and the one after it were both counted (2 for 1 delivered). Every other run counted correctly. I repeated the scenario eight times, cancelling at 0.8 s and 12.0 s instead of the original 8.3 s, and it counted correctly each time. I don't know the cause. It would cost a user one upload from their monthly allowance.
5. **AR aging and sampling design still return their result the old way:** FastAPI validates and encodes it on the main thread. Their responses are small (0.5 MiB at 100,000 rows), so it doesn't show in the measurements.
6. **py-spy runs show extra "worker exited" lines** with process numbers other than 25 and 26. Those are the profiler's own short-lived processes. Read the pass or fail from `results.jsonl`, not from the diagnostic file.
7. **`scripts/loadtest/measure_encode.py` (order 39) no longer runs above 25,000 rows**, because order 20's limit refuses the file. `measure_pieces.py` lifts the limit. I left the old script alone.
8. **The C drive is nearly full:** 7.3 GB free at the end, and 3.8 GB at the lowest point during the run. Docker's disk file is about 14 GB and the Windows page file 7.8 GB; my own files are small. Clearing old Docker images and build cache would help before the next load test. I didn't delete any.
9. **Result files** (not committed), in `%USERPROFILE%\paciolus-loadtest\`: `results.jsonl` and `summary-order40.md` (this order), `results-order39.jsonl` (order 39's, kept), `results-diag.jsonl` and `diag\` (py-spy).
