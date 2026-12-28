# Environment Variable Inventory

**Document Classification:** Internal (Operations)
**Version:** 1.0
**Last Updated:** March 20, 2026
**Owner:** Chief Technology Officer
**Review Cycle:** Quarterly (or when environment variables are added/removed)
**Created by:** AUDIT-10 remediation

---

## Purpose

This document is the authoritative inventory of all environment variables required
to operate Paciolus in production. It serves two critical functions:

1. **Disaster recovery:** During a restore, the responder must know every variable
   that needs to be set, where its value is stored, and who can retrieve it.
2. **Onboarding:** New operators can configure a complete environment from this
   single reference.

---

## 1. Secret-Class Variables

These variables contain credentials, keys, or connection strings that must **never**
be committed to version control. They must be stored in a durable secret manager
and rotated on the schedule noted below.

| Variable | Description | Authoritative Storage | Rotation Owner | Rotation Cadence |
|---|---|---|---|---|
| `JWT_SECRET_KEY` | Signs JWT access tokens (HS256, minimum 32 characters) | [DOCUMENT STORAGE] | [ASSIGN] | Every 90 days |
| `CSRF_SECRET_KEY` | HMAC CSRF token signing. Production refuses to start unless it is set, at least 32 characters and different from JWT_SECRET_KEY | [DOCUMENT STORAGE] | [ASSIGN] | Every 90 days |
| `AUDIT_CHAIN_SECRET_KEY` | HMAC signing of the audit log chain. Production refuses to start unless it is set, at least 32 characters and different from JWT_SECRET_KEY | [DOCUMENT STORAGE] | [ASSIGN] | On suspected compromise (rotation changes the chain key) |
| `DATABASE_URL` | Primary PostgreSQL connection string (Neon). Production refuses SQLite and requires `sslmode=require`, `verify-ca` or `verify-full` unless a dated `DB_TLS_OVERRIDE` is set | [DOCUMENT STORAGE] | [ASSIGN] | On credential rotation or instance change |
| `STRIPE_SECRET_KEY` | Stripe API secret key (starts with `sk_live` or `sk_test`) | [DOCUMENT STORAGE] | [ASSIGN] | Per Stripe security policy |
| `STRIPE_WEBHOOK_SECRET` | Stripe webhook signature verification (starts with `whsec`) — **must be re-registered if the backend endpoint URL changes** | [DOCUMENT STORAGE] | [ASSIGN] | On endpoint URL change |
| `STRIPE_PUBLISHABLE_KEY` | Stripe frontend publishable key (starts with `pk_live` or `pk_test`) | [DOCUMENT STORAGE] | [ASSIGN] | Per Stripe security policy |
| `STRIPE_COUPON_MONTHLY_20` | Stripe coupon ID for 20% off first 3 months promotional pricing | [DOCUMENT STORAGE] | [ASSIGN] | As promotions change |
| `STRIPE_COUPON_ANNUAL_10` | Stripe coupon ID for 10% off first annual invoice promotional pricing | [DOCUMENT STORAGE] | [ASSIGN] | As promotions change |
| `RESEND_API_KEY` | Resend API key for transactional email delivery (required in production; replaced `SENDGRID_API_KEY` in Sprint 915) | [DOCUMENT STORAGE] | [ASSIGN] | Annually or on suspected compromise |
| `SENTRY_DSN` | Backend Sentry error reporting data source name | [DOCUMENT STORAGE] | [ASSIGN] | Rarely (tied to Sentry project) |
| `SENTRY_AUTH_TOKEN` | Sentry auth token for frontend source map uploads (Vercel build-time) | [DOCUMENT STORAGE] | [ASSIGN] | Annually |

### Stripe Price IDs (Secret-Class)

These are Stripe-specific identifiers. They are not cryptographic secrets but are
operationally sensitive and should not be public.

