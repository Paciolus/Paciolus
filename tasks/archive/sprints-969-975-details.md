# Sprints 969–975 Details (council 2026-12-15 follow-up)

> Archived from `tasks/todo.md` Active Phase on 2026-12-17. All seven merged and live 2026-12-17:
> 969 #461 `8d1b8c1e`, 970 #460, 971 #462 `f608abd6`, 972 #469 `bf27170e` + M-5 #470 `9e905c3d`,
> 974 #467 `71afbbf0`, 973 #468 `88aed572`, 975 #466 `f9e0b3a8`.

---

### Council 2026-12-15: Sprints 969–973 (969–971 IN PROGRESS — CEO go-ahead 2026-12-16; 972–973 planned)
> Report: [`reports/council-audit-2026-12-15.md`](../reports/council-audit-2026-12-15.md). 7 of 7 members: "Ready with
> conditions"; 0 P0, 5 P1. Each sprint starts by re-checking its *reported* (not ✔ verified) items. Wording changes on
> the site, memos or policies wait for the CEO (copy/claims rule).

#### Sprint 969: Launch blockers in the code (P1) — Complexity 5/10
**Status:** MERGED 2026-12-16 (#461, `8d1b8c1e`; CEO OK). CI caught the bank-rec render snapshot (fixed in `10b595cf`). **Agents:** Accounting Expert (A-01),
Guardian (G-05), Designer (D-11/12/17), Critic. Re-check: D-12 and D-17 (*reported*) confirmed — four overlays had no
dialog role/trap/Escape; 17 classes named shades the palette lacks (`bg-sage-900/30`, `text-sage-800`, …).
- [x] A-01 bank-rec memo bridge rebuilt (`compute_ending_balance_bridge`): adjusted bank = bank + deposits in transit
      + outstanding checks (signed); adjusted book = GL + bank credits not in books + bank charges not in books. The
      signed items come from `summary.matches` (or four explicit totals); with neither, or a balance missing, the memo
      prints the balances and **no verdict**. Labels fixed ("Bank-Only (not yet in the books)"). The live memo export
      sends neither matches nor ending balances, so today the section appears only in the sample memo, whose
      figures were made consistent (signed ledger total 4,743,420; difference 84,590; bank 1,329,590 so GL stays the
      balance-sheet 1,245,000) and `sample-reports/10_bank_reconciliation.pdf` regenerated. Hand-worked test:
      `test_sprint969_bank_rec_bridge.py` (bank 10,000 + DIT 1,200 − checks 1,150 = 10,050 = GL 10,040 + 25 − 15).
- [x] G-05 `_export_scope`: whole client trees only for personal clients and for firm clients the user created in
      the firm they belong to now, while active; elsewhere only authored rows (client rows, engagements, expectations,
      misstatements by `created_by`; comments etc. by `user_id`). Tool runs and follow-up items carry no author, so a
      removed member no longer receives them. `test_sprint969_export_scope.py` (5; 3 fail on the old code).
- [x] D-11 `ColumnMappingModal` + `WorkbookInspector` in E2 (sage-700 / clay-700 text, `btn-primary`/`btn-secondary`,
      2px corners, amounts/counts `font-mono`); sheet rows are now keyboard checkboxes (`role="checkbox"`). Mapping
      toolbar Export/Clear text → sage-700 / clay-700. All labels, ids, aria-* and behaviour kept.
- [x] D-12 shared `components/ui/ModalShell.tsx` (dialog/alertdialog role, `aria-modal`, labelled by its heading,
      focus trap, Escape, backdrop) on the workbook inspector, new-expectation form (backdrop stays inert, as before),
      delete-client and clear-mappings confirmations (alertdialog), and the column-mapping modal.
- [x] D-17 `lint_design_tokens.py` route-aware: files under `app/(marketing)`, `app/(auth)` and the marketing-only
      component folders are dark; every other UI file is light and its `text-sage-*`/`text-clay-*` must pass 4.5:1 on
      the light surface (dark fills and `dark:` variants excepted). 47 older findings in 17 files are held by
      `scripts/design_token_light_baseline.json` (a ceiling that may only fall — Sprint 973). Undefined palette shades
      are now a finding; the 17 found were replaced with real tokens.
- Verification: axe-core WCAG 2.0/2.1 A+AA with each overlay **open** (column mapping with the uniqueness warning,
  workbook inspector, mapping toolbar, clear-mappings, new expectation) on the production CSS, light theme, 1440 and
  390 px: 0 violations, no sideways overflow (fixed on the way: two unlabelled number inputs and a disabled-grey
  storage notice in the new-expectation form). The delete-client confirmation is covered by jest (role, name,
  Escape), not this harness. tsc, eslint, full jest, `npm run build`, `lint_design_tokens.py`, ruff, mypy (no new
  errors), pytest: bank rec (88), erasure/export (34+14), design-token lint (80).
- For the CEO (Sprint 972, wording): the bank-rec CSV still heads bank-only items "OUTSTANDING DEPOSITS (BANK ONLY)"
  and the app's match table labels bank-only items "Outstanding Deposit/Check" — the same mislabel as A-01.

#### Sprint 970: Before Stripe live (P2) — Complexity 4/10
**Status:** MERGED 2026-12-16 (#460, `904fa3ec`; CEO OK). A Codex P2 thread (the dedup release could delete a newer run's row) was fixed in `21b39581`; Docker Hub 429s needed one CI rerun.
- [x] C-07 dunning: mark CANCELED only after Stripe confirms; retry hourly; alert on `invoice.paid` for a dunning-canceled subscription
      — `_cancel_at_stripe` returns whether Stripe confirmed (already canceled / no such subscription count as confirmed);
      on failure the episode stays `THIRD_ATTEMPT_FAILED`, plan and tier unchanged, ERROR + Sentry alert, next hourly run
      retries. `invoice.paid` on a plan dunning canceled → alert (refund or reinstate by hand); access stays Free.
- [x] C-08 TB dedup row only after a successful analysis (or removed on failure) — re-checked: confirmed (row committed
      before analysis, never removed). Now released on any failure (400/403/500/503) in `routes/audit_pipeline.py`.
- Verification: `tests/test_sprint_970_dunning_and_dedup.py` (10, Stripe mocked, no calls) + dunning, payment-failure,
  dedup, audit-pipeline, batched-query, policy-guard tests — 105 passed; ruff clean; mypy no new errors.

#### Sprint 971: Tax-table source and operations (P1/P2) — Complexity 3/10
**Status:** PR OPEN — CEO OK 2026-12-16 (branch `sprint-971-tax-source-ops`); branch protection changed, merging when CI is green. **Agents:** Scout (O-*), Accounting Expert (O-10), Critic.
- [x] O-10 2026 SS wage base re-cited from IRS Tax Topic 751 (now states 2027's $192,300) to the archived
      Publication 15 (2026), `irs-prior/p15--2026.pdf` — figure unchanged ($184,500). `fetch_tax_tables.py` fails a
      yearly figure that cites a live page (`INDEXED_FROM`, `is_versioned`); runbook updated. Live
      `--check-built-in` 2026-12-16: exit 0, both years. Closes #454 once merged. The figure is the one the CEO signed
      off on 2026-12-05; only its citation moved (the docstring says so; it no longer claims a separate approval).
- [x] O-11 `backend-tests` 3.12 only with `pytest -n auto` (coverage measured once, there); Postgres job xdist, no
      coverage; 3.11 weekly (`backend-py311-weekly.yml`); conftest gives each xdist worker its own app DB and PG DB;
      hotfix fast path in `emergency-playbook.md` §6. Branch protection: "Backend Tests (Python 3.11)" dropped 2026-12-16 (CEO OK).
- [ ] O-12 homepage uptime monitor (Sentry 11126253): re-enable refused — no uptime-seat budget. **CEO: raise the
      Sentry pay-as-you-go budget (an extra uptime monitor is $1/month), then enable it.**
- [x] O-13 Sentry metric monitor 11297085 "API 5xx responses (production)": extrapolated span count of
      `is_transaction:true http.response.status_code:>=500` > 10 in 10 min → the outage email alert (6437341).
- [x] O-14 "Backend Docker Image Boots" made a required check 2026-12-16 (CEO OK). Docker Hub 429s → images now pulled
      from AWS's mirror (#464).
- [x] O-2 run 2026-12-16 (`scripts/load_test_parallel_uploads.py`, local, 2 uvicorn workers, 2 parse slots each):
      **two parallel 10 MB TBs (~240k rows each): both 200 in ~530 s, server peak ~3.5 GB (one process 2.0 GB)**; 25 MB:
      no answer in 900 s; 100 MB: no answer in 600 s, ~2.4 GB per worker. Render Standard has 2 GB, so a single
      upload far below the 100 MB limit can exhaust a worker. Real TBs are a few thousand rows (< 1 MB), so customers
      are not affected today, but the limit invites it. **Sprint 974 (P1, CEO-approved 2026-12-16):** cap TB rows / lower the
      TB upload limit (recommend ~100k rows / 10 MB, with a clear message) and profile the per-row hot path (240k rows
      should not take 9 minutes). The script now kills the whole server tree and defaults to 10 MB.
- [x] O-17 not a digest problem: `digest-mismatch: error` is download-artifact's input echo (the digests matched).
      The red runs were 11-01 the deleted Render DB, 11-14 Neon PITR 0.25 d (now 7 d), 12-02 a 29 h-old backup
      (GitHub cron lateness; Render cron dispatch since Sprint 913). None remains. `dr-test-monthly.yml` now names
      the failed integrity checks in the report, the issue and the error line.

#### Sprint 972: Claims and memo wording (P2/P3; CEO approves wording) — Complexity 3/10
**Status:** MERGED 2026-12-17 (#469, `bf27170e`); M-5 follow-up PR open. Wording approved by the CEO 2026-12-16 (review doc
https://claude.ai/artifact/XkKnMhaSWeNVCCEssohZ6p). **Agents:** Executor ×3 (memos, copy, code), Critic.
- [x] L-11 sample client "Example Company, Inc.", preparer/reviewer "Preparer Name (sample)" / "Reviewer Name (sample)",
      other "Meridian" names generic; 21 sample PDFs regenerated; the public JE sample PDF patched in place (its Sprint 865
      source file is not in the repo; pixel diff = names and scope line only); `je-memo-proof-summary` re-rendered.
- [x] L-12 memo scope "uploaded by the user for the period the user selected" (FASB + GASB templates, fallback, sampling
      "Period (entered by user)"); memo render snapshot regenerated (suggested-procedure picks are hashed on the client
      name, so some procedure wording rotates with the new name).
- [x] L-13 materiality "Rec" marker removed. D-13/L-20 one retention sentence ("within about 90 days").
- [x] L-16 "we aim to reply"; L-17 caption without a count; L-18 "Paciolus conventions"; L-21 Free formats on homepage +
      pricing chip; L-22 security-log list = what is persisted, and the impersonation event now actually persists
      (`auth.py` passes `db`; 2 tests); D-16 unused `/audit/adjustments` routes, schemas, components and tests removed,
      then the disclosure lines (OpenAPI −7 paths); D-18 "Checkout Complete" + trial text; A-04 "Book pretax income
      (lines 1 + 2)"; A-06 four round-amount tiers in the AP/payroll/revenue guides; A-07 three-way match tolerance.
- [x] M-5 (CEO 2026-12-16, option A): `/demo` offers the five headline sample memos (TB diagnostic, JE, AP, revenue, bank
      rec) under the tour; annual prices were already on `/pricing` (monthly/annual switch). The L-11 rename also covered
      the sample file names (`meridian_*.csv` → `example_company_*`); `test_demo_sample_memos.py` checks files, page
      counts and names.
- [ ] L-14, L-15, L-19 and the Terms part of L-1 added to the counsel package (Sprint 863) — counsel.
- Left for a follow-up: the JE and TB guides list round-amount tiers without $25,000; sample 13 says "within the period
  under examination" in a procedure step; the Data Handling v3.2 history note mentions adjusting entries.

#### Sprint 973: E2 for the remaining pages (P2) — Complexity 4/10
**Status:** PR OPEN (branch `sprint-973-e2-remaining`) — Vercel preview for the CEO before merge (visual change).
- [x] D-14 `/flux`, `/recon`, composite risk, heatmap, loan amortization, multi-currency, engagement workspace (+ its
      panels), settings billing/profile: PageMasthead, ruled sections, LedgerTable, HeadlineFigure; no gradients or
      pulse; green only sage-700 on buttons/links/active; clay-700 only on flagged/high. `/engagements` only redirects.
- [x] D-15 workspace tabs: tablist/tab/tabpanel roles, aria-selected/controls, arrow + Home/End keys, roving tabindex,
      underline + weight for the active tab, sideways scroll on phones (`WorkspaceDetailTabs.test.tsx`).
- [x] D-19 `aria-current="page"` on the active toolbar / drawer / mega-menu link; profile dropdown pulse removed.
- [x] CEO wording (decisions doc items 20–22, approved 2026-12-17): delete-client confirmation now "You can't undo this
      in the app." + "The client, its workspaces and saved history are archived, not erased; deleting your account
      removes them."; Recon page title "Reconciliation Scoring" (was "Reconciliation Intelligence"); composite risk
      overall tier kept as a badge.
- [x] axe (WCAG 2.1 A/AA) + overflow sweep, signed in, local production build with the CI E2E seed account: all 10 pages
      at 1440 and 390 — 0 violations, 0 sideways overflow. Found outside scope: `/login` has two serious axe findings
      (`aria-toggle-field-name`, `color-contrast`) — follow-up.
- Checks: tsc, eslint, `npm run build`, jest 2,584/265, design-token lint (light baseline 47 → 46), frontend guard
  tests 145.

#### Sprint 974: Trial balance size cap and parse speed (P1; CEO-approved 2026-12-16) — Complexity 4/10
**Status:** PR OPEN (branch `sprint-974-tb-size-cap`). **Agents:** Executor, Critic.
- [x] Profiled in process (cProfile, generated TBs; no server, so the machine stays responsive): **80% of a TB run was
      account classification** — each account classified ~8 times (abnormal balances, concentration ×3, equity, rounding,
      lead sheets, classified list), each ~220 regex searches. `AccountClassifier.classify` now memoises per run on
      (name, balance), cleared when overrides change, returning a copy. 5k rows 8.2 s → 2.2 s; 10k 16.0 s → 4.2 s.
- [x] Cap: `TB_MAX_ROW_COUNT = 100_000` (`shared/upload_pipeline.py`), enforced during ingestion (single- and
      multi-sheet) before classification runs: a 400 naming the limit and pointing a ledger to Journal Entry Testing.
      Ledger tools keep the 500k limit. Wording CEO-approved 2026-12-17 (decisions doc item 5).
- [x] Measured at the cap (in process): 99k rows 57 s, peak 441 MB; 50k rows with the response built: 30 s, 382 MB, a
      40 MB JSON body (the generated file is 25% abnormal accounts, a worst case). One upload at the cap fits Render's
      2 GB; four at the cap at once (2 workers × 2 parse slots) could still exceed it. Follow-up if it matters: one TB
      parse slot per worker. The server load test was not rerun (it froze this machine before).
- Tests: `tests/test_sprint974_tb_size_cap.py` (memo equivalence, no aliasing, overrides, once-per-run; cap at/over,
      streaming refusal).

#### Sprint 975: Figure currency (P1; CEO-approved 2026-12-16) — Complexity 5/10
**Status:** IN PROGRESS (branch `sprint-975-figure-currency`). **Agents:** Scout (inventory), Accounting Expert (sources), Critic.
Standard: automation finds changes, a person approves them, users see sources and dates (`docs/runbooks/figure-currency.md`).
- [x] Step 1a: source currency register `backend/source_currency.py` (14 sources) + `tests/test_source_currency.py`:
      structure always enforced; overdue sources warn until `FAIL_FROM` 2027-02-01, then fail CI.
- [x] Step 1b: benchmark data date — `BENCHMARKS_COMPILED_ON` (2025-01-01) is the one date for engine, API and register;
      the dataclass default no longer stamps the request time.
- [x] Step 2a: `tax-tables-fetch.yml` runs year-round (monthly Feb–Sep, built-in check only; weekly Oct–Jan as before).
- [x] Step 2b: the Render backup trigger (`dispatch_backup.py`) also dispatches `tax-tables-fetch.yml` on its cron days
      (Mondays Oct–Jan, the 1st Feb–Sep; the 02:17 UTC slot only); no new Render service. A failed tax dispatch fails the Render run.
- [~] Step 1c: first review. **Done 2026-12-16:** US federal holidays (matches 5 U.S.C. §6103, 11 holidays), ISO 4217
      (XCG and ZWG were missing → added), 21% corporate rate (§11(b)), M-3 $10M threshold (Rev. 06/2025); PCAOB and IAASB
      (AS 2310 retitled "The Auditor's Use of Confirmation" for FY ending ≥ 15 Jun 2025; ISA 600 (Revised) full title —
      both registry titles corrected, CEO-confirmed 2026-12-17); FASB/IASB (titles unchanged; IFRS 18 replaces IAS 1
      from 2027, going concern → IAS 8; ASU 2025-05 AR expedient); COSO (2013 framework stands). **ACFE (CEO OK 2026-12-16):** the 2026
      edition still describes billing schemes and ghost employees (pp. 13, 106) → citations now "ACFE 2026". **Pub 946:** every MACRS table matches the 2025
      PDF; `scripts/check_pub946.py` re-checks it on the tax-check schedule. **AICPA AU-C:** all six titles match the AICPA's August 2026 PDF. **Benford + benchmarks:** accepted by the CEO 2026-12-16 (published
      restatements of Nigrini 2012; benchmark values disclosed as Paciolus reference values). **All 15 sources checked.**
- [x] ISA 240 / ISA 570 (decisions doc item 1, CEO-approved 2026-12-17): memos cite "ISA 240 (Revised): The Auditor's
      Responsibilities Relating to Fraud in an Audit of Financial Statements" (JE, payroll, revenue, AP methodology intro +
      disclaimer reference) with the line "For periods beginning before 15 December 2026, the earlier versions apply."
      (`TestingMemoConfig.standards_note`); going concern disclaimer cites "ISA 570 (Revised 2024)" with the same line;
      registry editions + `citations.ts` updated.
- [x] IAS 1.25–26 (item 2): no rendered PDF text cited it (docstrings only); docstrings and the registry note now read
      "IAS 1.25–26 (IAS 8 from 2027)".
- [x] Step 1d: `Standard` gains `edition` and `revision_note`; filled for AS 1105, 1215, 2310, ISA 240, 315, 540, 570, 600 and IAS 1.
- [x] Step 3 (pattern CEO-approved 2026-12-17, item 23): `source_currency.sources_line()` builds "Sources and dates: …,
      checked D. Figures and standards can change; each one is listed on Sources." from each entry's `line_label`
      (standards and the W-2/1099 tax figures stay out of the line). Shown on 22 tool pages (`DisclaimerBox sourcesFor`,
      a test checks every page but W-2/1099), at the foot of all 18 memos (`build_disclaimer(sources_tool=…)`, keyword
      required), in the TB report's Limitations and the TB Excel summary. Memos and Excel say "Sources
      (paciolus.com/sources)" since they are read off the site. CSV exports are left alone (an extra row breaks re-import).
      `/sources` gains a dated change log (`CHANGE_LOG`, five entries). The frontend reads
      `content/source-dates.generated.ts` (`scripts/generate_source_dates.py`; a test fails if it is stale).
