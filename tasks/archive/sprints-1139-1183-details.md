# Sprints 1139–1183 Details

> Archived from `tasks/todo.md` Active Phase on 2026-12-31.

---

### Sprints 1170–1179: History out of the comments (pre-launch order 31)
**Status:** COMPLETE 2026-12-31 on `prelaunch-queue-5`, not pushed. Comments and docstrings say what the code does and why, not when it
changed or in which sprint. One commit per area; no executable code changes, checked per file by syntax tree or token stream, with
the full suites after every area. Report: `prelaunch/reports/31-p30-history-out-of-the-comments.md`.
- [x] **1170** (`bf347fde`) `backend/services`: 24 files.
- [x] **1171** (`e9022282`) `backend/shared`: 138 files.
- [x] **1172** (`aabb743d`) `backend/routes`: 59 files; `scripts/openapi-snapshot.json` regenerated for the reworded endpoint docstrings.
- [x] **1173** (`e86da310`) The rest of `backend` outside tests, plus wording in `backend/services` and `backend/shared` found after Sprints 1170 and 1171 ("Extracted from", "Replaces N duplicates", old fix tags such as `BUG-006`).
- [x] **1174** (`801b4f3b`) `backend/tests`: docstrings say what a test protects. File and test names unchanged; proposed names are in the report.
- [x] **1175** (`6b60535f`) `frontend/src/app`: 106 files.
- [x] **1176** (`ef5436bf`) `frontend/src/components`: 215 files.
- [x] **1177** (`d0067d0b`) The rest of `frontend`: 435 files. The `// Export sharing` comment in `transport.ts` and the test that looks for it (`test_sprint1038_share_create_flow.py`) lose the sprint number together, as the owner decided.
- [x] **1178** (`78ec00f8`) `scripts`, with `docker-compose.yml`, `.gitignore` and `tests/qa/run_remediation_sweep.py`: 68 files.
- [x] **1179** (`eb097986`) `.github`: 12 files. New `scripts/check_comment_history.py` fails when a comment line starts with a sprint number; it runs in the required Lint Baseline Gate job (`tests/test_check_comment_history.py`).


---