| Variable | Description | Authoritative Storage | Rotation Owner |
|---|---|---|---|
| `STRIPE_PRICE_SOLO_MONTHLY` | Stripe price ID — Solo tier monthly | [DOCUMENT STORAGE] | [ASSIGN] |
| `STRIPE_PRICE_SOLO_ANNUAL` | Stripe price ID — Solo tier annual | [DOCUMENT STORAGE] | [ASSIGN] |
| `STRIPE_PRICE_PROFESSIONAL_MONTHLY` | Stripe price ID — Professional tier monthly | [DOCUMENT STORAGE] | [ASSIGN] |
| `STRIPE_PRICE_PROFESSIONAL_ANNUAL` | Stripe price ID — Professional tier annual | [DOCUMENT STORAGE] | [ASSIGN] |
| `STRIPE_PRICE_ENTERPRISE_MONTHLY` | Stripe price ID — Enterprise tier monthly | [DOCUMENT STORAGE] | [ASSIGN] |
| `STRIPE_PRICE_ENTERPRISE_ANNUAL` | Stripe price ID — Enterprise tier annual | [DOCUMENT STORAGE] | [ASSIGN] |
| `STRIPE_SEAT_PRICE_PRO_MONTHLY` | Professional tier seat add-on price ID (monthly) | [DOCUMENT STORAGE] | [ASSIGN] |
| `STRIPE_SEAT_PRICE_PRO_ANNUAL` | Professional tier seat add-on price ID (annual) | [DOCUMENT STORAGE] | [ASSIGN] |
| `STRIPE_SEAT_PRICE_ENT_MONTHLY` | Enterprise tier seat add-on price ID (monthly) | [DOCUMENT STORAGE] | [ASSIGN] |
| `STRIPE_SEAT_PRICE_ENT_ANNUAL` | Enterprise tier seat add-on price ID (annual) | [DOCUMENT STORAGE] | [ASSIGN] |

### Cloud Provider Credentials (if applicable)

The `secrets_manager.py` module supports four backends via the `SECRETS_PROVIDER`
variable: `env` (default), `aws`, `gcp`, `azure`. Only one is authoritative for
production.

| Variable | Description | When Required |
|---|---|---|
| `SECRETS_PROVIDER` | Active secrets backend: `env`, `aws`, `gcp`, or `azure` (default: `env`) | Always |
| `GCP_PROJECT_ID` | Google Cloud project ID | Only if `SECRETS_PROVIDER=gcp` |
| `AZURE_VAULT_URL` | Azure Key Vault URL | Only if `SECRETS_PROVIDER=azure` |
| AWS credentials | Standard AWS SDK credential chain | Only if `SECRETS_PROVIDER=aws` |

> **[DOCUMENT WHICH BACKEND IS AUTHORITATIVE FOR PRODUCTION]** — If using `env`
> (environment variables on Render/Vercel), then Render and Vercel are the de facto
> secret managers. Document this explicitly so a DR responder knows where to find
> values during recovery.

---

## 2. Configuration-Class Variables

These are non-sensitive configuration values. They can live in a repo-tracked
`.env.example` file and do not require a secret manager.

### Core Application

| Variable | Default | Description |
|---|---|---|
| `ENV_MODE` | `development` | Environment mode: exactly `development`, `test`, or `production` (case-sensitive). Any other value refuses to start, and a Render host (`RENDER` set) refuses anything but `production` (Sprint 852) |
| `API_HOST` | *(required)* | Host address for API server (`0.0.0.0` for all interfaces) |
| `API_PORT` | *(required)* | Port for API server (typically `8000`, or `${PORT}` on Render) |
| `CORS_ORIGINS` | *(required)* | Comma-separated list of allowed frontend origins |
| `DEBUG` | `false` | Enable debug mode (detailed error messages, never `true` in production) |
| `FRONTEND_URL` | `http://localhost:3000` | Frontend URL used in email templates and redirects |

### Authentication

| Variable | Default | Description |
|---|---|---|
| `JWT_EXPIRATION_MINUTES` | `15` | JWT access token expiration time in minutes |
| `REFRESH_TOKEN_EXPIRATION_DAYS` | `7` | Refresh token expiration time in days |
| `REFRESH_SESSION_MAX_DAYS_REMEMBER_ME` | `30` | Sprint 914: a "Remember me" sign-in ends this many days after sign-in, however often it refreshes |
| `REFRESH_SESSION_MAX_DAYS` | `REFRESH_TOKEN_EXPIRATION_DAYS` | Sprint 914: the same end for a sign-in without "Remember me" |
| `TRUSTED_PROXY_IPS` | *(empty)* | Comma-separated list of trusted reverse proxy IPs / CIDRs for X-Forwarded-For. **Production must set it** (see below); empty in production makes `/health/ready` report `degraded` (`client_key_unreliable`). |

