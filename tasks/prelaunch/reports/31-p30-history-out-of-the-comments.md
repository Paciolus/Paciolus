STATUS: needs-owner

1. **Order 31 · Prompt 30 · History out of the comments** (`prompts/31-p30-history-out-of-the-comments.txt`). Run 2026-12-30, unattended.
   - **Branch:** `prelaunch-queue-4`. **HEAD before and after:** `be5449b4`. **Commits made:** none.
   - **Working tree at the start:** clean. The branch does not match `origin/main`: 13 commits ahead, 10 behind.
   - **Ahead, not pushed:** `c1888f1c` (owner notes for orders 30 and 31), `8a59fe51`, `99a8820a`, `79ad711d`, `b80617e0`, `e2495d89`, `73b2e93e`, `d4b278c0`, `85ac49d9`, `64854d04`, `b92192fb`, `62082f52` (Sprints 1150–1160), `be5449b4` (order 30 records).
   - **Uncommitted:** only this report, because the runner says a `needs-owner` report stays uncommitted.
   - **Why it started:** order 50's report still says `needs-owner`, but `tasks/todo.md` records your decision (stay on ESLint 9). Order 13 has not run; the prompt's owner note accepts that.

2. **FINISH WITH**

   **The work stopped before any edit.** The prompt says to check first whether a guard, hook or test requires particular wording inside comments or docstrings, and to stop if one does. Several do. No comment was changed, so there are no batch tables, no proof results and no list of unclear comments.

   **How I checked:** in a throwaway clone I blanked the comments and docstrings (tool directives such as `noqa` and `eslint-disable` were kept, migrations were left alone). I then ran the 177 backend test files that a text search showed could read source text or run a script, the 14 Jest files that read source files, and 12 guard scripts. The other test files were not run against the clone.

   **What I found:** 33 backend tests and one guard script failed. No Jest test did. **One test requires a sprint number in a comment**; it is the first row of table A.

### A. Tests that need particular wording in a docstring or ordinary comment

| Test | Wording it needs | Where the wording is |
|---|---|---|
| `test_sprint1038_share_create_flow.py`: `test_share_refusals_the_frontend_lets_through_are_real_backend_messages` (line 124) | `// Export sharing (Sprint 1038)`, exactly. The test uses the comment to find the list of messages | `frontend/src/utils/transport.ts` |
| `test_ap_testing_memo.py`, `test_je_testing_memo.py`, `test_payroll_testing_memo.py`: `test_isa_references_present` | "PCAOB AS 2401" | Module docstring of each tool's `*_memo_generator.py` |
| `test_revenue_testing_memo.py`: `test_memo_generator_references_pcaob_as_2401` | "PCAOB AS 2401" | Module docstring of `revenue_testing_memo_generator.py` |
| `test_fixed_asset_testing_memo.py`, `test_inventory_testing_memo.py`: `test_memo_generator_references_pcaob_as_2501` | "PCAOB AS 2501" | Module docstring of each generator |
| `test_inventory_testing_memo.py`: `test_memo_generator_references_ias_2` | "IAS 2" | Module docstring of `inventory_testing_memo_generator.py` |
| `test_heading_consistency.py`: `test_heading_hierarchy_in_report_styles` | "H1", "H2", "H3", "title case" | Module docstring of `shared/report_styles.py` |
| `test_report_regression.py`: `test_template_memo_source_has_scope_section` | "Methodology" | Comments at `shared/memo_template.py:242` and `:301` |
| `test_sprint1001_admin_billing_actions.py`: `test_docstring_says_what_it_does` | The whole docstring, word for word | `admin_plan_override` in `billing/admin_customers.py` |
| `test_prelaunch20_no_hardcoded_row_limits.py`: `test_no_customer_facing_source_hard_codes_a_row_limit` | "10K rows" | Comment at `frontend/src/utils/constants.ts:46` |

### B. Comments that a tool or test reads as data

The prompt already protects these ("any comment a tool reads"). I would not touch the parts that are read.

