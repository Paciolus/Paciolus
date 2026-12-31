# Paciolus Full Sweep Audit — 2026-12-30

> Codex, read-only full sweep (`docs/prompts/CODEX_FULL_SWEEP.md`) of `main` at `0c0aeab4ec4fbc9241111c5c71004ff93578e013`. Relayed by the owner on 2026-12-30 and saved here verbatim (tables re-set as Markdown). Fixes: pre-launch order 13 (`tasks/prelaunch/prompts/13-p52-codex-full-sweep-fixes.txt`).

## Executive Summary

Four findings across the six phases comprise two medium and two low severity issues. The most consequential are a regression test that passes even when no sign reversal is detected and a depreciation calculation that rounds through binary floating point before deciding whether to flag a variance. This is a partial static review of Paciolus/Paciolus main at 0c0aeab4ec4fbc9241111c5c71004ff93578e013, with no application execution, live service testing, package installation or network dependency audits.

## Regression Check — Known Bug Status

The pointer at docs/audit/BASELINE.md:3–15 supersedes the archived architecture. Status uses §7 of docs/archive/AUDIT_BASELINE-superseded-2026-11-20.md and the current implementation. RESOLVED applies to the cited path. PARTIAL includes cases where rendering or end-to-end parity remains unverified.

| Bug | Status | Evidence |
| --- | --- | --- |
| Suggested procedures rotation | STILL PRESENT | backend/shared/follow_up_procedures.py:1115–1134 deliberately repeats the same suggestion for a given seed, tool and test. backend/ap_testing_memo_generator.py:298 omits the seed. Stable wording is now documented behavior. |
| Hardcoded risk labels | PARTIAL | backend/engagement_dashboard_engine.py:245,305–314 computes the aggregate tier. Lines 167,178 default missing report tiers to low independently of score. |
| PDF overflow | PARTIAL | backend/shared/drill_down.py:91–98 wraps cells and backend/pdf/chrome.py:112 handles long text. No full render sweep. |
| Orphaned ASC 250-10 | RESOLVED | No literal match in searched production sources. backend/standards_registry.py:271 names the broader ASC 250. |
| PP&E escaping | RESOLVED | backend/shared/drill_down.py:98 escapes cells with user_text. backend/pdf/components.py:138–143 also handles already escaped data. |
| Identical data quality | PARTIAL | backend/shared/data_quality.py:57–72,133–136 weights field completeness across input rows. Equal fill rates legitimately tie. Per-account differentiation remains unverified. |
| Empty drill-down stubs | PARTIAL | backend/shared/drill_down.py:64–98 builds actual PDF rows. Browser click paths unverified. |
| Dashboard vs PDF | PARTIAL | backend/engagement_dashboard_memo.py:80,115 consumes dashboard scores. backend/engagement_dashboard_engine.py:137–181,305–314 caps the fallback and aggregate at 100, but takes incoming composite scores directly. Original UI example unverified. |
| Identical procedure language | RESOLVED | backend/shared/follow_up_procedures.py:1128–1134 selects by tool and test. backend/bank_reconciliation_memo_generator.py:608,646 uses distinct keys. |

## Findings

### F-001: The sign-change regression test can pass with zero reversals
- **Severity** MEDIUM
- **Category** Correctness
- **Evidence** backend/tests/test_flag_regressions.py:458–476 accepts the substring "sign" anywhere in serialized output. backend/multi_period_comparison.py:222,440,912,1032 always includes the sign_change counter, even at zero. The first condition therefore succeeds without examining any movement.
- **Impact** A regression in revenue reversal classification can pass CI. This establishes a test defect, not a current classification error.
- **Recommendation** Assert the affected account and exact movement. Include a same-sign control.
- **Repair Prompt** [MEDIUM] Goal: Make the RPT-02 reversal test sensitive to missed classifications. Files: backend/tests/test_flag_regressions.py. Action: Require exactly one sign_change for account 4000 and a count of one. Keep both periods credit-side in a control and require zero changes of that type.

