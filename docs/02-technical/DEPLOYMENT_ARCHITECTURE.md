> ⚠️ **Parts of this document are outdated.** On 2026-12-23 the hosting, environment, backup, recovery and token sections (1–3, 5, 9, 12, 13, 16 and 17, plus the database lines in 10 and 11) were checked against `backend/config.py`, the live Render service and `docs/runbooks/backup-restore.md`. The other sections (Docker, database schema setup, scaling, cost) still reflect an earlier configuration. Verify them against `backend/Dockerfile`, `docker-compose.yml` and CI before relying on them.

# Deployment & Operations Architecture

**Document Classification:** Internal (DevOps, SRE)  
**Version:** 1.3  
**Last Updated:** December 23, 2026  
**Owner:** Chief Technology Officer / DevOps Lead  
**Review Cycle:** Monthly

---

## Executive Summary

This document provides comprehensive deployment and operational procedures for Paciolus. The platform follows a **stateless, cloud-native architecture** designed for reliability, scalability, and zero-downtime deployments.

**Production Stack:**
- **Frontend:** Vercel (Next.js) — `https://paciolus.com`
- **Backend:** Render web service `paciolus-api` (FastAPI, Docker) — `https://api.paciolus.com`. `paciolus-api.onrender.com` is the rollback hostname.
- **Database:** Neon PostgreSQL
- **Rate-limit storage:** Render Key Value (Redis)
- **Email:** Resend
- **Monitoring:** Sentry (error tracking)

DigitalOcean is not a maintained deployment target.

**Key Capabilities:**
- Zero-downtime deployments via blue-green strategy
- Automatic HTTPS with Let's Encrypt
- Horizontal scaling (backend instances)
- Neon point-in-time recovery plus a daily database dump in Cloudflare R2 (see `docs/runbooks/backup-restore.md`)
- 99.9% uptime SLA target

**Target Audience:** DevOps engineers, SRE teams, technical leadership

---

## Table of Contents

