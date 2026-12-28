STATUS: done

1. **Order 43 · Prompt 42 · Trigger words out of public copy and memo text** (`prompts/43-p42-trigger-words-out-of-public-copy-and-memo-text.txt`). Run 2026-12-27, unattended.
   - **Branch:** `prelaunch-queue`, nothing pushed (the branch has no upstream). **HEAD before:** `fbda9a63`. **HEAD after:** `37e87462`, plus the records commit that holds this report.
   - **Working tree:** clean at the start and after the records commit. At the start the branch was 130 commits ahead of `origin/main` (earlier pre-launch orders: `git log origin/main..fbda9a63`).
   - **Commits:**
     - `6ea9366b` Sprint 1108: the public methodology page no longer names example trigger words (43A)
     - `d156ee7c` Sprint 1109: the tool guides no longer name example trigger words (43B)
     - `90b4b2a1` Sprint 1110: memo text no longer prints words from withheld lists (43C, with the memo snapshots that pinned the old text)
     - `380869f8` Sprint 1111: guards keep trigger words out of public pages and memo text (43D)
     - `37e87462` fix: an export snapshot I had missed, and a gap in the memo guard (43D, tests only)

No list, threshold, flag, severity or score changed.

2. **FINISH WITH**

### Each place changed

**Public pages (43A and 43B)**

| Place | Old wording | New wording |
|---|---|---|
| `methodology-sources.ts`, journal entry T13 | "against a weighted keyword list (for example manual adjustment, override, reversal, dummy, related party, loan to officer) and flags…" | "against a fixed list of weighted keywords associated with management override and unusual entries, and flags…" |
| `methodology-sources.ts`, AP-T13 | "against a weighted keyword list (e.g. petty cash, void reissue, manual check, override, rush, one-time vendor) and flags…" | "against a fixed list of weighted keywords associated with payments made outside the normal purchasing process, and flags…" |
| `methodology-sources.ts`, suspense and clearing accounts | "match weighted suspense/clearing keywords (for example suspense, clearing, to be allocated) or structural signals…" | "match a fixed list of weighted keywords associated with suspense and clearing accounts, or structural signals…" |
| `methodology-sources.ts`, related-party accounts | "indicate related-party activity (for example officer, shareholder, related party) are flagged…" | "match a fixed list of words associated with related-party balances are flagged…" |
| `tool-guides/journal-entry-testing.ts`, T13 | "Descriptions with words such as "manual adjustment", "override", "reversal" or "dummy"." | "Descriptions that match a fixed list of keywords associated with management override and unusual entries." |
| `tool-guides/ap-testing.ts`, AP-T13 | "Descriptions with words such as "petty cash", "manual check", "override" or "rush"." | "Descriptions that match a fixed list of keywords associated with payments made outside the normal purchasing process." |
| `tool-guides/trial-balance.ts`, suspense and clearing accounts | "Accounts with names such as "suspense", "clearing" or "to be allocated", or placeholder names, that still carry a balance." | "Accounts whose names mark them as suspense or clearing accounts, or are placeholder names, and that still carry a balance." |
| `tool-guides/trial-balance.ts`, related-party accounts | "…point to related parties, such as officer or shareholder accounts, so you can…" | "…point to related parties, so you can…" |

**Memos and other PDFs (43C)**

