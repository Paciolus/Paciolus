# Lessons Learned

> **Protocol:** After any CEO correction, better pattern, mistake fixed or wrong assumption, add a lesson here (CLAUDE.md
> Directive Protocol §4). Read the standing rules at session start.
>
> **2026-11-15:** this file was cut from ~3,000 lines to the rules below. Every original entry is preserved verbatim in
> [`archive/lessons-through-2026-11-15.md`](archive/lessons-through-2026-11-15.md); each rule links to its source.
> Add new lessons under **Recent lessons**; when that section passes ~15 entries, fold them into the rules and archive them.

## Standing rules

### Verification & deploys
- "Merged" is not "deployed": after a merge, confirm the live deploy SHA equals `main` and the deploy is live. — [source](archive/lessons-through-2026-11-15.md#verify-a-dependencys-failure-contract-never-let-a-mock-define-it-sprint-774-2026-10-19)
- Set a required env var before shipping the hard-fail guard that needs it, or the deploy fails while the old image keeps serving. — [source](archive/lessons-through-2026-11-15.md#verify-a-dependencys-failure-contract-never-let-a-mock-define-it-sprint-774-2026-10-19)
- Before debugging "runtime isn't doing X", prove the new code is on the running instance (new symbol, new log line, version SHA). — [source](archive/lessons-through-2026-11-15.md#verify-the-code-is-deployed-before-debugging-why-isnt-runtime-doing-x-sprint-716)
- Never put a health or liveness probe behind a dependency it reports on; check its decorators and middleware, not just its body. — [source](archive/lessons-through-2026-11-15.md#verify-a-dependencys-failure-contract-never-let-a-mock-define-it-sprint-774-2026-10-19)
- For any fail-closed decision, ask what restores service and who has to be awake; abuse controls should degrade, not take the service down. — [source](archive/lessons-through-2026-11-15.md#verify-a-dependencys-failure-contract-never-let-a-mock-define-it-sprint-774-2026-10-19)
- Treat silence as a hypothesis: define the verification window and the disambiguator before declaring a recurring failure fixed. — [source](archive/lessons-through-2026-11-15.md#broaden-your-search-before-declaring-victory-treat-silence-as-a-hypothesis-sprint-732-step-2c-2026-04-28)
- When investigating one logger's failures, first list all its distinct messages, then narrow. — [source](archive/lessons-through-2026-11-15.md#broaden-your-search-before-declaring-victory-treat-silence-as-a-hypothesis-sprint-732-step-2c-2026-04-28)
- Before recommending "leave the safety net alone", show evidence it actually fires in the current deploy or test path. — [source](archive/lessons-through-2026-11-15.md#verify-the-safety-net-is-actually-firing-before-recommending-leave-alone-sprint-736)
- Treat `records_processed: 0` from a job as suspicious, not success; assert that the job has work and does it. — [source](archive/lessons-through-2026-11-15.md#a-constraint-that-exists-only-in-production-is-invisible-to-the-test-suite-sprint-741a-2026-10-20)
- Never screenshot a cloud env-var page in edit mode. If a secret leaks: don't save, rotate at the issuer, re-paste, then save. — [source](archive/lessons-through-2026-11-15.md#screenshotting-a-render-env-var-edit-form-leaks-secrets-into-the-tool-log-session-2026-04-23)
- Before scheduling "service X forwards to service Y", check that the wire protocols match. — [source](archive/lessons-through-2026-11-15.md#render-log-streams--grafana-cloud-loki--check-protocol-before-scheduling-sprint-716)
- Pin nightly and CI scanners to the environment production installs into (the venv, not system Python). — [source](archive/lessons-through-2026-11-15.md#overnight-scanners-can-scan-the-wrong-python-sprint-675)
- Give subprocess timeouts 2–3× headroom; if runtime is within 5% of the timeout, fix it this week. — [source](archive/lessons-through-2026-11-15.md#a-nightly-pytest-subprocess-timeout-is-a-ticking-clock-not-a-background-concern-sprint-674)
- Read the nightly even when CI is green; it catches failures that live between environments. — [source](archive/lessons-through-2026-11-15.md#sprint-786b-nightly--which-answering-is-not-the-tool-answering)

### Testing
- A new guard is done only after you've watched it fail on an injected violation and pass on restore. — [source](archive/lessons-through-2026-11-15.md#a-guard-that-cannot-fail-is-worse-than-no-guard-sprint-787b-2026-10-21)
- Regression-prove a guard with the case least likely to be covered, on the surface customers actually see. — [source](archive/lessons-through-2026-11-15.md#the-guard-i-wrote-to-prevent-a-defect-had-the-defect-sprint-792-review-2026-10-21)
- When a test is cited as the reason a risky choice is safe, break that choice and watch that test fail. — [source](archive/lessons-through-2026-11-15.md#a-fixture-can-be-orthogonal-to-the-property-it-claims-to-protect-sprint-789b-2026-10-21)
- When a proof passes, ask "what did I actually just measure?", not "is the fix good?" — [source](archive/lessons-through-2026-11-15.md#four-regression-proofs-failed-to-fail-and-each-one-taught-me-something-different-2026-10-22)
- A guard that parses before it checks needs a coverage self-check, built independently of the parser; unparseable input is an error, not a skip. — [source](archive/lessons-through-2026-11-15.md#a-parser-based-guard-can-shrink-without-any-test-noticing-sprint-786c-review-2026-10-21) · [oracle](archive/lessons-through-2026-11-15.md#the-oracle-must-not-share-the-parsers-blind-spot--i-nearly-shipped-that) · [741d](archive/lessons-through-2026-11-15.md#sprint-741d--a-hand-read-sample-is-not-a-measurement)
- Derive a scan set from the running system, else a glob, else a hand list with a test that it still matches; every scan asserts it found something. — [source](archive/lessons-through-2026-11-15.md#audit-the-class-once-you-have-seen-the-instance-three-times-sprint-792-2026-10-21)
- Dry-run a new static check across the real tree and review the passes as carefully as the failures. — [source](archive/lessons-through-2026-11-15.md#dry-run-a-new-guard-across-the-real-tree-and-read-the-passes-too-sprint-789b-2026-10-21)
- State a gate's coverage as the claims it checks, not the files it reads. — [source](archive/lessons-through-2026-11-15.md#a-gate-on-a-file-is-not-a-gate-on-the-files-claims-sprint-784c-2026-10-21)
- Assert the content of a finding (file, line, matched text), not just that findings exist; order regex alternations longest-first. — [source](archive/lessons-through-2026-11-15.md#a-guard-firing-is-not-the-same-as-a-guard-being-right-sprint-782a-2026-10-20)
- Pin false-positive classes in unit tests; a noisy first run gets a gate disabled. — [source](archive/lessons-through-2026-11-15.md#a-guard-that-cannot-fail-on-the-surface-that-matters-is-decoration-sprint-784-2026-10-20)
- Gates fail on unmapped items, key allowlists by content not line number, and assert exemptions are still needed. — [source](archive/lessons-through-2026-11-15.md#fixing-instances-is-cheaper-than-fixing-the-class-and-that-is-why-the-class-comes-back)
- Enumerate matches with `finditer` and dedupe; never `search` and stop at the first. — [source](archive/lessons-through-2026-11-15.md#search-means-is-there-a-match-not-are-the-matches-all-fine-sprint-789b-review-2026-10-21)
- Detect a command by its position, not by substring; don't add a dependency CI may lack just to write a guard. — [source](archive/lessons-through-2026-11-15.md#sprint-794b--run-the-real-tool-against-a-real-failure-before-writing-the-check)
- Assert against behaviour or the external system, never against a second description of the same fact. — [source](archive/lessons-through-2026-11-15.md#counting-the-catalog-twice-is-not-the-same-as-checking-it-works-sprint-789-2026-10-21) · [780](archive/lessons-through-2026-11-15.md#a-test-that-only-checks-a-table-against-itself-proves-nothing-sprint-780-2026-10-20)
- A test may only hardcode a value it owns; derive counts from the registry. — [source](archive/lessons-through-2026-11-15.md#a-test-that-hardcodes-a-count-defends-the-drift-it-was-meant-to-catch-sprint-787-2026-10-20)
- When changing behaviour, first find and rewrite the tests that encode the old (wrong) contract. — [source](archive/lessons-through-2026-11-15.md#silent-success-bugs-surface-only-when-you-explicitly-test-the-failure-mode-sprint-666)
- Build third-party mocks from the real library's behaviour and keep one offline test against the real SDK. — [source](archive/lessons-through-2026-11-15.md#a-fully-mocked-sdk-cannot-notice-the-sdk-changing-2026-10-27)
- Never test a copy of the code; make it importable. — [source](archive/lessons-through-2026-11-15.md#a-test-that-exercises-a-copy-of-the-code-proves-nothing-about-the-code-2026-10-24)
- Run tests that read process-global state (`Base.metadata`) in a subprocess. — [source](archive/lessons-through-2026-11-15.md#basemetadata-is-process-global-and-a-schema-test-that-forgets-it-measures-the-wrong-database-2026-10-23)
- Prefer fixtures that go through the real serializer, and fixtures that discriminate the property under test. — [source](archive/lessons-through-2026-11-15.md#a-green-test-can-be-evidence-of-nothing-and-the-fixture-is-where-to-look) · [795/796](archive/lessons-through-2026-11-15.md#rounding-each-column-independently-means-the-row-never-foots-sprints-795796-2026-10-22)
- When a test has to supply an input the product should supply, that is the gap; acceptance tests span every layer. — [source](archive/lessons-through-2026-11-15.md#three-sprints-in-a-row-claimed-a-path-they-had-each-only-half-built-sprint-787b-review-2026-10-21)
- Test durability through the real `get_db` and an independent read-back session; test "not yours" and "doesn't exist" IDs. — [source](archive/lessons-through-2026-11-15.md#a-declared-contract-nobody-implements-is-a-bug-with-documentation-sprint-787b-review-2026-10-21)
- Parity-test every two-form input path (Bearer/cookie, query/body) through one helper. — [source](archive/lessons-through-2026-11-15.md#two-form-code-paths-need-parity-tests-not-just-a-one-form-test-sprint-718)
- Log-emission tests assert severity, emitter and detail, not just a record count. — [source](archive/lessons-through-2026-11-15.md#log-emission-tests-must-inspect-message-content-not-just-count-records-sprint-715)
- Skip guards probe the capability (run it), not `shutil.which`. — [source](archive/lessons-through-2026-11-15.md#sprint-786b-nightly--which-answering-is-not-the-tool-answering)
- Never assert on raw PDF bytes; assert extracted text or structure. — [source](archive/lessons-through-2026-11-15.md#pdf-binary-search-assertions-are-unreliable)
- Never hardcode fixture dates or rely on `time.sleep`; use relative, deterministic timestamps. — [source](archive/lessons-through-2026-11-15.md#security-sprint-476--hardening)
- Pin the contract (prefix, severity) in tests, not editorial prose. — [source](archive/lessons-through-2026-11-15.md#sprint-786b-pr-195-review--grep-for-the-claim-not-just-for-the-number)

### Data handling & customer claims
- **A claim we cannot prove from the code or a published document is removed, not reworded** (CEO, 2026-11-14).
- Never use "Zero-Storage", "never stored", "zero retention" or "not written to disk" in customer-facing text, PDFs or emails; use the approved sentence in `frontend/src/content/storage-statement.ts`. — [source](archive/lessons-through-2026-11-15.md#2026-11-15--sprint-865-the-claims-guards-covered-the-website-not-the-documents-customers-file)
- State exactly where processing happens: most uploads are parsed on the server in memory; SoD, Intercompany, W-2 and 1099 parse CSVs in the browser. — [source](archive/lessons-through-2026-11-15.md#storage-claims-must-distinguish-server-in-memory-from-browser-only)
- Check every factual sentence in new or replacement copy against the code before it ships. Phrase guards don't catch false facts. — [source](archive/lessons-through-2026-11-15.md#2026-11-14--sprint-861-replacement-copy-needs-the-same-proof-as-the-copy-it-replaces)
- When retiring a claim, grep the whole repo (backend literals, PDF/email templates, fixtures), then add the phrase to the guard covering that surface. — [source](archive/lessons-through-2026-11-15.md#2026-11-15--sprint-865-the-claims-guards-covered-the-website-not-the-documents-customers-file)
- Never show a certification badge or "compliant" status; say what is and isn't held. — [source](archive/lessons-through-2026-11-15.md#self-assessed-vs-independently-attested-compliance-must-be-visually-distinguished)
- Mark "complete" only when the feature is reachable by users and computes correctly; grep for non-test callers. — [source](archive/lessons-through-2026-11-15.md#a-feature-can-be-correct-documented-and-reachable-by-nobody-sprint-798-2026-10-22)
- Write docs from the implementation; for an export, the ground truth is the writer's header row. — [source](archive/lessons-through-2026-11-15.md#writing-docs-from-the-engine-means-from-the-implementation-not-the-docstring-pr-184-review-2026-10-21)
- Where the choice is a wrong number or no number, refuse with an error that names the gap. — [source](archive/lessons-through-2026-11-15.md#an-input-accepted-echoed-back-and-never-read-sprint-795-2026-10-22)
- Quantize independent quantities and derive dependent ones; every schedule row foots and every column reconciles. — [source](archive/lessons-through-2026-11-15.md#rounding-each-column-independently-means-the-row-never-foots-sprints-795796-2026-10-22)
- Totals use the same function as the displayed detail rows; expose score breakdowns. — [source](archive/lessons-through-2026-11-15.md#pdf-report-totals-must-match-displayed-detail-rows-sprint-522) · [risk](archive/lessons-through-2026-11-15.md#risk-scores-require-transparency--unexplained-numbers-are-arbitrary-sprint-522)
- Generate sample-report data through the engine's own functions, never hand-typed values. — [source](archive/lessons-through-2026-11-15.md#statistical-sampling-evaluation-report-sprint-508)
- Keep one registry for any fact quoted in 3+ places, with a CI test that fails on disagreement. — [source](archive/lessons-through-2026-11-15.md#pair-every-stated-truth-with-a-ci-enforced-source-of-truth-sprint-717)
- Detect data anomalies, never assess audit risk: "Follow-Up Items", "Data Anomalies", "Items Flagged" — never "Findings", never auto-classify deficiencies. — [source](archive/lessons-through-2026-11-15.md#engagement-management--engagement-assurance)

### Citations & methodology
- Give every attribution a stated strength (required / described / published method / our convention); default to the weaker claim. — [source](archive/lessons-through-2026-11-15.md#a-citation-is-a-claim-catalogue-them-before-you-trust-them-sprints-835837-2026-10-24)
- Cite the standard number, not sub-paragraphs, unless quoting a known revision. — [source](archive/lessons-through-2026-11-15.md#digital-excellence-council-remediation-sprint-497)
- Before changing score aggregation, run clean fixtures through old and new side by side. — [source](archive/lessons-through-2026-11-15.md#averaging-hid-false-positives-a-floor-surfaced-them-sprint-831-2026-10-24)
- Verify a review's remedy separately from its finding; re-derive it from first principles. — [source](archive/lessons-through-2026-11-15.md#the-reports-recommended-fix-was-wrong-twice-in-opposite-directions)
- Validate classification rules against a reference population, not a list of known-bad names. — [source](archive/lessons-through-2026-11-15.md#measuring-against-a-population-finds-what-a-list-of-known-bad-names-cannot)
- Test substring keywords against longer words ("rent" in "current") and check conflicts across lists. — [source](archive/lessons-through-2026-11-15.md#substring-keyword-matching-can-cause-false-positives-on-unrelated-account-names-sprint-537)
- Compute ratios from the full TB population, never filtered subsets. — [source](archive/lessons-through-2026-11-15.md#analytical-procedures-report-sprint-505)
- Specific keyword tiers go before general escalation rules; cap the lowest tier's score contribution. — [source](archive/lessons-through-2026-11-15.md#new-severity-tiers-require-three-layer-propagation-engine--score--ui-sprint-538)
- Procedure text depends on the flag's context; identical text for different flags is a defect. — [source](archive/lessons-through-2026-11-15.md#procedure-text-and-score-labels-must-be-contextually-differentiated-not-template-driven-sprint-524)

### Backend (Python / FastAPI / SQLAlchemy / Pandas)
- If the client reads a value back immediately, write it synchronously, not in a `BackgroundTask`. — [source](archive/lessons-through-2026-11-15.md#a-background-task-finishes-after-the-client-is-already-acting-on-the-response-sprint-791-review-2026-10-21)
- Resolve request-supplied IDs before writing rows that reference them. — [source](archive/lessons-through-2026-11-15.md#ordering-a-write-before-its-validation-turns-bad-input-into-a-500-sprint-787b-review-2026-10-21)
- SQLite-green proves nothing about Postgres-only constraints; assert the mapping and read the migrations. — [source](archive/lessons-through-2026-11-15.md#a-constraint-that-exists-only-in-production-is-invisible-to-the-test-suite-sprint-741a-2026-10-20)
- `Enum(PyEnum)` without `values_callable` stores member NAMES; raw SQL uses `'ACTIVE'`. — [source](archive/lessons-through-2026-11-15.md#sqlalchemy-enumpythonenum-stores-member-names-not-values)
- Every new model needs an Alembic migration; `create_all()` in tests hides a missing one. — [source](archive/lessons-through-2026-11-15.md#model-without-migration-is-a-silent-production-bomb)
- Add `foreign_keys=` whenever a model has 2+ FKs to the same table, including mixin FKs. — [source](archive/lessons-through-2026-11-15.md#multiple-fks-to-same-table-require-foreign_keys-disambiguation)
- Use `Decimal.quantize(ROUND_HALF_UP)` and Decimal tolerances, never `round()` or float tolerances. — [source](archive/lessons-through-2026-11-15.md#python-round-uses-bankers-rounding)
- Use `pd.api.types.is_string_dtype()`, never `dtype == object`. — [source](archive/lessons-through-2026-11-15.md#pandas-30-string-dtype-dtype--object-guard-breaks-for-csv-string-columns)
- Filter by `user_id`/`org_id` in the query, never fetch-then-check. — [source](archive/lessons-through-2026-11-15.md#multi-tenant-data-isolation)
- Match Stripe line items by price ID, dedupe webhooks by event ID, convert SDK objects to plain dicts at the boundary. — [source](archive/lessons-through-2026-11-15.md#billing-security-patterns--tenant-isolation-stripe-line-items-webhook-idempotency-sprint-520)
- Never return `detail=str(e)`; use `sanitize_error`, and log `type(e).__name__` for SDK errors. — [source](archive/lessons-through-2026-11-15.md#data-hardening-security-audit-sprint-494)
- `logger.warning(..., exc_info=True)` for handled 4xx paths; `logger.exception` only for real defects (it pages Sentry). — [source](archive/lessons-through-2026-11-15.md#loggerexception-on-a-user-facing-400-is-a-sentry-escalation-sprint-713)
- Sanitize every user string written to CSV/Excel cells and Content-Disposition; derive redirect URLs server-side. — [source](archive/lessons-through-2026-11-15.md#server-side-url-derivation--allowlist-validation-for-redirect-security)
- Route every ingestion path through the shared format dispatcher. — [source](archive/lessons-through-2026-11-15.md#diagnostic-ingestion-bypasses-the-parser-dispatcher-sprint-665)
- Inventory call sites before a per-call-site fix; with hundreds, guard the shared boundary. — [source](archive/lessons-through-2026-11-15.md#count-the-call-sites-before-choosing-where-a-fix-lives-2026-10-27)
- In `BaseHTTPMiddleware`, return a JSON `Response` rather than raising `HTTPException`. — [source](archive/lessons-through-2026-11-15.md#basehttpmiddleware-cannot-raise-httpexception)

### Frontend (React / Next / Jest / Tailwind)
- Before fixing a component, confirm something renders it; delete dead code holding stale copies of live data. — [source](archive/lessons-through-2026-11-15.md#dead-code-with-a-stale-copy-of-real-data-misdirects-the-next-reader-sprint-788-2026-10-20)
- Derive layout constants from data rather than hardcoding counts. — [source](archive/lessons-through-2026-11-15.md#dead-code-with-a-stale-copy-of-real-data-misdirects-the-next-reader-sprint-788-2026-10-20)
- Theme with `data-theme` and semantic tokens; no `dark:` variants. — [source](archive/lessons-through-2026-11-15.md#the-reports-recommended-fix-was-wrong-twice-in-opposite-directions)
- Tailwind silently drops undefined shades and opacity modifiers on CSS-variable tokens; lint for them. — [source](archive/lessons-through-2026-11-15.md#tailwind-silently-drops-undefined-color-shades)
- Never hard-gate UI on `prefers-reduced-motion`; use `<MotionConfig reducedMotion="user">`; `as const` on transitions. — [source](archive/lessons-through-2026-11-15.md#heroproductfilm-redesign-sprint-480)
- React 19 + jsdom: `fireEvent.change` plus `act`-wrapped submit/blur for value-dependent validation. — [source](archive/lessons-through-2026-11-15.md#react-19--jsdom-form-submission-testing-pattern)
- Mock the exact import path a component uses, include every export it uses, and re-set `mockReturnValue` after `clearAllMocks`. — [source](archive/lessons-through-2026-11-15.md#mock-the-import-path-the-component-actually-uses)
- Run the full Jest suite for any TS/TSX change. — [source](archive/lessons-through-2026-11-15.md#npm-test-must-run-full-suite--never-targeted-subsets)

### Git, CI & process
- A check that depends on something outside the commit has three outcomes: pass, fail, did-not-run. — [source](archive/lessons-through-2026-11-15.md#sprint-794--pass--fail-is-the-wrong-shape-for-any-check-that-can-be-prevented-from-running)
- Assert each input of a verdict can independently change the outcome. — [source](archive/lessons-through-2026-11-15.md#one-broken-check-can-hide-another-indefinitely-sprint-778a-2026-10-21)
- When a job changes from always-pass to sometimes-fail, list its `needs:` dependents; they will silently skip. — [source](archive/lessons-through-2026-11-15.md#making-a-check-honest-can-disable-what-the-honesty-protects-sprint-778a-review-2026-10-21)
- Review re-enabled, previously suppressed code as brand-new code. — [source](archive/lessons-through-2026-11-15.md#un-suppressing-a-code-path-means-shipping-code-that-has-never-run-sprint-778a-review-2026-10-21)
- Wire every executable guard into a required check. — [source](archive/lessons-through-2026-11-15.md#the-tests-that-watch-the-build-were-themselves-unwatched-sprint-802-2026-10-22)
- When a pipeline computes a quantity twice, assert they agree before the irreversible step. — [source](archive/lessons-through-2026-11-15.md#when-two-passes-over-the-same-data-disagree-the-quiet-one-wins-sprint-785-2026-10-21)
- Never edit the tree while a long suite runs against it. — [source](archive/lessons-through-2026-11-15.md#do-not-edit-the-tree-while-a-suite-runs-against-it-2026-10-21)
- After any copy or doc change, run the full backend suite (private `--basetemp` on Windows), not just the guards you remember. — [source](archive/lessons-through-2026-11-15.md#2026-11-14--sprint-861862-run-the-whole-backend-suite-after-copy-changes-not-just-the-guards-you-know)
- Run `git ls-files`-based guards after `git add`; describe retired wording rather than quoting it. — [source](archive/lessons-through-2026-11-15.md#a-guard-that-scans-tracked-files-passes-on-the-file-you-just-created-2026-10-24)
- Check a filename is free before writing; an `M` instead of `??` in git status means you overwrote a file. — [source](archive/lessons-through-2026-11-15.md#a-test-that-exercises-a-copy-of-the-code-proves-nothing-about-the-code-2026-10-24)
- Run tools from their config directory (ruff in `backend/`) and confirm the config loaded. — [source](archive/lessons-through-2026-11-15.md#run-a-tool-from-the-directory-its-config-lives-in-same-sprint-twice)
- Record `pip freeze` in CI; decide floor vs pin per package. — [source](archive/lessons-through-2026-11-15.md#a--floor-is-a-standing-decision-to-accept-majors-you-never-see-sprint-786a-2026-10-20)
- On a version bump, grep for claims about the dependency as well as its number. — [source](archive/lessons-through-2026-11-15.md#sprint-786b-pr-195-review--grep-for-the-claim-not-just-for-the-number)
- Measure a candidate guard before building it; "don't build it" is a valid result. — [source](archive/lessons-through-2026-11-15.md#measure-before-building-the-guard--the-measurement-is-allowed-to-say-dont)
- After seeing a defect shape three times, gate the class instead of fixing instances. — [source](archive/lessons-through-2026-11-15.md#audit-the-class-once-you-have-seen-the-instance-three-times-sprint-792-2026-10-21)
- Before closing a pattern fix, grep the whole codebase and record the command and its zero result. — [source](archive/lessons-through-2026-11-15.md#remediation-completeness-sprint-482--audit-25)
- When changing a shared shape or renaming an enum, grep every consumer: backend, frontend, tests, runbooks. — [source](archive/lessons-through-2026-11-15.md#breaking-api-shape-changes-require-simultaneous-backend--frontend--test-updates-sprint-544)
- Before concluding a file lacks a behaviour, follow what it calls. — [source](archive/lessons-through-2026-11-15.md#no-references-in-the-file-is-evidence-of-delegation-not-of-a-defect-sprint-791-2026-10-21)
- Before testing an unused module to fix coverage, check whether it is dead code. — [source](archive/lessons-through-2026-11-15.md#a-coverage-sentinel-gap-can-be-dead-code-not-a-testing-gap-sprint-676)
- Verify subagent claims against live code before acting on or repeating them. — [source](archive/lessons-through-2026-11-15.md#subagent-findings-must-be-verified-against-live-code-before-acting-sprint-598)
- Verify a bug report's numbers against the source data before "fixing" the attributed cause. — [source](archive/lessons-through-2026-11-15.md#audit-the-file-before-auditing-the-code-on-a-misdiagnosed-bug-report-sprint-666)
- Never skip the Directive Protocol for urgent or security work; a 5-line todo entry is the minimum. — [source](archive/lessons-through-2026-11-15.md#directive-protocol-is-non-negotiable--urgency-does-not-waive-documentation-audit-29)
- Push decision-state (`reports/`, `tasks/`, `docs/`) promptly so GitHub matches local. — [source](archive/lessons-through-2026-11-15.md#keep-github-in-sync-with-local-so-claude-and-codex-dont-disagree-2026-04-28)
- Sprint numbers are claimed on `main`: before filing one, check open PRs for the same number (PR #312 filed 861/862 the same night they were used on `main`; renumbered 870/871).

### Working with the CEO
- Council advises and the CEO decides; carry out overrides fully and log them in todo.md. — [source](archive/lessons-through-2026-11-15.md#council-deferral-vs-ceo-override--respect-the-decision-hierarchy-sprint-519)
- When the CEO pushes back on a defensive framing, re-derive the cost from evidence instead of restating it. — [source](archive/lessons-through-2026-11-15.md#verify-the-safety-net-is-actually-firing-before-recommending-leave-alone-sprint-736)
- Bring changes that revise a standing decision to the CEO rather than deciding alone. — [source](archive/lessons-through-2026-11-15.md#a--floor-is-a-standing-decision-to-accept-majors-you-never-see-sprint-786a-2026-10-20)
- Give decisions as a recommendation with its reasoning, not a bare list of questions; answer what the code can answer yourself.
- Report status at its true scope, and say whether a list of defects is complete or only what has been found so far. — [source](archive/lessons-through-2026-11-15.md#three-sprints-in-a-row-claimed-a-path-they-had-each-only-half-built-sprint-787b-review-2026-10-21)

## Recent lessons

*(New entries go here, newest last. Earlier entries, including the three from 2026-11-14/15, are in the archive and in the rules above.)*
- **A library upgrade can silently disable a guard without failing a test (Sprint 883, 2026-11-18).** Under pandas 3,
  `Series.astype(str)` keeps a missing cell as NA instead of `"nan"`, so the streaming auditor's
  `isin(["", "nan", ...])` blank test stopped matching CSV blanks: the totals-row exclusion and `missing_names_count`
  went dead for CSV input, and no test noticed because the tests built DataFrames whose blanks were already `""`.
  Rule: test a guard through the real reader (`process_tb_chunked` / `parse_uploaded_file` on CSV bytes), not
  through a hand-built DataFrame, and after a pandas/numpy major re-check every `astype(str)` + string-compare blank test.
- **Make one parser the policy and route every path through it; then test the paths, not the parser (Sprint 883).**
  Four amount parsers disagreed on "$(2,000.00)", "1,234.56-", "€1,234.56" and "Infinity", and two of them crashed on
  inputs the others accepted. A single input table run through every path (preflight, intake, streaming, legacy,
  `safe_decimal`) found both crashes the review had not.
- **Route tests that pass only inside the full suite are order-dependent (Sprint 883).** The new mapping tests
  reached the routes in the full run but got 403 (CSRF) alone; another test had left CSRF bypassed. Run a new test
  file on its own before trusting it, and use the `bypass_csrf` fixture explicitly.
- **Run the snapshot suites, not just the tests named after the feature (Sprint 884).** The 9F revenue memo fix was
  committed after `-k revenue` passed; the Sprint 819 *route* snapshot that pins the same memo text
  (`route_testing_exports`) has no "revenue" in its name and failed later. After any change to a memo, export or
  serializer, run `tests/test_sprint819_*` and `tests/test_memo_render_equivalence.py` before committing.
- **`round()` on a Decimal is half-even; so is `"{:.2f}"` (Sprint 884).** The accrual, expense-category and 3WM
  serializers all called `round(x, 2)` on Decimals and so broke the half-up rule silently. Use `quantize_monetary`.
- **A Decimal pipeline can still lose digits in the writer (Sprint 884).** openpyxl writes every number with
  `"%.16g"`, so a Decimal cell holding 9007199254740993.01 reached the file as 9007199254740994 even with no `float()`
  in our code. Check the bytes on disk (the sheet XML), not the value handed to the library.
- **Find escape-hatch callers by instrumenting the hatch and running the suite (Sprint 885).** Changing the CSV
  writer from "skip anything that looks like a number" to "escape every str" needed every caller that passed amounts as
  formatted text. A temporary log line in the writer, run under the full suite, named the exercised sites (cash flow,
  testing-tool CSVs, multi-period, TB, depreciation) before a static sweep covered the rest.
- **For "escape user data" across ~1,000 call sites, build the detector first (Sprint 885).** Rendering every memo
  with white-text markup appended to each free-text input turned a vague review finding into a count per memo
  (~950 leaks → 0), told the codemods where they were not enough, and caught template text the codemods would have
  over-escaped (titles with `&amp;`) through the existing memo text snapshots.
- **AST codemods: `col_offset` counts UTF-8 bytes, not characters (Sprint 885).** A codemod that sliced source by
  `col_offset` corrupted a line holding "—" earlier on the line. Convert byte columns to character columns per line.
  Also: ruff here targets Python 3.11, so generated f-strings must not reuse the outer quote inside `{}`.
- **On this machine pass `--basetemp` to pytest when two runs overlap (Sprint 885).** A second pytest run while
  another held `pytest-of-<user>/pytest-current` failed with `PermissionError` before collecting anything.
- **Swapping a font is a layout change only if the metrics differ (Sprint 885).** Registering the metric-compatible
  Liberation fonts under the standard Times/Helvetica/Courier names changed no page count and moved text < 0.5pt —
  and exposed that the standard fonts had been printing substitute boxes for ✓ ⚠ ▢ all along.
- **A field can be dropped at three layers; check all three (Sprint 886).** The review found AP/payroll/AR schedules
  missing from the export model. The analysis *response model* (`extra="ignore"`) dropped them first, so the browser
  never had them, and the page did not send them either. For any "the document lacks X", trace X from the engine's
  `to_dict()` through the response model, the page's request body and the export model — a test through the real
  analysis route then the real export route is the only one that sees every layer.
- **A default in a document generator is a claim (Sprint 886).** `composite.get("score", 0)`, `.get("risk_tier",
  "low")`, `.get("going_concern", {})` and `.get("completeness_score", 0)` printed 0/100, LOW, "none identified" and
  0% for things nobody computed. Rule: in output code, absent is `None` and prints "Not available"/"Not evaluated";
  a test removes the field and asserts the wording.
- **Sample data written to a generator's expectations hides dead sections (Sprint 886).** The sample bank-rec, TWM and
  fixed-asset memos fed fields the engines never emit (`aging_summary`, a TWM score, register roll-forward), so those
  sections looked alive in every sample while no customer could get them. Build sample and test results from the
  engine's real output shape, and list each generator's `.get` keys against the engine's `to_dict()`.
- **Splitting one tree into per-item commits: stage computed blobs, not partial `-U0` patches (Sprint 886).**
  `git apply --cached --unidiff-zero` fails once an earlier hunk is skipped (line offsets shift). Stage the intended
  content instead — the working file with the later item's text reverted — via `git hash-object -w` + `git
  update-index --cacheinfo`; lint-staged keeps the unstaged remainder. On Windows, pipe patches as bytes (text mode
  turns LF into CRLF) and normalise CRLF before matching.
- **Grep for every removed name across the tests before committing; then run the full suite (Sprint 887).** Removing
  `TestingMemoConfig.risk_assessments` (12C) passed the targeted memo tests, but three other test files still passed
  the field and a fourth pinned the 12A thresholds dict; only the full run found them, two commits later. A second
  full run at the end found four more contract tests (CSV header, PDF section label, recorder signature, a factor
  name). Rule: `git grep <removed symbol or string>` in `backend/tests` and `frontend/src/__tests__` before each
  commit that renames or removes, and one full backend run before the record commit.
- **Scan for whole words when checking that a word is gone (Sprint 887).** A test that "LOW" no longer appears failed
  on "FOLLOW-UP ITEM POINTS". Use word boundaries (and allow listed terms such as "Passed AJE") in vocabulary scans.
- **Another session can commit onto your branch when sessions share a working tree (Sprint 887).** A Sprint 886
  follow-up landed on `sprint-887-generated-wording` mid-task. Check `git log` before each commit, and give parallel
  sessions their own worktree.
- **In this harness, write edit scripts to files, not shell heredocs (Sprint 887).** Inline heredocs dropped or
  doubled backslashes (`\u2265`, `\b`) and once failed to parse; the same script written with the file tool ran.
- **An event handler can make its sibling event look stale (Sprint 888).** `invoice.paid` writes the subscription row,
  moving the `updated_at` that the webhook ordering guard compares with `event.created`, so Stripe's
  `customer.subscription.updated` for the same recovery is skipped and the paying user stays on Free. Rule: when a
  handler writes the row an ordering guard reads, test every delivery order of the events Stripe sends together.
- **"Held for up to N minutes, then released" needs a timer, not lazy eviction (Sprint 888).** The preview cache
  checks expiry only on the next `put()` or lookup, so an unused file stays in memory indefinitely. Check how expiry
  is enforced, not only the TTL constant, before publishing a retention sentence.
- **Derive copy checks from the code, not a literal list (Sprint 888).** The format test computes the enabled set from
  `FORMAT_PROFILES` and `is_format_enabled`, so turning ODS on fails the copy test until the FAQ names it.
- **Run the old tests against the mutation too (Sprint 889).** A mutation that fails the new test proves little if it also
  failed the old suite. Running both showed which gaps were real (heatmap, multi-period, guarded asserts, the MUS
  one-row shift) and which mutations other tests already caught (lease timing). Keep a scratch mutation runner that
  restores the file in `finally`, and match CRLF endings on Windows checkouts.
- **`alembic upgrade head` on an empty PostgreSQL is a test of its own (Sprint 889).** The chain had never completed:
  enum types not created, new enum values used in the same transaction, a value added to one tier type but not the
  other. Production was built with `create_all` and stamped, which hides all of it until a disaster-recovery rebuild.
  An embedded server (`pgserver` in a scratch venv) is enough to find this without Docker.
- **E2E credentials in repository secrets do not exist in a CI-local database (Sprint 889).** The job started its own
  backend on a fresh SQLite file, so the secret account could never log in — and the repo had no secrets anyway, so
  everything skipped. Seed a fixed account into the throwaway database instead; use a domain the email validator
  accepts (`.test` is rejected).
- **Moving work off the event loop needs a session per unit, and tests must still see the test database (Sprint 890).**
  `database.get_session_scope` resolves `get_db` through `app.dependency_overrides`, so a synchronous unit opens its
  own session in production and the test's transactional session in tests. Never call `rollback()` in such a unit
  just to discard a probe — under the test override it rolls back the fixtures.
- **Prove "off the event loop" with a probe, not an AST check (Sprint 890).** Hold the blocking dependency open on a
  `threading.Event` and require `GET /health/live` to finish meanwhile (`tests/helpers/event_loop_probe.py`). Every
  step's probe failed before its change.
- **A static guard that reads one function at a time breaks when work moves into nested helpers (Sprint 890).** The
  Sprint 790 metering guard now judges a function together with the helpers defined inside it.
- **Replace a whole function by its boundaries, not by searching for its last statement (Sprint 890).** Twice an edit
  stopped at an earlier `return Response(...)` and left the old body behind; cut from `def` to the next decorator.


- **2026-11-16 (Sprint 853):** a destructive action can have more than one door. Engagement archive was reachable
  through `DELETE /engagements/{id}` *and* `PUT /engagements/{id}` with `status=archived`; a gate on the archive method
  alone would have left the PUT open. Put the gate where the state changes (the manager), and test every door.
- **2026-11-16 (Sprint 853):** an access rule derived from someone's *current* membership moves with them. Record the
  owning firm on the record itself, and scope every child record through that one column via a single shared filter
  (`client_scope`), never a per-manager copy.
- **2026-11-16 (Sprint 872):** `bypass_csrf` is session-scoped — once any test uses it, CSRF stays bypassed for every
  later test in the run. A test that needs a *real* CSRF rejection passed alone and failed in the full suite. Force the
  path you test (`monkeypatch` the validator) instead of assuming fixture state; prove order-independence by running it
  after a bypassing test file.
- **2026-11-16 (Sprint 872):** in cookie-auth mode the frontend `token` is a constant sentinel, so anything keyed or
  compared on it (caches, de-dup, "did the user change?") cannot tell accounts apart. Key private client state on the
  signed-in account id.
- **2026-11-16 (Sprint 872):** changing an error body's `message` can change what the UI shows: the frontend passes only
  allowlisted backend strings and otherwise shows a generic fallback. When moving an error into the common shape, check
  the allowlist (`SAFE_PASSTHROUGH`) — the 429 text had to be added.
- **2026-11-16 (Sprint 878):** a quota is only as strong as the thing it counts. The Free allowance counted
  ActivityLog rows the browser writes and the user can clear, so the meter was client-controlled. Count usage from a
  record the server writes on its own success path and no user route can touch; and make the check and the increment
  resolve the same source in one function, so they cannot drift (firm members were checked against the firm's
  allowance but counted alone).
- **2026-11-16 (Sprint 878):** check the input you will process, not the input you were handed. The analysis
  format-checked the new upload's name and then analysed a cached file from a preview token. Resolve the real input
  first, then gate it (by detected format when the name has no extension, as the parser does).
- **2026-11-16 (Sprint 878):** a fresh `git worktree` runs **no** commit hooks — `core.hooksPath` points at
  `frontend/.husky/_`, which is generated and untracked. Copy it from the main checkout before the first commit. And
  `next build` (Turbopack) cannot resolve packages through a `node_modules` junction outside the worktree; run `npm ci`
  in the worktree instead of linking.
- **2026-11-16 (Sprint 879):** to keep values out of logs, enforce it where the record is created (a log-record
  factory), not in a handler filter — filters run only on the handlers they are attached to, and Sentry's logging hook
  reads the record before any handler. But don't strip `exc_info` to do it: Sentry needs it for stack frames (its own
  scrubber removes the message). Pre-set `record.exc_text` to the safe summary; `logging.Formatter` renders a pre-set
  `exc_text` instead of the traceback. An existing test that asserted `exc_info` survived caught the first version.
- **2026-11-16 (Sprint 880):** SQLAlchemy drops an explicit `None` from the INSERT for any column that has a `default`
  or `server_default`, so the default fires: `ExportShare(stored_at=None)` was saved with "now". A "pending" marker
  modelled as a nullable timestamp with a default silently never pends. Model the exceptional state as a NOT NULL flag
  whose default is the normal state (`upload_pending=False`) and set the exception explicitly — and test that the
  pending row really is pending after commit.
- **2026-11-16 (Sprint 880):** a value a dependency puts on `request.state` is visible to `BaseHTTPMiddleware` after
  `call_next` (they share the ASGI scope's state), which is how the export token is bound to the signed-in user without
  touching 49 export routes. Tests that override `require_verified_user` with a lambda skip that line, so anything that
  depends on it must be tested with real Bearer auth (`create_access_token`), overriding only `get_db`.

- **2026-11-18 — Sprint 882 (TQ-01/02/03): a test fixture must itself be a valid trial balance, and expectations are
  worked by hand.** Three statement fixtures had debits ≠ credits (230K vs 285K, 255K vs 270K, 110K vs 150K) yet asserted
  "balanced" or were silently exempt from reconciliation; several tests computed their expected net change by summing
  the builder's own sections. All of that hid an invented financing flow and depreciation booked as investing cash.
  Rule: build statement fixtures from (account, debit, credit) rows with a debits = credits assertion, and state every
  expected figure as a literal derived from the example's bookkeeping. Also: check open PRs for the sprint before
  starting — TQ-01 was already fixed in PR #318, and this work was stacked on it instead of duplicated.

- **2026-11-16 — A response model with `extra="ignore"` deletes what the producer adds, and nothing notices** (Sprint 873).
  Concentration rows carried `coverage_analysis` and the TB PDF branched on it, but `AbnormalBalanceResponse` did not
  declare it, so every API response stripped it and the PDF (built from the app's payload) never saw it. A frontend
  test that fed the flag in directly passed while production stayed broken. Rule: for any flag a consumer branches
  on, test it through the real response model; gate the class by diffing emitted keys against declared fields
  (`test_tb_response_keeps_consumed_keys.py`). The audit found a second victim (`cross_reference_note`).
- **2026-11-16 — Investigate the reported symptom down to its key** (Sprint 872). "Re-uploading within 5 minutes shows
  raw API text" was really "every recalculation within 5 minutes fails": the dedup key omitted the request's
  settings. A guard against duplicate requests must key on everything that makes two requests different.
- **2026-11-16 — TruffleHog in CI scans every commit since the PR base, on every fetched branch** (PRs #315, #320).
  A flagged string fixed at the branch tip still fails the scan (the earlier commit is in range), and one flagged
  commit on any open branch fails the scan on *every* open PR. Fix by rewriting the unmerged commit, then re-run the
  other PRs' failed jobs. Never put a connection URL with a user-and-password part in tests or docs, not even as a placeholder;
  `construct_from(..., None)` instead of `"sk_test_…"` keys (the pre-commit hook blocks those).
- **2026-11-16 — `ipaddress.is_private` is true for documentation ranges** (Sprint 870). TEST-NET `203.0.113.0/24` is
  "private" to Python, so a raw-vs-hashed split on `is_private` would have logged customer-shaped addresses raw in
  tests and hidden the bug. Split on `is_global`; test with a globally routable address.
- **2026-11-16 — A fixture shape the serializer never produces hides real-data bugs** (Sprint 867). The SOCE read
  accounts as `name` / `net_balance` — the unit fixtures' shape — while every real grouping carries `account` /
  `debit` / `credit`, so exported SOCEs dropped every equity account. Build fixtures through
  `lead_sheet_grouping_to_dict(group_by_lead_sheet(...))`.
- **2026-11-16 — A green check that never ran is a failing check reporting success.** "E2E Smoke Tests" passes on every
  PR because its secrets are unset and the step is skipped (filed in `tasks/todo.md`).
- **2026-11-16 — On Windows, `--basetemp` must point inside an existing directory**; a missing parent turned 203
  `tmp_path` tests into setup errors that looked like failures.
- **2026-11-24 — Two long-lived local stacks off the same `main` diverge in ways a text merge cannot see** (integration
  of 853/872–882 with 883–894). Five classes of conflict needed real porting, not hunk-picking: a refactor that moved
  code (892's organization service) silently dropped the other stack's rules unless re-applied there; a float→Decimal
  conversion (884) meant every float the other stack added would raise `TypeError` at runtime; two stacks fixed the same
  defect differently (893 C vs 879 DH-07 preview cache); both added Alembic migrations on production's head (two heads);
  and binary goldens and generated files cannot be merged at all. Rule: before stacking a second long branch, push the
  first; when two must meet, replay one onto the other, run each conflicted sprint's own tests at the conflict, then
  re-record goldens and regenerate generated files once at the end, reviewing the text diff for unexplained changes.
- **2026-11-24 — `ExactMoney` is stricter than `float`: it rejects `inf`/`NaN`** (Sprint 894 C). Moving a ratio or
  percentage field to it would turn a division by zero into a 500. Only currency amounts move; and Python-side readers
  of a converted response attribute now get a `Decimal` (two sampling tests compared it with a float).
- **2026-11-25 — A local `.env` hides what CI lacks** (PR #333). Sprint 853's checkout test passed locally and failed in
  CI: Sprint 881 added Stripe admission calls the fixture did not stub, and only the local `.env` had a Stripe key.
  When combining branches, a test that touches an external service must stub every call path, not rely on a key.
- **2026-11-25 — Behind two proxies, trust both hops or the key is the proxy** (Sprint 870). Production rate limits
  never fired for eight weeks: Render's rotating internal proxies were the TCP peer and Cloudflare the next hop, and
  `TRUSTED_PROXY_IPS` was empty. The proof came from hashing Cloudflare's published ranges against the probe's
  hashed hops (no address logged raw). A missing security setting must make readiness say "degraded", not stay silent.
- **2026-11-25 — GitHub will not rebase-merge a PR of more than 100 commits.** With linear history required and `main`
  an ancestor of the tested tip, fast-forward `main` to that exact SHA (the PR then shows merged); never squash a
  chain whose sprint records cite commit SHAs.
- **2026-11-25 — A session-scoped test bypass makes later tests prove nothing** (Sprint 896). `bypass_csrf` replaces the
  CSRF validator for the rest of the session once any test uses it, so a test asserting "CSRF still applies" passed or
  failed by test order (401 in CI, 403 locally). A test about a security check must set the check's state itself.
- **2026-11-25 — A field is not delivered until every layer declares it** (Sprint 898, PR #339 review). The engine,
  response schema and memo generator carried the MUS credit disclosure, but the export input schema did not declare it
  (`model_dump()` dropped it) and the page did not forward it — the exported memo never showed it. Test through the
  route's input model, not the generator alone.
- **2026-11-25 — Turning a control on exposes everything that depended on it being off** (Sprints 870 → 896). Making
  rate limits fire immediately made two latent bugs real: browsers keyed as anonymous (cookie auth never read) and the
  Stripe webhook's 10/minute. After enabling a dormant control, audit everything it now touches the same day.
- **An engine unit test proves nothing about the route: the response model is a second contract (Sprint 900,
  2026-11-25).** Sprint 667 added an anomaly without six fields `AbnormalBalanceResponse` requires and Sprint 668 a
  column status its `Literal` did not allow. Every engine test passed; both routes answered 500 on common input (any
  out-of-balance TB; any generic-header file) for seven months. Rule: when an engine emits a new kind of row or a new
  enum value, add one test that posts realistic input through the route, or validates the engine output against the
  route's `response_model`.
- **A mocked E2E spec that has never run is not coverage (Sprint 900).** The Sprint 734 spec skipped in CI until
  Sprint 889; by then its mocks had drifted from the real responses and it never clicked through pre-flight, so it
  could not have caught that the mapping modal had been unreachable since Sprint 519. Prefer counting and passing
  requests through (`route.continue()`) over fulfilling them with hand-written bodies; and an advisory check that
  goes red is invisible, so a check that matters must be required.
- **Read production's schema before deciding what production holds (Sprint 901, 2026-11-30).** The static enum-drift
  guard listed 19 drifting types — that was the old *chain's* labels, not production's. A schema-only restore of the
  nightly backup (the restore drill, dispatched from a branch with one temporary step) showed production was mostly
  right and five types were wrong in the other direction — a live defect (two features could not save) the guard
  never reported. When a question is "what does production hold", get production's schema, not a model of it.
- **Squashing a migration chain breaks restores of older backups (Sprint 901, PR #356 review).** A backup retained for
  12 months carries revisions the baseline removed; `alembic upgrade head` and the restore drill both rejected it. Keep
  the archived chain runnable (`alembic_legacy.ini`, to the baseline only) and rehearse the recovery in a test.
- **Floor-pinned test tooling drifts under snapshots (2026-11-30).** CI installs the newest `pypdf>=` and 7.2.0
  changed reconstructed whitespace for unchanged PDFs, turning `main` red on 52 snapshot cases right after an unrelated
  merge. Snapshot tests that read text back through a library should compare what the document draws (characters,
  order, positions) and not the library's reconstruction; reproduce by installing CI's exact versions locally.
- **`secrets_manager` caches every env read, so `monkeypatch.setenv` does not reach `_load_optional` (Sprint 903,
  2026-12-01).** A test that deleted `STRIPE_PRICE_*` vars still saw the developer's `.env` values. Stub the loader
  (`price_config._load_stripe_price_ids`) instead of the environment. Same sprint: a readiness check that calls a
  third party must not run in tests — `conftest.py` seeds the billing mode cache so `/health/ready` stays offline.
- **Say only what the governing document says (Sprint 903).** The first draft of the refund line said "full refund
  within 30 days of your first payment"; Terms §8.3 says neither "full" nor when the 30 days start. Copy worded "from"
  a legal clause is quoted from it, not paraphrased into a stronger promise.
- **A ratio is only as right as the account types under it (Sprint 917).** Rebuilding the multi-period memo's gross
  margin on the TB tool's shared engine still gave the wrong answer at first: the shared classifier left Freight In,
  Manufacturing Overhead Applied and Purchase Price Variance unclassified and read Inventory Shrinkage as an asset, so
  the TB tool's own gross margin had always excluded them (and counted interest income as sales). Rule: when a figure
  is verified against a hand computation, trace each input account through classification first, and fix the shared
  layer — every tool that reads it was wrong the same way.
- **2026-11-18 (Sprint 881):** a concurrency test passing proves nothing until it fails with the guard removed. The
  first PostgreSQL checkout-race test passed with the user-row lock deleted, because the fake Stripe answered
  instantly and the two requests never really overlapped. Give fakes realistic latency (0.3 s on `Customer.create` /
  `Session.create`) and run the test once with each guard made a no-op; record the result. Writing that test also
  exposed a real gap: committing the attempt row released the lock before the Stripe session existed.
- **2026-11-18 (Sprint 881):** a seat count read from Stripe was really "quantity of the plan item" (always 1). When
  syncing from a provider, name what each provider field *means* in our model before storing it; the plan, not the
  line-item quantity, defines included seats. The same confusion made `add_seats` bump the plan item's quantity.
- **2026-12-07 (Sprint 918): a field the API reports is not reported to the user until a screen reads it.** Sprint
  917 put the dropped TOTAL row in `data_quality`, its tests checked the API, and the post-merge check found no
  frontend code reading it. When a sprint says "reported", name the screen (or export) that shows it and test there.
  Same check: a cache-invalidation rule keyed on the URL path misses reads cached under another path (`/engagements`
  vs `/clients/with-engagement-summary`) — list the dependent reads when adding a mutation.
- **2026-12-07 (Sprint 918): production post-merge checks are worth running with realistic, adversarial files.**
  Six findings came from one session: same-name accounts on both sides of the balance sheet, generic headers, a
  TOTAL row, an idle period. Browser note: a page's "Leave site?" guard leaves forced navigation hanging — use
  in-app links or a fresh tab.
- **2026-12-07 (Sprint 919): every network path needs the same session-renewal rule.** `apiClient` renewed on 401,
  but `uploadFetch` and `apiDownload` were written separately and never did, so uploads and exports said "Please
  sign in" after 15 idle minutes on every browser. A 145-minute idle check passed because it used a JSON action. When
  adding a transport, route its 401 through the shared renewal (`renewSessionAfter401`) and test an idle upload *and*
  an idle export, not just an idle page action.
- **2026-12-07 (Sprint 919): `backdrop-filter` (and `transform`, `filter`) makes an element the containing block for
  `position: fixed` children.** The phone menu sat inside the blurred toolbar and opened 0px tall. jsdom does no
  layout, so the guard is structural: overlays render outside any element carrying those classes.
- **2026-12-07 (Sprint 919): token-reuse detection must tell "rotated" from "revoked".** A stale cookie from the
  session's own Chrome tab, revoked by a password reset, triggered revoke-all and signed the CEO's iPhone out mid-check.
  Only a token that was *replaced* (`replaced_by_hash`) signals theft; a signed-out token gets a plain 401. Also: a
  session's browser must not open the site with an old cookie while the CEO runs a sign-in check.
- **2026-12-07 (Sprint 920): a delete test on an empty parent proves nothing.** `DELETE /clients/{id}` was tested only
  on a client with no engagements; any real client hit an IntegrityError (NOT NULL / RESTRICT children). Test deletes
  on a parent with every child type it can have. Same sprint: Starlette's catch-all 500 runs outside CORS, so every
  crash reached the browser as "Load failed" — the error handler must add CORS headers itself.
- **2026-12-07 (process): never switch branches in a checkout while a background test run reads it.** A mid-run
  `git checkout` produced a spurious alembic-parity failure. Use a worktree for the second branch.
- **2026-12-11 (Sprint 927): a field the export model does not declare is silently dropped — and the report prints
  its default.** `AuditResultInput` ignored `data_quality`, so every TB PDF said "0 unrecognized, 100% complete, no
  issues"; Sprint 873 hit the same trap with `coverage_analysis`. A renderer must never default a fact to its
  "clean" value: missing prints "Not reported". Test PDFs through the real round trip (pipeline → response model →
  JSON → export model), not with a hand-built dict. Also: a fix that splits a list (Sprint 668) must reach every
  copy of the calculation — the PDF and the multi-sheet path each had their own.
- **Dates in emails: use the date the buyer saw, not UTC (Sprint 926, 2026-12-08).** In the sandbox, Stripe Checkout
  said the trial ends December 15 (browser local time) while the first draft of the confirmation email, formatting
  `trial_end` in UTC, said December 16 for an evening checkout. Format customer-facing dates in a stated US zone
  (Pacific is never later than a mainland buyer's local date), and check one real sandbox event before trusting a
  fixture timestamp chosen at midday.
- **Send side effects after the commit, not inside the webhook handler (Sprint 926).** A handler that emails and then
  fails rolls back the event marker, Stripe retries, and the buyer gets two emails. Queue the action on the session
  (`webhook_handler.add_post_commit_action`), run it after `db.commit()`, drop it on rollback, and claim a unique
  per-object marker in the same transaction.
- **Check the test's "wrong" input is really wrong (Sprint 924).** The first wrong-type test dropped a `.docx` — an
  accepted format since Sprint 890's capabilities list — and failed for the wrong reason. Pick the rejected example
  from the live accepted list (`upload-capabilities.default.json`), not from memory.
- **A todo item can be done by a later sprint without anyone ticking it (Sprint 925).** The Sprint 875 "re-auth has no
  attempt limit" item had shipped in Sprint 914 (#385). Grep the code and `git log -S` before implementing a leftover.
- **2026-12-12 (email): Gmail filter "Send template" cannot be the support@ auto-reply on a forwarded domain.** Tested
  end to end: the reply came from `<you>+canned.response@gmail.com`, so the personal address leaked, whatever the
  "reply from the same address" setting said. It also went to ImprovMX's bounce address (the envelope sender after
  forwarding), not to the person who wrote. Gmail also quietly drops template replies to your own mail and to mail in
  Spam, so a self-test proves nothing. Test with the real path (contact form → Resend → ImprovMX → Gmail) and read the
  Sent copy's From/To before trusting any auto-reply. Only send acknowledgments from the app (Resend) to the
  submitter's address.
- **2026-12-13 (CI): run the repo-wide guard tests before pushing a new route or file writer.** #436 failed CI on
  the export-route gate (a new public route not in `APP_EXEMPT`) and #438 on the CSV formula guard (a raw
  `csv.writer`). Both guards scan the whole repo, so a feature branch's targeted tests never reach them. Before
  pushing, run every test that walks the tree: `grep -lE "rglob\(|os\.walk\(" backend/tests/test_*.py`.
- **2026-12-13 (rebase): two fixes can each pass and still break each other after a rebase.** #436's fallback
  (a row with a name and no number is keyed by its name) ran before #439's subtotal rule, so header and subtotal rows
  gained a key and 11 subtotal tests failed only on the rebased branch. Run the other PR's tests after every rebase
  of stacked or neighbouring PRs, and put a data-filling step after the rules that look for missing data.
- **2026-12-15 (E2 look, Sprint 968): an `sr-only` element inside a scroll box widens the page unless the box is
  positioned.** History overflowed to 1091px at 390 although its table sat in `overflow-x-auto`: the hidden "Actions"
  header is absolutely positioned, and an unpositioned scroller does not clip it. Give every scroll wrapper `relative`
  (now in `LedgerTable`), and measure overflow per element with the scroller's descendants excluded.
- **2026-12-15 (E2 look): local sweeps through many pages get signed out by the `/auth/refresh` rate limit.** Every
  full `page.goto` refreshes the session; after ~8 pages the backend returns 429 and the page shows "Sign in to get
  started", which an axe run happily scores as clean. Navigate with `window.next.router.push` and count signed-out
  pages in the report.
- **2026-12-15 (E2 look): a class sweep must skip inputs and overlays.** Mapping `bg-surface-card border border-theme`
  to a ruled panel also matched form inputs (they lost their box). Skip files with dialogs, grep the result for
  `focus:`/`placeholder` on the new class, and fix those by hand.
- **2026-12-15 (process): the archival gate counts a sprint as completed the moment its status says COMPLETE.** The
  fifth sprint of a multi-sprint branch is rejected by `commit-msg` until earlier ones are archived, and
  `archive_sprints.sh` could not parse the `#### Sprint N:` blocks — archive by hand to `tasks/archive/` with a pointer.
- **2026-12-16 (Sprint 969): a memo wording change also changes the pinned render snapshot.** #461's local checks ran
  the bank-rec tests but not `test_memo_render_equivalence.py`, which pins every memo's text; CI failed 50 minutes
  later. After touching any `*_memo_generator.py`, run that test; if the change is meant, regenerate with
  `MEMO_SNAPSHOT_UPDATE=1` and keep only the memos you changed (the extractor's whitespace can differ by machine —
  the test compares glyphs, so restore untouched entries from `HEAD` rather than committing that noise).
- **2026-12-16 (Sprint 971, O-17): a log line that names the symptom is not the cause.** "`digest-mismatch: error`"
  in the DR logs was `download-artifact` echoing its input; the digests matched. The real failures sat in a job that
  stays green by design. Read the verdict inputs, not a grep hit — and make the verdict name what failed.
- **2026-12-17 (Sprint 976): check a follow-up against the code and the logs before calling it a bug.** Two of six
  follow-ups listed after Sprints 973–975 were wrong: the "refresh retries every 1.5 s" matched the sweep script's own
  page-load pace, and the JE/TB guides were right not to name a $25,000 tier (those engines use three tiers). Before
  writing a finding, find the line of code that produces it, and for a timing pattern rule out the test's own cadence.
- **2026-12-18 (Sprint 977): a parallel load test needs files that differ.** The first two-tab 100 MB run sent
  byte-identical files, and the duplicate-run guard (same file + settings within 5 minutes) answered the second tab
  409 — so only one full analysis ran. Give each concurrent upload its own content, and read the server's status codes
  per request before calling a run "parallel".
- **2026-12-19 (Sprint 979): fix the condition, not the one path the note names.** The note proposed recording the
  threshold in the effect's early return; that leaves a default arriving after the file pick, and a slider move before
  the first run, still racing pre-flight. Guarding on "a run of this file exists" closes all three. Write the test for
  each way the state can arrive before choosing the fix.
- **2026-12-19 (overnight): a worktree folder that will not delete is usually held by a process.** Two `next start`
  servers from earlier sessions still ran from `Paciolus-973`/`-976` after git dropped the worktrees. Look for processes
  whose command line names the folder before forcing a delete. Also: one heavy job at a time — an `npm ci` that ran out
  of memory beside pytest + jest + build left a truncated jsdom file ("Invalid or unexpected token"); re-run `npm ci`.
- **2026-12-19: anchor a scripted edit on the line, not the first match.** Replacing from the first `**Main SHA:**`
  hit the format-rule sentence above the real line and deleted both; `check_state_docs.py` caught it. Match the full
  line (`^\*\*Main SHA:\*\*`) and run the docs guards before every docs push.
- **2026-12-22 (Sprint 996): to speed up an all-pairs loop that keeps the first flag per row, keep the old loop as a test
  oracle.** The first pair `(i, j)` containing row k in loop order is the one with k's lowest-index qualifying partner,
  so an index only has to find that partner and sort by `(min, max, side)`. Copy the old loop verbatim into the test and
  compare randomized cases field for field — two of my own hand-written expectations were wrong, the oracle was not.
- **2026-12-22 (Sprint 997): when a screen promises what the server decides, send the server's answer — don't mirror
  its rule.** Checkout copy guessed trial eligibility from the subscription record while the server used
  `users.trial_used_at`; the billing page tied the payment button to "has paid features" while the portal route checks
  for a Stripe customer. Both drifted. `GET /billing/subscription` now returns `trial_eligible`/`trial_days`/
  `can_manage_payment` computed beside the rule they mirror, and an absent field means "promise nothing".
- **2026-12-22 (Sprint 999): before fixing a memo passage, check it prints on the live path.** The bank memo's
  methodology table (where "pairs above $10,000" lived) renders only when the result carries `test_results`; the screen
  never sends it, so live memos print a one-line methodology and only `generate_sample_reports.py` reached the table.
  The follow-up text and Thresholds applied were the live copies. Render the memo through the export route in the test,
  and pin the other path separately. Also: publish score bands as "above X through Y" from the lookup's own upper
  bounds — integer ranges ("11–25") leave gaps once a score prints with a decimal.
- **2026-12-23 (Sprint 1000): overriding `require_current_user` in a test does not cover `require_verified_user`.**
  `require_verified_user` calls `require_current_user(...)` as a plain function, not through `Depends`, so a test that
  overrides only `require_current_user` passes on a route that forgot verification and fails (401) once the route is
  fixed. Prove a verification rule with a real access token for an unverified user (`create_access_token`, no auth
  overrides), and enforce "every export requires a verified user" with a route walk over the dependency tree.
- **2026-12-23 (Sprints 1005–1008): measure an index's candidate pool before trusting it, and make every bound the same
  float expression as the score it bounds.** A character prefix filter (the textbook set-similarity join) left 31,000 of
  50,000 names in the pool on a small alphabet; a numpy scan of the query's own character columns over the length-eligible
  slice was about 15× faster and exact. Lossless pruning held because each bound was computed with the same `*`/`+` order
  as the score (float rounding is monotone) and the best was kept as (score, input position) so ties still went to the
  earliest row. Two traps: a fixture built from a `set` and then shuffled differs per process (hash randomization), so
  sort first; and generators built in a loop and handed to `heapq.merge(*...)` all see the last loop values unless a
  function binds them.
- **2026-12-23 (Sprint 1009): moving work into a thread does not free the event loop if one native call holds the GIL.**
  Pydantic's `validate_python` / `dump_json` and freeing a large object graph never yield the GIL, so a 50,000-row JE
  response still stalled the loop 0.85 s after serialization moved to `asyncio.to_thread` (from 3.0 s). Measure with a
  10 ms `asyncio.sleep` ticker and time each phase, rather than assuming "in a thread" means "not blocking". Two more:
  `dump_json` is not byte-identical to `json.dumps` (floats below 1e-4 and exponent padding differ), so fuzz the formats
  and fall back where they can differ; and check what the stack already does — Starlette's `GZipMiddleware` was already
  compressing large bodies in a thread, and the app's `default_response_class` keeps FastAPI off its own direct-to-bytes path.

- **2026-12-23 · Trace what a generator reads; don't read its code (order 17 / Sprint 1010).** A dict/list proxy that records
  every key read, run on real analysis results, found reads a static scan missed (revenue memo's `posted_by`, the three-way
  memo's `row.get("document", row)` fallback) and showed fields never read (three-way match's full match list). Kept as a
  test, it fails the moment a generator starts reading a field the browser no longer sends.
- **Don't chain `git commit` after a test run in one command (Sprint 1017, 2026-12-23).** A `pytest ...; git commit`
  line committed while one test was red: the memo started reading `details.is_aggregate`, which the compact memo
  spec did not send (`test_every_field_the_generator_reads_is_sent`). Fixed in a follow-up commit. Read the test
  result, then commit; and when a memo reads a new key, add it to `shared/export_compact.py` and regenerate
  `exportSpecs.generated.ts` in the same change.
- **`generate_sample_reports.py` writes the committed sample PDFs (Sprint 1017).** Calling its `gen_*` functions
  to capture a result dict (with the memo generator stubbed) overwrote `sample-reports/06_revenue_testing.pdf` with
  an empty file; restored from git. Capture sample inputs by patching the writer too, or copy the fixture, and run
  `git status` after any measurement script.
- **Sample fixtures without per-entry severity disappear from severity-based sections (Sprint 1018).** The
  hand-built sample results give flags no `severity`, so once the High Severity sections chose entries by their own
  severity, the AP and JE samples lost theirs (6 → 5 pages). Real engine flags always carry a severity; build sample
  data from engine output (see the Sprint 886 lesson above).
- **A typed count sits next to a derived one and falls behind (Sprint 1021, order 23).** The tool pages' headings
  read `testCountFor`, but the information cards on the same pages typed their totals; JE showed 18 beside a
  19-test heading, and AR described its four trial-balance-only checks as "structural" when two are statistical.
  Payroll also leaves column-dependent tests out of its results instead of marking them skipped, so a page saying
  "skipped checks are identified" was untrue for it. Declare the battery once (`tools_registry.BatteryTest`),
  render from it, and pin it to the engines with a contract test that runs every optional-input case
  (`tests/test_battery_registry_contract.py`).
- **A format the product promises needs a parse test with a real file, not a signature (Sprints 1022–1026).** No
  `.xls` reader had ever been in `requirements.txt`; every test used `OLE magic + zeros`, which checks the extension
  and nothing else, so production answered 500 to every real `.xls` (not the "invalid file" message the review
  guessed: measure what the user sees). Rule: each supported upload format has a committed generator of genuine
  files and a route test that parses one. Two traps met on the way: the root `.gitignore` zero-storage rule
  (`*.xls`) silently left the new fixtures out of the commit (check `git show --stat`), and openpyxl stores any
  `"=..."` string as a formula, so an .xlsx "same data" counterpart must set `cell.data_type = "s"`.
- **2026-12-24 (Sprints 1038–1040, pre-launch order 36):** two hook test files for export sharing passed for months
  while every real create answered 422, the list rendered blank cells and revoke hit `/export-sharing/undefined`:
  the tests mocked the API with the hook's own wrong shapes. Rule: a hand-written frontend request or response type
  gets a contract test against `scripts/openapi-snapshot.json` (or the wire-type check in
  `test_sprint_890_frontend_wire_types.py`), never only a mock written from the same type. Related: a dialog built on
  `ModalShell` focuses its first control 50 ms after opening, so a test must wait for that focus before typing.
- **2026-12-24 (Sprints 1027 + 1070, pre-launch order 25):** `AccountEntry` (`debit ge=0`, `account min_length=1`)
  had never been wired into a request model, and the frontend type claimed to match it. Real trial balances send a
  negative Debit cell, a parenthesised credit (both kept signed by `parse_amount`) and a name of spaces only
  (stripped to `""`), and the model refused all three. Rule: before enforcing a model that was never applied,
  capture the bodies the real client builds from real upstream output (here, `/audit/trial-balance` →
  `extractAccounts`) and validate them; write the model from the data, not from what the data "should" be.
- **2026-12-24 (Sprint 1073, pre-launch order 20):** a row cap checked after each chunk is not a bounded read. The
  trial balance's CSV path refused only once a chunk pushed the count over, after earlier chunks had reached the
  streaming auditor, and its `.xlsx` path read the whole sheet (`pd.read_excel`, no `nrows`) before any check, so an
  oversized workbook was parsed in full first. The ledger `.xlsx` path trusted the recorded dimension and read the
  sheet unbounded when it was missing. Rule: read at most limit + 1 rows, refuse on that count, then chunk; and prove
  it with a test that fails if a row reaches the engine (`StreamingAuditor.process_chunk`, `DataFrame.to_dict`
  patched to raise) and with an `.xlsx` whose `<dimension>` is stripped.
- **2026-12-24 (Sprints 1076–1077, pre-launch order 41):** "check one dry run in the logs" was an owner step that could
  not be done: with nothing due the job logged at DEBUG and production logs start at INFO. Rule: when a step tells
  someone to look for a log line, check the level it is written at and that it is written when the count is zero.
  Also: `tests/test_email_secret_resolution.py` reloads `email_service`, so a test that raises one of its exceptions
  must look the class up on the module when it raises, not import it at the top (it passed alone, failed in the suite).
- **2026-12-24 (Sprints 1079–1082, pre-launch order 38):** the Team Dashboard had the same fault as export sharing
  (order 36): its hook test mocked the frontend's own wrong type, so blank cells passed. Two rules added. A figure's
  field name is not its definition: "uploads" counted browser-written `ActivityLog` rows, so seed the cases that
  separate the definitions (failed run, cleared row, other tool, previous month) before renaming anything. And a page
  test's fixture is asserted equal to a real response by a backend test. Also: `frontend/.env.local` points at the
  production API, so a local browser run needs `NEXT_PUBLIC_API_URL=http://localhost:8000` set at build time.
- **2026-12-25 (Sprint 1088, pre-launch order 22):** a new response field that varies by run (the methodology record's
  run time) broke byte-for-byte and equality tests in files that never mention the feature, and new CSV sections broke a
  test that counted rows by their first cell. Only the full suite found them. Rule: when a response or a CSV gains a field, search the
  tests for whole-response comparisons and row counts before calling the named suites enough. Also: every module in
  `services/audit/<tool>/` is treated as an engine that needs a root shim, so tool declarations go in `shared/`.
- **2026-12-27 (Sprints 1089–1107, pre-launch order 22):** a helper script ran `ruff format` on whole files and reflowed
  code nobody had touched, twice (35 files on an empty file list, then one engine). Rule: a check script reports
  (`ruff format --check`); if it must write, refuse an empty list and read `git diff --stat` before staging. Also: the
  trial balance's related tests (4,383) passed, and the full suite still found a byte-for-byte comparison of two runs
  (`test_sprint1045_tb_prebuilt_response.py`) that needed the record's clock frozen. A new run time means searching for
  every test with a frozen clock, not only for whole-response comparisons.
- **2026-12-27 (Sprints 1108–1111, pre-launch order 43):** a wording change to a memo is pinned in two places: `memo_render_snapshot.json`
  and `tests/snapshots/sprint819/*.json.gz`. A text search never finds the second, because it is compressed and has its spaces removed.
  Rule: after changing memo text, run both snapshot tests. Also: the pre-commit hook runs Jest with no worker limit, so a batch
  held to 2 workers has to cap it from outside the hook.
- **2026-12-27 (Sprints 1112–1116, pre-launch order 44):** the AP memo read a detail key the engine never writes, and
  `details.get(key, 10000)` turned that into a wrong limit on every row. Rule: a memo reads an engine value without a
  plausible default, so a missing key shows as blank, and its test feeds real engine output, not a hand-built payload.
  Also: record snapshots in one process (`-p no:xdist`); two workers overwrite each other's file. And a changed number
  format (`10.0%` to `10%`) needs a search for the old text in every test, not only in the changed memo's own tests.
- **2026-12-27 (Sprints 1117–1119, pre-launch order 27):** samples built from hand-written memo inputs hid defects that a real
  run shows at once: a "Confidence Level 0%" line, a match completeness of 1%, a pre-flight request that fails when an engagement
  is linked. Rule: a sample or fixture that stands for the product starts from an uploaded file and uses the page's own request.
  Also: a "same output every run" check needs two processes and every random source; the sampling tool drew its start from the
  operating system, and only a second run showed it. And run mypy on a new script before starting the full suite, not during it.
- **2026-12-27 (Sprints 1120–1124, pre-launch order 45):** the same standard had different titles in the memos, tooltips and guides because each
  place typed its own. Rule: print a citation from `standards_registry.py` and name an extra standard for a tool only with a reason in
  `NAMED_BY_TOOL`. Also: a guard that lists files with `git ls-files` does not see a new file until it is tracked, so stage new files before the
  full run. And never run `ruff format .`: format only the files you changed.
- **2026-12-28 (Sprints 1126–1132, pre-launch order 46):** many keyword lists matched letters, not words: "contra" in "contract",
  "ask" in "Basket", "land" in "Cleveland", "cto" in "contractor". Rule: match a name with `shared/keyword_match.py`
  (`contains_keyword`, or `word_in` where a list adds up weights), and give each list a near-miss test. Also: an export model silently
  drops a field it does not declare, and a memo default then prints 0%, $0.00 or "no exceptions". Rule: a missing input reads
  "Not provided", "Not computed" or "did not run", never a number or a clean result. And a commit that adds a detail key to an
  engine has to run that engine's reference-implementation test too: the related suites chosen by file name missed it.
- **2026-12-28 (Sprints 1133–1134, pre-launch order 47):** a continuous-use IRS instruction keeps printing the figure of the year it was
  written for: the 1099 instructions still say $2,000 while the 2027 threshold is $2,100. Rule: read an indexed figure only from a document
  issued for that year, and make a checker report it missing when that document is absent. Also: the test clock is pinned to 2026-12-15
  (`_tax_tables_in_grace`), when unsigned tax tables still ran, so a test of the sign-off refusal must move `tax_figures_status._today` itself.
- **2026-12-28 (Sprints 1135–1136, pre-launch order 48):** a lock that is deleted when the run ends stops two runs at once, not two runs
  an interval: the second worker fired 15 seconds later and took the free lock. Rule: a job that must run once per interval records its last
  start in the database and checks it when taking the lock. Also: anything that reads per-process state ("when did this job last run")
  goes wrong once another worker may do the work, so move the reader to the shared record in the same change.
- **2026-12-29 (Sprint 1137, pre-launch order 51):** a test that signs with a timestamp taken at import passes alone and fails in the full
  suite, because Stripe accepts a signature for 300 seconds and the suite runs for 29 minutes. Rule: take "now" inside the test or helper
  whenever the code under test compares it with the clock.
- **2026-12-29 (Sprint 1138, pre-launch order 52):** moving Python broke two tests that had pinned details of the interpreter, not of our
  output: a fingerprint over every syntax-tree field (3.15 added `is_lazy`) and a snapshot holding the byte size of a compressed PDF
  (another zlib, another size). Rule: a digest or snapshot covers content we produce; check sizes against the body, and skip syntax-tree
  fields that hold their default. Also: a base-image bump must change the site-packages path with it (`tests/test_python_version_pins.py`).
- **2026-12-29 (Sprint 1141, after #511):** the Python 3.15 change passed every PR check, then the slow tests on `main` failed: the
  100k-row journal entry run took 38 s (limit 30). The slow tests run only after a merge, so an interpreter upgrade meets them last.
  Cause: `strptime` keeps 5 compiled formats and empties its cache when it overflows; a loop over 22 formats rebuilt a pattern on almost
  every call (713,000 in one run). Rules: run the slow tests on the PR before merging a runtime upgrade (`gh workflow` dispatch or
  locally with `-m slow`); a loop trying many `strptime` formats goes through `shared.parsing_helpers.strptime_first`.
- **2026-12-30 (Sprint 1150, pre-launch order 30):** a rehearsal meant for a copy of the repository ran in the real one. `git clone` failed,
  the `cd` after it failed too, and the script went on in the old folder and made four commits there while a test suite was running. Rules:
  a script that changes folder starts with `set -e` or `cd DIR || exit 1`, and checks `git rev-parse --show-toplevel` before it commits;
  nothing edits the tree while a suite runs.
- **2026-12-30 (Sprint 1151, pre-launch order 30):** deleting code can fail a ratchet. The design-token lint fails when a file has fewer
  findings than its baseline. Rule: run `python scripts/lint_design_tokens.py` after deleting frontend code, before the full suite.
- **2026-12-30 (Sprint 1161, pre-launch order 13):** a regression test fed the comparison engine rows keyed `Account` / `Debit`; the engine
  reads `account` / `debit`, so every balance was zero and only a loose substring check kept the test green. Rule: assert the exact record
  and count the test is about, and break the code once to see the test fail.
- **2026-12-30 (Sprint 1143):** two daily jobs had never run on production, and nothing said so. Each interval job waited one whole
  interval after startup, Render restarts the server on every deploy, and the watchdog skipped a job that had never finished a run and
  forgave time before the latest start. One query of `scheduler_locks` showed it: a row for every hourly job, none for the daily ones.
  Rules: a periodic job runs soon after startup and lets its persisted last run decide whether it is due; a monitor counts "never ran"
  as a finding, not a grace period; check the evidence table, not the code, when asking whether a job runs.
- **2026-12-31 (Sprint 1179, pre-launch order 31):** rewrapping a comment broke a test: `test_ci_gate_manifest.py` reads the header of
  `ci.yml`, and a line holding only the word "coverage" became a job name. Rule: a comment that a test reads is data; after touching one,
  run the tests that read that file (`grep -l` its name in `backend/tests`) before the full suite.
- **2026-12-31 (Sprint 1185):** the sampling evaluation took its interval from the design, so it was right only in the session that made
  the design. Evaluated later, it assumed one from tolerable misstatement, and any error at all failed. Unit tests passed; running
  the page by hand with round numbers showed it. Rules: try each tool the way it is used, including coming back another day; when an
  input is missing, ask for it or work it out from what was tested, and say so in the result, never from the limit it is compared with.