### F-002: Depreciation estimates lose precision before the variance decision
- **Severity** MEDIUM
- **Category** Correctness
- **Evidence** backend/services/audit/fixed_asset_testing/analysis.py:1646–1670 divides elapsed days by 365.25 and raises a float factor to a fractional power. Converting that result back to Decimal cannot recover lost digits. The resulting estimate determines the closest convention, tolerance and severity.
- **Impact** A variance very close to a boundary can fall on the wrong side. No actual misclassified customer record was observed.
- **Recommendation** Use Decimal day fractions and powers with explicit precision and round only at the prescribed monetary boundary.
- **Repair Prompt** [MEDIUM] Goal: Preserve decimal precision through depreciation comparisons. Files: backend/services/audit/fixed_asset_testing/analysis.py, backend/tests/test_fixed_asset_testing.py. Action: Keep both elapsed-year calculations and declining-balance powers in Decimal. Test fractional years, salvage caps and values immediately below, at and above each cutoff.

### F-003: Checkout analytics still takes the first Stripe item
- **Severity** LOW
- **Category** Billing
- **Evidence** backend/billing/webhook_handler.py:322–336 maps the first plan interval to an analytics event. An explicit empty data list raises IndexError. A missing interval defaults to monthly. backend/billing/subscription_manager.py:90–103 already excludes seat prices in normal sync.
- **Impact** Mixed intervals can mislabel analytics and an empty list interrupts event processing. This is a residual part of the March billing issue. Seat mutation itself uses a dedicated selector at backend/billing/checkout_orchestrator.py:383–396.
- **Recommendation** Share base-plan selection and explicitly handle missing data.
- **Repair Prompt** [LOW] Goal: Make checkout analytics independent of item order. Files: backend/billing/webhook_handler.py, backend/billing/subscription_manager.py. Action: Use the resolved base interval. Test reversed item order and missing, empty and seat-only collections without fabricating a monthly interval.

### F-004: The PDF can omit a debit or credit marker
- **Severity** LOW
- **Category** Correctness
- **Evidence** backend/pdf/sections/diagnostic.py:932–945 subtracts two floats to determine the side. For example, decimal strings 1000000000000000.01 and 1000000000000000.00 convert to equal binary64 values. The helper returns an empty suffix for that pair.
- **Impact** Near-offsetting large values can lose the side in presentation. The helper does not change ledger totals. Reachability at this magnitude through every upload format is unverified.
- **Recommendation** Compare exact decimal operands before formatting.
- **Repair Prompt** [LOW] Goal: Preserve the sign of small net amounts in ledger labels. Files: backend/pdf/sections/diagnostic.py. Action: Compare Decimal operands in _balance_side. Test reversed inputs, equal balances, missing values and unsigned amount-only rows.

## Verification notes

### Phase 2 — Data handling
Applied docs/04-compliance/DATA_HANDLING_ARCHITECTURE.md:45–52,73–81,136–142. Summaries, flagged account names, temporary FX tables and shared exports have distinct permissions. Archiving is distinct from deletion.
- backend/main.py:74–81 aligns multipart spooling with the body limit. backend/engagement_export.py:173 uses BytesIO and backend/shared/xlsx_in_memory.py:44–53 blocks openpyxl temporary files.
- backend/retention_cleanup.py:22–39,61–76,118–127 uses configurable archive and security-event cutoffs. backend/routes/auth_routes.py:595–611 reauthenticates before erasure. backend/services/account_erasure.py:283–290,420 covers object and SQL deletion. Deployed cutoffs, backup expiry, FX cleanup timing, every migration and all deletion cascades remain unverified.
- backend/main.py:88–102 wires Sentry scrubbing. backend/routes/audit_pipeline.py:293,326 logs the exception class or a fixed message. Seven direct browser setItem sites reviewed included navigation, recent command IDs, plan choice and preferences, e.g. frontend/src/contexts/CommandPaletteContext.tsx:85 and frontend/src/lib/authFlowState.ts:38. The old financial fallback was absent from these sites. No exhaustive indirect storage, Redis, IndexedDB, metrics or telemetry trace.