| Place | Old wording | New wording |
|---|---|---|
| Bank reconciliation memo, NSF items | "keywords indicating returned or dishonored items (NSF, RETURN, INSUFFICIENT, R01, R02, CHARGEBACK, REVERSED, DISHONORED)" | "a fixed list of terms that banks use for payments that did not clear" |
| Fixed asset memo, lease indicators | "keywords suggesting operating or finance leases (lease, ROU, right-of-use, leasehold)… proper ASC 842 / IFRS 16 right-of-use asset treatment" | "a fixed list of terms that suggest a lease arrangement… proper lease accounting under ASC 842 / IFRS 16" |
| Revenue memo, RT-12 description | "Flags elevated returns/allowances relative to gross revenue" | "Flags contra-revenue that is high relative to gross revenue" |
| Revenue memo, sign anomaly detail | "a legitimate contra-revenue entry (return, allowance) or a misposting" | "a legitimate contra-revenue entry or a misposting" |
| Revenue memo, contra-revenue ratio note | "the nature of returns and allowances" | "the nature of the contra-revenue entries" |
| Revenue follow-up, sign anomalies (first wording) | "a legitimate return, allowance, or contra-revenue entry, or a misposting" | "a legitimate contra-revenue entry or a misposting" |
| Revenue follow-up, sign anomalies (second wording) | "a specific return/refund trend" | "a specific contra-revenue trend" |
| Revenue follow-up, RT-12 (first wording) | "the contra-revenue ratio (returns and allowances / gross revenue)… detail of returns and allowances" | "the ratio of contra-revenue to gross revenue… detail of the contra-revenue entries" |
| Revenue follow-up, RT-12 (second wording) | "stratifying returns and allowances… whether elevated contra-revenue is concentrated" | "stratifying contra-revenue entries… whether elevated amounts are concentrated" |
| Multi-period memo and page, net sales basis | "less returns and discounts, excluding interest income and gains" | "less contra-revenue, leaving out income that does not come from sales" |
| Trial balance PDF, population footnote | "(contra accounts such as accumulated depreciation or sales returns reduce it)" | "(contra accounts reduce it)" |
| Trial balance PDF, procedure for a debit revenue balance | "a returns and allowances contra-account" | "a contra-revenue account" |
| Pre-flight report, missing cost of sales | "COGS-like activity (Cost of Goods Sold / Cost of Sales / Cost of Revenue)" | "cost of goods sold activity" |

**Tests (43D)**

| File | Change |
|---|---|
| `backend/tests/fixtures/memo_render_snapshot.json` | Re-recorded for four memos (bank reconciliation, fixed assets, revenue, trial balance). I compared old and new: only the wording above differs |
| `backend/tests/snapshots/sprint819/route_testing_exports.json.gz` | Re-recorded: the revenue and fixed asset wording above, nothing else |
| `backend/shared/methodology_revisions.json` | Two source files hold both wording and test code, so I recorded "no logic change" for multi-period and trial balance. Both version identifiers are unchanged (`MP-r1-2ec3429d`, `TB-r1-8083f866`) |
| `backend/tests/test_sprint1111_trigger_words_not_printed.py` (new) | Two guards. The first fails if a public page gives a word from the four lists as an example. The second fails if a memo's fixed text or follow-up procedure prints words from a withheld list. Both read the engines' own lists, so a word added later is covered. Run on the old text, they fail on every line changed |

**Limits of the guards.** They look for words given as examples ("such as", in brackets, in quotes) or two or more in a row; a single withheld word used in an ordinary sentence passes. For the trial balance they skip three lists of everyday account names ("rent", "equity") and the related-party exclusions, because a memo can't describe balances without those words.

### Found and left alone

