STATUS: needs-owner

1. **Order 50 · Prompt 49 · ESLint 10** (`prompts/50-p49-eslint-10.txt`). Run 2026-12-28, unattended.
   - **Branch:** `prelaunch-queue-3`, nothing pushed. **HEAD before and after:** `7ad4a021`.
   - **Commits made:** none.
   - **Working tree:** clean at the start. The only change now is this report, uncommitted because the order stopped. The repository was never moved off ESLint 9; all trials ran in scratch copies outside it, now deleted.
   - **Commits ahead of `origin/main`:** the ones listed at the end of this report, all from earlier orders.

2. **FINISH WITH**

### Stopped: two plugins have no release that supports ESLint 10

| Package | In use | Newest release | ESLint 10 declared? |
|---|---|---|---|
| eslint | 9.39.5 | 10.17.0 | n/a |
| **eslint-plugin-import** | 2.32.0 | 2.32.0 (June 2025) | **No, up to 9** |
| **eslint-plugin-jsx-a11y** | 6.10.2 | 6.10.2 (October 2024) | **No, up to 9** |
| eslint-plugin-react-hooks | 7.1.1 | 7.1.1 | Yes |
| @typescript-eslint/eslint-plugin and parser | 8.77.0 | 8.79.0 | Yes |
| eslint-import-resolver-typescript | 4.4.6 | 4.4.6 | Accepts any version |

- **Effect:** with ESLint 10 and today's plugins, `npm ci` fails with `ERESOLVE`. That is consistent with the install-dependent jobs failing on #494; I did not read those job logs. `eslint-config-next` is not used here and is not the cause.
- **eslint-plugin-import:** the request for an ESLint 10 release was closed as a duplicate of "Cut new release" (issue 3278), which is still open. The maintainer's last comment there (2026-09-02) gives no date.
- **eslint-plugin-jsx-a11y:** the support request (issue 1075) and two pull requests (1079, 1081) are open and unreviewed. A comment on 1081 suggests an npm override, which this prompt forbids.

### Maintained replacements exist for both

| Today | Replacement | Newest release | Notes |
|---|---|---|---|
| eslint-plugin-import | eslint-plugin-import-x | 4.20.5 (2026-12-28) | Has the three import rules we use. One npm maintainer |
| eslint-plugin-jsx-a11y | eslint-plugin-jsx-a11y-x | 0.2.1 (2026-12-02) | In the eslint-community GitHub organisation. Still 0.x, four releases, one npm maintainer |

I tried both with ESLint 10.17.0 in a scratch copy:

- **No active rule is lost.** The accessibility recommended set has the same rules at the same severity. The only one missing from it is `label-has-for`, which is off today.
- **The rules still fire.** A file written to break 18 of our rules gave the same 21 findings, rule by rule, on both setups. Rules it did not break were compared by name and setting only.
- **Lint counts for `src` (955 files):** ESLint 9 today, 0 errors and 0 warnings. ESLint 10 with the replacements, 66 errors, all `import/order`. Most concern where `@/content` and `@/domain` imports go; the config does not list those paths. `eslint --fix` cleared all 66, touching 62 files, and lint then passed.
- **npm needs one extra step.** npm keeps the old import plugin in the lockfile as an optional peer, and `npm ci` then fails. Removing that one stale entry and running `npm install` again gave a lockfile with no conflict, and an `npm ci` dry run passed. No force flag or override was used.
- **The new accessibility plugin names its rules `jsx-a11y-x/...`.** A small mapping in `eslint.config.mjs` keeps our current names.

### What the ESLint 10 migration itself needs

Little, from the migration guide. The config is already flat, there are no `.eslintrc` files or `eslint-env` comments, and the new recommended rules do not apply because we do not use that set. The guide lists no change to the four core rules we enable. Node must be 20.19+, 22.13+ or 24+; this PC has 22.23.4.

### Pull request #494

Not superseded. It cannot pass as it stands. Leave it open until you decide, then close it if you choose the replacements.

3. **Tests run**

| Check | Result |
|---|---|
| `npm run lint` in the repository (ESLint 9) | 0 errors, 0 warnings |
| `npm audit`, everything including dev tools | 25 (1 critical, 5 high, 19 moderate), the same totals order 49 recorded |
| Frontend tests and build | Not run: nothing in the repository changed |

## Needs the owner

**May I replace `eslint-plugin-import` with `eslint-plugin-import-x`, and `eslint-plugin-jsx-a11y` with `eslint-plugin-jsx-a11y-x`, to move to ESLint 10?**