### Sprints 1180–1181: Required checks and test names (CEO 2026-12-31)
**Status:** COMPLETE 2026-12-31 (#520; `d4488300`, `a119dec4`). **Agents:** none convened. **Complexity Score:** 3/10.
- [x] **1180** The gate manifest in `ci.yml` lists `docker-image-boot`, `openapi-drift-check`, `accounting-policy`, `doc-consistency` and `report-standards` as required; the last four are added to branch protection on `main` with the same change.
- [x] **1181** 243 test files (241 from the report's list, 2 found after it), the engine snapshot folder, about 40 test classes and functions and about 80 test titles are named for what they protect. Live references updated; dated records keep the old names (old → new list: `prelaunch/reports/31-p30-history-out-of-the-comments.md`). `scripts/check_comment_history.py` now refuses such names. `SPRINT819_UPDATE_SNAPSHOTS` is now `UPDATE_OUTPUT_SNAPSHOTS`. No test added or lost by the renames.


---

### Sprint 1182: Overview video on the demo page, a walkthrough on every tool page
**Status:** COMPLETE 2026-12-31. **Source:** CEO 2026-12-31 (overview at the top of `/demo` with new music to the CEO's written brief; the clips open from a small icon on the tool pages; go live now, changes later). **Agents:** none convened. **Complexity Score:** 4/10.
- [x] `OverviewVideo` at the top of `/demo`, above the three-screen tour: 84 s, original synthesized music, nothing downloads or plays before a click, text version under it. Headline now "See Paciolus at work."
- [x] `ToolWalkthroughButton` in `ToolMasthead`: all 18 tools, 16 s each (trial balance 45 s), without the free-trial card, because people there already have an account. Steps repeated as text (`content/tool-walkthroughs.ts`).
- [x] Files in `public/marketing/video/` (34 MB) are cached for a year and carry a version in their names. Source, music script and stems: `D:\\Dev\\paciolus-video`, outside the repository.
- [x] Tests: `ProductVideos.test.tsx` (every tool has its files, no early download, keyboard and focus). Production build checked in Edge at 1440 and 390 px: all videos play, no console errors.
- [ ] CEO: voice recording for the overview, when wanted (the music has separate stems, so it can sit under a voice).



---

### Sprint 1183: The sprint archive script loses no section
**Status:** COMPLETE 2026-12-31. **Source:** found while archiving. **Agents:** none convened. **Complexity Score:** 2/10.
- [x] `scripts/archive_sprints.sh` deleted any section of the Active Phase whose heading was not `### Sprint N` (here the pre-launch queue and two combined blocks) without archiving it. One splitter now decides both files, every line must be in one of them before `todo.md` is replaced, and an existing archive is never overwritten. Tests: `test_archive_sprints_script.py`.


---

### Sprint 1140: Homepage hero background video ("Window light")
**Status:** COMPLETE — MERGED + live 2026-12-29 (#514, `089fde3c`). **Source:** CEO 2026-12-29 (take, palette and brand rules approved; brief: artifact `Tee8ZomuYBBXL22734rjw7`).
**Agents:** none convened; the CEO chose the design from rendered takes. **Complexity Score:** 3/10.
- [x] `HeroVideo` behind the home hero through a new `DotGridHero` `backdrop` prop; the other marketing pages keep the dot grid.
- [x] Still in the server HTML; video added after page load, from 768px up, not for reduced motion or data saving; pause button (WCAG 2.2.2).
- [x] Anchored to the top at 16:10 and wider than the page below 1300px, so the papers stay clear of the headline; phones have their own still.
- [x] `/marketing/hero/*` cached for a year (versioned names); `mp4`/`webm` skip the CSP proxy; video files marked binary in git.
- [x] Intro offer pill opaque on the home page (unreadable over the phone still's pages).
- [x] Brand rules recorded in `oat-and-obsidian.md` ("Marketing Imagery") and CLAUDE.md.

**Review:** Frontend jest 2,828 passed, production build clean, 86 page routes dynamic, docs guard tests 236 passed. Checked in Edge on the production build at nine widths from 320 to 2560: no sideways scroll, video plays from 768px, keyboard pause works, reduced motion gets the still. Lowest contrast under the letters over the loop: headline 4.7:1, lead 8.4:1, fine print 5.1:1. Video 0.56 MB (WebM) or 1.0 MB (MP4); phones load a 28 KB still. Not tested: Safari and Firefox.


---

### Sprint 1142: Homepage hero video plays on phones and recovers from a refused start
**Status:** COMPLETE (#516; CEO approved the merge 2026-12-29). **Source:** CEO 2026-12-29: the video did not run on their desktop or phone, and a play button showed with the phone held sideways.
**Agents:** none convened (fix). **Complexity Score:** 2/10.
- [x] Desktop cause: Windows "Animation effects" is off on the CEO's PC, so Chrome reports `prefers-reduced-motion: reduce` and the hero keeps the still, as built.
- [x] Phones held upright now play their own framing (`window-light-v2-phone.mp4`, same scene).
- [x] A refused start (iPhone Low Power Mode) keeps the still with no button; each tap tries again. The video restarts when the visitor returns to the tab, unless they paused it.
- [x] MP4 only (the WebM is removed), `muted` set as an attribute too, and the video is hidden until it plays.

**Review:** Frontend jest 2,830 passed, production build clean. Edge at nine widths (320 to 1920) and WebKit at three: the video plays, no sideways scroll; turning the phone swaps the framing; a simulated refusal keeps the still and one tap starts it. Lowest contrast over the loop: headline 4.5:1, lead 8.9:1, fine print 5.8:1. Phone video 0.28 MB. Not tested: a real iPhone, Low Power Mode itself, Firefox. CEO 2026-12-29: reduced motion keeps the still. Codex review fixed: a pause survives turning the phone; a video added again starts from scratch.


---

### Sprint 1144: Visitors with animations off can play the homepage hero video
**Status:** COMPLETE (merge awaits green CI; the CEO approved the change 2026-12-30). **Source:** CEO 2026-12-30: the video did not play in Chrome or Edge. Windows "Animation effects" was off, and the page gave no sign that a video existed.
**Agents:** none convened (small UI change). **Complexity Score:** 1/10.
- [x] `HeroVideo`: with reduced motion the still now has a play button. Nothing moves or downloads until it is pressed; the button then pauses and plays as usual. Turning motion off stops a video started earlier.
- [x] Data-saver visitors still get only the still. The theme file's marketing-imagery rule names the button.

**Review:** Frontend jest 2,833 passed, production build clean. Edge with reduced motion at 1440, 1024, 390 and 320 px: no video request before the button is pressed, then it plays and pauses, no sideways scroll; without reduced motion it still starts by itself. Not repeated in Safari or on a real phone.


---

### Sprint 1141: Date parsing skips formats a value cannot match (slow test failed on `main` after Python 3.15) — COMPLETE
After #511, "Backend Slow Tests" on `main` failed: the 100k-row journal entry run took 38.1 s on Python 3.15 (limit 30; 22 s
locally on 3.12). `strptime` keeps 5 compiled formats, so the 22-format date loop and the 11-format time loop rebuilt a pattern on
almost every call (713,000 in one run).
- [x] `shared.parsing_helpers.strptime_first`: each number-only format's strptime pattern compiled once (the stdlib builder); a value
      that cannot match it in full is skipped; formats with month names or AM/PM still go straight to strptime. `_parse_date_uncached`
      and the JE `_extract_time_uncached` use it. Locally: 22 s → 8 s, strptime calls 713,000 → 190,000.
- [x] `tests/test_sprint1141_strptime_prefilter.py`: same answer as the old loop for every format, both orders, padded, lower case,
      unpadded and trailing-text values, and text no format parses. Methodology digests recorded as no logic change for the 11 tools
      that read `parsing_helpers` (no version number moved).


---

### Sprint 1139: Admin credits add to the balance, refunds only this customer's payments, all webhook events in the runbook — COMPLETE
Owner 2026-12-29 ("work on the fixes"): two items from the order 51 report, plus the refund check order 11 asked for before live mode.
- [x] Credit: `admin_issue_credit` creates a customer balance transaction (`amount=-cents`, `currency="usd"`, the reason as description) instead of setting `balance`, which replaced it (two $10 credits left $10; a credit erased an amount owed). Stripe must confirm the transaction id and this customer; the audit entry records `stripe_balance_transaction_id` and the ending balance.
- [x] Refund: `admin_issue_refund` retrieves the payment intent first and refuses (404, no refund, no audit entry) when it is not this customer's; the audit entry records `stripe_customer_id`.
- [x] `docs/runbooks/billing-launch.md` Step 4 lists all 11 `WEBHOOK_HANDLERS` events (it listed 6: no dispute events, so a disputed charge kept access); `tests/test_billing_runbook_webhook_events.py` fails if they disagree (fails on the old runbook).
- [x] Tests: `test_sprint1001_admin_billing_actions.py` (another customer's payment, expanded customer, unconfirmed transaction, call arguments), `test_sprint1137_stripe_wire_contract.py` (real library: `GET /v1/payment_intents/pi`, `POST /v1/customers/cus/balance_transactions`).


---

### Sprint 1143: Daily background jobs run although the server restarts on every deploy — COMPLETE
Owner 2026-12-29 approved. Production `scheduler_locks` on 2026-12-30 held a row for every hourly job and none for the three daily ones: `team_activity_cleanup` (90-day purge) and `verify_database_tls` (signed TLS evidence) had never run, and scheduled retention ran only as the unlocked start-up pass in `main.py`. Each interval job first ran one interval after startup, and Render restarts the server on every deploy.
- [x] `cleanup_scheduler.py`: every interval job first runs `FIRST_RUN_DELAY` (5 min) after startup, then once per interval. The lock's minimum gap (0.8 × interval, held in the database) still keeps each job to one run per interval across restarts and workers.
- [x] Codex review on #517 (P1): the jobs share one worker thread, and APScheduler 3 skips a run that starts over 1 s late, so jobs queued behind a slow one would miss their first run. `misfire_grace_time=None` for every job (coalescing still merges piled-up runs into one) and first runs `FIRST_RUN_STAGGER` (20 s) apart; a test runs a job 10 min late through APScheduler's own `run_job`.
- [x] Watchdog: a restart no longer resets the clock, and a job that never finished a run is judged too (it was skipped). A job with no run since startup is due at its first run or one interval after its last finish, whichever is later; due at the first run, it is overdue `FIRST_RUN_GRACE` (30 min) later. `verify_database_tls` is skipped off PostgreSQL (it records no run there).
- [x] Tests: `test_sprint1143_first_run_after_startup.py` (first-run times of all 12 jobs, the 3 daily ones under 10 min, the overdue rule, watchdog warnings); `test_prelaunch48_one_run_per_interval.py` downtime test updated to the new rule (nothing overdue inside the first-run window, the stale daily job overdue after it, a switched-off job never).


---

