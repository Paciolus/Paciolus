# Backup and Restore Runbook

**Sprint:** 778b (off-provider backup, restore drill, DR workflows on Neon + R2)

Production Postgres runs on **Neon** (us-east-1). Two independent recovery
mechanisms stand behind it:

| Mechanism | What it is | Where | Recovers from |
|---|---|---|---|
| **Neon PITR** | Neon's history retention: any branch can be restored to any moment inside the window | Neon (same provider) | Bad migration, accidental delete, data corruption — fast, to the second |
| **R2 `pg_dump`** | Daily logical dump, with a manifest, in Cloudflare R2 `paciolus-backups` | Cloudflare (different provider) | Loss of the Neon project or account, or anything older than the PITR window |

An untested backup is not a backup, so both are checked automatically and the
R2 dump is restored into a throwaway database every month.

---

## 1. What runs when

| Workflow | Schedule | Does | Secrets |
|---|---|---|---|
| `backup-pg-dump.yml` | One backup a day. **Primary trigger (Sprint 913):** the Render cron job `paciolus-backup-trigger` (02:17, 08:17, 14:17, 20:17 UTC) dispatches the workflow with `gate=true`. **Second trigger:** GitHub's own four slots (01:41, 07:41, 13:41, 19:41 UTC; Sprint 911), which GitHub often starts late or not at all. Either kind of run takes a backup only if the newest one is ≥ 20 h old, else exits after the check; a manual run (gate off) always backs up | `pg_dump` → R2, writes manifest, verifies upload size, applies retention (30 daily + 3 monthly by default; inputs on manual run) | `NEON_BACKUP_DATABASE_URL` + the four `R2_BACKUPS_*`; `SENTRY_CRON_DSN` (check-in) |
| `backup-integrity-check.yml` | Mondays 06:00 UTC + manual | Newest R2 dump is complete, < 26 h old, sha256 matches its manifest; Neon's **live** PITR window ≥ floor; production branch `ready`. Opens/updates a `dr-failure` issue on non-PASS | four `R2_BACKUPS_*` + `NEON_API_KEY`, `NEON_PROJECT_ID` |
| `dr-test-monthly.yml` | 1st of month 06:00 UTC + manual | The integrity checks **and** the restore drill; combined verdict; report artifact (365 days); `dr-failure` issue on non-PASS | all of the above except `NEON_BACKUP_DATABASE_URL` |
| `backup-restore-drill.yml` | Called monthly by `dr-test-monthly.yml` + manual | Downloads a dump, checks sha256, restores into a Postgres container of the same major version, compares table list, exact row counts, schema fingerprint and alembic revision with the manifest | four `R2_BACKUPS_*` |
| `neon-pitr-drill.yml` | 2nd of month 06:00 UTC + manual | **Neon PITR restore:** picks an R2 backup 24–120 h old, branches production *as of that backup's snapshot time*, reads the branch as `backup_ro`, compares tables, row counts, schema fingerprint and alembic revision with that manifest, deletes the branch (always; leftovers from a crashed run first). `dr-failure` issue on non-PASS | `NEON_API_KEY`, `NEON_PROJECT_ID`, `NEON_BACKUP_DATABASE_URL` + the four `R2_BACKUPS_*` |

Code: `scripts/dispatch_backup.py` (the Render trigger), `scripts/pg_backup.py` (backup, retention, locate, drill) and
`scripts/verify_backup_integrity.py` (integrity checks), `scripts/neon_pitr_drill.py`
(PITR drill). Tests: `backend/tests/test_backup_scripts.py`, `backend/tests/test_neon_pitr_drill.py`.

**Object layout in `paciolus-backups`:**

```
pg_dump/YYYY/MM/paciolus-YYYYMMDDTHHMMSSZ.dump            # pg_dump --format=custom (compressed)
pg_dump/YYYY/MM/paciolus-YYYYMMDDTHHMMSSZ.manifest.json   # written LAST
```

