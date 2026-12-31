# Deployment Governance

> Last updated: 2026-03-18 (Sprint 555 — AUDIT-04)

## Branch Protection Rules (main)

The following rules are enforced on the `main` branch via GitHub repository settings:

### Required Status Checks

All of the following CI jobs must pass before a PR can be merged to `main`:

> Sprint 971 (2026-12-16): the authoritative list is the GATE MANIFEST at the top of
> `.github/workflows/ci.yml` (checked by `backend/tests/test_ci_gate_manifest.py`). The table
> below is a summary.

| Job | Purpose |
|-----|---------|
| `backend-tests` | Python 3.15 test suite with pytest-xdist; the only job that measures coverage. Reports as "Backend Tests (Python 3.12)", the fixed name branch protection requires (Python 3.12 itself runs weekly in `backend-oldest-python-weekly.yml`, not on PRs) |
| `backend-tests-postgres` | The same suite against PostgreSQL 15, pytest-xdist, no coverage |
| `e2e-smoke` | Playwright smoke tests (required since Sprint 901) |
| `frontend-build` | Next.js build + ESLint |
| `frontend-tests` | Jest test suite (1,400+ tests) |
| `backend-lint` | Ruff linter |
| `lint-baseline-gate` | Ensures no lint regression above baseline |
| `pip-audit-blocking` | Python dependency audit (HIGH/CRITICAL) |
| `npm-audit-blocking` | Node dependency audit (HIGH/CRITICAL) |
| `bandit` | Python SAST (HIGH severity) |
| `secrets-scan` | TruffleHog secret detection |
| `mypy-check` | Python type checking |
| `docker-image-boot` | Builds the production image and boots it |
| `openapi-drift-check` | The OpenAPI snapshot matches the API |
| `accounting-policy` | Accounting invariant checkers |
| `doc-consistency` | Catalog and tool-count claims in the docs |
| `report-standards` | Report standards validator |

### Advisory Jobs (Do Not Block Merge)

| Job | Purpose |
|-----|---------|
| `pip-audit-blocking` (advisory step) | Full Python vulnerability report — a non-failing step inside the blocking job since Sprint 822 |
| `npm-audit-advisory` | Full Node vulnerability report |
| `merge-revert-guard` | Detects silent reverts (PR-only) |
| `backend-tests-slow` | Long-running suite |

### Branch Protection Settings

- **Require status checks to pass before merging:** Enabled (jobs listed above)
- **Require branches to be up to date before merging:** Enabled
- **Dismiss stale pull request approvals when new commits are pushed:** Enabled
- **Require pull request reviews before merging:** Recommended (single-maintainer repo — currently advisory)

## Production Deployment Pipeline

### Frontend (Vercel)

- **Trigger:** Automatic deployment on merge to `main`
- **Platform:** Vercel (auto-deploy)
- **Preview:** Every PR gets a preview deployment
- **Rollback:** Instant via Vercel dashboard (previous deployment promotion)

### Backend (Render)

- **Trigger:** Automatic deployment on merge to `main`
- **Platform:** Render (auto-deploy from GitHub)
- **Health check:** `/health/live` endpoint verified post-deploy
- **Rollback:** Manual via Render dashboard (redeploy previous commit)

### Deployment Flow

```
PR opened → CI runs all jobs → Required checks must pass → Merge to main
                                                              ↓
                                                    Vercel auto-deploys frontend
                                                    Render auto-deploys backend
                                                    (Alembic migrations run on startup)
```

## Override Authorization

- **Who can bypass branch protection:** Repository owner only
- **When:** Emergency hotfixes where CI infrastructure itself is broken
- **Requirement:** Post-merge, a follow-up PR must be created to verify CI passes on the merged code
- **Audit trail:** GitHub records all bypass events in the repository audit log

## Related Documents

- CI workflow: `.github/workflows/ci.yml`
- Pinned actions registry: `.github/actions-pin-registry.md`
- Incident Response Plan: `docs/04-compliance/INCIDENT_RESPONSE_PLAN.md`
- BCP/DR Plan: `docs/04-compliance/BUSINESS_CONTINUITY_DISASTER_RECOVERY.md`