**Production value (Sprint 870, set 2026-11-25).** Requests reach the app as client → Cloudflare edge → Render
internal proxy (`10.x`, rotating). Trust Render's internal range plus Cloudflare's published ranges
(<https://www.cloudflare.com/ips-v4>, <https://www.cloudflare.com/ips-v6>, read 2026-11-25), so the
right-to-left `X-Forwarded-For` read (Sprint 851) lands on the client:

```
10.0.0.0/8,173.245.48.0/20,103.21.244.0/22,103.22.200.0/22,103.31.4.0/22,141.101.64.0/18,108.162.192.0/18,190.93.240.0/20,188.114.96.0/20,197.234.240.0/22,198.41.128.0/17,162.158.0.0/15,104.16.0.0/13,104.24.0.0/14,172.64.0.0/13,131.0.72.0/22,2400:cb00::/32,2606:4700::/32,2803:f800::/32,2405:b500::/32,2405:8100::/32,2a06:98c0::/29,2c0f:f248::/32
```

Unset, the key was the rotating proxy, one client spread over ~7 buckets, and no limit fired from 2026-10-01 to
2026-11-25 (#274). Re-check Cloudflare's lists on the yearly Nov 1 day (`docs/runbooks/backup-restore.md` §6): a
new Cloudflare range missing here makes that edge the key, which is shared by many clients.

### Database Transport and Rate-Limit Storage

| Variable | Default | Description |
|---|---|---|
| `DB_TLS_REQUIRED` | `true` in production, `false` otherwise | Refuse to start unless `DATABASE_URL` uses `sslmode=require`, `verify-ca` or `verify-full` |
| `DB_TLS_OVERRIDE` | *(empty)* | Break-glass bypass in the form `TICKET-ID:YYYY-MM-DD`; ignored once expired |
| `REDIS_URL` | *(empty)* | Shared rate-limit storage (Render Key Value in production). Required whenever strict mode is on |
| `RATE_LIMIT_STRICT_MODE` | `true` in production, `false` otherwise | Strict mode refuses to start without `REDIS_URL`. Production refuses `false` unless `RATE_LIMIT_STRICT_OVERRIDE` is set |
| `RATE_LIMIT_STRICT_OVERRIDE` | *(empty)* | Break-glass override in the form `TICKET-ID:YYYY-MM-DD`; an expired or malformed value refuses to start |
| `RETENTION_DAYS` | `365` | Activity logs and diagnostic summaries older than this are archived. Zero, negative or non-integer values refuse to start |

### Database Connection Pool

| Variable | Default | Description |
|---|---|---|
| `DB_POOL_SIZE` | `10` | Max persistent connections per worker (PostgreSQL only) |
| `DB_MAX_OVERFLOW` | `20` | Burst connections above pool_size (PostgreSQL only) |
| `DB_POOL_RECYCLE` | `3600` | Recycle connections after N seconds to avoid stale TCP (PostgreSQL only) |

### Feature Flags

| Variable | Default | Description |
|---|---|---|
| `ENTITLEMENT_ENFORCEMENT` | `hard` | Tier-based feature gating: `hard` (block access) or `soft` (log only) |
| `SEAT_ENFORCEMENT_MODE` | `hard` | Seat limit enforcement: `hard` (block) or `soft` (log only) |
| `FORMAT_ODS_ENABLED` | `false` | Enable ODS (LibreOffice Calc) file format support |
| `FORMAT_PDF_ENABLED` | `true` | Enable PDF file format support |
| `FORMAT_IIF_ENABLED` | `true` | Enable IIF (Intuit Interchange Format) file format support |
| `FORMAT_OFX_ENABLED` | `true` | Enable OFX (Open Financial Exchange) file format support |
| `FORMAT_QBO_ENABLED` | `true` | Enable QBO (QuickBooks Online) file format support |
| `FORMAT_DOCX_ENABLED` | `true` | Enable DOCX file format support |

CSV, XLSX, XLS, TSV and TXT have no switch and are always enabled. Format switches are read at startup; restart or redeploy to apply a change.

### Monitoring & Observability

| Variable | Default | Description |
|---|---|---|
| `SENTRY_TRACES_SAMPLE_RATE` | `0.1` | Fraction of transactions sent to Sentry (0.0–1.0) |

### Cleanup Scheduler

| Variable | Default | Description |
|---|---|---|
| `CLEANUP_SCHEDULER_ENABLED` | `true` | Master switch for background cleanup scheduler |
| `CLEANUP_REFRESH_TOKEN_INTERVAL_MINUTES` | `60` | Interval for expired refresh token cleanup (minutes) |
| `CLEANUP_VERIFICATION_TOKEN_INTERVAL_MINUTES` | `60` | Interval for expired verification token cleanup (minutes) |
| `CLEANUP_TOOL_SESSION_INTERVAL_MINUTES` | `30` | Interval for expired tool session cleanup (minutes) |
| `CLEANUP_RETENTION_INTERVAL_HOURS` | `24` | Interval for activity log and diagnostic summary retention cleanup (hours) |
| `ACCOUNT_DELETION_JOB_MODE` | `dry_run` | Hourly erasure of terminated accounts 29.5+ days after `terminated_at` (Sprint 1062), and of accounts whose email is still unverified 30 days after sign-up, reminded once at day 23 (Sprint 1077). `off`: does nothing. `dry_run`: checks each due account and logs counts of what it would erase; deletes nothing, sends no reminder, calls neither R2 nor Stripe. `on`: sends reminders and erases through the account-erasure service. Any other value stops startup. Switching it on is an owner decision (`tasks/ceo-actions.md`); see `docs/runbooks/account-deletion.md`. |

### Email

| Variable | Default | Description |
|---|---|---|
| `EMAIL_FROM_ADDRESS` | `noreply@paciolus.com` | From address; its domain must be verified in Resend |
| `EMAIL_FROM_NAME` | `Paciolus` | From name |
| `CONTACT_EMAIL` | `contact@paciolus.com` | Destination email for contact form submissions |

### Frontend (NEXT_PUBLIC_)

All `NEXT_PUBLIC_` variables are embedded at build time and exposed to the browser.

| Variable | Default | Description |
|---|---|---|
| `NEXT_PUBLIC_API_URL` | `http://localhost:8000` | Backend API URL |
| `NEXT_PUBLIC_SENTRY_DSN` | *(empty)* | Sentry DSN for client-side error tracking |
| `NEXT_PUBLIC_SENTRY_TRACES_SAMPLE_RATE` | `0.1` | Sentry performance sampling rate |
| `NEXT_PUBLIC_ANALYTICS_WRITE_KEY` | *(empty)* | Experimental. When set, the browser sends usage beacons to `/api/telemetry`, which validates and acknowledges them without forwarding them anywhere. No analytics provider is connected. The backend has no analytics key |
| `NEXT_TELEMETRY_DISABLED` | *(empty)* | Set to `1` to disable Next.js telemetry |

### Gunicorn / Docker

| Variable | Default | Description |
|---|---|---|
| `WEB_CONCURRENCY` | `2` | Gunicorn worker count. Render Standard is 2 GB / 1 CPU for the whole container; keep 2–3 (Sprint 897). |
| `GUNICORN_TIMEOUT` | `120` | Heartbeat timeout in seconds: a worker whose event loop sends no heartbeat for this long is killed. Not the request time limit (see below) |
| `GUNICORN_GRACEFUL_TIMEOUT` | `180` | Seconds an in-flight request gets to finish when its worker is recycled or shut down; then it is cancelled (Sprint 1047, see below) |
| `GUNICORN_KEEP_ALIVE` | `5` | Keep-alive timeout in seconds |
| `GUNICORN_MAX_REQUESTS` | `10000` | Worker recycling after N requests, plus up to 1,000 jitter (0 to disable). Health checks count (Sprint 1047, see below) |
| `HEAVY_ADMISSION_LIMIT` | `1` | Heavy requests (file analyses, multi-period comparisons, PDF/CSV exports) one process runs at once, held from before the upload is read until the response is sent. Others get 503 + `Retry-After` at once and the browser retries (Sprint 1013) |
| `HEAVY_ADMISSION_RETRY_AFTER_SECONDS` | `10` | The `Retry-After` a refused heavy request is given |

**Worker recycling and long analyses (Sprint 1047, pre-launch order 39D).** Gunicorn recycles a
worker after `GUNICORN_MAX_REQUESTS` requests as a guard against slow memory growth. The 2 GB load
test (order 19, item 6.6) found that a recycle killed a long analysis: uvicorn's stock worker
stopped sending its heartbeat while it waited for the request, and the arbiter killed it
`GUNICORN_TIMEOUT` (120 s) later. The image now runs `shared.gunicorn_worker.PaciolusUvicornWorker`,
which keeps the heartbeat going during shutdown and gives in-flight work `GUNICORN_GRACEFUL_TIMEOUT`
seconds before cancelling it.

- `GUNICORN_GRACEFUL_TIMEOUT=180`: the longest analysis inside the current limits measured under
  the 2 GB / 1 CPU container was a 100,000-row trial balance at about 40 s (bank reconciliation at
  250,000 lines took 44 s). 180 s leaves room for Render's shared CPU being slower than the test
  machine. It applies to recycles in full. On a deploy or restart Render sends SIGTERM and kills
  the process after its own shutdown delay (30 s by default, configurable up to 300 s), which
  comes first.
- `GUNICORN_MAX_REQUESTS=10000` (+ up to 1,000 jitter): every request counts, health checks
  included; 2,200 `/health/live` requests recycled a worker in the load test. Render does not
  publish its health-check interval; at one check every 5 s split over 2 workers a worker sees
  about 8,640 checks a day, so checks alone recycle it about once a day. At 1,000 it was about
  every 3 hours. The recycle stays as the memory-leak safeguard.
- `GUNICORN_TIMEOUT=120` is unchanged: it still kills a worker whose event loop is blocked.
| `UPLOAD_PARSE_CONCURRENCY` | `2` | Heavy upload parses (TB analysis, tool uploads) one process runs at once; the rest wait (Sprint 897) |
| `UPLOAD_PARSE_WAIT_SECONDS` | `60` | How long a parse waits for a slot before answering 503 + `Retry-After` |
| `MEMO_RSS_WARN_MB` | `600` | Per-process RSS (MB) above which memo generation sends a Sentry warning |

### Rate Limiting (Dynamic)

Rate limits can be overridden per tier and category via environment variables
following the pattern `RATE_LIMIT_{TIER}_{CATEGORY}` (e.g.,
`RATE_LIMIT_PROFESSIONAL_AUDIT=50/minute`). See `backend/config.py` for the
default rate limit matrix.

---

## 3. GitHub Actions Secrets

These secrets are used exclusively in CI/CD workflows and are **not** required for
application runtime. They are stored in GitHub repository settings (Settings →
Secrets and variables → Actions).

| Secret | Workflow | Description |
|---|---|---|
| `NEON_BACKUP_DATABASE_URL` | `backup-pg-dump.yml` | Neon **direct** (non-`-pooler`) connection string for `pg_dump` |
| `R2_BACKUPS_ENDPOINT` | `backup-pg-dump.yml`, `backup-restore-drill.yml`, `backup-integrity-check.yml`, `dr-test-monthly.yml` | R2 S3 endpoint (same value as on Render) |
| `R2_BACKUPS_BUCKET` | same | `paciolus-backups` |
| `R2_BACKUPS_ACCESS_KEY_ID` | same | R2 Object R&W token scoped to `paciolus-backups` |
| `R2_BACKUPS_SECRET_ACCESS_KEY` | same | Matching secret |
| `NEON_API_KEY` | `backup-integrity-check.yml`, `dr-test-monthly.yml` | Neon API key — reads the live PITR window and branch state |
| `NEON_PROJECT_ID` | same | Neon project ID |

Sprint 778b retired `RENDER_API_KEY`, `RENDER_POSTGRES_ID`, `DATABASE_URL_READONLY` and
`RESTORE_TEST_BACKUP_URL` (they addressed the Render Postgres deleted 2026-04-22). Where each
value comes from: `docs/runbooks/backup-restore.md` §2.

---

## 4. Break-Glass / Skeleton Key Recovery

If the primary secret manager account credentials are lost, the following
out-of-band recovery path applies:

- **Account ownership:** [DOCUMENT WHO HOLDS THE MASTER SECRET MANAGER ACCOUNT]
- **MFA escrow:** [DOCUMENT WHERE BACKUP MFA CODES ARE STORED, e.g., printed and
  locked, secondary admin account, etc.]
- **Backup secret admin:** [DOCUMENT WHO HAS SECONDARY ADMIN ACCESS]
- **Last resort:** [DOCUMENT PROVIDER-LEVEL ACCOUNT RECOVERY PROCESS]

This section must be reviewed and updated any time account ownership changes.
Last reviewed: [DATE]

---

## Related Documents

| Document | Relationship |
|----------|-------------|
| [BCP/DR Plan](../04-compliance/BUSINESS_CONTINUITY_DISASTER_RECOVERY.md) | Recovery procedure references this variable inventory (Step 4) |
| [Deployment Architecture](../02-technical/DEPLOYMENT_ARCHITECTURE.md) | Section 3 covers environment configuration |
| [Security Policy](../04-compliance/SECURITY_POLICY.md) | Secrets management requirements |

---

*Paciolus — Zero-Storage Trial Balance Diagnostic Intelligence*