1. [Production Architecture](#1-production-architecture)
2. [Prerequisites](#2-prerequisites)
3. [Environment Configuration](#3-environment-configuration)
4. [Frontend Deployment (Vercel)](#4-frontend-deployment-vercel)
5. [Backend Deployment (Render)](#5-backend-deployment-render)
6. [Docker Deployment](#6-docker-deployment)
7. [Database Configuration](#7-database-configuration)
8. [Monitoring and Observability](#8-monitoring-and-observability)
9. [Backup and Recovery](#9-backup-and-recovery)
10. [Scaling Strategies](#10-scaling-strategies)
11. [Security Hardening](#11-security-hardening)
12. [Runbook: Common Operations](#12-runbook-common-operations)
13. [Disaster Recovery](#13-disaster-recovery)
14. [Cost Optimization](#14-cost-optimization)
15. [Post-Deployment Checklist](#15-post-deployment-checklist)
16. [Troubleshooting](#16-troubleshooting)
17. [Disaster Recovery Documents and Drills](#17-disaster-recovery-documents-and-drills)
18. [Dependency Compliance Gate](#18-dependency-compliance-gate)

---

## 1. Production Architecture

### 1.1 Deployment Topology

```
Browser
  │
  ├── https://paciolus.com ──────► Vercel (Next.js frontend)
  │
  └── https://api.paciolus.com ──► Render web service `paciolus-api`
                                   (Docker image from backend/Dockerfile,
                                    Gunicorn + Uvicorn workers, Virginia region)
                                     │
                                     ├──► Neon PostgreSQL (TLS required)
                                     ├──► Render Key Value (Redis: rate-limit counters)
                                     ├──► Resend (email)
                                     ├──► Stripe (billing)
                                     └──► Sentry (errors)

Backups: Neon point-in-time recovery + a daily pg_dump in Cloudflare R2.
```

### 1.2 Infrastructure Providers

| Component | Provider | Notes |
|-----------|----------|-------|
| **Frontend** | Vercel | `https://paciolus.com` |
| **Backend** | Render web service `paciolus-api` | Docker runtime, root directory `backend`, Standard plan. `https://api.paciolus.com`; `paciolus-api.onrender.com` is the rollback hostname |
| **Database** | Neon PostgreSQL | Backups and recovery: `docs/runbooks/backup-restore.md` |
| **Redis** | Render Key Value | Shared rate-limit counters (`REDIS_URL`) |
| **Email** | Resend | `RESEND_API_KEY` |
| **Billing** | Stripe | Optional at startup; see §3.1 |
| **Monitoring** | Sentry | `SENTRY_DSN` (empty disables it) |

---

## 2. Prerequisites

### 2.1 Accounts Required

- [ ] GitHub account (code repository)
- [ ] Vercel account (frontend hosting)
- [ ] Render account (backend hosting and Key Value)
- [ ] Neon account (PostgreSQL)
- [ ] Resend account (email; production refuses to start without it)
- [ ] Cloudflare account (R2 buckets for backups and shared exports)
- [ ] Domain registrar
- [ ] Sentry account (error monitoring, optional)

### 2.2 Local Development Tools

**Required:**
- Node.js 20+ (`node --version`)
- Python 3.12 or newer (`python --version`; the production image uses 3.15)
- Git (`git --version`)

**Optional:**
- Docker Desktop (`docker --version`)
- PostgreSQL client (`psql --version`)
- Postman / Insomnia (API testing)

---

## 3. Environment Configuration

### 3.1 Backend Environment Variables

`backend/config.py` checks the environment when the backend starts. If a check fails, the process exits. On Render, a failed start leaves the previous image running, so confirm the live deploy after changing variables. The full inventory is in `docs/ops/ENVIRONMENT_VARIABLES.md`; production names and owners are in `docs/runbooks/backup-restore.md` §6.

**`ENV_MODE`** must be `development`, `test` or `production`. Values are case-sensitive; anything else refuses to start. On Render (the `RENDER` variable is set), `ENV_MODE` must be `production`.

**Required in every mode:**

| Variable | Rule |
|----------|------|
| `API_HOST` | For example `0.0.0.0` |
| `API_PORT` | Required by config. The Docker image binds Gunicorn to port 8000, so use `8000` |
| `CORS_ORIGINS` | Comma-separated. In production every origin must start with `https://`, and `*` is refused |

**Production refuses to start without:**

| Variable | Rule |
|----------|------|
| `JWT_SECRET_KEY` | At least 32 characters |
| `CSRF_SECRET_KEY` | At least 32 characters. Must differ from `JWT_SECRET_KEY` |
| `AUDIT_CHAIN_SECRET_KEY` | At least 32 characters. Must differ from `JWT_SECRET_KEY` |
| `RESEND_API_KEY` | Email sending (verification and password reset) |
| `DATABASE_URL` | PostgreSQL only; SQLite is refused. `DB_TLS_REQUIRED` defaults to `true` in production, so the URL must include `sslmode=require`, `verify-ca` or `verify-full`. Break-glass: `DB_TLS_OVERRIDE=TICKET:YYYY-MM-DD` (ignored after that date) |
| `REDIS_URL` | `RATE_LIMIT_STRICT_MODE` defaults to `true` in production, and strict mode without `REDIS_URL` refuses to start. `RATE_LIMIT_STRICT_MODE=false` is refused in production unless `RATE_LIMIT_STRICT_OVERRIDE=TICKET:YYYY-MM-DD` is set and not expired |

**Other startup checks:**

- `RETENTION_DAYS` must be a positive whole number (default 365). Zero or a negative number refuses to start.
- **Stripe is optional.** If `STRIPE_SECRET_KEY` is set in production, the backend exits unless `STRIPE_WEBHOOK_SECRET` and the monthly and annual price IDs of every self-service tier are set. Solo is the only self-service tier today, so that means `STRIPE_PRICE_SOLO_MONTHLY` and `STRIPE_PRICE_SOLO_ANNUAL` (`required_price_tiers()` in `backend/billing/price_config.py`). Professional and Enterprise price IDs are needed only when those tiers become self-service.
- Stripe test-mode credentials (a test-mode secret or publishable key, or a test webhook secret) refuse to start in production.

**Set in production, though not checked at startup:**

| Variable | Default | Why |
|----------|---------|-----|
| `FRONTEND_URL` | `http://localhost:3000` | Links in emails and Stripe Checkout redirects |
| `TRUSTED_PROXY_IPS` | empty | Empty in production makes `/health/ready` report `degraded` (rate-limit client key unreliable) |
| `SENTRY_DSN` | empty | Empty disables Sentry. `SENTRY_TRACES_SAMPLE_RATE` defaults to 0.1 |
| `DEBUG` | `false` | Keep `false`. It also sets the log level (DEBUG when true, INFO otherwise) |

There is no log-level or log-format variable. Production logs are JSON automatically.

**Token lifetimes:**

| Variable | Default | Meaning |
|----------|---------|---------|
| `JWT_EXPIRATION_MINUTES` | 15 | Access token lifetime |
| `REFRESH_TOKEN_EXPIRATION_DAYS` | 7 | Refresh token lifetime. The token rotates on every refresh |
| `REFRESH_SESSION_MAX_DAYS` | same as `REFRESH_TOKEN_EXPIRATION_DAYS` | A sign-in without "Remember me" ends this many days after sign-in, however often it refreshes |
| `REFRESH_SESSION_MAX_DAYS_REMEMBER_ME` | 30 | The same limit with "Remember me" |

The JWT algorithm is fixed at HS256 in code; there is no `JWT_ALGORITHM` setting. Browsers receive tokens as HttpOnly cookies. A client that sends the header `X-Token-Response: bearer` can receive the access token in the response body instead.

**Production example (values are placeholders):**

```bash
ENV_MODE=production
API_HOST=0.0.0.0
API_PORT=8000
CORS_ORIGINS=https://paciolus.com
FRONTEND_URL=https://paciolus.com
JWT_SECRET_KEY=<64 hex characters>
CSRF_SECRET_KEY=<64 hex characters, different from JWT_SECRET_KEY>
AUDIT_CHAIN_SECRET_KEY=<64 hex characters, different from JWT_SECRET_KEY>
DATABASE_URL=postgresql://<role>:<password>@<neon-pooled-host>/<database>?sslmode=require
REDIS_URL=<Render Key Value internal URL>
RESEND_API_KEY=<Resend API key>
TRUSTED_PROXY_IPS=<proxy IPs or CIDRs; see docs/ops/ENVIRONMENT_VARIABLES.md>
SENTRY_DSN=<optional>
```

**Generate a secret** (run once per key; each key must be different):

```bash
python -c "import secrets; print(secrets.token_hex(32))"
```

### 3.2 Frontend Environment Variables

**Production (Vercel environment variables):**

```bash
# === API Configuration ===
NEXT_PUBLIC_API_URL=https://api.paciolus.com
# Rollback hostname: https://paciolus-api.onrender.com

# === Error tracking (optional) ===
NEXT_PUBLIC_SENTRY_DSN=https://xxx@sentry.io/xxx
```

**Note:** All variables prefixed with `NEXT_PUBLIC_` are exposed to the browser.

### 3.3 Secrets Management

| Environment | Storage Method | Access Control |
|-------------|----------------|----------------|
| **Local Dev** | `.env` files (gitignored) | Developer machine only |
| **Production** | Render (`paciolus-api` → Environment) and Vercel environment variables | Admin access only |

**Security practices:**
- Never commit `.env` files to Git
- Use different secrets per environment
- Limit access to production secrets
- Rotation dates, owners and the effect of rotating each secret are in `docs/runbooks/backup-restore.md` §6 (yearly review on November 1)

---

## 4. Frontend Deployment (Vercel)

### 4.1 Initial Setup

**Step 1: Connect Repository**

1. Go to [vercel.com](https://vercel.com) and sign in with GitHub
2. Click "Add New → Project"
3. Import your Paciolus repository
4. Configure:
   - **Framework Preset:** Next.js
   - **Root Directory:** `frontend`
   - **Build Command:** `npm run build` (default)
   - **Output Directory:** `.next` (default)
   - **Install Command:** `npm ci` (default)

**Step 2: Environment Variables**

In Vercel dashboard → Project Settings → Environment Variables:

```
NEXT_PUBLIC_API_URL = https://api.paciolus.com
```

**Step 3: Deploy**

Click "Deploy" → Vercel builds and deploys automatically.

**Deployment URL:** `https://paciolus.vercel.app` (auto-generated)

### 4.2 Custom Domain

**Add custom domain:**

1. Go to Project Settings → Domains
2. Add `paciolus.com` and `www.paciolus.com`
3. Configure DNS records as instructed by Vercel:
   - **A record:** `@` → `76.76.21.21`
   - **CNAME:** `www` → `cname.vercel-dns.com`
4. Wait for DNS propagation (5-60 minutes)
5. Vercel automatically provisions SSL certificate (Let's Encrypt)

**Update backend CORS:**

```bash
# backend/.env (production)
CORS_ORIGINS=https://paciolus.com,https://www.paciolus.com
```

### 4.3 Vercel Deployment Configuration

**`vercel.json` (optional, for advanced config):**

```json
{
  "buildCommand": "cd frontend && npm run build",
  "outputDirectory": "frontend/.next",
  "framework": "nextjs",
  "rewrites": [
    {
      "source": "/api/:path*",
      "destination": "https://api.paciolus.com/:path*"
    }
  ],
  "headers": [
    {
      "source": "/(.*)",
      "headers": [
        {
          "key": "X-Content-Type-Options",
          "value": "nosniff"
        },
        {
          "key": "X-Frame-Options",
          "value": "DENY"
        },
        {
          "key": "X-XSS-Protection",
          "value": "1; mode=block"
        }
      ]
    }
  ]
}
```

### 4.4 Continuous Deployment

**Automatic deploys:**
- Every push to `main` branch → Production deployment
- Every push to feature branches → Preview deployment

**Disable auto-deploy:**
Project Settings → Git → Uncheck "Production Branch: main"

---

## 5. Backend Deployment (Render)

### 5.1 Service Configuration

The production service is configured in the Render dashboard; the repository has no `render.yaml`. As of 2026-12-23 the live service `paciolus-api` is:

- **Runtime:** Docker, root directory `backend`, Dockerfile `backend/Dockerfile`
- **Branch:** `main`, auto-deploy on commit
- **Region:** Virginia (US East); **Plan:** Standard; **Instances:** 1
- **Port:** 8000. The image runs `alembic upgrade head`, then Gunicorn with `WEB_CONCURRENCY` Uvicorn workers (default 2)
- **Health check path:** `/health/live`
- **URLs:** `https://api.paciolus.com` (custom domain); `https://paciolus-api.onrender.com` (rollback hostname)

**Database:** Render does not host the database. Production uses Neon PostgreSQL. Follow `docs/runbooks/backup-restore.md` for point-in-time recovery, dump verification, isolated restoration and recovery drills.

**Redis:** Render Key Value `paciolus-ratelimit`. Use its internal URL as `REDIS_URL`.

**Environment variables:** set them in Render → `paciolus-api` → Environment. §3.1 lists what production requires.

### 5.2 Health Checks

Configure in Render dashboard → Settings → Health & Alerts:

```
Health Check Path: /health/live
```

Render pings the path regularly and restarts an instance that keeps failing it.
Use the **liveness** probe `/health/live` (static, no I/O), not `/health/ready`:
readiness checks the database and Redis, and a Redis blip must not put the
service into a restart loop. `/health/ready` is for external uptime monitors,
which must match the body (`"status":"healthy"`), not only the status code — it
answers `degraded` behind a 200 (Sprint 774). History: Sprint 897 (O-1) found the
live service had **no** health check path configured, so a hung worker was never
restarted. The path is now set to `/health/live` (confirmed 2026-12-23).

### 5.3 Auto-Scaling

Not in use. The service runs one instance (confirmed 2026-12-23).

---

## 6. Docker Deployment

### 6.1 Backend Dockerfile

**`backend/Dockerfile` (multi-stage build):**

```dockerfile
# === Stage 1: Builder ===
FROM python:3.15-slim AS builder

WORKDIR /app

# Install build dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements and install
COPY requirements.txt .
RUN pip install --no-cache-dir --user -r requirements.txt

# === Stage 2: Runtime ===
FROM python:3.15-slim

WORKDIR /app

# Copy installed packages from builder
COPY --from=builder /root/.local /root/.local

# Copy application code
COPY . .

# Create non-root user
RUN useradd -m -u 1000 appuser && chown -R appuser:appuser /app
USER appuser

# Add .local/bin to PATH
ENV PATH=/root/.local/bin:$PATH

# Expose port
EXPOSE 8000

# Health check
HEALTHCHECK --interval=30s --timeout=3s --start-period=10s --retries=3 \
  CMD python -c "import requests; requests.get('http://localhost:8000/health')"

# Run application
CMD ["gunicorn", "main:app", "--bind", "0.0.0.0:8000", "--workers", "4", "--worker-class", "uvicorn.workers.UvicornWorker", "--timeout", "120"]
```

**Build and run:**

```bash
# Build
docker build -t paciolus-backend:latest backend/

# Run locally
docker run -p 8000:8000 --env-file backend/.env paciolus-backend:latest

# Test
curl http://localhost:8000/health
```

### 6.2 Docker Compose (Local Development)

**`docker-compose.yml`:**

```yaml
version: '3.8'

services:
  backend:
    build:
      context: ./backend
      dockerfile: Dockerfile
    ports:
      - "8000:8000"
    environment:
      - API_HOST=0.0.0.0
      - API_PORT=8000
      - ENV_MODE=development
      - CORS_ORIGINS=http://localhost:3000
      - JWT_SECRET_KEY=dev-secret-change-me
      - DATABASE_URL=postgresql://postgres:postgres@db:5432/paciolus
    depends_on:
      - db
    volumes:
      - ./backend:/app  # Hot reload in dev

  db:
    image: postgres:15-alpine
    environment:
      - POSTGRES_USER=postgres
      - POSTGRES_PASSWORD=postgres
      - POSTGRES_DB=paciolus
    ports:
      - "5432:5432"
    volumes:
      - postgres_data:/var/lib/postgresql/data

  frontend:
    build:
      context: ./frontend
      dockerfile: Dockerfile
    ports:
      - "3000:3000"
    environment:
      - NEXT_PUBLIC_API_URL=http://localhost:8000
    volumes:
      - ./frontend:/app  # Hot reload in dev
      - /app/node_modules  # Persist node_modules
      - /app/.next  # Persist Next.js build cache

volumes:
  postgres_data:
```

**Usage:**

```bash
# Start all services
docker-compose up -d

# View logs
docker-compose logs -f backend

# Stop all services
docker-compose down

# Rebuild after code changes
docker-compose up --build
```

---

## 7. Database Configuration

### 7.1 Initial Schema Setup

**Automatic schema creation:**

SQLAlchemy creates tables automatically on first run:

```python
# backend/database.py
def init_db():
    Base.metadata.create_all(bind=engine)
```

**Manual schema creation (if needed):**

```bash
# Connect to database
psql $DATABASE_URL

# Verify tables were created
\dt

# Expected tables:
# - users
# - clients
# - activity_logs
# - diagnostic_summaries
```

### 7.2 Database Migrations (Alembic)

Alembic is installed and configured since Phase XXI (Sprint 181). The baseline migration
covers the full current schema.

```bash
# Create a new migration after model changes
cd backend
alembic revision --autogenerate -m "Add new field to users table"

# Apply all pending migrations
alembic upgrade head

# Check current migration state
alembic current

# Roll back one migration
alembic downgrade -1
```

**Note:** `init_db()` still calls `Base.metadata.create_all()` at startup for fresh
installs. For existing databases, use Alembic migrations to apply schema changes.

### 7.3 Connection Pooling

Implemented in Sprint 274. PostgreSQL connections use SQLAlchemy's QueuePool with
tunable parameters via environment variables. SQLite bypasses pooling automatically.

```python
# backend/database.py (actual implementation)
engine = create_engine(
    DATABASE_URL,
    pool_pre_ping=True,               # Verify connections before use
    pool_size=DB_POOL_SIZE,            # env: DB_POOL_SIZE, default 10
    max_overflow=DB_MAX_OVERFLOW,      # env: DB_MAX_OVERFLOW, default 20
    pool_recycle=DB_POOL_RECYCLE,      # env: DB_POOL_RECYCLE, default 3600
)
```

**Environment variables** (set in `.env` or container env):

| Variable | Default | Description |
|----------|---------|-------------|
| `DB_POOL_SIZE` | 10 | Max persistent connections per worker |
| `DB_MAX_OVERFLOW` | 20 | Burst connections above pool_size |
| `DB_POOL_RECYCLE` | 3600 | Recycle after N seconds (avoids stale TCP) |

---

## 8. Monitoring and Observability

### 8.1 Error Tracking (Sentry)

Implemented in Sprint 275. Both backend and frontend initialize Sentry only when
the DSN environment variable is set. Zero-Storage compliant: no PII, no request
bodies, no session replays.

**Backend** (`backend/main.py`):

- `sentry-sdk` (3.x; FastAPI is auto-instrumented without an extra) — auto-instruments FastAPI routes
- `SENTRY_DSN` env var (empty = disabled)
- `SENTRY_TRACES_SAMPLE_RATE` env var (default 0.1 = 10%)
- `send_default_pii=False`, `before_send` strips request bodies

**Frontend** (`frontend/sentry.client.config.ts`, `frontend/sentry.server.config.ts`):

- `@sentry/nextjs` — auto-instruments Next.js pages and API routes
- `NEXT_PUBLIC_SENTRY_DSN` env var (empty = disabled)
- `replaysSessionSampleRate: 0`, `replaysOnErrorSampleRate: 0`
- `next.config.js` conditionally wraps with `withSentryConfig` only when DSN set

### 8.2 Application Metrics

**Custom metrics to track:**

| Metric | Description | Alert Threshold |
|--------|-------------|-----------------|
| **API response time (p95)** | 95th percentile latency | >3 seconds |
| **Error rate** | 5XX errors / total requests | >5% |
| **Database connection pool usage** | Active connections / pool size | >80% |
| **Memory usage** | RAM consumption | >85% |
| **Failed login attempts** | Potential brute force | >100/minute |

### 8.3 Logging Strategy

**Log levels:**

| Level | Use Case | Example |
|-------|----------|---------|
| **DEBUG** | Development only | SQL queries, detailed traces |
| **INFO** | Normal operations | User login, file uploaded |
| **WARNING** | Recoverable errors | Slow query, deprecated API |
| **ERROR** | Application errors | Uncaught exceptions, API failures |
| **CRITICAL** | System failures | Database offline, Zero-Storage violation |

**Centralized logging (future):**
- Datadog Logs
- Logtail
- CloudWatch Logs

---

## 9. Backup and Recovery

### 9.1 Database Backup Strategy

Production uses Neon PostgreSQL. Follow `docs/runbooks/backup-restore.md` for point-in-time recovery, dump verification, isolated restoration and recovery drills.

In short, two independent mechanisms protect the database:

- **Neon point-in-time recovery.** The window depends on the Neon plan. Read it live with `python scripts/verify_backup_integrity.py --only neon_pitr_window`, not from any document.
- **A daily `pg_dump` in Cloudflare R2** (`paciolus-backups`). Each dump is custom format (`pg_dump --format=custom`) with a manifest that records its sha256, alembic revision, schema fingerprint and row counts. A backup exists only once its manifest exists.

Do not restore a dump with `psql`. Dumps are custom format and restore with `pg_restore` into an empty database, as the runbook describes.

### 9.2 Zero-Storage Advantage

**What needs backup:**
- ✅ User accounts (credentials)
- ✅ Client metadata
- ✅ Activity logs (aggregate summaries)
- ❌ **Trial balance data (never stored, no backup needed)**

**Recovery time:** see `docs/runbooks/backup-restore.md` §5. A Neon point-in-time restore takes minutes. Restoring from an R2 dump loses whatever was written after that dump (up to about 24 hours on the daily schedule).

---

## 10. Scaling Strategies

### 10.1 Horizontal Scaling (Backend)

**Stateless backend** enables easy horizontal scaling:

```
Before:                    After (scaled 1 → 3):
┌──────────────┐          ┌──────────────┐
│ Instance 1   │          │ Load Balancer│
│ 100 req/s    │          └───────┬──────┘
└──────────────┘                  │
                          ┌───────┴────────────┐
                          │                    │
                    ┌─────▼──────┐      ┌─────▼──────┐      ┌────────────┐
                    │Instance 1  │      │Instance 2  │      │Instance 3  │
                    │ 33 req/s   │      │ 33 req/s   │      │ 33 req/s   │
                    └────────────┘      └────────────┘      └────────────┘
```

**When to scale:**
- CPU >70% for >5 minutes
- API response time (p95) >2 seconds
- Queue depth >100 requests

### 10.2 Database Scaling

**Vertical scaling (current):**
- Increase the Neon compute size (RAM, CPU)

**Horizontal scaling (future):**
- Read replicas for analytical queries
- Connection pooling (PgBouncer)

### 10.3 Frontend Scaling

**Vercel automatic scaling:**
- Global CDN (automatic)
- Serverless functions auto-scale
- No manual configuration needed

---

## 11. Security Hardening

### 11.1 Production Security Checklist

**Backend:**
- [ ] `ENV_MODE=production` (disables debug endpoints)
- [ ] `DEBUG=false` (no stack traces in responses)
- [ ] CORS origins set to production domains only
- [ ] `JWT_SECRET_KEY`, `CSRF_SECRET_KEY` and `AUDIT_CHAIN_SECRET_KEY` set, each different (production refuses to start otherwise)
- [ ] Database password is strong (32+ characters)
- [ ] TLS 1.3 enforced (default on Render/Vercel)
- [ ] `user` in Docker container is non-root

**Frontend:**
- [ ] Environment variables use `NEXT_PUBLIC_` prefix
- [ ] No API keys or secrets in client-side code
- [ ] CSP headers configured (Content Security Policy)
- [ ] HSTS header enabled (Strict-Transport-Security)

---

## 12. Runbook: Common Operations

### 12.1 Deploy New Version

**Automatic (recommended):**

```bash
# 1. Merge PR to main branch
git checkout main
git merge feature/sprint-XX

# 2. Push to GitHub
git push origin main

# 3. Vercel and Render auto-deploy (2-5 minutes)
```

**Manual (emergency):**

```bash
# Vercel
vercel --prod

# Render (via dashboard)
# Dashboard → Manual Deploy → Deploy latest commit
```

### 12.2 Rollback Deployment

**Vercel:**
1. Dashboard → Deployments
2. Find previous working deployment
3. Click "..." → "Promote to Production"

**Render:**
1. Dashboard → Events
2. Find previous deployment
3. Click "Rollback"

### 12.3 Restart Backend

**Render:**
1. Dashboard → Manual Deploy → "Clear build cache & deploy"
2. Or: Settings → "Suspend" then "Resume"

### 12.4 View Logs

**Backend logs (Render):**

```bash
# Via CLI
render logs --service paciolus-api --tail

# Via dashboard
Dashboard → Logs (real-time stream)
```

**Frontend logs (Vercel):**

```bash
# Via CLI
vercel logs paciolus.vercel.app

# Via dashboard
Dashboard → Runtime Logs
```

### 12.5 Database Maintenance

**Vacuum (optimize storage):**

```bash
psql $DATABASE_URL -c "VACUUM ANALYZE;"
```

**Check database size:**

```bash
psql $DATABASE_URL -c "SELECT pg_size_pretty(pg_database_size('paciolus'));"
```

---

## 13. Disaster Recovery

### 13.1 Failure Scenarios

| Scenario | Impact | Recovery Time | Recovery Procedure |
|----------|--------|---------------|-------------------|
| **Vercel outage** | Frontend down | 0s (auto-failover to edge) | Wait for Vercel recovery |
| **Backend instance crash** | API unavailable | 30s | Auto-restart via health check |
| **Database outage** | All services degraded | Depends on Neon | Neon recovers its own service; watch `/health/ready` |
| **Data damaged or deleted** | Wrong or missing records | Minutes | Neon point-in-time restore (runbook §5.A) |
| **Neon project or account lost** | All stored data unavailable | Not measured; up to ~24 h of data lost | Restore the newest R2 dump into a new database (runbook §5.B) |
| **Zero-Storage violation** | **CRITICAL** | 1 hour | Delete data, external audit |

### 13.2 Recovery Procedures

**Database restore:** Production uses Neon PostgreSQL. Follow `docs/runbooks/backup-restore.md` for point-in-time recovery, dump verification, isolated restoration and recovery drills.

**Complete infrastructure rebuild:**

1. Restore the database as the runbook describes (§5.B if the Neon project is gone).
2. Set `DATABASE_URL` and the other §3.1 variables on Render → `paciolus-api` → Environment, then deploy.
3. Confirm the live Render deploy SHA matches `main` (`scripts/latest_live_deploy_sha.py`).
4. Re-deploy the frontend from the Vercel dashboard if needed.
5. If the public API hostname changed, update DNS and re-register the Stripe webhook (§17.4).
6. Check the backend: `curl https://api.paciolus.com/health/ready` and confirm the body says `healthy`. Then sign in and open an engagement.

---

## 14. Cost Optimization

### 14.1 Current Monthly Costs (Estimated)

| Service | Tier | Cost |
|---------|------|------|
| **Vercel** | Pro | $20/month (team) |
| **Render** | Starter (backend) | $7/month |
| **Render** | Starter (database) | $7/month |
| **Domain** | .com TLD | $12/year (~$1/month) |
| **Sentry** | Developer | Free (up to 5K errors/month) |
| **Total** | | **~$35/month** |

### 14.2 Cost Scaling

**At 1,000 users:**
- Backend: Render Standard ($50/month) for more CPU
- Database: Render Standard ($50/month) for larger storage
- **Total:** ~$120/month

**At 10,000 users:**
- Backend: 2-3 instances (Render Pro, ~$200/month)
- Database: PostgreSQL Pro ($200/month)
- Monitoring: Sentry Team ($29/month)
- **Total:** ~$430/month

---

## 15. Post-Deployment Checklist

### 15.1 Functional Verification

- [ ] Frontend loads: `https://paciolus.com`
- [ ] User can register: `https://paciolus.com/register`
- [ ] User can log in: `https://paciolus.com/login`
- [ ] Trial balance upload works
- [ ] PDF export generates
- [ ] Excel export generates
- [ ] Activity history displays
- [ ] Client management works (create, edit, delete)

### 15.2 Security Verification

- [ ] HTTPS enforced (no HTTP access)
- [ ] JWT token required for protected endpoints
- [ ] CORS policy restricts origins
- [ ] Password requirements enforced
- [ ] No sensitive data in logs
- [ ] Zero-Storage compliance verified (no files on disk)

### 15.3 Performance Verification

- [ ] Home page loads in \u003c2 seconds
- [ ] API health check responds in \u003c200ms: `GET /health`
- [ ] Trial balance analysis completes in \u003c5 seconds (10K rows)
- [ ] No memory leaks (monitor for 24 hours)

---

## 16. Troubleshooting

### 16.1 Common Issues

**Issue: CORS errors in browser**

```
Access to fetch at 'https://api.paciolus.com/audit/trial-balance' from origin
'https://paciolus.com' has been blocked by CORS policy
```

**Solution:**
1. Check `CORS_ORIGINS` in backend `.env`
2. Ensure it includes `https://paciolus.com` (no trailing slash)
3. Restart backend service

---

**Issue: JWT token invalid**

```
401 Unauthorized: Could not validate credentials
```

**Solution:**
1. Check `JWT_SECRET_KEY` is the same across all backend instances. Changing it invalidates outstanding access tokens
2. Access tokens last 15 minutes by default (`JWT_EXPIRATION_MINUTES`). The browser renews them with the refresh cookie (7 days by default, `REFRESH_TOKEN_EXPIRATION_DAYS`), so a 401 after a long idle period is expected
3. Sign out and sign in again. Tokens are HttpOnly cookies, so clearing browser storage does not remove them; clear the site's cookies instead

---

**Issue: Database connection failed**

```
sqlalchemy.exc.OperationalError: could not connect to server
```

**Solution:**
1. Verify `DATABASE_URL` is correct
2. Check the database is running (Neon Console) and the URL includes `sslmode=require`
3. Verify network allows connection (firewall rules)
4. Check connection pool isn't exhausted

---

**Appendix A: Environment Variable Reference**

See Section 3 for complete list.

---

**Appendix B: Docker Commands**

```bash
# Build
docker build -t paciolus-backend backend/
docker build -t paciolus-frontend frontend/

# Run
docker run -p 8000:8000 --env-file backend/.env paciolus-backend
docker run -p 3000:3000 --env-file frontend/.env.local paciolus-frontend

# Debug
docker exec -it <container-id> /bin/bash
docker logs <container-id>

# Clean up
docker system prune -a  # Remove unused images
```

---

## 17. Disaster Recovery Documents and Drills

### 17.1 Documentation Locations

| Document | Location | Purpose |
|----------|----------|---------|
| DR Runbook | `docs/04-compliance/BUSINESS_CONTINUITY_DISASTER_RECOVERY.md` | Full recovery procedures, RTO/RPO targets, dependency map |
| Environment Variable Inventory | `docs/ops/ENVIRONMENT_VARIABLES.md` | All env vars with classification, storage, and rotation owners |
| Semi-Annual DR Test Template | `docs/08-internal/dr-test-2026-Q1.md` | Structured test report for manual restore tests |

### 17.2 Automated DR Validation

Production uses Neon PostgreSQL. Follow `docs/runbooks/backup-restore.md` for point-in-time recovery, dump verification, isolated restoration and recovery drills. Its §1 lists the schedules; in short:

| Workflow | When | What it checks |
|----------|------|----------------|
| `backup-pg-dump.yml` | Daily | Takes the `pg_dump` to Cloudflare R2, writes its manifest, applies retention |
| `backup-integrity-check.yml` | Mondays 06:00 UTC | Newest dump is complete, under 26 h old and matches its manifest sha256; Neon's live PITR window meets the floor |
| `dr-test-monthly.yml` | 1st of the month 06:00 UTC | The integrity checks plus `backup-restore-drill.yml`: restores a dump into an isolated Postgres container and compares tables, row counts, schema fingerprint and alembic revision with the manifest |
| `neon-pitr-drill.yml` | 2nd of the month 06:00 UTC | Branches production at a past backup's snapshot time and compares it with that backup's manifest, then deletes the branch |

A failed check opens or updates a GitHub issue labeled `dr-failure`.

### 17.3 RPO

Data written after the newest R2 dump is not in that dump, so restoring from R2 can lose up to about 24 hours. A Neon point-in-time restore can go to any moment inside Neon's retention window. Read the current window live (§9.1); do not rely on a figure in a document.

### 17.4 Stripe Webhook Re-Registration

Any recovery that changes the public backend endpoint URL requires:

1. Webhook re-registration in Stripe Dashboard (Developers → Webhooks → Add endpoint).
2. Rotation of `STRIPE_WEBHOOK_SECRET` with the new signing secret from Stripe.
3. Verification via Stripe test event before DNS cutover.

Failure to re-register the webhook will cause all Stripe-initiated events
(subscription changes, payment confirmations, invoice updates) to fail silently.
See `BUSINESS_CONTINUITY_DISASTER_RECOVERY.md` §5.6 Step 6 for the full procedure.

### 17.5 Required GitHub Actions Secrets for DR

The backup and DR workflows use `NEON_BACKUP_DATABASE_URL`, `NEON_API_KEY`, `NEON_PROJECT_ID` and the four `R2_BACKUPS_*` secrets. `docs/runbooks/backup-restore.md` §1 shows which workflow uses which, and §6 records each secret's scope, issuer and expiry.

---

## 18. Dependency Compliance Gate

### 18.1 Overview

The `dependency-compliance` workflow (`.github/workflows/dependency-compliance.yml`) enforces two automated gates on every PR, push to `main`, and on a weekly schedule (Monday 07:00 UTC):

1. **CVE Audit** — `pip-audit` (Python) and `npm audit` (Node) fail the build if any HIGH or CRITICAL vulnerability is found in production dependencies.
2. **License Policy Check** — `scripts/check_license_policy.py` compares the full license inventory of both ecosystems against the policy file and fails if any prohibited license is detected.

### 18.2 What It Enforces

| Check | Tool | Threshold |
|-------|------|-----------|
| Python CVEs | `pip-audit --severity high` | HIGH or CRITICAL → fail |
| Node CVEs | `npm audit --omit=dev --audit-level=high` | HIGH or CRITICAL → fail |
| Python licenses | `pip-licenses` → policy check | Prohibited license → fail |
| Node licenses | `license-checker` → policy check | Prohibited license → fail |

### 18.3 Policy File

**Location:** `docs/compliance/LICENSE_POLICY.json`

The policy file defines:
- **`prohibited`** — Licenses that automatically fail the build (AGPL, GPL variants).
- **`manual_review_required`** — Licenses that should be reviewed but do not block CI (LGPL, MPL, EUPL, CC-BY-SA).
- **`allowlist`** — Dependencies that have been flagged by automated checks but manually reviewed and approved. Each entry requires a justification, reviewer name, and review date.

### 18.4 Allowlist Process

When a dependency is flagged by the license policy check:

1. Investigate the flagged license — confirm it is accurate (some packages report dual licenses or incorrect SPDX identifiers).
2. If the dependency can be upgraded or replaced with a permissively-licensed alternative, do so.
3. If the dependency must be kept, add a reviewed entry to the `allowlist` array in `LICENSE_POLICY.json`:
   ```json
   {
     "package": "package-name",
     "license": "LICENSE-SPDX",
     "justification": "Reason this is acceptable — e.g., commercial exception, linking exception",
     "reviewed_by": "Reviewer Name",
     "reviewed_date": "YYYY-MM-DD"
   }
   ```
4. The allowlist entry and its justification are committed to version control and visible in PR review.

### 18.5 Weekly Advisory Scan

The scheduled weekly run (`cron: '0 7 * * 1'`) catches newly published CVEs between PRs. If a new advisory is published for a dependency already in `main`, the weekly run will fail and surface the issue without waiting for a new PR.

### 18.6 License Inventory Artifacts

Each CI run uploads two artifacts (retained 30 days):
- `python-licenses` — Full JSON inventory from `pip-licenses`
- `node-licenses` — Full JSON inventory from `license-checker`

These serve as point-in-time license audit records.

### 18.7 Required Status Check (Manual Post-Deployment Step)

> **Action required:** After merging the `dependency-compliance` workflow, enable it as a **required status check** on the `main` branch in GitHub repository settings (Settings → Branches → Branch protection rules → Require status checks → add `Python CVE & License Audit`, `Node CVE & License Audit`, and `License Policy Check`).

This is a GitHub repository settings change and cannot be automated via CI configuration.

---

**Document Version History:**

| Version | Date | Author | Changes |
|---------|------|--------|---------|
| 1.3 | 2026-12-23 | Engineering | Neon replaces Render-hosted database setup and restore steps (pointer to `docs/runbooks/backup-restore.md`); §3.1 matches backend startup validation; token lifetimes corrected; DR workflows and secrets corrected; DigitalOcean section removed and sections renumbered (old §7–§19 are now §6–§18) |
| 1.2 | 2026-03-20 | Engineering | Added §18 Disaster Recovery governance section (AUDIT-10); renumbered §18→§19 Dependency Compliance Gate |
| 1.1 | 2026-03-20 | Engineering | Added §19 Dependency Compliance Gate (AUDIT-09) |
| 1.0 | 2026-02-04 | CTO | Initial publication, migrated from DEPLOYMENT.md |

---

*Paciolus — Zero-Storage Trial Balance Diagnostic Intelligence*
