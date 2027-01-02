STATUS: done

- **Order:** 36 · Export sharing: create, list and revoke (`prompts/36-p35-export-sharing-create-list-revoke.txt`). Run 2026-12-24, unattended.
- **Branch:** `prelaunch-queue`. The working tree was clean at the start. The branch has no upstream on origin (it has never been pushed), so "matches origin" doesn't apply. Before this run it was 79 commits ahead of `origin/main`: orders 2–35 and their records commits (`e3ef639c` … `2b716c68`), all listed in earlier reports, none pushed.
- **Gates:** Needs first: "Decision 9 approved 2026-12-23". After: blank.
- **Baseline:** the five backend test files the prompt names (`test_export_sharing_routes`, `test_export_sharing_ip_throttle`, `test_export_sharing_hygiene`, `test_sprint_611_r2_export_share`, `test_sprint_880_share_lifecycle`) passed before any change: 72 passed.
- **HEAD before:** `2b716c68` (fix: records — pre-launch order 35 …)
- **HEAD after:** the records commit that adds this report (on top of `b4ad6384`)
- **Commits** (one per item, in the order I made them; 36B came first because 36A and 36C build on its type):
  - `43521006` Sprint 1039: the share list renders the API's real fields (pre-launch order 36, 36B)
  - `64b78094` Sprint 1040: revoke a share link by its ID (pre-launch order 36, 36C)
  - `a3bd2f13` Sprint 1038: share links can be created from a tool's exports (pre-launch order 36, 36A)
  - `a5f122e5` Sprint 1041: a downgraded user can still see and revoke live links (pre-launch order 36, 36D)
  - `1a983b9e` Sprint 1042: share times are written as UTC with an offset (pre-launch order 36, 36E)
  - `b4ad6384` Sprint 1043: shared files are deleted on every path, checked through the routes (pre-launch order 36). These are the data-handling tests. No code changed.
  - records commit: this report, `tasks/todo.md`, `tasks/lessons.md`

## FINISH WITH

| Item | Outcome | Files changed | Tests added |
| --- | --- | --- | --- |
| 36A No way to create a share link | **Fixed.** All three breaks were confirmed first: the hook sent `{tool, format, data}`; nothing in `frontend/src` called `createShare`; `apiDownload` never read the token header. The new token test failed before the fix. | `utils/downloadAdapter.ts` (returns `exportToken`; `ApiDownloadResult`), `utils/apiClient.ts` (re-export), `utils/transport.ts` (share refusals added to the safe-message list), `types/exportSharing.ts` (`CreateShareRequestBody`, `ExportShareCreated`, `ShareFormat`), `hooks/useExportSharing.ts` (`buildCreateShareBody`, `blobToBase64`, new `createShare` signature), new `components/export/ShareLinkControl.tsx`, `components/export/index.ts`, `DownloadReportButton.tsx`, `hooks/useTestingExport.ts` (`fetchExport`), `components/shared/testing/SingleFileTestingPage.tsx`, the AR aging / JE / revenue / three-way match pages, `hooks/useTrialBalanceExports.ts` (`shareExport`; each download and share request is now built once), `hooks/useTrialBalanceAudit.ts`, `app/tools/trial-balance/page.tsx`, `AuditResultsPanel.tsx`, `PreFlightSummary.tsx`, `PopulationProfileSection.tsx`, `ExpenseCategorySection.tsx`, `AccrualCompletenessSection.tsx`, the empty-state text on `settings/shares/page.tsx` | Contract test in `__tests__/hooks/useExportSharing.test.ts`: the keys `createShare` sends equal `CreateShareRequest`'s properties in the OpenAPI snapshot, and every required key is sent. New `downloadAdapterExportToken.test.ts`: the token is returned when the header is present and absent otherwise. New `ShareLinkControl.test.tsx` (11 tests): absent for Free and Solo; present for Professional and Enterprise; a weak passcode shows the server's message; success shows the link once with a 24 h or 48 h lifetime; the chosen format is shared; an export with no token, or a failed export, is never sent to create; nothing is written to Storage or cookies. Both hook test files were rewritten against the real shapes. New backend `test_sprint1038_share_create_flow.py` (12 tests): a memo and a CSV go through the real routes, the token comes from the response header, the share is created and then downloaded through GET and POST, and the bytes match the export. Also: passcode with single use, weak passcode → 400 with the dialog's message, Free/Solo → 403, and each passthrough message is a real backend string. |
| 36B List shows blank rows | **Fixed.** Confirmed first: the new page test and the new wire-type case both failed. | `types/exportSharing.ts`, `app/settings/shares/page.tsx`, `backend/tests/test_sprint_890_frontend_wire_types.py` | New `ExportSharingPage.test.tsx`: with the real response shape, each row shows its tool and format, with no duplicate-key warning. `ExportShareInfo` ↔ `ExportShareResponse` added to the cross-language wire-type check. |
| 36C Revoke can't work from the list | **Fixed.** Confirmed first: 7 of 8 new route tests failed. | `backend/routes/export_sharing.py` (`DELETE /export-sharing/shares/{share_id}`; the token DELETE is removed), `hooks/useExportSharing.ts`, `app/settings/shares/page.tsx`, `scripts/openapi-snapshot.json`, `test_sprint_611_r2_export_share.py` (revokes by ID), `test_post_audit_2026_04_20_batch2.py` (the exemption table names the new path) | New `test_sprint1040_share_revoke_by_id.py` (8 tests). After revoke, both download routes answer 404, and the file and the row are gone. With a failing delete, the revoked, unservable row stays and the next purge deletes it. Another user's ID answers 404 and changes nothing. A missing ID and an already-purged ID give identical 404s. Expired and pending shares revoke cleanly. The token DELETE answers 405. Only one DELETE route is registered. Page tests: Revoke calls the ID route and removes the row; a failed revoke keeps the row and shows the error. |
| 36D Downgraded user can't see or revoke live links | **Fixed.** Confirmed first: the Solo-with-link tests failed. | `app/settings/shares/page.tsx` (no plan gate on the list), `app/settings/page.tsx` (the card shows to plans with sharing, or to anyone with a live link) | A Solo user with a live link sees it, can revoke it and sees no share control. A Solo user with no links sees no card. A downgraded Solo user with a link sees the card. Professional sees the card without a list request. These are in `ExportSharingPage.test.tsx` and `SettingsShareLifetime.test.tsx`. |
| 36E Share times read as local time | **Fixed.** Confirmed first: a share read back from the database wrote `2026-12-24T06:13:37.152580`, with no offset. All 3 new tests failed. | `backend/export_share_model.py` (`_utc_iso` in `to_dict`) | New `test_sprint1042_share_times_utc.py`: list and create return times with an offset, at the right instant (+24 h Professional, +48 h Enterprise), and a database round trip writes `+00:00`. New `ExportSharingTimeZone.test.tsx`: in America/New_York with a fixed clock, 24 hours left shows `24h 0m`, not `29h 0m`. |

