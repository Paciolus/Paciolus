STATUS: done

1. **Order 19 · Prompt 18 · Load test inside a 2 GB container** (`prompts/19-p18-load-test-inside-a-2-gb-container.txt`). Run 2026-12-23, unattended.
   - **Branch:** `prelaunch-queue`. **HEAD before:** `e59c2af7`.
   - **Working tree at start:** clean.
   - **Origin:** the branch has no upstream (it has never been pushed), so "matches origin" doesn't apply. Before this run it was 42 commits ahead of `origin/main`: orders 2–12 and 14–18 with their records commits (`git log origin/main..e59c2af7`).
   - **Gates:**
     - Needs first: "Docker confirmed running 2026-12-22". Docker 29.10.2 was running (WSL2, cgroup v2).
     - After 14–18: all five reports start `STATUS: done`.
   - **Commits I made:**
     - `105c173a` Sprint 1014: load test inside a 2 GB container — harness in scripts/loadtest, no application code changed
     - The records commit that adds this report and the todo entry (`fix: records — pre-launch order 19 …`). HEAD after is that commit.
   - **No application code changed.** The only new files are `scripts/loadtest/{run_loadtest,gen_data,sampler,monitor}.py`. Top-level `scripts/` is outside the image's build context (`backend/`), so none of it reaches the production image.

   **How it was measured**
   - **Image:** built from `backend/Dockerfile` unchanged, from a clean `git archive HEAD:backend`, the way the host builds from git.
     - The first local build accidentally picked up the git-ignored Windows `backend/venv/` (the backend `.dockerignore` doesn't exclude it), so I rebuilt from the archive. See For the owner 14.
   - **Container:** `--memory 2g --memory-swap 2g` (so no swap; the cgroup's `memory.swap.max` is 0) and `--cpus 1` (CFS 100 ms per 100 ms).
     - It runs the Dockerfile's own command: Alembic, then Gunicorn with 2 Uvicorn workers, timeout 120, max-requests 1000.
     - It uses the Dockerfile's environment (`MALLOC_ARENA_MAX=2`) and `ENV_MODE=production`, so every production guard applies.
   - **Database and Redis:** PostgreSQL 17 and Redis 7, each in its own container on a private Docker network. Redis is flushed before each scenario so rate-limit counters start empty.
   - **Settings I had to add** (each only to boot locally, none tuning): throwaway secrets; a dummy `RESEND_API_KEY` (production refuses to start without one); and `DB_TLS_OVERRIDE=LOADTEST-ORDER19:2026-12-31`, the documented dated bypass, because the local Postgres has no certificate.
   - **Fresh container per scenario,** so each scenario's cgroup `memory.peak` and each worker's VmHWM belong to that scenario alone.
   - **Memory sampler:** a sidecar outside the app's cgroup that shares its PID namespace. It records `memory.peak`, `memory.events` oom_kill, and per Gunicorn process VmHWM/VmRSS and exits/spawns.
   - **Probe and database poller:** a separate process sends `GET /health/live` every 250 ms on a fresh connection and polls `pg_stat_activity`.
   - **Accounts:** Enterprise tier, so 150+ runs don't exhaust a monthly allowance. Their allowance is counted on `upload_usage_events`.
   - **Data:** all synthetic, generated at run time into `%USERPROFILE%\paciolus-loadtest\data`, outside the repo. No data file is committed and no real client file was used.
   - **Exports:** built the way each page builds them (JE page body; `SingleFileTestingPage` for AP/payroll; the whole result for three-way match; `bankRecExportBody`; `{...auditResult, filename}` for TB). Then compacted with `shared/export_compact.compact_request`, the server-side twin the golden tests keep identical to `exportCompaction.ts`.
     - The client refuses to send a body over `max_request_body_bytes`, as `prepareExportRequest` does.
     - The TB page has no CSV button, so I measured `/export/csv/trial-balance` directly with the PDF body.
   - **Busy answers:** on 503 `SERVER_BUSY`, the client waits `retry_after` and resends, up to 30 times, as `serverBusy.ts` does.
   - **Scenarios:**
     - D runs inside B: a fresh sign-in, then `GET /auth/me` every 2 s while B runs.
     - E cancels by closing the connection at 40% of A's analysis time after the upload finished.
     - F sends SIGTERM to the busiest worker at the same point. That is the graceful exit Gunicorn's max-requests recycling triggers; the in-flight request is then followed.
   - **Rows:** "rows" means rows per file. Three-way match is three files of N documents; bank rec is a bank and a ledger file of N lines.
   - **Skipping:** where A failed at a size, B, C, E and F at that size are recorded as "not run" (they do strictly more work than A).
   - **Extra sizes:** I added 10,000 and 25,000 rows for three-way match and TB. Both fail B at 50,000 only on the probe gap, so the prompt's sizes couldn't say where between 1,000 and 50,000 they stop passing.

   **The probe rule, and why a 429 counts as an answer.** `/health/live` is rate limited to 60 a minute per client (`shared/rate_limits.RATE_LIMIT_HEALTH`, AUDIT-07). A probe every 250 ms from one address gets 429 after 15 s, and my first runs showed a false 44 s "gap" that was only the limiter. A 429 is still an answer from a worker whose event loop is running, so the gap is measured between any HTTP answers. 429s are counted separately (12,223 over the run). Only 26 probes in the whole run got no answer at all; all of them were in runs that failed anyway. I re-ran the two scenarios measured under the first rule (JE 100k C, JE 250k A).

   **The synthetic data.** The headers are each tool's input-template headers, and every column was detected.
   - At 1,000 rows the flag rates are realistic: JE 13%, AP 2%, payroll 4%, bank rec 15%, and three-way match 100% full matches with 6% material variances.
   - JE at 100,000 rows flags 91%. This is the engine, not the data: T15's split detection (`services/audit/je_testing/analysis.py:2729`) flags every entry on an account-day where each entry is under $5,000 but the day's total is over. A 25-account ledger with 100,000 lines has that on nearly every account-day.
   - So the JE sizes are conservative: a ledger with a wider chart of accounts would flag less and return less. See For the owner 6.
   - The padded files lengthen one text column with random words per row. The first version used the same filler on every row, which made every padded payroll address alike. I regenerated all six padded cases and re-ran them; every padded number below is from the regenerated files.

2. **FINISH WITH**

**1. A table for each tool**

"Peak MiB" is the cgroup `memory.peak` of the scenario's fresh container. The pass line is 85% of 2 GiB, 1,741 MiB; 2,048 MiB means the kernel OOM-killed a worker. "Worker peak RSS" is each Gunicorn process's VmHWM in B: the master is the ~32 MiB entry, and a ~222 MiB entry is a replacement worker. An idle container already peaks at 382–385 MiB: both workers boot at ~226 MiB, plus the master and the Alembic step. D shows the sign-in time and the slowest `/auth/me` during B. "First failure" is the earliest failed constraint by time, in the first failing scenario.

**Journal entries** (91% flagged from 50k up; see above)

| Rows | A | B | C | D | E | F | Peak MiB (A / B / C) | Worker peak RSS MiB (B) | Wall s (A analysis / PDF / CSV) | Probe gap s (B) | First failure |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1,000 | pass | pass | pass | pass (0.88 s / –) | pass | pass | 383 / 391 / 392 | 232 / 232 | 0.40 / 0.46 / 0.13 | 0.51 | |
| 50,000 | pass | pass | pass | pass (1.12 s / 0.45 s) | pass | pass | 631 / 853 / 875 | 481 / 479 | 6.71 / 1.15 / 1.17 | 1.33 | |
| 100,000 | pass | pass | **fail** | pass (1.30 s / 4.72 s) | pass | pass | 945 / 1,452 / 1,676 | 793 / 792 | 12.50 / 2.18 / 3.14 | 0.60 | C: probe gap 2.18 s |
| 100,000 padded to 100 MiB | pass | **fail** | **fail** | pass (1.15 s / 2.62 s) | **fail** | pass | 1,492 / 2,048 / 2,048 | 1,070 / 1,042 (+2 replacements) | 27.85 / 3.21 / 4.47 | 7.89 | B: memory > 85%, then 2 OOM kills |
| 250,000 | **fail** | not run | not run | not run | not run | not run | 1,903 / – / – | – | 33.23 / 5.47 / 8.73 | – | A: memory > 85% |
| 500,000 | **fail** | not run | not run | not run | not run | not run | 2,048 / – / – | – | killed | – | A: memory > 85%, then OOM kill |

**AP payments**

| Rows | A | B | C | D | E | F | Peak MiB (A / B / C) | Worker peak RSS MiB (B) | Wall s (A analysis / PDF / CSV) | Probe gap s (B) | First failure |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1,000 | pass | pass | pass | pass (1.09 s / 0.24 s) | pass | pass | 384 / 394 / 395 | 232 / 232 | 0.53 / 0.34 / 0.13 | 0.70 | |
| 50,000 | pass | pass | pass | pass (1.78 s / 0.38 s) | pass | pass | 472 / 564 / 575 | 319 / 323 | 4.88 / 0.32 / 0.16 | 0.53 | |
| 100,000 | pass | pass | pass | pass (1.29 s / 0.39 s) | pass | pass | 565 / 739 / 772 | 416 / 414 | 9.45 / 0.35 / 0.24 | 0.51 | |
| 100,000 padded to 100 MiB | pass | pass | pass | pass (1.59 s / 0.42 s) | pass | pass | 833 / 1,275 / 1,279 | 683 / 681 | 20.51 / 0.32 / 0.37 | 0.52 | |
| 250,000 | pass | pass | pass | pass (1.09 s / 2.05 s) | pass | pass | 829 / 1,236 / 1,464 | 678 / 679 | 24.60 / 0.79 / 1.72 | 1.57 | |
| 500,000 | **fail** | not run | not run | not run | not run | not run | 1,909 / – / – | – | 58.85 / 3.46 / 7.65 | – | A: memory > 85% |

**Payroll**

| Rows | A | B | C | D | E | F | Peak MiB (A / B / C) | Worker peak RSS MiB (B) | Wall s (A analysis / PDF / CSV) | Probe gap s (B) | First failure |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1,000 | pass | pass | pass | pass (1.07 s / 0.11 s) | pass | pass | 384 / 394 / 396 | 233 / 234 | 0.75 / 0.36 / 0.12 | 0.70 | |
| 50,000 | pass | pass | pass | pass (0.51 s / 0.09 s) | pass | pass | 551 / 577 / 731 | 222 / 427 | 4.80 / 0.41 / 0.42 | 0.37 | |
| 100,000 | pass | pass | pass | pass (1.82 s / 0.28 s) | pass | pass | 608 / 845 / 834 | 459 / 460 | 7.86 / 0.47 / 0.50 | 0.90 | |
| 100,000 padded to 100 MiB | **fail** | not run | not run | not run | not run | not run | 887 / – / – | – | not finished | – | A: worker recycled mid-analysis and killed after 120 s (see 6) |
| 250,000 | pass | **fail** | **fail** | pass (1.40 s / 2.01 s) | pass | pass | 1,153 / 1,877 / 2,048 | 1,012 / 1,003 | 20.86 / 1.58 / 2.43 | 2.56 | B: memory > 85% |
| 500,000 | **fail** | not run | not run | not run | not run | not run | 2,048 / – / – | – | killed | – | A: memory > 85%, then OOM kill |

**Three-way match** (rows = documents per file; three files)

| Rows | A | B | C | D | E | F | Peak MiB (A / B / C) | Worker peak RSS MiB (B) | Wall s (A analysis / PDF / CSV) | Probe gap s (B) | First failure |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1,000 | pass | pass | pass | pass (1.03 s / 0.29 s) | pass | pass | 385 / 402 / 407 | 237 / 237 | 0.53 / 0.32 / 0.15 | 0.41 | |
| 10,000 (extra) | pass | pass | pass | pass (1.99 s / 0.11 s) | pass | pass | 541 / 583 / 621 | 332 / 329 | 1.99 / 0.25 / 0.30 | 0.75 | |
| 25,000 (extra) | pass | pass | pass | pass (1.15 s / 0.79 s) | pass | pass | 632 / 873 / 941 | 485 / 481 | 4.29 / 0.22 / 0.75 | 1.41 | |
| 50,000 | pass | **fail** | **fail** | pass (1.17 s / 1.12 s) | pass | pass | 885 / 1,353 / 1,472 | 738 / 731 | 8.67 / 0.25 / 1.66 | 2.38 | B: probe gap 2.38 s (memory fine) |
| 100,000 | pass | **fail** | **fail** | pass (1.23 s / 9.13 s) | pass | pass | 1,390 / 2,048 / 2,048 | 1,057 / 1,239 (+1) | 15.97 / 0.30 / 3.32 | 7.70 | B: probe gap 7.70 s, then OOM kill |
| 100,000, invoice file padded so the request is just under 110 MiB | **fail** | not run | not run | not run | not run | not run | 1,800 / – / – | – | 26.61 / 0.27 / 3.27 | – | A: memory > 85% |
| 250,000 | **fail** | not run | not run | not run | not run | not run | 2,048 / – / – | – | killed | – | A: memory > 85%, then OOM kill |
| 500,000 | **fail** | not run | not run | not run | not run | not run | 384 / – / – | – | 413 | – | A: 413, three 500k files are 157 MiB, over the 110 MiB body limit |

**Bank reconciliation** (rows = lines per file; bank + ledger)

| Rows | A | B | C | D | E | F | Peak MiB (A / B / C) | Worker peak RSS MiB (B) | Wall s (A analysis / PDF / CSV) | Probe gap s (B) | First failure |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1,000 | pass | pass | pass | pass (1.09 s / –) | pass | pass | 384 / 397 / 397 | 235 / 235 | 0.43 / 0.34 / 0.15 | 0.50 | |
| 50,000 | pass | pass | pass | pass (1.26 s / 1.25 s) | pass | pass | 634 / 856 / 836 | 481 / 482 | 7.71 / 0.25 / 2.26 | 1.24 | |
| 100,000 | pass | pass | **fail** | pass (1.26 s / 1.91 s) | pass | pass | 877 / 1,354 / 1,652 | 728 / 736 | 16.81 / 0.27 / 4.59 | 1.99 | C: probe gap 3.61 s |
| 100,000, bank file padded to 100 MiB | **fail** | not run | not run | not run | not run | not run | 1,372 / – / – | – | 37.12 / 0.27 / not sent | – | A: CSV export request 119.7 MiB, over the 110 MiB limit; the browser refuses to send it |
| 250,000 | pass | **fail** | **fail** | pass (1.56 s / 0.72 s) | pass | pass | 1,668 / 2,048 / 2,048 | 1,045 / 1,070 (+2) | 44.31 / 0.31 / 12.22 | 7.57 | B: memory > 85%, then 2 OOM kills |
| 500,000 | **fail** | not run | not run | not run | not run | not run | 2,048 / – / – | – | killed | – | A: memory > 85%, then OOM kill |

**Trial balance** (own limit 100,000 rows, so 250k and 500k weren't run)

| Rows | A | B | C | D | E | F | Peak MiB (A / B / C) | Worker peak RSS MiB (B) | Wall s (A analysis / PDF / CSV) | Probe gap s (B) | First failure |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1,000 | pass | pass | pass | pass (1.67 s / 0.10 s) | pass | pass | 385 / 402 / 411 | 237 / 239 | 1.14 / 0.22 / 0.14 | 1.10 | |
| 10,000 (extra) | pass | pass | pass | pass (1.34 s / 0.58 s) | pass | pass | 449 / 521 / 589 | 297 / 298 | 4.14 / 0.37 / 0.37 | 0.69 | |
| 25,000 (extra) | pass | pass | pass | pass (2.31 s / 1.49 s) | pass | pass | 557 / 728 / 928 | 408 / 402 | 9.84 / 0.74 / 0.86 | 0.98 | |
| 50,000 | pass | **fail** | **fail** | pass (1.44 s / 3.40 s) | pass | pass | 727 / 1,096 / 1,247 | 586 / 593 | 19.56 / 1.29 / 1.74 | 2.97 | B: probe gap 2.97 s (memory fine) |
| 100,000 | pass | **fail** | **fail** | pass (1.46 s / 5.09 s) | pass | pass | 1,071 / 1,811 / 2,048 | 961 / 933 | 39.04 / 2.72 / 3.74 | 4.31 | B: probe gap 4.31 s, then memory > 85% |
| 100,000 padded to 100 MiB | **fail** | not run | not run | not run | not run | not run | 2,048 / – / – | – | killed after ~345 s | – | A: memory > 85%, then OOM kill |

**Sizes, responses and export requests (scenario A)**

| Tool | Rows | Upload MiB | Found | Analysis response MiB | PDF request MiB | CSV request MiB | CSV file MiB |
| --- | --- | --- | --- | --- | --- | --- | --- |
| JE | 50,000 | 5.6 | 37,681 of 50,000 flagged | 26.1 | 9.3 | 9.1 | 10.3 |
| JE | 100,000 | 11.3 | 91,231 of 100,000 flagged | 62.9 | 22.7 | 22.1 | 25.1 |
| JE | 100,000 padded | 99.9 | 91,231 of 100,000 flagged | 154.7 | 103.5 | 102.9 | 31.1 |
| JE | 250,000 | 28.2 | 247,652 of 250,000 flagged | 171.4 | 62.2 | 60.8 | 68.6 |
| AP | 100,000 | 12.0 | 7,535 of 100,000 flagged | 5.2 | 0.7 | 1.5 | 1.9 |
| AP | 250,000 | 30.3 | 43,693 of 250,000 flagged | 33.3 | 4.4 | 9.1 | 12.3 |
| AP | 500,000 | 60.7 | 189,158 of 500,000 flagged | 164.6 | 19.6 | 41.6 | 59.9 |
| Payroll | 100,000 | 15.5 | 28,812 of 100,000 flagged | 18.3 | 3.7 | 3.4 | 4.6 |
| Payroll | 250,000 | 38.8 | 109,548 of 250,000 flagged | 69.4 | 14.6 | 12.0 | 17.3 |
| Three-way match | 25,000 | 7.8 | 25,000 full matches, 1,278 material variances | 22.4 | 0.1 | 5.3 | 2.5 |
| Three-way match | 50,000 | 15.7 | 50,000 full matches, 2,529 material variances | 44.9 | 0.2 | 10.7 | 5.0 |
| Three-way match | 100,000 | 31.3 | 100,000 full matches, 5,115 material variances | 89.9 | 0.4 | 21.3 | 10.1 |
| Bank rec | 100,000 | 10.8 | 14,631 of 116,993 flagged | 39.3 | 0.0 | 25.9 | 10.8 |
| Bank rec | 100,000 padded | 104.6 | 14,631 of 116,993 flagged | 133.1 | 0.0 | 119.7 (not sendable) | – |
| Bank rec | 250,000 | 27.4 | 38,538 of 294,875 flagged | 99.5 | 0.0 | 65.4 | 28.8 |
| TB | 25,000 | 1.2 | 20 abnormal balances | 12.4 | 12.4 | 12.4 | 1.7 |
| TB | 100,000 | 4.8 | 20 abnormal balances | 49.6 | 49.6 | 49.6 | 6.8 |

TB exports send the whole analysis result back: there is no compact spec for `/export/pdf` or `/export/csv/trial-balance`.

**Other recorded values**
- **Database connections:** at most 5 open and 4 in use across all 153 runs.
- **Upload allowance:** before and after, per run. Every successful analysis added exactly one. The exceptions are in 6 (cancelled and killed runs also add one).
- **Busy answers in C** (four at once): in 25 of 27 runs exactly two requests were admitted at once and two got `SERVER_BUSY`, then succeeded on retry. In the other 2 runs one was admitted and three got busy, then succeeded. A request in C waited through 1 to 10 busy answers (10 s each) before admission. At 100k TB, two requests each waited 100 s.
- **Busy worker while the other worker is idle** (order 18's open question): in B (two requests, two workers) a request was refused while the other worker was idle in **1 of 27 runs**, not the ~50% estimated.
- **Scenario F:** in every run where the recycle landed mid-analysis (23 of 27), the in-flight request completed with 200 after SIGTERM, and Gunicorn booted a replacement worker. In the other 4 (1,000 rows) the analysis finished before the signal.
- **Scenario E:** the follow-up request always succeeded, and E passed wherever A passed, except JE 100k padded (1,772 MiB).

**2. Largest size that passes scenario B**

| Tool | Largest passing B (all constraints) | First size that fails B, and why | Largest passing B on memory alone |
| --- | --- | --- | --- |
| Journal entries | **100,000** | 250,000: A already over 85% (1,903 MiB) | 100,000 (B 1,452 MiB) |
| AP payments | **250,000** | 500,000: A over 85% (1,909 MiB) | 250,000 (B 1,236 MiB) |
| Payroll | **100,000** | 250,000: B 1,877 MiB | 100,000 (B 845 MiB) |
| Three-way match | **25,000** | 50,000: probe gap 2.38 s (memory 1,353 MiB is fine) | 50,000; 100,000 OOMs |
| Bank reconciliation | **100,000** | 250,000: B OOM | 100,000 (B 1,354 MiB) |
| Trial balance | **25,000** | 50,000: probe gap 2.97 s (memory 1,096 MiB is fine) | 50,000; 100,000 B is 1,811 MiB |

**Largest single size that passes B for all ledger tools (JE, AP, payroll, three-way match, bank rec): 25,000 rows.** Three-way match sets it. JE, AP, payroll and bank rec weren't run at 25,000 but pass B at 50,000, which does strictly more work.
- On memory alone, setting the probe-gap rule aside, it is 50,000. The next size, 100,000, has three-way match OOM in B.
- Under the full pass rule, C (four at once) also passes for every ledger tool at 50,000 except three-way match, which fails C on the probe gap as well.

The probe-gap failures at three-way match 50k and TB 50k come from one code cause each (see 6). A fix there would move both tools to their memory-only column. The row limit should be chosen against the current code, though, and that is the "all constraints" column.

**3. The adverse shapes** (scenario A; all synthetic)

| Shape | Result | Peak MiB | Wall s (analysis / PDF / CSV) | Analysis response |
| --- | --- | --- | --- | --- |
| 340 journal entries of one amount on one date (680 lines) | pass | 389 | 0.49 / 0.38 / 0.13 | 1.5 MB |
| One compound journal of 1,000 lines | pass | 388 | 0.51 / 0.39 / 0.13 | 1.5 MB |
| 1,500 equal payments to one vendor | pass | 396 | 0.62 / 0.31 / 0.14 | 2.2 MB |
| 10,000 distinct vendor names (AP, 10,000 payments) | pass | 401 | 3.17 / 0.35 / 0.13 | 0.2 MB |
| 300-row bank and ledger files of alternating equal transfers | pass | 385 | 0.28 / 0.33 / 0.13 | 0.1 MB |
| 3,000 unmatched bank items per side | pass | 398 | 0.96 / 0.32 / 0.17 | 2.0 MB |
| 1,000 three-way documents with unmatched references | pass | 387 | 0.81 / 0.34 / 0.14 | 0.9 MB |

None is a memory or time risk any more: orders 14 and 15's fixes hold. The slowest is 10,000 distinct vendors at 3.2 s.

**4. Wall time at each passing size** (A passes; B and C marked where they fail)

The "slowest request" columns are end to end for one user: analysis, then PDF, then CSV, including any busy waits. In C that includes up to 100 s of `Retry-After` waits. The hosting proxy's timeout applies per HTTP request, so the longest single step is the column to compare with it.

| Tool | Rows | A analysis | A analysis + PDF + CSV | B slowest request | C slowest request | Longest single step in any scenario |
| --- | --- | --- | --- | --- | --- | --- |
| JE | 1,000 | 0.4 | 1.0 | 1.8 | 11.5 | 10.4 (includes a 10 s busy wait) |
| JE | 50,000 | 6.7 | 9.0 | 20.5 | 53.9 | 49.6 |
| JE | 100,000 | 12.5 | 17.8 | 45.1 | 87.3 (C fails) | 76.9 |
| AP | 50,000 | 4.9 | 5.4 | 11.8 | 32.0 | 31.2 |
| AP | 100,000 | 9.4 | 10.0 | 21.1 | 42.0 | 40.9 |
| AP | 250,000 | 24.6 | 27.1 | 58.7 | 116.0 | 109.9 |
| Payroll | 50,000 | 4.8 | 5.6 | 16.7 | 33.6 | 21.5 |
| Payroll | 100,000 | 7.9 | 8.8 | 20.9 | 43.1 | 40.6 |
| Payroll | 250,000 | 20.9 | 24.9 | 59.3 (B fails) | 123.6 (C fails) | 115.0 |
| Three-way match | 10,000 | 2.0 | 2.5 | 6.0 | 15.7 | 14.1 |
| Three-way match | 25,000 | 4.3 | 5.3 | 12.6 | 33.1 | 31.1 |
| Three-way match | 50,000 | 8.7 | 10.6 | 24.2 (B fails) | 49.0 (C fails) | 41.0 |
| Bank rec | 50,000 | 7.7 | 10.2 | 23.1 | 44.8 | 41.4 |
| Bank rec | 100,000 | 16.8 | 21.7 | 50.4 | 107.6 (C fails) | 97.1 |
| Bank rec | 250,000 | 44.3 | 56.8 | B fails | C fails | 86.8 |
| TB | 10,000 | 4.1 | 4.9 | 10.8 | 31.1 | 29.2 |
| TB | 25,000 | 9.8 | 11.4 | 25.0 | 55.4 | 51.6 |
| TB | 50,000 | 19.6 | 22.6 | 49.4 (B fails) | 97.5 (C fails) | 93.4 |
| TB | 100,000 | 39.0 | 45.5 | 99.1 (B fails) | 206.2 (C fails) | 197.6 |

The "1 CPU" here is a CFS quota on a 16-core desktop. Render's single shared CPU may be slower, so treat these times as a floor. The single step that took longest of everything that finished is a TB 100k analysis in C at 197.6 s, about 100 s of that waiting on busy answers. A padded TB took ~345 s before it was killed.

**5. The exact commands to repeat the test**

From the repo root, with Docker running and the backend venv. On macOS/Linux use `backend/venv/bin/python`. Results go to `%USERPROFILE%\paciolus-loadtest\` (`$HOME/paciolus-loadtest`); set `LOADTEST_WORK` to change it.

```sh
# Build the image from HEAD (committed code only), start PostgreSQL + Redis, seed 5 load-test users,
# build the py-spy sidecar image used by --diag
backend/venv/Scripts/python.exe scripts/loadtest/run_loadtest.py setup

# The full matrix: 6 tools x 1k/50k/100k/250k/500k (TB to 100k) x A,B(+D),C,E,F,
# then a 100 MiB padded file per tool, then the 7 adverse shapes (about 4 hours)
backend/venv/Scripts/python.exe scripts/loadtest/run_loadtest.py run --padded --adverse

# The extra sizes in this report
backend/venv/Scripts/python.exe scripts/loadtest/run_loadtest.py run --tools twm,tb --sizes 10000,25000

# Tables (markdown) from results.jsonl
backend/venv/Scripts/python.exe scripts/loadtest/run_loadtest.py summary

# Where in the code: the same run with py-spy stack dumps (results-diag.jsonl, diag/*.txt)
backend/venv/Scripts/python.exe scripts/loadtest/run_loadtest.py run --diag --tools twm --sizes 50000 --scenarios B

# Remove the containers and network (images are kept)
backend/venv/Scripts/python.exe scripts/loadtest/run_loadtest.py teardown
```

**Before raising a limit,** re-measure only the sizes around it, from a fresh results file. For example:

```sh
backend/venv/Scripts/python.exe scripts/loadtest/run_loadtest.py run --fresh --tools je,ap,payroll,twm,bank --sizes 25000,50000,75000
```

**Things to know when re-running:**
- `run` resumes: a (tool, size, scenario) already in `results.jsonl` is skipped.
- `setup` measures the committed HEAD, so commit the change you want to measure first.
- The harness never takes a URL. It starts every container itself on `127.0.0.1`.

**6. What failed, and where in the code** (not fixed in this session)

I found the code locations by re-running the first failure of each kind with `--diag`: py-spy dumps every worker's stack once a second, so I could read the stacks inside the probe gap and the killed worker's last stack. The diagnostic re-runs reproduced the measured peaks to within 1% (JE 250k A: 1,903 vs 1,901 MiB).

1. **Probe gaps over 2 s when both workers build large responses at once** (three-way match 50k B, TB 50k B, JE 100k C, bank rec 100k C, and the larger failures).
   - Each worker's event loop is free, because the work runs in a thread, but it can't run without the GIL. Response validation and serialization each hold the GIL for seconds in one call over the whole result.
   - With both workers in that phase at once, neither answers anything, health probes included.
   - The stacks inside every gap:
     - `shared/json_response_builder.py:85` `_validated` → pydantic `TypeAdapter.validate_python(content, from_attributes=True)`
     - `:100` `adapter.dump_json` (with `shared/exact_json._serialize_money` per amount)
     - and, for the largest bodies, `:101`/`:103` (next item)
   - Bank rec 100k C also showed `bank_reconciliation.py:1738/1774/553` `to_dict` → `_money` → `shared/monetary.quantize_monetary`.
2. **A second full encoding on large bodies.** `prebuilt_json_response` (`shared/json_response_builder.py:101–103`) searches the encoded body for `0.0000` or `e-` (`_FLOAT_TEXT_MAY_DIFFER`). If either appears, it throws the body away and encodes again: `dump_python(mode="json")`, then `json.dumps`.
   - On large results the pattern almost always appears somewhere, so the second encode runs. It doubles the encode time and holds the validated model, the JSON-ready dict and the JSON string together.
   - It is where AP 500k A and JE 250k A cross 85%: AP at +52.3 s, at `:101–103`; JE at `:101–103`.
3. **The trial-balance response is validated and encoded on the event loop.**
   - Stack (MainThread): `routes/audit_pipeline.py` `audit_trial_balance` returns the model → `fastapi/routing.py serialize_response` (`validate_python`, `dump_python` with `exact_json._serialize_money`) → `main.py:67` `DecimalJSONResponse.render` → `shared/json_response_builder.encode_json_content:59` (`json.dumps`).
   - Order 16 (Sprint 1009) moved this into the worker thread for the testing tools, three-way match and bank rec. The TB route wasn't in its list.
   - So a TB worker stops answering anything, health probes included, for the whole encode of a 12–50 MB response. That is why TB fails B at 50k with memory to spare, and why the padded TB was killed in this phase.
4. **OOM kills: where the killed worker was.**
   - **JE 500k:** over 85% at +44.9 s, killed at +46.1 s in `json_response_builder.py:85` (response validation), after `_process_and_record` built the 500k-entry `to_dict()`.
   - **Payroll 500k:** killed at +39.8 s in `json_response_builder.py:100` (`dump_json`).
   - **Three-way match 250k:** killed at +22.0 s in `json_response_builder.py:85` (validation), after `three_way_match_engine.py:1148` `to_dict`.
   - **Bank rec 500k:** killed at +27.1 s inside the engine, not the response: `bank_reconciliation.py:858` `match_transactions` → `:1126` `_split_match_pass`. It crossed 85% at +17.6 s, in the one-to-one pass (`:793–830`).
   - **TB padded:** killed at ~349 s in response serialization on the event loop (item 3). Before that it spent over 240 s in the account classifier (item 7).
   - In every response-phase kill, the parsed rows had already been released (Sprint 1009). What fills memory is the result `dict` plus the pydantic model built from it plus the encoded body, all alive at once.
5. **A cancelled analysis, and an analysis killed before its response, still consume an upload.**
   - **Cancelled:** in all 27 E runs the allowance counter went up by 2 for one delivered result. The cancelled run kept running in its thread and was recorded.
   - **Killed:** every run whose worker was OOM-killed or recycled after the engine finished was counted, though the user got no result. Examples: JE 500k A (+1, 0 delivered), three-way match 100k B (+2, 1 delivered), payroll 250k C (+4, 3 delivered).
   - **Where:** `shared/testing_route.py:213` (`_process_and_record`) calls `maybe_record_tool_run(..., consumes_upload=True)` before `prebuilt_json_response` validates, encodes and sends. The three-way match and bank rec routes show the same counts.
   - This contradicts the metering rule in `shared/entitlement_checks.uploads_used_this_period` ("a run that fails costs nothing").
6. **Worker recycling kills an analysis that needs more than ~120 s after the recycle starts.**
   - Padded payroll A, main run: the busy worker logged `Shutting down` at +312 s (Gunicorn's max-requests recycle, 1,000 requests + jitter). It then stopped sending its heartbeat. At +430 s the arbiter logged `WORKER TIMEOUT (pid:26)` and SIGKILLed it, and the request was lost.
   - I confirmed the trigger separately: 2,200 `/health/live` requests on a fresh container recycled one worker. 429 answers count as requests.
   - Scenario F didn't hit this because every F analysis finished within 45 s of the signal.
   - In production every request counts toward the 1,000, Render's health checks included.
7. **Very long text cells make some tests extremely slow.** Neither shape is realistic, but both are allowed by the current limits.
   - **Padded TB** (100k accounts with ~1 KB names): over 240 s in `account_classifier.py:174` `_calculate_keyword_scores`, called per account from `audit/rules/balance.py:64` `detect_abnormal_balances_streaming`. Then `lead_sheet_mapping.py:751–760` `_assign_by_keywords`.
   - **Padded payroll** (100k rows with ~1 KB addresses): the time goes to `services/audit/payroll_testing/analysis.py:1973` `_test_duplicate_bank_accounts` → `shared/fuzzy_match.pairs_that_flag:342` → `ratio:312` → `similarity_at_least:28–32`, pairwise string similarity on 1 KB strings. In the diagnostic copy, where that worker happened not to recycle, the analysis took about 15 minutes.
8. **Exports of a 100 MiB file that can't be sent, or barely fit.**
   - Bank rec, bank file padded to 100 MiB: the CSV export request is 119.7 MiB, so the browser refuses it (Sprint 1012's check) and the user can't export the CSV. The match list carries the long descriptions.
   - JE 100k padded: the PDF and CSV requests are 103.5 and 102.9 MiB, within 7 MiB of the limit.
9. **Three-way match at 500k:** three 500k-document files are 157 MiB, so the request is refused 413 before any work. Three-way match's practical ceiling is set by the 110 MiB body limit across all three files: about 350k documents per file with these columns.

3. **Tests run**
   - **Load test:** 197 records in `results.jsonl`: 153 scenario runs (125 pass, 28 fail) and 44 recorded as "not run" because A had failed at that size.
     - Plus 12 diagnostic re-runs with py-spy (`results-diag.jsonl`) and the max-requests check.
     - The containers were removed afterwards (`teardown`); the images are kept.
   - **Harness:** `ruff check scripts/loadtest/` and `ruff format`: clean. The padded re-run and the extra sizes ran on the committed, formatted code.
     - The main matrix ran on the same logic before formatting. `ruff --fix` changed only imports and pairwise iteration.
   - **Frontend** (project verification step): `npm run build` passed. `npm test`: **279 suites, 2,690 tests passed**.
   - **Backend:** no backend code or tests changed, so I didn't run pytest.
   - **Data handling** for the new flow: synthetic data only, generated and kept on this machine outside the repo, sent only to local containers. Nothing reaches a deployed service. The Postgres database holds only the five load-test users and their runs.

## Needs the owner

Nothing stopped the work. The row-limit choice is order 20's input, as the manifest says. My reading of the numbers is in For the owner 1.

## For the owner to read

1. **Row limits, from these numbers.**
   - **Under the prompt's pass rule on the current code,** one limit for all ledger tools is **25,000 rows**, set by three-way match. TB passes to 25,000 as well.
   - **Per tool:** JE 100,000, AP 250,000, payroll 100,000, three-way match 25,000, bank rec 100,000, TB 25,000.
   - **What decides it:** at three-way match and TB 50,000 the binding constraint is the 2 s probe gap from items 6.1 and 6.3, not memory. On memory alone, all ledger tools pass B at 50,000.
   - **My recommendation: 25,000 for launch.** Re-measure after the response-encoding fixes, before raising it: the commands are in 5, and `--sizes 50000,75000` covers the next steps.
   - If 50,000 matters commercially, it is the probe gap you'd be accepting, not a memory risk. Users see a 2–3 s stall on light pages while two large analyses finish at once.
   - Either is under 250,000, so order 17's deferred 14D server rebuild isn't needed at either.
2. **Fix candidates, in the order I'd take them.** None was fixed here, as the prompt says.
   - (a) Record the upload only after the response is sent (6.5). It touches billing.
   - (b) Move the TB response into the worker thread like the other tools (6.3).
   - (c) Avoid the second encode in `prebuilt_json_response` (6.2).
   - (d) Decide how recycling should treat a long in-flight request (6.6). Gunicorn can't leave health checks out of the max-requests count, so the options are a longer `GUNICORN_TIMEOUT` or a higher max-requests.
   - (e) A cell-length limit far below today's `MAX_CELL_LENGTH` = 100,000 for the name and address columns (6.7).
3. **Light pages during two large analyses (D).**
   - Sign-in took 0.5–2.3 s.
   - The slowest `GET /auth/me` was 4.7 s (JE 100k), 5.1 s (TB 100k) and 9.1 s (three-way match 100k, where B fails). At every size that passes B it stays under 2 s, except JE 100k (4.7 s) and AP 250k (2.0 s).
   - The pass rule doesn't bound D, so these don't change any pass/fail above.
4. **Idle baseline is 19% of the limit.** Both workers boot at ~226 MiB RSS each, plus a ~32 MiB master, so an idle container already peaks at ~383 MiB. That leaves ~1,360 MiB under the 85% line for requests.
5. **Admission works as order 18 intended.**
   - C admitted exactly two of four in 25 of 27 runs.
   - The feared "refused by the busy worker while the other is idle" happened in 1 of 27 B runs.
   - A refused request never cost an upload.
6. **The JE results are conservative.** T15's split detection (JE 91% flagged from 50k up) makes the JE response and exports larger than a ledger with a wider chart of accounts would produce. A real 100k-line ledger probably fits more comfortably than these numbers say.
7. **Health-probe rate limit.** `/health/live` allows 60 a minute per client address. Render's health check and an uptime monitor stay well under it. Anything probing faster than once a second gets 429s, though those 429s still show the worker is alive.
8. **TB exports send the whole result back.** The TB PDF/CSV export request equals the analysis response (49.6 MiB at 100k), because there is no compact spec for `/export/pdf` or `/export/csv/trial-balance`. At the TB row limit (100k) this fits under 110 MiB, but the CSV doesn't need most of it.
9. **The TB page has no CSV export button.** The endpoint exists and works; I measured it directly.
10. **An unexplained log line.** In the main TB padded run the worker logged `Shutting down` 25 s before its OOM kill. That fits item 6.6 (the probes' request count), but I didn't confirm it for that run.
11. **Where the measurement may differ from production.**
    - The CPU is a CFS quota on a desktop, not Render's shared vCPU.
    - Postgres is local, without TLS (Neon is remote, with TLS).
    - The accounts are Enterprise, with no subscription row.
    - Memory behavior should carry over closely: same image, same limit, same kernel accounting. Wall times may be longer on Render.
12. **Harness limits.**
    - The client doesn't refresh the 15-minute access token. A run longer than 15 minutes, as in one diagnostic re-run, gets 401 on its exports afterwards. No measured run was that long.
    - In `--diag` runs, the sampler counts py-spy's own `grep` processes as worker exits, so diagnostic records show spurious "worker exited" entries. Those records are only for stacks; the measurements are in `results.jsonl`.
13. **Result files.** Raw results and stack dumps are on this machine at `%USERPROFILE%\paciolus-loadtest\` (`results.jsonl`, `results-diag.jsonl`, `diag/*.txt`, `summary.md`), not committed.
14. **The backend `.dockerignore` doesn't exclude `venv/`.** A local `docker build backend/` copies a developer's virtualenv into the image. Render builds from git, where `venv/` doesn't exist, so production is unaffected. Left alone; a one-line fix.