A backup exists only once its manifest exists. The manifest records the dump's
size and sha256, the server version, the alembic revision, a schema
fingerprint (sha256 over public-schema columns and index definitions) and the
exact row count of every public table. Counts and fingerprint are taken in the
**same snapshot** `pg_dump --snapshot` dumps, so they describe exactly the
bytes in the dump even while the app is writing.

**Retention** keeps the newest backup of each of the last *N* days *that have a
backup* (not calendar days — if the cron stops for six weeks, the last copies
are not aged out) and the newest of each of the last *M* months; the newest
backup is always kept. A dump with no manifest older than 24 h is an
interrupted upload and is deleted; a manifest with no dump is kept so the
integrity check flags it. Override with `BACKUP_KEEP_DAILY` /
`BACKUP_KEEP_MONTHLY` or the manual-run inputs; `dry_run_retention` lists what
would go without deleting.

**How long a deleted record stays in R2** (Sprint 1064): with the defaults and
one healthy backup a day, at most **63 days** after the deletion. The worst case
is a deletion just after the last backup of a 30-day month (30 June, 30
November): that backup is the month's monthly copy until the first backup three
months on (1 September, 1 February). `tests/test_backup_scripts.py` simulates two
years of daily backups and fails if a retention change moves the figure.
Retention runs only after a successful backup and counts days that have one, so
while backups fail nothing ages out and the figure grows by the length of the
outage. Neon's own history window (7 days, read 2026-12-24) is separate.

### Verdicts

Every script and workflow uses the same three outcomes, and the job status
**is** the verdict (Sprint 778a's rule — a verdict that cannot fail the job is
a comment, not a check):

| Verdict | Exit code | Job | Meaning |
|---|---|---|---|
| PASS | 0 | green | Checked, and good |
| FAIL | 1 | red | Checked, and bad — or a check crashed |
| UNVERIFIED | 2 | **red** | Could not be checked. The log, step summary and issue title say `UNVERIFIED — missing secret X, Y` |

UNVERIFIED is red on purpose: nothing is known to be broken, and nothing has
been verified either. FAIL outranks UNVERIFIED; a skipped or silent job counts
as UNVERIFIED (or FAIL if it was supposed to run), never as PASS. Until the
secrets below exist, **all four workflows are red** and the weekly check keeps
one `dr-failure` issue open naming the missing secrets.

---

## 2. Secrets the CEO must add

GitHub → repo → **Settings → Secrets and variables → Actions → New repository secret**.
Names are exact.

