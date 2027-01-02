# Pre-launch prompt queue

One row per pre-launch prompt, in run order. The prompt text is in the file named in each row; nothing here repeats it.

- **Run** says how a row may be run. `batch`: it can run unattended. `you`: it needs you first, for the reason under Needs first. `waiting`: the prompt isn't written yet.
- **After** lists the orders that must be finished before this one starts. Blank means only the order of the table matters.
- A row is finished when `reports/` holds its report and the report's first line is `STATUS: done`.

To let a `you` row run in a batch once you've supplied what it needs, change its Run cell to `batch`.

| Order | Prompt | File | Run | After | Needs first | Stage | Codex findings |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | 1 · Two security patches | prompts/01-p01-two-security-patches.txt | batch |  |  | Fixes | DEP-01, DEP-02 |
| 2 | 19 · Agent instructions and sprint verification | prompts/02-p19-agent-instructions-and-sprint-verification.txt | batch |  |  | Fixes | ROT-01, ROT-12, ROT-14, ROT-58, ROT-59, ROT-70, ROT-71, ROT-74 |
| 3 | 2 · Exact CSV row count | prompts/03-p02-exact-csv-row-count.txt | batch |  |  | Fixes | PERF A-07, B-08 |
| 4 | 3 · Practice settings that save | prompts/04-p03-practice-settings-that-save.txt | batch |  |  | Fixes | CHG-30 |
| 5 | 4 · Half-up rounding in matching and sampling | prompts/05-p04-half-up-rounding-in-matching-and-sampling.txt | batch |  |  | Fixes | PERF A-09, CHG-07 |
| 6 | 5 · AP duplicate pairs and journal account pairs | prompts/06-p05-ap-duplicate-pairs-and-journal-account-pairs.txt | batch |  |  | Fixes | PERF A-04, B-05, B-10 |
| 7 | 6 · Billing promises | prompts/07-p06-billing-promises.txt | batch |  |  | Fixes | CHG-01, CHG-02, CHG-03, part of CHG-05 |
| 8 | 7 · Skipped tests and revenue labels | prompts/08-p07-skipped-tests-and-revenue-labels.txt | batch |  |  | Fixes | CHG-31, CHG-33 |
| 9 | 8 · Wording that matches the engines | prompts/09-p08-wording-that-matches-the-engines.txt | batch |  |  | Fixes | CHG-35, CHG-37, CHG-08 |
| 10 | 21 · Safeguards that say more than they do | prompts/10-p21-safeguards-that-say-more-than-they-do.txt | batch |  |  | Fixes | ROT-02, ROT-06, ROT-07, ROT-08, ROT-57 |
| 11 | 22 · Admin billing actions | prompts/11-p22-admin-billing-actions.txt | batch |  |  | Fixes | ROT-10, ROT-11, ROT-26 |
| 12 | 20 · Operations documents and environment examples | prompts/12-p20-operations-documents-and-environment-examples.txt | batch |  |  | Fixes | ROT-03, ROT-04, ROT-05, ROT-15, ROT-18, ROT-19, ROT-21, ROT-33, ROT-55, ROT-60, ROT-61 |
| 13 | 52 · Codex full-sweep fixes | prompts/13-p52-codex-full-sweep-fixes.txt | batch |  |  | Fixes | Codex full sweep 2026-12-30: F-001 to F-004 |
| 14 | 9 · Grouped evidence for pair tests | prompts/14-p09-grouped-evidence-for-pair-tests.txt | batch | 5, 6 | Decision 2 approved 2026-12-22 | Capacity | PERF A-01, B-03, B-04 |
| 15 | 15 · Lossless matching indexes | prompts/15-p15-lossless-matching-indexes.txt | batch | 5 |  | Capacity | PERF A-05, A-06, B-06, B-07, B-14, B-15 |
| 16 | 23 · Large responses built off the event loop | prompts/16-p23-large-responses-built-off-the-event-loop.txt | batch |  |  | Capacity | PERF B-01 |
| 17 | 14 · Exports that always fit | prompts/17-p14-exports-that-always-fit.txt | batch | 14 | Decision 17 approved 2026-12-22. It still stops at item 14D for your go-ahead | Capacity | PERF A-02, B-02 |
| 18 | 12 · Memory admission through the whole request | prompts/18-p12-memory-admission-through-the-whole-request.txt | batch |  |  | Capacity | PERF A-03, B-09 |
| 19 | 18 · Load test inside a 2 GB container | prompts/19-p18-load-test-inside-a-2-gb-container.txt | batch | 14-18 | Docker confirmed running 2026-12-22. You read the results and choose the row limit (that choice gates order 20) | Capacity | Both efficiency reports |
| 39 | 38 · Response-phase fixes and re-measure | prompts/39-p38-response-phase-fixes-and-re-measure.txt | batch | 19 |  | Capacity | Order 19 report §6 |
| 20 | 13 · Row limits and every statement of them | prompts/20-p13-row-limits-and-every-statement-of-them.txt | batch | 19, 39 | LIMITS filled in 2026-12-24 from order 39 (owner approved per-tool limits) | Capacity | PERF A-12 |
| 40 | 39 · Response validation stall and re-measure | prompts/40-p39-response-validation-stall-and-re-measure.txt | batch | 39 | Owner approved 2026-12-24 | Capacity | Order 39 report |
| 21 | 10 · Flag counts and severity in workpapers | prompts/21-p10-flag-counts-and-severity-in-workpapers.txt | batch |  | Decisions 5 and 6 approved 2026-12-23; 10D approved | Workpapers | CHG-36, CHG-32 |
| 22 | 24 · A methodology record in every workpaper | prompts/22-p24-a-methodology-record-in-every-workpaper.txt | batch |  | Nothing to supply, but it stops after journal entry testing for your approval of the layout. Owner 2026-12-25: run unattended; answer the layout question on resume | Workpapers | CHG-19 |
| 23 | 25 · Test counts taken from the registry | prompts/23-p25-test-counts-taken-from-the-registry.txt | batch |  |  | Workpapers | ROT-73 |
| 24 | 11 · Legacy .xls reader | prompts/24-p11-legacy-xls-reader.txt | batch |  | Decision 3 approved 2026-12-23 (keep .xls) | Workpapers | PERF A-08, B-11, DEP-04, ROT-56 |
| 25 | 27 · Two input checks | prompts/25-p27-two-input-checks.txt | batch |  |  | Workpapers | PERF A-15, ROT-63 |
| 26 | 16 · Published facts: Terms, guide, retention, plan changes | prompts/26-p16-published-facts-terms-guide-retention-plan-changes.txt | batch | 37 | Decision 8 approved. Stopped 2026-12-24 for the owner to read the Terms/Privacy/DPA wording table (16 rows). Backup clause counted from deletion (approved). Owner approved the whole table 2026-12-24; the edits are order 42 | Workpapers | CHG-04, CHG-06, CHG-09, CHG-15 |
| 27 | 17 · Public sample reports | prompts/27-p17-public-sample-reports.txt | batch | 8, 9, 14, 21, 22, 43, 44 | Stops before any website statement about a sample changes | Workpapers | CHG-34 |
| 32 | 31 · Settings and features with no effect, hidden | prompts/32-p31-unused-settings-and-parked-features-hidden.txt | batch |  | Approved 2026-12-23 (weighted materiality hidden; decision 18 parks four features) | Workpapers | Order 4 report; decision 18 |
| 33 | 32 · Skipped tests out of the composite score | prompts/33-p32-skipped-tests-out-of-the-composite-score.txt | batch |  | Approved 2026-12-23 | Workpapers | Order 8 report |
| 34 | 33 · Three safeguard decisions | prompts/34-p33-three-safeguard-decisions.txt | batch |  | Approved 2026-12-23 | Fixes | Order 10 report |
| 35 | 34 · AR credit memos and payroll shared-account evidence | prompts/35-p34-ar-credit-memos-and-payroll-shared-evidence.txt | batch |  | Approved 2026-12-23 | Fixes | Order 17 report |
| 36 | 35 · Export sharing: create, list and revoke | prompts/36-p35-export-sharing-create-list-revoke.txt | batch |  | Decision 9 approved 2026-12-23 (before the first Professional or Enterprise account) | Fixes | Decision 9 |
| 37 | 36 · Closed-account data deleted on schedule | prompts/37-p36-closed-account-data-deleted-on-schedule.txt | batch |  | Approved 2026-12-23. Ships in dry run; asks before deleting from a tamper-evident audit chain | Fixes | Order 26 lead (Terms §12.3, DPA) |
| 38 | 37 · Team Dashboard that matches its API | prompts/38-p37-team-dashboard-matches-its-api.txt | batch | 32, 34 | DEFINITION filled in 2026-12-24 (owner approved the recommendation) | Fixes | ROT-32 |
| 41 | 40 · Terminations and unverified accounts | prompts/41-p40-terminations-and-unverified-accounts.txt | batch | 37 | Owner answered order 37's questions 2026-12-24 | Fixes | Order 37 report |
| 42 | 41 · Approved legal and policy wording | prompts/42-p41-approved-legal-and-policy-wording.txt | batch | 20, 26, 41 | Owner approved every row 2026-12-24 (order 26 T1–T7, P1–P7, D1–D2, backup clock from deletion, T1 pricing-page wording, P7 row; order 20's two policy passages; order 41's Privacy sentence) | Workpapers | Orders 20, 26, 41 reports |
| 43 | 42 · Trigger words out of public copy and memo text | prompts/43-p42-trigger-words-out-of-public-copy-and-memo-text.txt | batch | 22 | Owner decided 2026-12-27: public site withholds concealment-signal examples only (JE, AP, suspense, related party); memos follow order 22's full withheld set | Workpapers | Order 22 report, owner items 3 and 4 |
| 44 | 43 · Memo and score fixes before the samples | prompts/44-p43-memo-and-score-fixes-before-the-samples.txt | batch | 22 | Owner approved 2026-12-27, including the combined-sheet score change (44B) | Workpapers | Order 22 report, owner items 5–7 and two noticed items |
| 45 | 44 · Accounting and audit citations made right | prompts/45-p44-accounting-and-audit-citations-made-right.txt | batch | 22, 43, 44 | Owner 2026-12-27: make the citations the best they can be; rules R1–R7 in the prompt (registry as the one source, official titles, nothing superseded, relevance, the four open questions settled by the registry) | Workpapers | Order 22 report, citation conflicts; 2026-12-27 registry check |
| 46 | 45 · Defects the samples show | prompts/46-p45-defects-the-samples-show.txt | batch | 27, 43, 44, 45 | Owner approved 2026-12-28: fix all of order 27's 18 defects, memo covers from the engagement, the ifac.org links, the suspense wording, the signed-in pages' words and the keyword substring match, then rebuild the samples | Workpapers | Orders 27, 43, 45 reports |
| 47 | 46 · Tax year 2027 and choosing the tax year | prompts/47-p46-tax-year-2027-and-tax-year-choice.txt | batch | 46 | Owner approved 2026-12-28: ty2027 from the IRS and SSA sources, left for the owner's sign-off; one tax-year control wherever a year applies | Workpapers | Issue #410 |
| 48 | 47 · Deletion job alarm without Sentry, one run per hour | prompts/48-p47-deletion-job-alarm-without-sentry.txt | batch | 47 | Owner approved 2026-12-28: free outside alarm (Sentry free plan has one cron monitor); stop interval jobs running once per worker | Operations | Sentry email 2026-12-28 |
| 49 | 48 · Safe dependency updates | prompts/49-p48-safe-dependency-updates.txt | batch | 48 | Owner approved 2026-12-28: Dependabot #448, #450, #490, #491, #505, #506, #507 in one step | Dependencies | Dependabot |
| 50 | 49 · ESLint 10 | prompts/50-p49-eslint-10.txt | batch | 49 | Owner approved 2026-12-28: major updates before launch; Dependabot #494 | Dependencies | Dependabot |
| 51 | 50 · Stripe 17 | prompts/51-p50-stripe-17.txt | batch | 49 | Owner approved 2026-12-28: major updates before launch; Dependabot #496 | Dependencies | Dependabot |
| 52 | 51 · Python 3.15 | prompts/52-p51-python-3-15.txt | batch | 51 | Owner approved 2026-12-28: major updates before launch, only if every dependency supports 3.15; Dependabot #497 | Dependencies | Dependabot |
| 28 | 26 · Monitoring and build safety | prompts/28-p26-monitoring-and-build-safety.txt | batch |  |  | Operations | DEP-03, DEP-12, DEP-13, ROT-37, ROT-69 |
| 29 | 29 · Tests and guards that check what they claim | prompts/29-p29-tests-and-guards-that-check-what-they-claim.txt | batch |  |  | Clean-up | ROT-13, CHG-11, ROT-28, ROT-29, ROT-30, ROT-31, ROT-68 |
| 30 | 28 · Unused code, removed in stages | prompts/30-p28-unused-code-removed-in-stages.txt | batch | 1-29, 32-52 |  | Clean-up | ROT-22, ROT-27, ROT-38 to ROT-51, ROT-64 to ROT-67, ROT-71, ROT-72, ROT-75 to ROT-107 |
| 31 | 30 · History out of the comments | prompts/31-p30-history-out-of-the-comments.txt | batch | 1-30, 32-52 |  | Clean-up | ROT-20, ROT-34, ROT-35, ROT-36 |