| Place | Why |
|---|---|
| Public examples for contra-revenue, leases, bank NSF, suggested entries, intercompany phrases and round-balance account types | Your decision: lists that only sort or classify keep their examples |
| Methodology page and trial balance guide: "(no letters, placeholder names)" and "placeholder names" | They describe the shape of a name, and you named only the words. See the question under "For the owner to read" |
| Names of tests and findings: "Suspense and clearing accounts", "Related-party accounts", "NSF / returned items" | They say what the check is |
| Demo page data and marketing images (`c2-findings`, `d1-related-party-card`, `d1b-suspense-card`, `f3-memo-p4`) | They show flagged accounts, which are results. I opened each one |
| User guide, README, other public documents | They name the checks, and AP's list size (16), but none of the words |
| Fixed asset and revenue tool pages (signed in): "(lease, ROU, right-of-use, leasehold)" and "returns/allowances" | Screen text from the engines. The memos print their own description instead, so it reaches no memo |
| Lead sheet workbook: "High Risk Keyword (Suspense/Clearing)" | Printed only on an account that matched, and it is a workbook, not a memo |
| AR aging memo: "Allowance for Doubtful Accounts", "contra-AR" | The accounting term for the account the test checks for; there is no other way to say it |
| Bank reconciliation memo: "bank charges, interest, direct credits and returned items", "(e.g. interest)", "(e.g. fees)" | Typical unrecorded bank items. Those lines describe unmatched items, not a word search |
| Fixed asset follow-up: "right-of-use assets under ASC 842" | The standard's term, in a step about assets already flagged |
| Accrual checklist: "Payroll Accrual", "Warranty Accrual" and so on; the "Matched Keyword" column | The checklist's results, and the word an account matched |
| Expense memo: "for example consulting fees, software/subscriptions, travel, legal"; currency memo: "cash, receivables, payables" | Questions to ask about a balance, and IAS 21's own categories |
| Segregation of duties page | Your decision |

### Sample files order 27 must rebuild

| File | Prints |
|---|---|
| `frontend/public/samples/paciolus-sample-bank-reconciliation.pdf` | The NSF words |
| `frontend/public/samples/paciolus-sample-revenue-testing.pdf` | "returns/allowances", "(return, allowance)" |
| `frontend/public/samples/paciolus-sample-trial-balance-diagnostic.pdf` | "such as accumulated depreciation or sales returns" |
| `sample-reports/01_trial_balance_diagnostic.pdf` | Same as the public trial balance sample |
| `sample-reports/06_revenue_testing.pdf` | Same as the public revenue sample |
| `sample-reports/08_fixed_asset_testing.pdf` | The lease words |
| `sample-reports/10_bank_reconciliation.pdf` | The NSF words |

I read the text of all 26 sample PDFs. None prints words from the four concealment lists as examples.

3. **Tests run**

| Run | Result |
|---|---|
| Frontend tests, all, on each of the two frontend commits (2 workers) | 2,779 passed (289 files), both times |
| `npm run build` | Passed |
| Backend memo, methodology, follow-up, PDF and related tests, on the final wording | 2,597 passed, 1 skipped |
| Full backend suite (`-m "not slow"`, 2 workers, 50 min) | 16,795 passed, 2 failed, 9 skipped |
| The two files with failures, afterwards | All passed: `test_sprint819_route_snapshots.py` 11, and `test_alembic_models_parity.py` with the new guard 29 |
| ruff check, methodology version check | Passed |

The two failures:

- `test_sprint819_route_snapshots.py` compared exports with a compressed snapshot that still held the old wording. I re-recorded it after checking the difference.
- `test_alembic_models_parity.py` stopped at its own 180-second limit. It passed when run without the rest of the suite, so I put it down to load on the PC. This work touches no model or migration.

I did not repeat the full suite after that fix, which changed test files only. I did not run the browser tests or the slow-marked backend tests.

The commit hook runs Jest with no worker limit. For my commits I put a small wrapper outside the repository on the path, so the hook ran the same tests with 2 workers. The hook itself is unchanged.

## Needs the owner

Nothing.

## For the owner to read

**One question, not blocking.** The public methodology page still says suspense accounts are also found by "structural signals (no letters, placeholder names)". Order 22 withheld those name shapes from workpapers. I recommend shortening it to "or the form of the name", in the guide too, because it tells a reader which names get flagged. I left it because you listed the suspense words only.

**Noticed and left alone**

- The signed-in tool pages for fixed assets and revenue still name words (table above). If you want them to match the memos, it is two strings in the engines.
- The lead sheet workbook's "High Risk Keyword (Suspense/Clearing)" note also fires on any account name containing the letters "ask" (for example "Basket" or "Task"), so it can be wrong about why an account scored. That is a detection matter, outside this prompt.
