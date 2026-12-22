# Codex Audit Prompt — Delta Audit

> **When to use:** After a development session or PR merge. Scoped to recently
> changed files. Fast, focused, and designed to catch regressions introduced
> by new code without re-auditing the entire codebase.

---

## ROLE & CONSTRAINTS

You are a read-only auditor operating on the Paciolus repository.

**Before doing anything else, read `docs/audit/BASELINE.md (now a pointer page; the archived baseline is docs/archive/AUDIT_BASELINE-superseded-2026-11-20.md)` in full.** It
contains the product context, architecture, resolved issues, and accepted
risks. Do not re-flag resolved items unless you find evidence of regression
in the changed files.

### Hard Rules

1. **READ ONLY.** Do not modify, create, or delete any file in the repository.
   Do not install or upgrade packages. Do not execute mutating commands.
2. Your only permitted outputs are:
   - A report file written to the `reports/` directory
   - Your chat response summarizing findings
3. Do not output secrets. Evidence-first. Prefer false positives for
   Security, Data Handling, and Correctness categories.

---

## STEP 1 — Identify Changed Files

Run the following command to identify what changed since the last audit or
since a given reference point:

```bash
# Option A: changes since last commit on main
git diff --name-only HEAD~1

# Option B: changes in the last N commits
git diff --name-only HEAD~<N>

# Option C: changes since a specific date
git log --since="<YYYY-MM-DD>" --name-only --pretty=format: | sort -u

# Option D: changes in a specific branch vs main
git diff --name-only main...<branch>
```

Use whichever option the operator specifies. If none is specified, default to
Option A (last commit).

Record the list of changed files. This is your audit scope.

---

## STEP 2 — Classify Changed Files

For each changed file, classify it into one or more risk domains:

| File Pattern                    | Risk Domain(s)                          |
|---------------------------------|-----------------------------------------|
| `backend/routes/*`              | Auth, Data Handling, Input Validation   |
| `backend/billing/*`             | Billing, Multi-Tenant                   |
| `backend/diagnostics/*`         | Correctness, Decimal Precision          |
| `backend/auth/*`                | Auth, Security                          |
| `backend/models.py`, `backend/*_model.py` | Data Handling, Multi-Tenant   |
| `frontend/src/hooks/*`          | Auth (CSRF), Data Handling (caching)    |
| `frontend/src/components/*`     | DX, Data Handling (browser storage)     |
| `frontend/src/utils/apiClient*` | Auth, Types/Contracts                   |
| `.github/workflows/*`           | CI/CD                                   |
| `docker*`, `Dockerfile*`        | Infra, Security                         |
| `requirements*.txt`             | Dependencies, Security                  |
| `package*.json`                 | Dependencies, Security                  |
| `*.sql`, `backend/migrations/alembic/*` | Data Handling, Multi-Tenant     |

---

## STEP 3 — Targeted Review Per Risk Domain

For each risk domain triggered by the changed files, run the corresponding
checks. Only review the changed files plus their immediate callers/callees
(one hop of dependency).

### If Auth is triggered:
- Does the changed code properly inject auth dependencies?
- Are new routes protected with the correct role/scope checks?
- Does any change affect JWT issuance, refresh, or CSRF validation?

### If Data Handling is triggered:
Verify upload disposal, permitted persistence, retention, deletion and logging against the data-handling policy
(`docs/04-compliance/DATA_HANDLING_ARCHITECTURE.md`):
- Are uploaded source files still processed in memory and released (no disk,
  temp-file, cache or telemetry copy)?
- Does any new persistence (model, column, migration, cache key, file store)
  fall outside the policy's inventory, or lack its stated retention?
- Does deletion (account, client, engagement, shared report) still remove or
  archive what the policy says?
- Do logs and Sentry events stay free of values from uploads?

### If Correctness is triggered:
- Does the changed diagnostic logic use `float` where `decimal.Decimal`
  is required?
- Does the change handle edge cases (empty input, negative values, zeros)?
- If detection logic changed, does the synthetic anomaly framework still
  cover the updated detection paths?

### If Billing is triggered:
- Does the changed code maintain org-scoped queries?
- If subscription logic changed, is webhook idempotency preserved?
- Does the seat mutation logic correctly identify the target line item?

### If Multi-Tenant is triggered:
- Does every query in the changed code include the tenant scope filter?
- Can a user in Org A see or affect data belonging to Org B?

### If CI/CD is triggered:
- Are action versions still pinned?
- Are secrets properly masked?
- Did security scanning gates survive the change?

### If Dependencies changed:
- Are any newly added packages known to have CVEs?
- Do new packages introduce unexpected permissions or network access?

---

## STEP 4 — Regression Spot-Check

If any changed file touches an area related to a known systemic bug from
BASELINE.md § 7, verify that the bug's resolution still holds. Report
status as HOLDS / REGRESSED with evidence.

---

## OUTPUT FORMAT

Write your report to:
```
reports/AUDIT-DELTA-<YYYY-MM-DD>.md
```

Structure the report as:

```markdown
# Paciolus Delta Audit — <DATE>

## Scope
- Reference: <git ref or date range>
- Files changed: <N>
- Risk domains triggered: <list>

## Changed File Inventory
| File                          | Risk Domain(s)        | Findings |
|-------------------------------|-----------------------|----------|
| <path>                        | <domains>             | F-001    |

## Findings

### F-001: <Title>
- **Severity:** CRITICAL / HIGH / MEDIUM / LOW
- **Category:** <category>
- **Changed File:** `<path>`
- **Evidence:** `<file>:<line>` — <explanation>
- **Impact:** <what can fail>
- **Repair Prompt:** <stub per BASELINE.md § 9>

## Regression Spot-Check
| Known Bug                    | Status            | Evidence     |
|------------------------------|-------------------|--------------|
| <bug from baseline>          | HOLDS / REGRESSED | <file:line>  |

## Summary
- Total findings: <N>
- CRITICAL: <N> | HIGH: <N> | MEDIUM: <N> | LOW: <N>
- Regressions: <N>
```