- **Recommended: stay on ESLint 9 for launch.** ESLint is a development tool, so users get nothing from the upgrade. Going ahead means a young 0.x plugin for the accessibility rules and import reordering in about 62 files just before launch. Revisit after launch, or when the original plugins release support.
- **If you want ESLint 10 now:** say yes to both replacements. The trial shows it works. What remains is applying it, then the frontend tests, the build and the audit.

**Orders 51 (Stripe 17) and 52 (Python 3.15) are held by this.** Order 51 lists 50 under After, and 52 lists 51. If you stay on ESLint 9, remove order 50 from the manifest and clear it from order 51's After cell; the batch can then continue.

## For the owner to read

- **The npm audit clean-up order 49 suggested for this order was not done.** This prompt does not ask for it, and the order stopped. The findings are still in development tools only, per order 49. It does not depend on ESLint 10 and can be its own small fix.
- **Import order has a gap today.** `@/content` and `@/domain` are not in the import order list in `eslint.config.mjs`. Adding them would make their position deliberate, but might itself move imports.

### Commits ahead of `origin/main`

- `7ad4a021` fix: records — pre-launch order 49 done, safe dependency updates (report, todo)
- `bab92f93` fix: dependency updates — uvicorn 0.58, reportlab 5.2, FastAPI 0.168.5, Sentry 11.29 and minor bumps (pre-launch order 49)
- `8ede8174` fix: records — pre-launch order 48 done, deletion job alarm and one run per interval (report, todo, lesson, owner action)
- `c884e4f8` Sprint 1136: outside alarm for the account deletion job (pre-launch order 48, item 48A)
- `8d8d2343` Sprint 1135: each interval job runs once per interval across all workers, and its last run is recorded (pre-launch order 48, item 48B)
- `f5b032ed` fix: pre-launch queue - orders 48 (deletion job alarm without Sentry, one run per hour) and 49-52 (safe dependency updates, ESLint 10, Stripe 17, Python 3.15), owner 2026-12-28
- `f1e7cda7` fix: route snapshots for W-2, 1099 and book-to-tax follow order 47 and the 2027 sign-off
- `c709bb19` fix: tax year 2027 signed off by the owner, and its figures cited on the methodology page
- `d76c7ef7` fix: records — pre-launch order 47 done, 2027 awaits the owner's sign-off (report, todo, lesson, owner action)
- `0c382dc3` fix: no sprint number in the text the 2027 table shows (pre-launch order 47)
- `d4922df8` Sprint 1134: one tax-year list on the W-2, 1099 and book-to-tax pages; unsigned years cannot be chosen (pre-launch order 47, item 47B)
- `1c111d14` Sprint 1133: 2027 tax figures from the IRS documents, awaiting sign-off, and the tax years a page may offer (pre-launch order 47, item 47A and the API side of 47B)
- `a812d772` fix: records — pre-launch order 46 done, defects the samples show (report, todo, lesson)
- `fbcf7fae` fix: tests for the sampling design lines and the lead sheet note fail on the old code (pre-launch order 46)
- `5f978c35` Sprint 1132: samples rebuilt from the corrected memos (pre-launch order 46, item 46E)
- `ec4ee94a` Sprint 1131: IAASB citation links and keyword lists that match whole words (pre-launch order 46, item 46D)
- `fc19e29b` Sprint 1130: memo covers name the client and period of the linked engagement (pre-launch order 46, item 46C)
- `7f19bd07` Sprint 1129: flux memo names its accounts and uses one sign convention; statements say what needs a prior period (pre-launch order 46, items 17, 18)
- `3cbd58ab` Sprint 1128: accrual checklist reads every payable, expense memo without unsourced ranges, singular/plural and cut text in every memo (pre-launch order 46, items 9, 10, 13, 14, 16)
- `5e3f2664` Sprint 1127: memos print what was measured - sampling design, three-way match, contra revenue, split payments, payroll totals and tests that did not run (pre-launch order 46, items 2-8, 11, 15)
- `bf74b7d6` Sprint 1126: Pre-flight runs with an engagement linked and reports what it cannot read (pre-launch order 46, items 1 and 12)
- `d3ee8520` fix: pre-launch queue - orders 46 (defects the samples show) and 47 (tax year 2027 and choosing the tax year), owner 2026-12-28; AICPA sampling guide noted for once profitable
