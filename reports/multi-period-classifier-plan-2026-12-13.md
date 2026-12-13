# Multi-Period follows the TB classifier — plan (2026-12-13)

Deferred item: "Multi-period comparison groups accounts by name keywords only" (Sprint 938 follow-up).
Planned by a planning agent, file references spot-checked. **Complexity: 6/10.** Implemented in Sprint 945 (CEO approved all three decisions 2026-12-13).

## Finding (corrects the deferred item's wording)

Multi-period *does* receive the TB classifier's type per account per period: each period file goes through the full
TB upload (`usePeriodUploads.ts`) and `extractAccounts` (`useMultiPeriodComparison.ts`) copies `all_accounts[].type`.
What it lacks:

1. **Lead-sheet placement ignores the classifier.** `_get_lead_sheet_info` (`multi_period_comparison.py` ~718) calls
   `assign_lead_sheet(name, category)` without the Sprint 938 `follow_classifier` rules, so name keywords win, unknown
   accounts are keyword-guessed instead of going to Z, and current/non-current is not taken from the file's subtype.
   That placement drives lead-sheet rollups, credit-normal sign, variance direction and budget position.
2. **Type taken from one period only** (~842): current if present, else prior; the prior period's own type is dropped.
3. **Dropped inputs:** `extractAccounts` drops `type_supplied` and `account_subtypes`; multi-period sends no
   `accountTypeOverrides` (only the TB page does).
4. **Memo is name-only:** `_classify_account_for_procedure` (`multi_period_memo_generator.py` ~346) defaults to
   "asset" ("Accrued Rent" → expense, "Deferred Revenue" → revenue); the cash note matches "cash" by name
   ("Bank Service Charges" counts as cash).
5. Acceptable as is: ratio-trend `MARKETING_KEYWORDS` / `OTHER_INCOME_KEYWORDS` (already type-gated, per period).

## Design

1. Factor the per-account logic of `group_by_lead_sheet(follow_classifier=True)` (`lead_sheet_mapping.py`) into a
   public `assign_lead_sheet_following_classifier(name, category, subtype)`; use it in both places — one code path, so
   statements and multi-period cannot drift.
2. `AccountMovement` gains `prior_type`, `current_type`, `classification_changed`; `MovementSummary` gains
   `reclassified_accounts` (API, CSV, memo).
3. Frontend: send `subtype` and `type_supplied`; pass the TB tool's Account Type overrides to every period upload.
   Backend `AccountEntry` gains `subtype`.
4. Memo: procedure category from the account's type (lead sheet M → COGS, A → cash); cash note on `lead_sheet == "A"`;
   delete the keyword tables.
5. Same account typed differently in two periods: placed by the current period's type (budget's when only in budget),
   flagged "reclassified between periods"; never split across two sheets.

## What users would see

Unknown accounts move to Z (Unclassified); some current/non-current swaps (D/F, H/J); typed accounts with misleading
names move (e.g. "Deferred Revenue" L → J); memo procedures change and some cash notes disappear. Account-level
movement amounts and significance do **not** change.

Tests likely touched: `test_multi_period_comparison.py` (fixture default type "asset"), `test_three_way_comparison.py`,
`test_sprint917_multi_period_fixes.py`, `test_multi_period_quantization.py`, `test_multi_period_memo.py`,
`test_multi_period_api.py`, `test_variance_basis_contract.py`, `test_remediation_2026_04_20.py`, `test_lead_sheet.py`;
frontend `MultiPeriodPage.test.tsx`, `MultiPeriodSprint917.test.tsx`, `usePeriodUploads.test.ts`.

New tests: unknown → Z; typed "Deferred Revenue" → J; non-current subtype → F; reclassified account placed by current
type and flagged; closed account uses prior type; budget-only uses budget type; parity test (multi-period lead sheets ==
statements' `group_by_lead_sheet(follow_classifier=True)` for the same TB); memo procedure/cash-note cases; frontend
sends subtype and overrides.

## CEO decisions (recommendations)

1. **Reclassified account:** present on the current period's type, prior balance in the same sheet, flagged —
   comparatives on the current basis (IAS 1.41 / ASC 205 practice). **Recommend yes.**
2. **Unknown accounts go to Z**, as the statements do (some rollups shrink). **Recommend yes.**
3. **Apply the TB tool's Account Type mappings to every period.** **Recommend yes.**