| Secret | Value | Where to get it |
|---|---|---|
| `NEON_BACKUP_DATABASE_URL` | Neon **direct** connection string, e.g. `postgresql://<role>:<pw>@ep-xxxx.us-east-1.aws.neon.tech/neondb?sslmode=require` | Neon Console → project → **Connect** → turn **Connection pooling OFF** → copy. The host must **not** contain `-pooler`: the pooled endpoint is PgBouncer in transaction mode, which cannot hold the snapshot `pg_dump` uses, and the job refuses it. Recommended: a dedicated role (`CREATE ROLE backup_ro LOGIN PASSWORD '…'; GRANT pg_read_all_data TO backup_ro;`) — if Neon refuses the grant, use the owner role. |
| `R2_BACKUPS_ENDPOINT` | `https://8fd7f43a3458f2ec09d400e0b7a7a5e8.r2.cloudflarestorage.com` | Already set on Render `paciolus-api` → Environment (same name). |
| `R2_BACKUPS_BUCKET` | `paciolus-backups` | Same. |
| `R2_BACKUPS_ACCESS_KEY_ID` | R2 token access key ID, scoped to `paciolus-backups` (Object Read & Write) | Render `paciolus-api` → Environment, or mint a new one: Cloudflare → R2 → **Manage R2 API Tokens**. Read & Write is required — the backup job uploads and deletes. |
| `R2_BACKUPS_SECRET_ACCESS_KEY` | Matching secret | Same place. Cloudflare shows it once at creation. |
| `NEON_API_KEY` | Neon API key | Neon Console → **Account settings → API keys** (or the organization's API keys, project-scoped if offered) → Create. Used read-only: project and branch metadata. |
| `NEON_PROJECT_ID` | e.g. `cool-name-12345678` | Neon Console → project → **Settings → General → Project ID**. |
| `SENTRY_CRON_DSN` | The `python-fastapi` project DSN | Sentry → project `python-fastapi` → **Settings → Client Keys (DSN)**. Optional: without it the daily backup skips its cron check-in (the 60-idle-day alarm is off). |

**Render trigger token (Sprint 913).** Not a GitHub secret: one environment variable on the Render cron job
`paciolus-backup-trigger` (Render → that cron job → **Environment**).

| Variable | Value | Where to get it |
|---|---|---|
| `GITHUB_DISPATCH_TOKEN` | Fine-grained personal access token | GitHub → your avatar → **Settings → Developer settings → Personal access tokens → Fine-grained tokens → Generate new token**. Name `paciolus-backup-trigger`; resource owner `Paciolus`; **Only select repositories** → `Paciolus/Paciolus`; **Repository permissions → Actions: Read and write** (Metadata: read is added automatically); nothing else. Expiry: the longest allowed (one year); put the date in §6. |

Without it the cron job logs `UNVERIFIED — GITHUB_DISPATCH_TOKEN is not set` and fails (Render emails failures to
the workspace owner); the GitHub slots still run when GitHub starts them. To test after setting it: Render → the
cron job → **Trigger Run**; the log ends `PASS — dispatched …`, and a `workflow_dispatch` run of *Backup — pg_dump
to R2 (Daily)* appears in Actions within a minute (it skips if a backup under 20 h old exists).

Optional repository **variables** are not used; the defaults (26 h freshness,
1-day PITR floor, retention of 30 daily + 3 monthly copies) live in the scripts and can be overridden
with env vars `BACKUP_MAX_AGE_HOURS`, `PITR_MIN_DAYS`, `BACKUP_KEEP_DAILY`,
`BACKUP_KEEP_MONTHLY`.

**After adding them:** run, in order, Actions → *Backup — pg_dump to R2 (Daily)*
→ Run workflow; then *DR Test (Monthly)* → Run workflow. The first is green when
a dump and manifest land in R2; the second is green when integrity and the
restore drill both PASS. Record both run URLs in Sprint 778's
`**Verification:**` line in `tasks/todo.md`.

**Keep the scheduled workflows alive.** GitHub disables scheduled workflows
after 60 days without repository activity — that is how the old checks sat
disabled until 2026-10-19. If the repo goes quiet, the weekly integrity check
cannot warn you either. Re-enable from the Actions tab if a workflow shows
"disabled".

The alarm for this lives outside GitHub: every daily backup run checks in to the
Sentry cron monitor `backup-pg-dump-daily` (project `python-fastapi`, secret
`SENTRY_CRON_DSN`). A day with no check-in — the workflow disabled, or not
scheduled — or a check-in reporting `error` raises a Sentry issue.
A slot that skips because a backup under 20 hours old exists also checks in `ok`:
it listed R2 and saw that backup. The monitor expects a check-in by 07:41 UTC with 12
hours' margin, so it alerts when no slot at all ran between 07:41 and 19:41 UTC.

**If the alert fires:** run **Backup — pg_dump to R2 (Daily)** by hand (Actions →
Run workflow; a manual run always backs up), then look at the run history. Before
Sprint 911 a single 07:15 slot started 10–21 hours late and on 2026-12-02 not at all,
which is why there are four slots now. On 2026-12-03 GitHub started none of the
four, so Sprint 913 made the Render cron job the primary trigger (§1, §2). If the
alert fires now, also open Render → `paciolus-backup-trigger` → **Logs**: a `FAIL`
line names the cause (an expired token answers 401).

---

## 3. Verifying Neon's real PITR window

Do not trust a figure in the docs (`DEPLOYMENT_ARCHITECTURE.md` once said
"7 days free / 30 days paid"); the window is a per-project setting and changes
with the plan. Read it live:

```bash
NEON_API_KEY=… NEON_PROJECT_ID=… \
  python scripts/verify_backup_integrity.py --only neon_pitr_window
```

or directly:

```bash
curl -s -H "Authorization: Bearer $NEON_API_KEY" \
  "https://console.neon.tech/api/v2/projects/$NEON_PROJECT_ID" \
  | python -c "import sys,json; p=json.load(sys.stdin)['project']; print(p['history_retention_seconds']/86400, 'days')"
```

The weekly and monthly runs do this automatically and FAIL if the window drops
below `PITR_MIN_DAYS` (default 1 day — the minimum that bridges two daily
dumps). Raise the floor if the plan's window is longer and you want a downgrade
noticed.

### PITR restore drill (automated — Sprint 909)

`neon-pitr-drill.yml` runs monthly and on demand (Actions → **Neon PITR Drill
(Monthly)** → Run workflow). It restores production's history at the instant
an R2 backup was taken and requires the two to agree exactly — so one run proves
both that Neon can restore a past point and that the R2 dump describes the same
data. Production is not touched: the branch is a copy-on-write child, read with
the read-only role, and deleted at the end.

If a run ever leaves a `pitr-drill-*` branch behind (the report says
`branch_deleted FAIL`), the next run deletes it; or delete it in the Neon console
— branches retain history and cost storage.

The restore point is the manifest's `snapshot_at` — the server clock read inside
the dump's snapshot transaction (recorded since Sprint 909), rounded up to the
next second — so the drill compares exact row counts. A backup taken before
Sprint 909 has no `snapshot_at`; the drill then estimates the point from
`created_at` and reports a row-count difference as **UNVERIFIED**, not FAIL (the
table list, schema fingerprint and revision stay strict). It prefers a backup
that has `snapshot_at` whenever one is in the 24–120 h band. Any FAIL is a real
disagreement between the two recovery paths — investigate before trusting either.

---

## 4. Running the restore drill by hand

Actions → **Backup — Restore Drill** → Run workflow. Leave `stem` blank for the
newest backup, or give one (e.g. `pg_dump/2026/10/paciolus-20261028T071500Z`)
to test an older copy. Evidence: the `restore-drill-<run id>` artifact and the
run summary.

Locally (needs Docker and the four `R2_BACKUPS_*` env vars):

```bash
pip install -r scripts/requirements-backup.txt
docker run -d --name drill -e POSTGRES_PASSWORD=drill -e POSTGRES_DB=drill -p 55432:5432 postgres:17
python scripts/pg_backup.py locate                     # prints newest stem + Postgres major
python scripts/pg_backup.py drill --stem <stem> --container drill \
  --target-url postgresql://postgres:drill@localhost:55432/drill \
  --alembic-ini backend/alembic.ini
docker rm -f drill
```

Use the Postgres major `locate` prints for the image tag.

If `pg_restore` fails on something Neon-specific (an extension or role that
does not exist outside Neon), the drill FAILs with the error. That is a real
finding about restorability off Neon — fix the cause, do not loosen the drill.

---

## 5. Emergency: restoring production

Pick the mechanism by what was lost.

### A. Data damaged, Neon healthy → Neon PITR (minutes)

1. Find the last good moment (Sentry, logs, the deploy timeline).
2. Neon Console → branch `main` → **Restore** → *to a point in time* → that
   timestamp. Neon keeps the pre-restore state as a backup branch, so this is
   reversible. (Alternative: create a branch at that time, verify it, then
   point `DATABASE_URL` on Render at it.)
3. Render `paciolus-api` → Manual Deploy → restart so pools reconnect.
4. Smoke test: `curl https://paciolus-api.onrender.com/health/ready` (check the
   **body** says `healthy`), log in, open an engagement.

### B. Neon project/account lost, or the damage is older than the PITR window → R2 dump

1. Create a new Neon project (us-east-1) or any Postgres of the **same major
   version** as the dump's manifest (`server_version`).
2. Download the newest good backup and check it:
   ```bash
   aws s3 cp s3://paciolus-backups/<stem>.dump . --endpoint-url "$R2_BACKUPS_ENDPOINT"
   aws s3 cp s3://paciolus-backups/<stem>.manifest.json . --endpoint-url "$R2_BACKUPS_ENDPOINT"
   sha256sum <file>.dump      # must equal manifest.dump_sha256
   ```
   (`python scripts/pg_backup.py locate` finds the newest stem.)
3. Restore into the **empty** database, using the **direct** (non-pooler) host:
   ```bash
   pg_restore --dbname "$NEW_DIRECT_URL" --no-owner --no-privileges --exit-on-error <file>.dump
   ```
4. Check parity: `SELECT version_num FROM alembic_version;` must equal
   `manifest.alembic_version`; spot-check row counts against `manifest.tables`.
   If the repo has migrations newer than that revision, run
   `cd backend && DATABASE_URL=… alembic upgrade head`.
   **Backups taken before 2026-11-25** carry a revision older than the Sprint 901
   baseline `d881b3c5e7f9` (e.g. `b9d3f6a2c418`), which `alembic.ini` no longer
   knows. Bring them to the baseline with the archived chain first, then continue:
   ```bash
   cd backend
   DATABASE_URL=… alembic -c alembic_legacy.ini upgrade d881b3c5e7f9
   DATABASE_URL=… alembic upgrade head
   ```
   (Rehearsed in `tests/test_migration_baseline_matches_orm.py`. Never run
   `alembic_legacy.ini` past `d881b3c5e7f9` or on a newer database.)
5. Render `paciolus-api` → Environment → set `DATABASE_URL` to the new
   **pooled** URL → deploy. Confirm the live deploy SHA matches `main`
   (`scripts/latest_live_deploy_sha.py`) and smoke test as in A.4.
6. Update `NEON_BACKUP_DATABASE_URL`, `NEON_PROJECT_ID` (and `NEON_API_KEY` if
   the account changed) so backups resume against the new database, then run
   the backup workflow by hand.

Data written between the dump and the outage is lost under B — at most ~24 h
with the daily schedule. Record the incident per
`docs/04-compliance/INCIDENT_RESPONSE_PLAN.md`.

---

## 6. Credentials inventory

Names, scope, where each is created and when it expires — **never values**. Compiled 2026-11-16 from the
repository (`.github/workflows/*.yml`, `backend/config.py`, `backend/shared/export_share_storage.py`) and
`gh secret list`. Where the repository cannot establish a fact (a value set only in a provider console, an expiry
only the issuer knows) the cell says **unknown**; check it at the issuer and fill it in here.

### GitHub Actions repository secrets

All eight were set on 2026-11-14 (`gh secret list`).

| Secret | Used by | Scope | Created at | Expires |
|---|---|---|---|---|
| `NEON_BACKUP_DATABASE_URL` | `backup-pg-dump.yml` | Neon role `backup_ro` (read-only), direct (non-pooler) host | Neon Console → Connect | Role password: no expiry unless rotated |
| `NEON_API_KEY` | `backup-integrity-check.yml`, `dr-test-monthly.yml` | Read project + branch metadata | Neon → Account settings → API keys | unknown |
| `NEON_PROJECT_ID` | same as above | Identifier, not a credential | Neon → Settings → General | — |
| `R2_BACKUPS_ACCESS_KEY_ID` / `R2_BACKUPS_SECRET_ACCESS_KEY` | all four backup / DR workflows | R2 token `github-actions-backups`, Object Read & Write on `paciolus-backups` only | Cloudflare → R2 → Manage R2 API Tokens | **~2027-11-14** |
| `R2_BACKUPS_ENDPOINT` / `R2_BACKUPS_BUCKET` | same | Identifiers, not credentials | — | — |
| `RENDER_API_KEY` | `uptime-check.yml` (deploy-SHA drift probe) | Render account API key — Render keys are account-wide, not per service | Render → Account settings → API keys | unknown |

Referenced but **not set**: `SMOKE_USER`, `SMOKE_PASS` (`ci.yml`, job *E2E Smoke Tests*). Without them the job's
test step is skipped and the job still reports success, so that green check has never run a test. Setting the
two secrets would not be enough on its own: the job starts a fresh SQLite backend with no users, so the login
would fail. See the finding in `tasks/todo.md`.

### Render cron job `paciolus-backup-trigger` (Sprint 913)

Each run also starts `uptime-check.yml` (the outside alarm for the account deletion job) and, on its days,
`tax-tables-fetch.yml`, with the same token.

| Variable | What it protects | Issuer / where created | Expires |
|---|---|---|---|
| `GITHUB_DISPATCH_TOKEN` | Can start (and read) Actions runs on `Paciolus/Paciolus`, nothing else | GitHub fine-grained token (§2) | **2027-12-04** (created 2026-12-04; CEO read it off GitHub 2026-12-05). Renew by 2027-11-27 — a calendar reminder is set |

### Render `paciolus-api` environment (production)

Values live only in Render → `paciolus-api` → Environment. Expiries are **unknown** unless stated.

| Variable | What it protects | Issuer / where created | Rotation impact |
|---|---|---|---|
| `JWT_SECRET_KEY` | Signs access tokens | Generated locally | Outstanding access tokens stop verifying; refresh tokens are opaque database rows, not JWTs |
| `CSRF_SECRET_KEY` | Stateless HMAC CSRF tokens | Generated locally | Outstanding CSRF tokens stop validating |
| `AUDIT_CHAIN_SECRET_KEY` | HMAC on the audit chain and the daily TLS evidence | Generated locally | Production refuses to boot without it (Sprint 768). Rotating breaks verification of earlier signatures, so keep the old key with the evidence it signed |
| `DATABASE_URL` | Neon app role, pooled host, `sslmode=require` | Neon Console | Role password |
| `REDIS_URL` | Render Key Value `paciolus-ratelimit` (internal URL) | Render | Render-managed |
| `STRIPE_SECRET_KEY`, `STRIPE_PUBLISHABLE_KEY`, `STRIPE_WEBHOOK_SECRET` | Billing | Stripe Dashboard → Developers | Webhook secret is per endpoint. It changes when the endpoint moves to `api.paciolus.com` (Sprint 868) |
| `RESEND_API_KEY` | Transactional email (Sprint 915; replaced `SENDGRID_API_KEY`) | Resend → API Keys | Production refuses to boot without it. Rotate by creating the new key, setting it on Render, then revoking the old one |
| `SENTRY_DSN` | Error reporting (a DSN is not a secret in the usual sense, but treat it as private) | Sentry project settings | — |
| `R2_EXPORTS_ACCESS_KEY_ID` / `R2_EXPORTS_SECRET_ACCESS_KEY` (+ `_BUCKET`, `_ENDPOINT`) | Export-share bytes in `paciolus-exports` | Cloudflare R2 token, scoped to that bucket | unknown — all four confirmed set on Render 2026-12-05 (names only, via the Render API) |
| `R2_BACKUPS_*` (four) | Same names as the GitHub secrets; on Render since 2026-04-23 | Cloudflare R2 | unknown |
| `LOKI_URL` / `LOKI_USER` / `LOKI_TOKEN` | Optional log shipping (off by default) | Grafana Cloud | Only if enabled |

### Yearly rotation and sign-off — **November 1**

One day a year, shared with the Sprint 860 tax-table sign-off:

1. Walk both tables above. Rotate anything expiring within the next 13 months, starting with the R2
   `github-actions-backups` token (~2027-11-14), and fill in every **unknown** expiry from the issuer.
2. After rotating a GitHub secret, run *Backup — pg_dump to R2* and *DR Test (Monthly)* by hand. After rotating a
   Render variable, confirm the deploy is live on `main`'s SHA and `/health/ready` is healthy.
3. Confirm no scheduled workflow shows "disabled" in the Actions tab (GitHub disables them after 60 idle days;
   see §2).
4. Record the date and what was rotated in `tasks/todo.md`.