### Export buttons with and without the Share link control

**With the control** (Professional and Enterprise only; every other plan sees the export buttons exactly as before):
- Through `SingleFileTestingPage`: AP testing, payroll testing, fixed assets, inventory. Shares the testing memo (PDF) or the flagged entries (CSV).
- Through `useTestingExport.fetchExport`: AR aging, journal entry testing, revenue testing, three-way match. Memo or CSV. These four pages place their own buttons, so the control is one element on each page; the export itself goes through the shared hook.
- `DownloadReportButton`: the TB diagnostic summary PDF.
- Through `useTrialBalanceExports.shareExport`: the TB pre-flight summary, population profile, expense category and accrual completeness sections. Memo or CSV.

**Without the control.** Each of these has its own export code on its page, not a shared path. Adding the control means wiring each page by hand, which the prompt keeps out of scope. Every one of their endpoints except the ZIP already carries an export token, so each could be wired later:
- Bank reconciliation (CSV and memo): page-level `apiDownload` calls.
- Flux (memo and CSV): page-level calls.
- Depreciation, loan amortization: page-level calls. The loan-amortization exports are proven shareable by the existing Sprint 880 tests.
- Financial statements (`FinancialStatementsPreview`): its own call.
- Multi-period memo (`useMultiPeriodMemoExport`) and multi-period CSV (`useMultiPeriodComparison`): their own hooks.
- Engagement workspace:
  - The analytical-expectations and SUM-schedule exports, and the convergence CSV, are their own calls.
  - The diagnostic package is a ZIP, which can't be shared (see the endpoint list).
- Statistical sampling: it uses `useTestingExport` twice (design memo plus CSV, and evaluation memo), so `fetchExport` already supports it. With two export sets on one page, where the control goes is a layout choice. I left it out.
- The `createJsonAnalysisHook` tools (book-to-tax, 1099, W-2, intercompany, cash-flow projector, SoD) and the account risk heatmap: these have their own hook or page calls.
- Settings → account data export (personal data JSON) and the admin activity CSV aren't reports to share.

