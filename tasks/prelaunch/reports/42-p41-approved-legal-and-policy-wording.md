STATUS: done

1. **Order 42 · Prompt 41 · Approved legal and policy wording** (`prompts/42-p41-approved-legal-and-policy-wording.txt`). Run 2026-12-24, unattended.
   - **Branch:** `prelaunch-queue`. **HEAD before:** `91d2836c`. **HEAD after:** the records commit that adds this report (`fix: records — pre-launch order 42 …`).
   - **Working tree at start:** clean.
   - **Origin:** the branch has no upstream (never pushed), so "matches origin" doesn't apply. At the start it was 99 commits ahead of the local `origin/main` ref and 0 behind (earlier pre-launch orders and their records, `git log origin/main..91d2836c`).
   - **Gates:** orders 20, 26 and 41 say `STATUS: done`, and order 41 proposes the Privacy sentence, so 42C's sentence was applied.
   - **Commits I made:**
     - `6001b55d` Sprint 1083: the Terms carry the approved wording (42A)
     - `70d722e5` Sprint 1084: the DPA carries the approved deletion and storage wording (42B)
     - `e0aa8a10` Sprint 1085: the Privacy Policy carries the approved wording (42C)
     - `8791c49b` Sprint 1086: the policy documents state the row limits in force (42D)
     - `0777d682` Sprint 1087: the guards check the approved legal figures (42E)
     - The records commit (this report).

2. **FINISH WITH**

Every row was applied; none was skipped. Each "Current wording" was still on the page, and each published figure still matches the code.

| Row | Result | Where |
| --- | --- | --- |
| T1 formats (pricing-page alternative) | applied | Terms §1.1 |
| T2 Enterprise row without bulk upload | applied | Terms §8.1 |
| T3 what cancelling does | applied | Terms §8.2, after "You may cancel at any time with no penalty" |
| T4 30 days of termination, 90 days after deletion | applied | Terms §12.3 |
| T5 cancelling is not termination | applied | Terms §12.3, before "Upon termination:" |
| T6 currency rate exception | applied | Terms §5.3 |
| T7 daily backup | applied | Terms §5.2, last bullet |
| P1 analysis summaries | applied | Privacy §1.3 |
| P2 flagged account names | applied, both places | Privacy §1.3 and the Summary table |
| P3 three exceptions | applied; the 48-hour figure is unchanged | Privacy §3 |
| P4 line-level rows | applied in the "How Long" cell, where "Not kept" is written (the "Kept?" cell holds only an icon) | Privacy §1.3 |
| P5 what we keep | applied | Privacy §5 |
| P6 two rows for "Usage Statistics" | applied | Privacy Summary table |
| P7 Database Backups row | applied, placed above "Reports Shared by Link" because backups don't hold shared reports and the row says "the stored data above" | Privacy §1.3 |
| D1 deletion and backups | applied | DPA §6 |
| D2 what is stored | applied | DPA §2 |
| 42C unverified accounts (order 41) | applied | Privacy §5, "Deletion" box |
| Security Policy "Uploads." | applied | §4, version 3.3 |
| Data Handling "The life of an upload", step 1 | applied | version 3.5 |

**Dates and versions:** the Terms and Privacy Policy now say December 24, 2026 (they said February 4, 2026). The DPA is 2.1-draft.

**Files changed**
- 42A: `frontend/src/app/(marketing)/terms/page.tsx`
- 42B: `docs/04-compliance/DATA_PROCESSING_ADDENDUM.md`
- 42C: `frontend/src/app/(marketing)/privacy/page.tsx`, `frontend/src/__tests__/LegalPages.test.tsx` (it pinned the old date)
- 42D: `docs/04-compliance/SECURITY_POLICY.md`, `docs/04-compliance/DATA_HANDLING_ARCHITECTURE.md`, `frontend/src/content/policies.generated.ts` (sync script), `backend/tests/test_prelaunch20_no_hardcoded_row_limits.py`
- 42E: `backend/guards/doc_consistency_guard.py`, `backend/tests/test_sprint1069_published_fact_guard.py`, `backend/tests/test_sprint1087_approved_legal_figures.py` (new), `backend/tests/test_published_formats.py` (docstring only)
- With 42B–42D: `docs/04-compliance/README.md` (versions and dates) and `docs/04-compliance/CHANGELOG.md` (one entry for this order; the index requires it for every version change)
- With every item: `tasks/todo.md`