### Phase 3 — Defensive controls
- backend/auth.py:856–874,968–982 binds CSRF ownership to refresh rotation and handles competing refreshes. Cookie settings depend on deployment at backend/routes/auth_routes.py:114–123. CORS reads configured origins at backend/main.py:307. JWT issuance, verification mail, every revocation path and deployed headers were not fully validated.
- backend/shared/upload_pipeline.py:85–87,141 selects archive expansion limits. backend/bank_reconciliation.py:1467–1472 sanitizes CSV text. No hostile inputs or parser stress tests were run.
- backend/billing/webhook_service.py:43,53–69 verifies signatures and records event IDs for deduplication. See F-003 for analytics.
- backend/requirements.txt pins FastAPI 0.168.5, pandas 3.1.2 and PyJWT 2.15.1. The Next and React ranges in frontend/package.json resolve to 16.5.3 and 19.3.1 in frontend/package-lock.json. No specific affected version confirmed. CVE status remains unverified.

### Phase 4 — Diagnostic evidence
Numbers alone refer to lines in backend/tests/test_flag_regressions.py. Other test names omit backend/tests/test_ and .py. These are static expectations. "Case" indicates a fixture, with no assurance of correct classification. A dash means no direct revenue denominator in the cited operation. "?" means unverified.

| RPT and operation | Empty | Unexpected negative | Zero revenue | Single row |
| --- | --- | --- | --- | --- |
| 01 TB | Blocking failure, audit_core 386–394 | Direction depends on classification¹ | ? | 318–335 accepts count alone |
| 02 Comparison | Zero movements, multi_period_comparison 462–465 | Sign flip, F-001 | ? | Increase case, multi_period_comparison 467 |
| 03 JE | Valid result, je_testing_engine 106 | 479–485 checks existence | — | 338 case |
| 04 AP | Valid result, ap_testing_engine 78 | 488 case | — | 346 case |
| 05 Payroll | Valid result, payroll_testing_engine 85 | 497 case | — | 352 case |
| 06 Revenue | Zero score, revenue_testing 1260 | 506 case | 892 all-zero case | 358 case |
| 07 AR | Valid result, ar_aging_engine 77 | 515 credit case | ? | 364 case |
| 08 Assets | Zero score, fixed_asset_testing 1171 | Negative cost flagged, fixed_asset_testing 581 | — | 370 case |
| 09 Inventory | Zero score, inventory_testing 1222 | Quantity and cost cases, inventory_testing 596–610 | — | 376 case |
| 10 Bank | No matches, bank_reconciliation 315 | 524 case | — | 382 paired case |
| 11 Match | No matches, three_way_match 1122 | 537 case | — | 389 one per source |
| 12 Sampling | Raises, sampling_engine 654 | ? | — | ? |
| 13 FX | No conversion, currency_engine 300 | 546 case | — | ? |
| 14 Ratios | Zero assets, ratio_analysis 97 | ? | Gross margin unavailable, ratio_core 312–318 | Aggregated inputs, 1133 |
| 15 Flux | 930 empty prior only | ? | ? | 1153 matched account |
| 16 Profile | Zero count and empty buckets, population_profile_engine 83 | 558 case | 943 assets only | 398 case |
| 17 Benchmark | ? | 568 ratio case | Depends on supplied ratio | 405 case |
| 18 Composite | 957 no assessments | 574–586 checks existence | — | 410 case |
| 19 Expenses | Zero categories, expense_category 72 | 589 case | Percentage absent, expense_category 79–86 | Same one-expense fixture |
| 20 Accruals | Zero balance, accrual_completeness 373 | 599 case | Division guarded² | 422 case |
| 21 Anomalies | Same engine as 01, 829 | Same direction rule¹ | ? | Same engine as 01 |

¹ backend/tests/anomaly_framework/COVERAGE_MAP.md:12–24 maps rounding, suspense, abnormal signs, related parties, four concentration types, imbalance and equity signals. Unknown classifications and suppressed categories limit detection. Weekend injection simulates an intercompany mismatch rather than a dated transaction (backend/tests/anomaly_framework/generators/weekend_posting.py:3–9). Missing offsets may show only as imbalance. Balanced duplicate pairs evade that check, while JE and AP have separate transaction rules. These documented limitations are excluded from finding counts. Individual generators were not replayed.