| What reads it | What it reads |
|---|---|
| `test_ci_gate_manifest.py` (6 failures) | The gate manifest at the top of `ci.yml`: the REQUIRED and ADVISORY lists, and "SHOULD BE REQUIRED" beside four jobs. The sprint numbers and dates around them are not checked |
| `scripts/check_audit_exceptions.py` | The advisory, reason, owner and "Revisit:" date beside each audit exception in the workflows |
| `test_memo_boundary_phrasing.py` (2 failures) | `# allow-deny-phrase:` markers |
| `test_no_module_global_state_in_routes.py`, `test_no_process_local_auth_state.py`, `check_destructive_migrations.py` | `# allow-module-mutable:` and `# expand-contract:` markers. These did not fail in the check; I found them by reading the code |
| Eight "generated file is current" tests | The header comments of generated files, which the prompt already excludes |

### C. Scripts that need a docstring to exist

The remaining failures are scripts that take their `--help` text from the first line of their docstring and crash without one. Any wording works. Rewording the docstring changes the `--help` text.

3. **Tests run**

| Check | Result |
|---|---|
| Baseline: backend, full (2 workers) | 17,224 passed, 9 skipped |
| Baseline: frontend type check and lint | Pass |
| Baseline: Jest, full (2 workers) | 293 suites, 2,830 passed |
| Baseline: production build | Pass |
| Clone without comments: 177 backend test files | 4,546 passed, 33 failed, 7 skipped |
| Clone without comments: 14 Jest files | 161 passed |
| Clone without comments: 12 guard scripts | 11 passed; `check_audit_exceptions.py` failed. All 12 pass on the real code |

## Needs the owner

**1. May the rewrite go ahead with the wording in tables A and B kept as it is?**

I recommend yes. Only one item is sprint history: the `transport.ts` comment. For that one, I recommend changing the comment to `// Export sharing` and making the same change to the text the test searches for. That edits one string in a test, which the prompt's "no executable code" rule forbids without your approval, and that test file would be a named exception to the proof. The rest of the wording can stay, and the sprint numbers and dates around it can still go.

The alternative is to fix the tests in table A first, as a separate order. The seven memo-citation tests are weak: each says it checks what the memo cites, but passes because of a docstring. That is worth fixing, but it does not need to hold this order up.

**2. May docstrings that appear in the API description be reworded too?**

The prompt says to change no executable code, including strings. FastAPI copies route and data-model docstrings into the API description, and 95 descriptions or summaries in `scripts/openapi-snapshot.json` name a sprint. Rewording those docstrings passes the prompt's proof but changes that text. The drift check compares structure only, so it would not notice.

I recommend yes, with the snapshot regenerated by its own script in the same commit.

**To continue:** add this to the prompt's OWNER NOTE, commit it, and run order 31 again. This report must be moved, deleted or committed first, because the runner stops on uncommitted changes.

> Tests that need particular wording in comments are known (report of 2026-12-30, tables A and B). Keep that wording and carry on, with one exception: change `// Export sharing (Sprint 1038)` in transport.ts to `// Export sharing`, and make the same change to the string in test_sprint1038_share_create_flow.py, line 124. Docstrings that appear in the API description may be reworded; regenerate the snapshot with its script.

## For the owner to read

- **The job is larger than the review counted.** These are today's counts for the review's three expressions in `backend`, `frontend`, `scripts` and `.github`, without migrations. The review's scope may have differed slightly.

| Expression | Review, 22 December | Now |
|---|---|---|
| Starts with a sprint reference | 2,164 lines, 786 files | 2,538 lines, 865 files |
| Narrates earlier behavior (many are fine) | 500 lines, 322 files | 561 lines, 346 files |
| Carries a date | 186 lines, 125 files | 231 lines, 154 files |

- **Test time:** the full backend suite took 43 minutes at two workers. The prompt asks for the full suites after each of ten batches, so backend tests alone come to about seven hours.
- **`main` has moved.** The branch lacks 10 commits, including the hero video change (#516) and a Python dependency update (#513). Bring `main` in before the rewrite: this order touches hundreds of files, and conflicts will be harder to resolve afterwards. If #516 is finished, say whether the "leave alone" list still applies.
- **No instruction to change so far.** I searched `CLAUDE.md`, `AGENTS.md`, `tasks/PROTOCOL.md` and `docs/sprint-close-checklist.md` for a rule telling sessions to tag code comments with a sprint and found none.
- **Not started:** the list of test files named after a sprint or date, with proposed names. A quick file-name search finds about 239.
- **Clean-up:** I deleted the throwaway clone and logs, which were in the Windows temp folder.