**Guards that failed on approved wording**
- One: `test_prelaunch20_no_hardcoded_row_limits.py`, on 42D's text:

  ```text
  A customer-facing source states a row limit of its own. …
    frontend/src/content/policies.generated.ts:4: '150,000 rows'
    frontend/src/content/policies.generated.ts:4: '50,000 rows'
    frontend/src/content/policies.generated.ts:8: '150,000 rows'
  ```

  The two allowed entries for the old "500,000" text are replaced by two for the new text. A new test compares both passages with `shared/row_limits.py`, so they fail if a limit changes.
- `LegalPages.test.tsx` pinned the old effective date. I changed it along with the page.

**What the guards now check**
- The published-facts guard requires these figures on these pages, reads their new phrasings and compares them with the code:
  - currency table, 2 hours / 30 minutes: Terms, Privacy, DPA
  - backups, 30 daily and 3 monthly: Terms, Privacy, DPA
  - security events, 365 days: Privacy, DPA
  - deletion within 30 days of termination: Terms, DPA
  - unverified accounts, 30 days: Privacy
- The new test file covers what the guard can't:
  - Each of the five "within 90 days" backup sentences is at least the 63 days the backup simulation gives, counted from the deletion.
  - The reminder goes out 7 days before an unverified account is deleted.
  - The pricing page lists exactly the enabled upload formats, now that the Terms refer to that list.

**Anything that needs your decision:** nothing that stops the work. See "For the owner to read".

3. **Tests run**
   - **Baseline** (14 guard and claims files): 388 passed.
   - **After 42E** (the same files, the new one and `test_sprint926_checkout_confirmation_email.py`): 435 passed. `python -m guards.doc_consistency_guard` and `scripts/check_state_docs.py` pass. `ruff` is clean.
   - **Frontend:** the commit hook's full Jest run passed on 42A, 42C and 42D (289 suites, 2,779 tests; held to two workers). `tsc --noEmit`, ESLint on the changed pages and `npm run build` pass.
   - **Full backend suite** (`-n 2`, on `0777d682`): **16,550 passed, 9 skipped, 1 failed** (29 min). The failure is `test_sprint1045_tb_prebuilt_response.py::test_building_a_large_tb_response_leaves_the_loop_free`, a timing check (`loop stall 0.57 s, old path 1.12 s`, needs under 0.56 s). Order 26's full run saw the same one fail under the same load. Run alone, the file passes (7 passed). This order changed no trial-balance code.
   - **Data handling:** no new data flow. No billing, retention, deletion or row-limit behaviour changed.

## Needs the owner

Nothing.

## For the owner to read

1. **Switch the deletion job on when this text goes live.** The Terms and DPA say stored data is deleted within 30 days of termination, and the Privacy Policy says unverified accounts are deleted and reminded. The code does this by itself only with `ACCOUNT_DELETION_JOB_MODE=on` in Render (`ceo-actions.md` 6b). The default is still `dry_run`.
   - Until then, the termination promise depends on the weekly hand erase, and **the unverified-account sentence is not true**: nothing reminds or deletes those accounts.
   - Merging publishes the pages, so do 6b right after the deploy and its dry-run check.
2. **Render values must match the text:** `RETENTION_DAYS` unset or 365, `CLEANUP_TOOL_SESSION_INTERVAL_MINUTES` unset or 30, and the `FORMAT_*` flags at their defaults. The guards compare with the code's defaults. I didn't read Render's environment.
3. **Approved wording that is slightly broader than the code.** I applied it as approved:
   - P6 says the security log holds "sign-ins". It holds **failed** sign-ins; successful ones aren't recorded. "Failed sign-ins" would be exact.
   - P5 says security-log entries are "no longer linked" to a deleted account. That is true of the account link, which is emptied. But when the scheduled job erases a **terminated** account, its one "account erased" entry records the old user ID number in its text, for 365 days.
4. **Sentences no row covered, so I left them:**
   - Privacy §3, step 5 still says the names of flagged accounts are saved "to your history". P2 now says they are saved with an engagement's tool run. The two disagree on the same page.
   - Privacy §4 lists Cloudflare R2 only for shared reports. The database backups are stored there too.
   - The Data Handling Architecture and the audit-logging policy still name "Clear history", which has no button in the app.
   - The User Guide doesn't mention the 30-day rule for unverified accounts (order 41 noted this).
5. **Counsel:** Sprint 863 in `todo.md` still says nothing merges without counsel's sign-off, and the counsel redline branch was written against the old text. This order relied on your approval of 2026-12-24. If counsel still reviews the pages, send the new text.
6. **No archive snapshot was made.** `docs/04-compliance/README.md` asks for one when the Terms or Privacy date changes. The prompt says to leave the archive folder alone, and the previous text is in git at `91d2836c`.