² backend/accrual_completeness_engine.py:652–653.

**Precision inventory.** A syntax scan of 444 production Python modules looked for explicit float calls directly participating in binary operations. Beyond F-002 and F-004, review monetary thresholds at backend/multi_period_comparison.py:125, quartile subtraction at backend/population_profile_memo.py:57, and adjusted equity at backend/pdf/sections/ratios.py:101–124. Other candidates include ratios, scores and statistics, where conversion alone does not demonstrate a monetary defect.
- Under backend/ the remaining candidates were account_risk_heatmap_engine.py:73, pdf/sections/loan_amortization.py:48, ratio_engine.py:2518, revenue_testing_memo_generator.py:344,361, shared/testing_enums.py:178,180,183 and sample-only sample_report_data.py:590–591,598.
- Under backend/services/audit/ they were fixed_asset_testing/analysis.py:1107, flux/analysis.py:225, inventory_testing/analysis.py:965, payroll_testing/analysis.py:1475 and revenue_testing/analysis.py:1341,1385. The scan cannot resolve implicit floats, aliases or all downstream arithmetic.

### Phase 5 — Architecture and contracts
Weekly review checks access and passes trusted user and organization IDs at backend/routes/billing.py:413–431. Membership lookup filters by organization at backend/billing/analytics.py:40–49. This addresses the archived global-scope issue in that path. A source search counted 334 query calls. Full tenant tracing across those calls, SQL expressions, exports and admin paths remains incomplete.

The snapshot has 230 path keys in scripts/openapi-snapshot.json. The 241 Python decorated handlers counted separately can share paths. Counts cannot establish drift. backend/main.py:60–61,222 serializes Decimal as strings. TypeScript parity and normalized error envelopes were not exhaustively checked. .github/workflows/ci.yml:35–55,184–208 documents blocking dependency jobs, describes the OpenAPI branch-protection caveat and configures artifact upload and coverage. All scanned uses lines contained commit pins. Live branch rules, secret scope and artifact provenance remain unverified.

### Phase 6 — Rate limits
185 of 241 decorated handlers contained a direct limiter.limit reference. The remainder cannot be classified by decorator count alone. backend/shared/rate_limits.py:462,580 specifies a 60/minute default and explains overrides. backend/routes/ap_testing.py:23, backend/routes/audit_diagnostics.py:33,73 and backend/routes/auth_routes.py:198,245 declare route limits. backend/security_middleware.py:691,740–766 defaults to five failures and reserves attempts atomically. Throughput, effective shared counters and peak memory under concurrent uploads were not measured.

## Checklist Status

PASS is scoped to the cited control. UNVERIFIED avoids implying a pass or a demonstrated failure where evidence is incomplete.

| Area | Status | Notes |
| --- | --- | --- |
| Data-handling enforcement | UNVERIFIED | Partial persistence and deletion trace |
| Auth lifecycle integrity | UNVERIFIED | Rotation and lockout reviewed |
| Upload threat modeling | UNVERIFIED | Selected limits and CSV handling reviewed |
| CSRF/refresh coupling | PASS | Owner check in rotation |
| Observability data leakage | UNVERIFIED | Scrubber wired, incomplete sink coverage |
| OpenAPI/TS contract drift | UNVERIFIED | No regenerated contract comparison |
| CI security gate integrity | UNVERIFIED | Pins checked, branch rules unknown |
| Multi-tenant isolation | UNVERIFIED | Weekly review scoped, incomplete query tracing |
| Rate limiting | PASS | Static defaults and sampled overrides |
| Decimal precision compliance | FAIL | F-002 and F-004 |

## Summary Statistics
- Total findings: 4
- CRITICAL: 0 | HIGH: 0 | MEDIUM: 2 | LOW: 2
- New findings: 3 candidates relative to the archived open list. Historical uniqueness unverified.
- Regressions detected: 0 confirmed. F-003 is residual.
