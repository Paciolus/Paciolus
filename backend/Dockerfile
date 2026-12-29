# =============================================================================
# Paciolus Backend Dockerfile
# Sprint 150: Multi-stage hardening
# =============================================================================
# Uploaded files are processed in memory. What the database stores is described
# in docs/04-compliance/DATA_HANDLING_ARCHITECTURE.md.
# =============================================================================

# -----------------------------------------------------------------------------
# Stage 1: Builder — install compiled dependencies (gcc required)
# -----------------------------------------------------------------------------
# pinned 2026-12-28 (Sprint 1138: 3.12 -> 3.15; a minor bump also changes the site-packages COPY below)
FROM public.ecr.aws/docker/library/python:3.15-slim-bookworm@sha256:d774b04182cb28e408cc2857045ca7de23fcd4e813e901ea7c7038c0f43c8017 AS builder

ENV PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt .

# Install to isolated prefix — avoids copying pip/setuptools/wheel to production (~20MB savings)
# No fallback here: a failed install must fail the build.
RUN pip install --no-cache-dir --prefix=/install -r requirements.txt

# -----------------------------------------------------------------------------
# Stage 2: Production — clean image, no compiler toolchain
# -----------------------------------------------------------------------------
# pinned 2026-12-28 (Sprint 1138: 3.12 -> 3.15; a minor bump also changes the site-packages COPY below)
FROM public.ecr.aws/docker/library/python:3.15-slim-bookworm@sha256:d774b04182cb28e408cc2857045ca7de23fcd4e813e901ea7c7038c0f43c8017 AS production

# MALLOC_ARENA_MAX=2 (Sprint 978): stop glibc giving every thread its own heap arena, so memory
# freed after a large parse can be returned instead of held per arena. A Render env var overrides it.
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONFAULTHANDLER=1 \
    MALLOC_ARENA_MAX=2

WORKDIR /app

# Copy only application dependencies from builder (no gcc, pip, setuptools)
COPY --from=builder /install/lib/python3.15/site-packages /usr/local/lib/python3.15/site-packages
COPY --from=builder /install/bin/gunicorn /usr/local/bin/gunicorn
COPY --from=builder /install/bin/uvicorn /usr/local/bin/uvicorn
COPY --from=builder /install/bin/alembic /usr/local/bin/alembic

# Create non-root user for security
RUN groupadd --gid 1000 paciolus \
    && useradd --uid 1000 --gid paciolus --shell /bin/bash --create-home paciolus

# Copy application code
COPY --chown=paciolus:paciolus . .

# Ensure /app/data exists with correct ownership before USER switch.
# Docker named-volume initialization inherits ownership from the image layer.
RUN mkdir -p /app/data && chown paciolus:paciolus /app/data

# Switch to non-root user
USER paciolus

# Expose port
EXPOSE 8000

# Health check — Python-native probe (no external tool dependency)
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/health/live')" || exit 1

# Production command: run Alembic migrations (once, before workers) then start Gunicorn.
# Alembic runs exactly once per deploy — eliminates multi-worker migration races.
#
# SPRINT 797 — `alembic upgrade head` now runs on an empty database too.
#
# This branch used to be `stamp head` when no `alembic_version` table existed,
# on the reasoning that a brand-new database is already at head because
# `init_db()`'s `create_all()` builds it from `Base.metadata`. That was wrong
# in two compounding ways:
#
#   1. `create_all()` only sees the model modules that have been imported, and
#      `init_db()` imported 11 of 15. A fresh environment got 27 of 29 tables.
#   2. `stamp head` then marked all 45 migrations applied without running
#      them, so the two missing tables — `admin_audit_logs` and
#      `dunning_episodes` — could never be created by any later deploy.
#
# A new region, a fresh staging environment or a DR rebuild into an empty
# database therefore booted healthy and 500'd the first time an admin action
# was logged or a payment failed. Both causes are fixed (model_registry, and
# migration c9e4a1b73f20 for the four tables the chain never created), and
# with the chain complete, running it is strictly better than asserting it has
# already been run: it exercises the documented build path instead of leaving
# it permanently untested.
#
# Production is unaffected — it has an `alembic_version` table and has always
# taken the `upgrade head` branch.
#
# Tuning parameters (all configurable via environment variables):
#   WEB_CONCURRENCY:          Worker count. Default 2 (Sprint 897, O-2): Render Standard is
#                             2 GB / 1 CPU shared by ALL workers, and one 100 MB upload parse
#                             can take several hundred MB. 4 workers could OOM the container.
#   GUNICORN_TIMEOUT:         Heartbeat timeout: a worker whose event loop sends no heartbeat
#                             for this long is killed. Default 120s
#   GUNICORN_GRACEFUL_TIMEOUT: Time in-flight requests get to finish when a worker is recycled
#                             or shut down. Default 180s (Sprint 1047): above the longest
#                             analysis the row limits allow, with a margin for a slower CPU.
#   GUNICORN_KEEP_ALIVE:      Keep-alive for reverse proxy compatibility. Default 5s
#   GUNICORN_MAX_REQUESTS:    Worker recycling to prevent memory leaks (Pandas). Default 10000
#                             (+ up to 1000 jitter; Sprint 1047): health checks count, so at
#                             one check every 5 s across 2 workers they alone recycle a worker
#                             about once a day, not about every 3 hours as at 1000.
#   Worker class: shared.gunicorn_worker.PaciolusUvicornWorker keeps the heartbeat going while a
#   recycled worker finishes its in-flight request and honours GUNICORN_GRACEFUL_TIMEOUT.
#   See docs/ops/ENVIRONMENT_VARIABLES.md.
CMD ["sh", "-c", \
    "python -c \"\
from config import DATABASE_URL; \
from sqlalchemy import create_engine, inspect; \
e = create_engine(DATABASE_URL); \
has_version = 'alembic_version' in inspect(e).get_table_names(); \
e.dispose(); \
print('alembic_version exists:', has_version); \
import subprocess, sys; \
print('Running: alembic upgrade head'); \
sys.exit(subprocess.call(['alembic', 'upgrade', 'head']))\" && \
     gunicorn main:app \
     --bind 0.0.0.0:8000 \
     --workers ${WEB_CONCURRENCY:-2} \
     --worker-class shared.gunicorn_worker.PaciolusUvicornWorker \
     --timeout ${GUNICORN_TIMEOUT:-120} \
     --graceful-timeout ${GUNICORN_GRACEFUL_TIMEOUT:-180} \
     --keep-alive ${GUNICORN_KEEP_ALIVE:-5} \
     --max-requests ${GUNICORN_MAX_REQUESTS:-10000} \
     --max-requests-jitter 1000 \
     --error-logfile - \
     --capture-output"]