**Export endpoints whose response carries no export token** (these can't be shared):
- `POST /engagements/{engagement_id}/export/package`: a ZIP. Its media type isn't a shareable format, so `attachment_response` adds no digest.
- `GET /templates/{tool}.xlsx` and `GET /templates/{tool}.csv`: blank input templates, built without the export helper.
- `GET /auth/account/export`: JSON (the data-subject access export).

Every other file export goes through `shared.export_helpers` and gets a token for the signed-in user. One exception: a support session that is impersonating a user gets no token (`security_middleware._issue_export_token`), so an impersonating admin can't create shares. That is by design. I worked this out by reading the code (every route that builds a file response either uses the helper or is one of the four above). It isn't a dynamic walk of every endpoint.

### Data handling

Checked through the real routes, the purge and the reconciliation, with R2 mocked, in `test_sprint1043_share_data_handling.py` (7 tests). **None failed:**
- A revoked share's file is deleted at revoke. If that delete fails, the next purge deletes it, and the row stays until it does.
- A consumed single-use share's file is deleted by the next purge. Until then it stays in R2, but it can't be served.
- An expired share's file is deleted when the link is opened (410), or by the next purge if nobody opens it.
- An abandoned pending upload is deleted by the first purge after its 10-minute grace period.
- A stored file with no row is deleted by the reconciliation. A file with a row is kept.

**Longest a file can outlive its stated lifetime under normal running:** I agree with your reading. It is up to one purge interval, **10 minutes**, after expiry. The same bound applies after a consumed single-use download, and after a revoke whose delete failed. It is longer only when R2 deletes keep failing. The row then stays and is retried every pass, and `paciolus_export_share_oldest_undeleted_seconds` plus a warning fire once a file is more than 1 hour past its end.

Two edges are outside "a link's lifetime":
- An abandoned pending upload, which never became a link, is gone within about 20 minutes of creation: the 10-minute grace, then the next pass.
- An untracked file (a bug or an out-of-band write) waits until it is 10 minutes old and then for the hourly reconciliation, so up to about 70 minutes.

I didn't edit the policy.

**Browser storage:** the new create flow keeps the blob, the export token, the passcode and the share token in React state only. They are not written to localStorage, sessionStorage, cookies, logs or a requested URL. `ShareLinkControl.test.tsx` checks Storage and cookies. Closing the dialog drops the link.

### OpenAPI difference

I regenerated the snapshot with `scripts/generate_openapi_snapshot.py` and the generated types with `scripts/generate_response_required_keys.py`. `responseRequiredKeys.ts` didn't change. `check_openapi_drift.py` reports no drift. The whole difference:
- **Removed:** `DELETE /export-sharing/{token}` (operation `revoke_share_export_sharing__token__delete`, `token: string`).
- **Added:** `DELETE /export-sharing/shares/{share_id}` (operation `revoke_share_export_sharing_shares__share_id__delete`, `share_id: integer`, same `DetailResponse`).
- No schema changed.

One change the snapshot can't show: `created_at`, `expires_at` and `revoked_at` strings now end in `+00:00` (36E).

### Walkthrough (Professional user)

1. **Create.** Run AP testing. The results bar shows "Export Flagged CSV", **Share link** and "New Test".
   - Click Share link. The dialog offers:
     - File: Testing memo (PDF), preselected, or Flagged entries (CSV)
     - an optional Passcode, with its rule shown under the field
     - "Single use: the link stops after one download"
   - Click **Create link**. The app runs the export in the background (nothing downloads), then sends the bytes and the fresh export token to `POST /export-sharing/create`.
2. **Copy.** The dialog shows `https://paciolus.com/shared/<token>`, a Copy button, "Expires in 24 hours" (48 on Enterprise) and "This link can't be shown again. Copy it now." If a passcode was set, it also says to send the passcode separately. Closing the dialog drops the link for good.
3. **Open in a private window.** The recipient page (`/shared/<token>`) downloads the file with `GET`. For a passcode link it asks for the passcode and downloads with `POST`. The file is byte-for-byte the export (backend test).
4. **Revoke.** Go to Settings → Export Sharing. The row shows the tool, the format, the protection badges, the view count and the countdown (now correct in any time zone). Click **Revoke**. The page calls `DELETE /export-sharing/shares/{id}`, the row disappears, and the stored file is deleted.
5. **The link afterwards.** Both download routes answer 404. The recipient page treats a GET 404 as "maybe passcode-protected", on purpose (Sprints 718/896: a GET can't reveal which tokens exist). So the private window shows the passcode box with the line "A link without a passcode that ends up here has been removed or revoked." Submitting anything gives `POST` 404, and the page shows "Share link unavailable". It does not say "not found" on the first screen. That is existing anti-enumeration behaviour, and I left it unchanged.

### Needs your decision

Nothing here blocks the run; see "For the owner to read".

## Tests run

- Baseline before any change (the 5 named files): 72 passed.
- Per item, during the work: each new test file failed before its fix and passed after. All tests that touch export shares ran together after 36E: 134 passed. `test_sprint1043_share_data_handling.py`: 7 passed.
- Backend full suite (`pytest -n 2`): **16,041 passed, 3 failed, 9 skipped** (29 min).
  - The 3 failures are the same local-environment ones every earlier report records: `test_sprint_879_xlsx_no_disk::test_no_production_code_saves_a_workbook_another_way` and `test_sprint_986_no_sync_db_in_async::test_no_async_function_does_session_work_in_its_own_body` / `test_allowlist_entries_still_exist`.
  - I checked again: they fail parsing stale copies under the git-ignored `backend/_pytest_tmp/` (`_pytest_tmp/test_parse_jwt_default_none_wh0/backend/shared/entitlements.py`, and others). They are unrelated to this change.
- Frontend Jest, full (`--maxWorkers=2`): **2,761 passed, 287 suites.** The pre-commit Jest gate also passed on every commit.
- Frontend `npm run build`: passed. `tsc --noEmit`: clean.
- `scripts/check_openapi_drift.py`: no drift.

## Needs the owner

Nothing.

## For the owner to read

- **Policy wording (your decision):** the longest a shared file outlives its stated 24 or 48 hours is about 10 minutes under normal running, longer only while R2 deletes fail (warning after 1 hour). This is set out under Data handling. I didn't edit `DATA_HANDLING_ARCHITECTURE.md`.
- **Passcode length messages:**
  - A passcode shorter than 10 or longer than 128 characters is refused by the request schema (`CreateShareRequest.passcode` `min_length` / `max_length`). It comes back as the generic 422 "The request could not be processed. Please check your input.", not the server's passcode text. The dialog shows the rule under the field, so the user can see why.
  - Only the 3-of-4 character rule comes back as the server's own message. I kept the create route's checks exactly as they were, as the prompt asks.
  - To show the length messages too, the length check would move into `validate_passcode_strength`.
- **Pages without the control:** bank rec, flux, depreciation, loan amortization, financial statements, the multi-period memo and CSV, the engagement workspace exports, statistical sampling, the JSON-analysis tools and the account risk heatmap. All of them except the ZIP produce shareable files.
- **Single-use files after download:** a consumed single-use link's file stays in R2, unservable, until the next purge (up to 10 minutes). It could be deleted at download instead. I left it.
- **Revoked link on the recipient page:** it shows the passcode prompt first, not "not found" (the anti-enumeration design from Sprints 718/896).
- **Other naive datetime responses** (36E asked for this list; nothing changed). No timestamp column in the backend has a time zone. These `to_dict` methods write `isoformat()` with no offset:
  - `analytical_expectations_model` (actual_captured_at, created_at, updated_at, archived_at)
  - `engagement_model` (period_start, period_end, completed_at, created_at, updated_at, run_at, archived_at)
  - `firm_branding_model` (created_at, updated_at)
  - `follow_up_items_model` (created_at, updated_at, archived_at, ×2)
  - `models.py` (timestamp, archived_at, created_at, updated_at, period_date)
  - `organization_model` (created_at, updated_at, joined_at, and the invite's expires_at and accepted_at)
  - `subscription_model` (current_period_start, current_period_end, dpa_accepted_at, created_at, updated_at)
  - `team_activity_model` (created_at)
  - `uncorrected_misstatements_model` (created_at, updated_at, archived_at)

  Pydantic response models with `datetime` fields that are fed naive values serialize the same way. The ones the frontend counts down or compares to now are the most likely to be misread: the organization invite `expires_at` and `current_period_end`.
- **Noticed, left alone:** `GET /export-sharing/` (the list) carries no rate-limit decorator; the other share routes do.
- **Order of commits:** I committed 36B before 36A and 36C, because both build on the corrected `ExportShareInfo`. Each item is still one commit. 36B's commit says that revoke kept answering 404, as before, until 36C.
- **Lesson** added to `tasks/lessons.md`: hand-written frontend request and response types need a contract test against the OpenAPI snapshot, not only mocks written from the same type.
