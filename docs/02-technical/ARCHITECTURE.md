# System Architecture

**Document Classification:** Internal (Technical Teams)
**Version:** 4.1
**Last Updated:** December 23, 2026
**Owner:** Chief Technology Officer
**Review Cycle:** Quarterly

---

## Executive Summary

Paciolus is a cloud-hosted audit intelligence platform with an 18-tool diagnostic suite (`backend/tools_registry.py`). Uploaded files are processed in memory and not kept after analysis; it saves the account, client list, analysis summaries and anything entered in an engagement. This document provides a comprehensive technical overview of the system design, technology stack, and architectural patterns.

**Current Version:** 2.1.0 (Phase LXIX Complete)

**Key Architectural Decisions:**
- ✅ **Uploads not kept** — uploaded files are processed in memory and not kept after analysis; summaries and engagement entries are saved (`docs/04-compliance/DATA_HANDLING_ARCHITECTURE.md`)
- ✅ **Serverless Frontend** — Next.js on Vercel CDN for global performance
- ✅ **API** — FastAPI with JWT access tokens in HttpOnly cookies; sign-ins are tracked as refresh-token rows in the database
- ✅ **Multi-Tenant Database** — PostgreSQL; tenant isolation is enforced in application code (each query is scoped to the user or firm)
- ✅ **Streaming Processing** — Handles large files (50K+ rows) via chunked processing

**Target Audience:** Engineering teams, technical leadership, DevOps, security auditors

---

## Navigation Model

Paciolus uses a Workspace-centric navigation model.

**Workspaces** are the primary organizational unit. Each Workspace represents a discrete
client engagement and is the container within which all 18 diagnostic tools are executed.

**Dashboard** is a summary view only. It surfaces active Workspace status, recent activity,
and account-level metrics. It does not represent a separate product area.

The term "Diagnostic Workspace" is retired. Use "Workspace" throughout.

---

## Table of Contents

1. [System Overview](#1-system-overview)
2. [Technology Stack](#2-technology-stack)
3. [Frontend Architecture](#3-frontend-architecture)
4. [Backend Architecture](#4-backend-architecture)
5. [Data Architecture](#5-data-architecture)
6. [Security Architecture](#6-security-architecture)
7. [Deployment Architecture](#7-deployment-architecture)
8. [Scalability and Performance](#8-scalability-and-performance)
9. [Development Workflow](#9-development-workflow)
10. [Future Architecture](#10-future-architecture)

---

## 1. System Overview

### 1.1 High-Level Architecture

```
┌───────────────────────────────────────────────────────────────┐
│                         USER'S BROWSER                         │
│                                                                │
│  ┌──────────────────────────────────────────────────────────┐ │
│  │ Next.js Frontend (React 19, TypeScript)                  │ │
│  │ - Static pages (marketing, login, register)              │ │
│  │ - Client-side state (React Context, hooks)               │ │
│  │ - Auth tokens in HttpOnly cookies (not readable by JS)   │ │
│  └───────────────────────┬──────────────────────────────────┘ │
└────────────────────────────┼─────────────────────────────────┘
                             │ HTTPS (TLS 1.3)
                             │
        ┌────────────────────┴────────────────────┐
        │                                         │
        ▼                                         ▼
┌───────────────────┐                    ┌──────────────────┐
│  Vercel CDN       │                    │  FastAPI Backend │
│  (Global Edge)    │                    │  (Python 3.15)   │
│                   │                    │                  │
│  - Static assets  │                    │  - REST API      │
│  - Next.js SSG    │                    │  - JWT auth      │
│  - DDoS protection│                    │  - Trial balance │
│                   │                    │    processing    │
└───────────────────┘                    └────────┬─────────┘
                                                  │
                                    ┌─────────────┴──────────────┐
                                    │                            │
                                    ▼                            ▼
                            ┌──────────────┐          ┌─────────────────┐
                            │ PostgreSQL   │          │ In-Memory       │
                            │ (Metadata)   │          │ Processing      │
                            │              │          │                 │
                            │ - Users      │          │ - BytesIO       │
                            │ - Clients    │          │ - pandas        │
                            │ - Activity   │          │ - NumPy         │
                            │   logs       │          │ - Audit engine  │
                            └──────────────┘          └─────────────────┘
```

**Key Characteristics:**
- **3-tier architecture**: Frontend (Next.js) → API (FastAPI) → Database (PostgreSQL)
- **Sign-in sessions**: short-lived JWT access token plus a refresh token; each refresh token is a row in the database (see 4.4)
- **Upload processing**: uploaded files are processed in memory and not kept after analysis; summaries and engagement entries are saved

### 1.2 Design Principles

| Principle | Implementation | Benefit |
|-----------|---------------|---------|
| **Uploads not kept** | Uploaded files processed in memory and not kept after analysis; summaries and engagement entries saved | Security, privacy |
| **Short-lived tokens** | 15-minute JWT access token; refresh tokens stored as database rows so a sign-in can be revoked | Instances share no in-process session state |
| **API-First** | Backend as REST API, frontend as consumer | Flexibility, future mobile apps |
| **Multi-Tenant** | Isolation enforced in application code: routes scope queries by user or firm (`backend/shared/client_access.py`); no database row-level security | Security, SaaS-ready |
| **Immutable Infrastructure** | Docker containers, no manual server config | Reliability, reproducibility |

---

## 2. Technology Stack

### 2.1 Frontend Stack

| Technology | Version | Purpose | License |
|------------|---------|---------|---------|
| **Next.js** | 16.1.7 (Turbopack) | React framework, SSG/SSR | MIT |
| **React** | 19.x | UI library | MIT |
| **TypeScript** | 6.x (`frontend/package.json`) | Type safety | Apache 2.0 |
| **Tailwind CSS** | 4.2.x | Utility-first CSS | MIT |
| **framer-motion** | 12.x | Animations | MIT |
| **Lucide React** | (icons) | Icon library | ISC |

**Build tools:**
- **Turbopack** (Next.js 16) for fast builds
- **ESLint** for linting
- **Prettier** for code formatting

### 2.2 Backend Stack

| Technology | Version | Purpose | License |
|------------|---------|---------|---------|
| **FastAPI** | 0.135+ | Web framework | MIT |
| **Python** | 3.15 | Language | PSF |
| **pandas** | 2.x | Data processing | BSD |
| **NumPy** | 1.x | Numerical computing | BSD |
| **SQLAlchemy** | 2.x | ORM | MIT |
| **PyJWT** | 2.x | JWT handling | MIT |
| **bcrypt** | 5.0+ | Password hashing | Apache 2.0 |
| **Gunicorn** | 21.x | WSGI server | MIT |
| **Uvicorn** | 0.27+ | ASGI server | BSD |
| **ReportLab** | 4.x | PDF generation | BSD |
| **openpyxl** | 3.x | Excel generation | MIT |

**Development tools:**
- **pytest** for testing
- **Black** for code formatting
- **mypy** for type checking

### 2.3 Infrastructure Stack

| Component | Provider | Purpose |
|-----------|----------|---------|
| **Frontend Hosting** | Vercel | Next.js deployment, CDN |
| **Backend Hosting** | Render (`https://api.paciolus.com`) | FastAPI deployment |
| **Database** | Neon PostgreSQL | Accounts, clients, summaries, engagement records |
| **Cache / rate limits** | Render Key Value (Redis) | Rate limiting, shared counters |
| **DNS** | Vercel / Cloudflare | Domain management |
| **Monitoring** | Sentry | Error tracking |
| **Analytics** | None | No analytics provider is connected. |

---

## 3. Frontend Architecture

### 3.1 Next.js Application Structure

```
frontend/
├── src/
│   ├── app/                    # Next.js App Router (22 routes)
│   │   ├── page.tsx            # Platform homepage (18-tool showcase)
│   │   ├── login/page.tsx      # Login page
│   │   ├── register/page.tsx   # Registration
│   │   ├── portfolio/page.tsx  # Client portfolio
│   │   ├── history/page.tsx    # Activity history
│   │   ├── settings/           # Settings (general + practice + profile)
│   │   ├── tools/              # 18 audit tools + side-cars; canonical list in backend/tools_registry.py
│   │   │   ├── trial-balance/  # TB Diagnostics + Financial Statements
│   │   │   ├── multi-period/   # Multi-Period Comparison
│   │   │   ├── bank-rec/       # Bank Reconciliation
│   │   │   ├── three-way-match/ # Three-Way Match
│   │   │   ├── journal-entry-testing/ # JE Testing
│   │   │   ├── ap-testing/     # AP Payment Testing
│   │   │   ├── revenue-testing/ # Revenue Testing
│   │   │   ├── ar-aging/       # AR Aging
│   │   │   ├── payroll-testing/ # Payroll Testing
│   │   │   ├── fixed-assets/   # Fixed Assets
│   │   │   ├── inventory-testing/ # Inventory Testing
│   │   │   ├── statistical-sampling/ # Statistical Sampling (ISA 530)
│   │   │   ├── sod/            # Segregation of Duties
│   │   │   ├── intercompany/   # Intercompany Elimination
│   │   │   ├── w2-reconciliation/ # W-2 / W-3 Reconciliation
│   │   │   ├── form-1099/      # 1099 Vendor Threshold Review
│   │   │   ├── book-to-tax/    # Book-to-Tax Reconciliation
│   │   │   ├── cash-flow-projector/ # Cash Flow Projector
│   │   │   ├── multi-currency/ # Multi-Currency Conversion (side-car, not one of the 18)
│   │   │   ├── composite-risk/ # Composite Risk Scoring (ISA 315 workflow)
│   │   │   ├── account-risk-heatmap/ # Account Risk Heatmap
│   │   │   ├── depreciation/   # Depreciation schedules
│   │   │   └── loan-amortization/ # Loan Amortization
│   │   ├── verify-email/       # Email verification
│   │   └── layout.tsx          # Root layout (global providers)
│   │
│   ├── components/             # React components
│   │   ├── auth/               # Authentication (ProfileDropdown, etc.)
│   │   ├── workspace/          # Workspace (WorkspaceHeader, etc.)
│   │   ├── marketing/          # Marketing (FeaturePillars, etc.)
│   │   ├── risk/               # Risk dashboard (AnomalyCard, etc.)
│   │   ├── mapping/            # Column mapping modal
│   │   ├── workbook/           # Workbook inspector
│   │   ├── financialStatements/ # Balance Sheet + Income Statement
│   │   ├── apTesting/          # AP score, test grid, flagged table
│   │   ├── bankRec/            # Match table, summary cards, bridge
│   │   └── ...
│   │
│   ├── contexts/               # React Context providers
│   │   ├── AuthContext.tsx     # Authentication state
│   │   └── MappingContext.tsx  # Column mapping state
│   │
│   ├── hooks/                  # Custom React hooks
│   │   ├── useClients.ts       # Client management API
│   │   ├── useSettings.ts      # User settings API
│   │   ├── useAPTesting.ts     # AP Testing API
│   │   ├── useBankReconciliation.ts # Bank Rec API
│   │   └── ...
│   │
│   ├── types/                  # TypeScript type definitions
│   │   ├── auth.ts
│   │   ├── client.ts
│   │   ├── audit.ts
│   │   ├── mapping.ts
│   │   ├── apTesting.ts
│   │   ├── bankRec.ts
│   │   ├── settings.ts
│   │   └── ...
│   │
│   └── lib/                    # Utility functions
│       └── api.ts              # API client utilities
│
├── public/                     # Static assets
│   ├── PaciolusLogo_DarkBG.png
│   └── ...
│
└── package.json
```

### 3.2 State Management

**React Context API** for global state:

```typescript
// AuthContext: User authentication state
const AuthContext = createContext<AuthContextType>({
  user: null,
  isAuthenticated: false,
  isLoading: true,
  login: async () => {},
  logout: () => {},
  token: null,
});

// MappingContext: Column mapping preferences (session storage)
const MappingContext = createContext<MappingContextType>({
  savedMappings: {},
  saveMappingSet: () => {},
  clearMappingSet: () => {},
});
```

**Component-level state** (useState, useReducer) for local UI state.

**No global state management library** (Redux, Zustand) — unnecessary overhead for this application size.

### 3.3 Routing

**Next.js App Router** (file-based routing):

| Route | Component | Auth Required | Description |
|-------|-----------|---------------|-------------|
| `/` | `page.tsx` | No | Platform homepage (18-tool showcase) |
| `/login` | `login/page.tsx` | No | Login page |
| `/register` | `register/page.tsx` | No | Registration |
| `/verify-email` | `verify-email/page.tsx` | No | Email verification |
| `/cancel-email-change` | `cancel-email-change/page.tsx` | No | Cancels a pending email change, from the link sent to the current address |
| `/portfolio` | `portfolio/page.tsx` | Yes | Client management |
| `/history` | `history/page.tsx` | Yes | Activity history |
| `/settings` | `settings/page.tsx` | Yes | User preferences |
| `/settings/practice` | `settings/practice/page.tsx` | Yes | Practice settings + thresholds |
| `/settings/profile` | `settings/profile/page.tsx` | Yes | User profile |
| `/tools/trial-balance` | `tools/trial-balance/page.tsx` | Verified | TB Diagnostics + Financial Statements |
| `/tools/multi-period` | `tools/multi-period/page.tsx` | Verified | Multi-Period Comparison |
| `/tools/bank-rec` | `tools/bank-rec/page.tsx` | Verified | Bank Reconciliation |
| `/tools/three-way-match` | `tools/three-way-match/page.tsx` | Verified | Three-Way Match |
| `/tools/journal-entry-testing` | `tools/journal-entry-testing/page.tsx` | Verified | JE Testing |
| `/tools/ap-testing` | `tools/ap-testing/page.tsx` | Verified | AP Payment Testing |
| `/tools/revenue-testing` | `tools/revenue-testing/page.tsx` | Verified | Revenue Testing |
| `/tools/ar-aging` | `tools/ar-aging/page.tsx` | Verified | AR Aging |
| `/tools/payroll-testing` | `tools/payroll-testing/page.tsx` | Verified | Payroll Testing |
| `/tools/fixed-assets` | `tools/fixed-assets/page.tsx` | Verified | Fixed Assets |
| `/tools/inventory-testing` | `tools/inventory-testing/page.tsx` | Verified | Inventory Testing |
| `/tools/statistical-sampling` | `tools/statistical-sampling/page.tsx` | Verified | Statistical Sampling (ISA 530) |
| `/tools/sod` | `tools/sod/page.tsx` | Verified | Segregation of Duties |
| `/tools/intercompany` | `tools/intercompany/page.tsx` | Verified | Intercompany Elimination |
| `/tools/w2-reconciliation` | `tools/w2-reconciliation/page.tsx` | Verified | W-2 / W-3 Reconciliation |
| `/tools/form-1099` | `tools/form-1099/page.tsx` | Verified | 1099 Vendor Threshold Review |
| `/tools/book-to-tax` | `tools/book-to-tax/page.tsx` | Verified | Book-to-Tax Reconciliation |
| `/tools/cash-flow-projector` | `tools/cash-flow-projector/page.tsx` | Verified | Cash Flow Projector |
| `/tools/multi-currency` | `tools/multi-currency/page.tsx` | Verified | Multi-Currency Conversion (side-car) |
| `/tools/composite-risk` | `tools/composite-risk/page.tsx` | Verified | Composite Risk Scoring (ISA 315) |
| `/tools/account-risk-heatmap` | `tools/account-risk-heatmap/page.tsx` | Verified | Account Risk Heatmap |
| `/tools/depreciation` | `tools/depreciation/page.tsx` | Verified | Depreciation schedules |
| `/tools/loan-amortization` | `tools/loan-amortization/page.tsx` | Verified | Loan Amortization |

**Protected routes** use `AuthContext` to redirect unauthenticated users to `/login`.
**Verified routes** require email-verified users (3-state: guest → sign in CTA, unverified → verification banner, verified → full access).

### 3.4 API Integration

**Centralized API client:** `frontend/src/utils/apiClient.ts` (`apiGet`, `apiPost`, `apiPut`, `apiPatch`,
`apiDelete`) over `utils/transport.ts`. Requests go with `credentials: 'include'`: the access and refresh tokens
are HttpOnly cookies (never `sessionStorage`), and the CSRF token is sent as a header. Downloads use
`utils/downloadAdapter.ts` (`apiDownload`); uploads `utils/uploadTransport.ts`. These return `{ ok: false }` on
failure rather than throwing — check `ok`. Components do not call `fetch` directly. (Sprint 891: this section
showed a `lib/api.ts` with `sessionStorage` and bare `fetch`, which no longer exists.)

**Custom hooks** abstract API calls:

```typescript
// hooks/useClients.ts
export function useClients() {
  const [clients, setClients] = useState<Client[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  
  useEffect(() => {
    apiRequest<Client[]>('/clients')
      .then(setClients)
      .finally(() => setIsLoading(false));
  }, []);
  
  return { clients, isLoading };
}
```

---

## 4. Backend Architecture

### 4.1 FastAPI Application Structure

```
backend/
├── main.py                       # FastAPI app, middleware, router registration
├── config.py                     # Environment configuration
├── database.py                   # SQLAlchemy engine, session
├── models.py                     # SQLAlchemy models (User, Client, etc.)
├── auth.py                       # JWT authentication, password hashing
│
├── # Core Engines
├── audit_engine.py               # Trial balance processing (StreamingAuditor)
├── classification_rules.py       # Account classification heuristics (80+ keywords)
├── ratio_engine.py               # 9 core financial ratios
├── industry_ratios.py            # 8 industry-specific ratios
├── benchmark_engine.py           # 6 industry benchmarks
├── lead_sheet_mapping.py         # A-Z lead sheet categories
├── financial_statement_builder.py # Balance Sheet + Income Statement from lead sheets
├── multi_period_comparison.py    # 2-way + 3-way period comparison
├── je_testing_engine.py          # JE tests (count: backend/tools_registry.py)
├── ap_testing_engine.py          # AP tests (count: backend/tools_registry.py)
├── bank_reconciliation.py        # Transaction matching + reconciliation
├── prior_period_comparison.py    # Prior period movement analysis
├── adjusting_entries.py          # Multi-line journal entry validation
│
├── # Export
├── pdf_generator.py              # PDF report generation (ReportLab)
├── excel_generator.py            # Excel workpaper generation (openpyxl)
├── je_testing_memo_generator.py  # JE Testing Memo PDF (PCAOB AS 2401 / ISA 240)
├── ap_testing_memo_generator.py  # AP Testing Memo PDF (ISA 240 / PCAOB AS 2401)
│
├── # Infrastructure
├── email_verification.py         # Email verification (sent through Resend)
├── workbook_inspector.py         # Multi-sheet Excel inspection
├── client_manager.py             # Client CRUD operations
├── practice_settings.py          # Practice settings & materiality formulas
├── security_utils.py             # File processing utilities
├── secrets_manager.py            # Production credential management
│
├── routes/                       # APIRouter modules, one per domain
│   ├── __init__.py               # Router registry
│   ├── health.py                 # Health checks
│   ├── auth_routes.py            # Auth endpoints (login, register, refresh, verify, etc.)
│   ├── users.py                  # User management
│   ├── activity.py               # Activity history
│   ├── clients.py                # Client CRUD
│   ├── settings.py               # User/practice settings
│   ├── diagnostics.py            # Dashboard stats
│   ├── audit.py                  # TB analysis + flux
│   ├── export.py                 # Export hub
│   ├── export_diagnostics.py     # PDF/Excel diagnostic exports
│   ├── export_testing.py         # Testing tool exports
│   ├── export_memos.py           # Workpaper memo exports
│   ├── benchmarks.py             # Industry benchmarks
│   ├── trends.py                 # Trend analysis
│   ├── prior_period.py           # Prior period comparison
│   ├── multi_period.py           # Multi-period comparison
│   ├── adjustments.py            # Adjusting entries
│   ├── je_testing.py             # Journal Entry Testing
│   ├── ap_testing.py             # AP Payment Testing
│   ├── bank_reconciliation.py    # Bank Reconciliation
│   ├── payroll_testing.py        # Payroll & Employee Testing
│   ├── three_way_match.py        # Three-Way Match Validator
│   ├── revenue_testing.py        # Revenue Testing
│   ├── ar_aging.py               # AR Aging Analysis
│   ├── fixed_asset_testing.py    # Fixed Asset Testing
│   ├── inventory_testing.py      # Inventory Testing
│   ├── currency.py               # Multi-Currency Conversion
│   ├── engagements.py            # Engagement Workspace
│   ├── follow_up_items.py        # Follow-Up Items Tracker
│   └── contact.py                # Contact form
│
├── shared/                       # Cross-router utilities (16 modules)
│   ├── rate_limits.py            # Rate limiting tiers (AUTH/AUDIT/EXPORT/WRITE/DEFAULT)
│   ├── helpers.py                # File validation, parsing, memory cleanup
│   ├── schemas.py                # Shared Pydantic schemas
│   ├── column_detector.py        # Column detection across 9 engines
│   ├── data_quality.py           # Data quality scoring
│   ├── test_aggregator.py        # Test result aggregation
│   ├── benford.py                # Benford's Law analysis
│   ├── export_schemas.py         # Export Pydantic schemas
│   ├── testing_route.py          # Testing route factory
│   ├── memo_template.py          # Config-driven memo generation
│   └── ...                       # + response schemas, error messages, etc.
│
├── tests/                        # pytest test suite (3,100+ tests)
│   ├── test_audit_engine.py      # Core audit engine tests
│   ├── test_auth.py              # Authentication + JWT + refresh tokens
│   ├── test_je_testing.py        # Journal Entry Testing
│   ├── test_ap_testing.py        # AP Payment Testing
│   ├── test_bank_reconciliation.py # Bank Reconciliation
│   ├── test_tool_sessions.py     # DB-backed tool sessions + sanitization
│   ├── test_rate_limit_*.py      # Rate limit coverage + enforcement
│   ├── test_retention_cleanup.py  # Retention policy enforcement
│   └── ...                       # 40+ test files across all tools
│
├── requirements.txt              # Python dependencies
├── Dockerfile                    # Docker container definition
└── .env.example                  # Environment variable template
```

### 4.2 API Design

**RESTful API** with clear resource hierarchy:

**Core endpoints** (see API_REFERENCE.md for full documentation):

| Endpoint | Method | Auth | Description |
|----------|--------|------|-------------|
| `/health` | GET | No | Health check |
| `/auth/register` | POST | No | User registration |
| `/auth/login` | POST | No | User login (sets HttpOnly auth cookies) |
| `/auth/me` | GET | Yes | Get current user info |
| `/audit/trial-balance` | POST | Verified | Upload & analyze trial balance |
| `/audit/inspect-workbook` | POST | Verified | Inspect Excel workbook sheets |
| `/audit/compare-periods` | POST | Verified | Two-way period comparison |
| `/audit/compare-three-way` | POST | Verified | Three-way period + budget comparison |
| `/audit/journal-entries` | POST | Verified | JE Testing (19 tests; `backend/tools_registry.py`) |
| `/audit/ap-payments` | POST | Verified | AP Payment Testing (14 tests; `backend/tools_registry.py`) |
| `/audit/bank-reconciliation` | POST | Verified | Bank statement reconciliation |
| `/export/pdf` | POST | Verified | Generate PDF report |
| `/export/excel` | POST | Verified | Generate Excel workpaper |
| `/export/financial-statements` | POST | Verified | Financial statements PDF/Excel |
| `/export/je-testing-memo` | POST | Verified | JE Testing Memo PDF |
| `/export/ap-testing-memo` | POST | Verified | AP Testing Memo PDF |
| `/export/csv/bank-rec` | POST | Verified | Bank rec CSV export |
| `/clients` | GET/POST | Yes | Client management |
| `/clients/{id}` | GET/PUT/DELETE | Yes | Client CRUD |
| `/activity/history` | GET | Yes | Activity history |
| `/dashboard/stats` | GET | Yes | Dashboard statistics |
| `/settings` | GET/PUT | Yes | User settings |
| `/benchmarks/*` | GET | No | Industry benchmarks (public) |

**APIRouter modules** organized by domain (registered in `backend/routes/__init__.py`). See `backend/routes/`.

**OpenAPI documentation** auto-generated at `/docs` (Swagger UI).

### 4.3 Upload Processing

**Core principle:** uploaded files are processed in memory and not kept after analysis. Summaries (category totals, ratios, row counts) and engagement entries are saved. What exactly is kept, and for how long: `docs/04-compliance/DATA_HANDLING_ARCHITECTURE.md`.

```python
# audit_engine.py
async def audit_trial_balance(file: UploadFile):
    """
    Process trial balance in-memory without disk persistence.
    """
    # 1. Read file into BytesIO buffer (memory, not disk)
    contents = await file.read()
    buffer = io.BytesIO(contents)
    
    # 2. Load into pandas DataFrame (memory)
    df = pd.read_csv(buffer)
    
    # 3. Process data
    results = classify_and_analyze(df)
    
    # 4. Explicit cleanup
    del df
    del buffer
    gc.collect()  # Force garbage collection
    
    # 5. Return results to browser (ephemeral); persist only aggregates to DB
    return {
        "balanced": results.is_balanced,
        "total_debits": results.total_debits,
        "total_credits": results.total_credits,
        "anomaly_count": len(results.anomalies),
        # Full results returned to browser for display; only aggregates written to DB
    }
```

**Streaming for large files:**

```python
# For files >50K rows
for chunk in pd.read_csv(buffer, chunksize=10000):
    process_chunk(chunk)
    del chunk
    gc.collect()  # Clear each chunk after processing
```

### 4.4 Authentication Flow

**JWT access token in an HttpOnly cookie, plus a refresh token stored in the database.**

1. The user posts email and password to `/auth/login`.
2. The backend checks the bcrypt hash. Repeated failures lock the account for a while.
3. The backend issues two tokens:
   - an **access token** (JWT, HS256). It lasts 15 minutes by default (`JWT_EXPIRATION_MINUTES`).
   - a **refresh token**. It lasts 7 days by default (`REFRESH_TOKEN_EXPIRATION_DAYS`). Only its hash is saved, as a row in the `refresh_tokens` table.
4. Both tokens go back as HttpOnly cookies. JavaScript cannot read them.
   - `paciolus_access` is sent on every API path. It expires with the JWT.
   - the refresh cookie is sent only on `/auth` paths.
   - In production the cookies are `Secure` and `SameSite=None`, because the frontend and API are on different origins.
5. The JSON response carries the user, the expiry and a CSRF token. It does not carry the access token.
6. When the access token expires, the browser calls `/auth/refresh`. The backend rotates the refresh token: the old row is revoked and a new one is saved.
7. One sign-in ends after `REFRESH_SESSION_MAX_DAYS` (default 7 days), or `REFRESH_SESSION_MAX_DAYS_REMEMBER_ME` (default 30 days) with "Remember me", however often it refreshes.
8. On every request the backend reads the token from an `Authorization: Bearer` header if present, else from the cookie. It checks the signature and expiry. It also rejects tokens issued before the last password change or before the user's sessions were revoked.

**Non-browser clients.** A client that sends `X-Token-Response: bearer` on `/auth/login`, `/auth/register` or `/auth/refresh` gets the access token in the JSON body. It then sends it as `Authorization: Bearer ...`.

**CSRF.** State-changing requests (POST, PUT, PATCH, DELETE) need a valid `X-CSRF-Token` header. The token is HMAC-signed with a separate `CSRF_SECRET_KEY` and bound to the user. The Origin or Referer, when present, must be on the allow-list. Pre-sign-in and public paths are exempt. `/auth/refresh` and `/auth/logout` also accept an allowed Origin plus `X-Requested-With`.

Code: `backend/routes/auth_routes.py`, `backend/auth.py` (`resolve_access_token`), `backend/models.py` (`RefreshToken`), `backend/security_middleware.py` (CSRF), `backend/config.py` (lifetimes).

---

## 5. Data Architecture

### 5.1 Database Schema

The schema is not written out here, because a hand-written copy goes stale. The sources are:

- **Models:** `backend/models.py` and the `backend/*_model.py` files (engagements, organizations, subscriptions, tool sessions and others).
- **Migrations:** the Alembic chain in `backend/migrations/alembic/versions/`.

**Tenant isolation** is enforced in application code. PostgreSQL row-level security is not used. Routes and managers scope every query to the caller. Client records and their child records (engagements, follow-up items, tool runs, saved summaries, exports) go through `client_scope()` in `backend/shared/client_access.py`. A firm client is reachable by the firm's current members. A personal client is reachable only by its creator. Other per-user records filter on `user_id`.

**What is saved, and for how long:** `docs/04-compliance/DATA_HANDLING_ARCHITECTURE.md`.

### 5.2 Data Flow: Trial Balance Upload

```
┌─────────────────────────────────────────────────────────────┐
│ Step 1: User uploads CSV/Excel                              │
│ Frontend: <input type="file" accept=".csv,.xlsx" />         │
└──────────────────────┬──────────────────────────────────────┘
                       │ POST /audit/trial-balance
                       ▼
┌─────────────────────────────────────────────────────────────┐
│ Step 2: FastAPI receives file as UploadFile                 │
│ Type: multipart/form-data                                   │
│ Storage: BytesIO buffer (memory, NOT disk)                  │
└──────────────────────┬──────────────────────────────────────┘
                       │
                       ▼
┌─────────────────────────────────────────────────────────────┐
│ Step 3: pandas reads file into DataFrame                    │
│ df = pd.read_csv(buffer)                                    │
│ Memory footprint: ~10MB for 10K rows                        │
└──────────────────────┬──────────────────────────────────────┘
                       │
                       ▼
┌─────────────────────────────────────────────────────────────┐
│ Step 4: Audit engine processes data                         │
│ - Classify accounts (heuristics)                            │
│ - Detect anomalies (debit/credit violations)                │
│ - Calculate materiality (user threshold)                    │
│ - Generate summary statistics                               │
└──────────────────────┬──────────────────────────────────────┘
                       │
                       ▼
┌─────────────────────────────────────────────────────────────┐
│ Step 5: Database writes (summaries)                         │
│ INSERT INTO activity_logs + diagnostic_summaries            │
│ - Totals, ratios, counts; see DATA_HANDLING_ARCHITECTURE.md │
└──────────────────────┬──────────────────────────────────────┘
                       │
                       ▼
┌─────────────────────────────────────────────────────────────┐
│ Step 6: Return JSON summary to client                       │
│ { "balanced": true, "anomaly_count": 3, ... }               │
└──────────────────────┬──────────────────────────────────────┘
                       │
                       ▼
┌─────────────────────────────────────────────────────────────┐
│ Step 7: Memory cleanup (backend)                            │
│ del df; del buffer; gc.collect()                            │
│ The uploaded file is not kept after analysis                │
└─────────────────────────────────────────────────────────────┘
```

**Total time:** 3-5 seconds (typical)  
**Uploaded file kept after the response:** no (a previewed file may be held in memory for reuse; see the Data Handling document)

---

## 6. Security Architecture

**See SECURITY_POLICY.md for comprehensive details.**

### 6.1 Summary of Security Controls

| Layer | Control | Implementation |
|-------|---------|----------------|
| **Transport** | TLS 1.3 encryption | All HTTPS connections |
| **Authentication** | JWT tokens (HS256) in HttpOnly cookies | 15-min access + 7-day refresh token rotation, refresh tokens stored as database rows; one sign-in ends after 7 days (30 with "Remember me") however often it refreshes (Sprint 914) |
| **Authorization** | Multi-tenant isolation | Enforced in application code: queries scoped by user or firm (`shared/client_access.py`) |
| **Password** | bcrypt hashing | Work factor 12, auto-salted |
| **Input Validation** | Server-side validation | All user inputs sanitized |
| **SQL Injection** | ORM parameterization | SQLAlchemy (no raw SQL) |
| **XSS** | React auto-escaping | No dangerouslySetInnerHTML |
| **CSRF** | Stateless HMAC tokens | Separate CSRF_SECRET_KEY, user-bound; exempt only for pre-sign-in and public paths (`security_middleware.py`) |
| **Data** | Uploads not kept | Uploaded files not kept after analysis; summaries and engagement entries saved |

### 6.2 Threat Model

**Primary threats:**
- **Data breach** (financial data exposure)
  **Mitigation:** uploaded files are not kept after analysis, so they are not at rest to leak; the summaries, engagement entries and backups that are kept are client financial content, protected as the Security Policy describes
  
- **Credential theft** (user account compromise)  
  **Mitigation:** bcrypt hashing, JWT short expiration, HTTPS only
  
- **Man-in-the-middle** (interception)  
  **Mitigation:** TLS 1.3, HSTS headers

- **Denial of service** (service disruption)  
  **Mitigation:** Vercel DDoS protection, rate limiting (5 tiers: AUTH/AUDIT/EXPORT/WRITE/DEFAULT)

**Out of scope:**
- Client-side attacks (user's browser, outside our control)
- Physical access to user's devices
- Social engineering (phishing user credentials)

---

## 7. Deployment Architecture

**See DEPLOYMENT_ARCHITECTURE.md for full details.**

### 7.1 Production Environment

```
┌──────────────────────────────────────────────────────────────┐
│ Vercel CDN (Global Edge Network)                             │
│ - Next.js frontend (static + serverless functions)           │
│ - Automatic HTTPS (Let's Encrypt)                            │
│ - DDoS protection                                            │
│ - 99.99% uptime SLA                                          │
└────────────────────────┬─────────────────────────────────────┘
                         │ HTTPS
                         ▼
┌──────────────────────────────────────────────────────────────┐
│ Render (https://api.paciolus.com)                            │
│ - FastAPI backend (Docker container)                         │
│ - Gunicorn + Uvicorn (ASGI)                                  │
│ - Render Key Value (Redis): rate limits, shared counters     │
│ - Health checks: GET /health                                 │
└────────────────────────┬─────────────────────────────────────┘
                         │ Internal network
                         ▼
┌──────────────────────────────────────────────────────────────┐
│ Neon PostgreSQL (managed)                                    │
│ - Pooled connection                                          │
│ - Backups: see DEPLOYMENT_ARCHITECTURE.md                    │
│ - Encryption at rest                                         │
└──────────────────────────────────────────────────────────────┘
```

### 7.2 Development Environment

**Local development:**

```bash
# Frontend (Next.js dev server)
cd frontend
npm run dev  # http://localhost:3000

# Backend (FastAPI with auto-reload)
cd backend
python -m uvicorn main:app --reload --port 8000
```

**Environment variables:**

```bash
# Backend (.env)
ENV_MODE=development
API_HOST=0.0.0.0
API_PORT=8000
CORS_ORIGINS=http://localhost:3000
JWT_SECRET_KEY=dev-secret-key-change-in-production
DATABASE_URL=sqlite:///./paciolus.db  # SQLite for dev

# Frontend (.env.local)
NEXT_PUBLIC_API_URL=http://localhost:8000
```

---

## 8. Scalability and Performance

### 8.1 Frontend Performance

| Metric | Target | Current | Optimization |
|--------|--------|---------|--------------|
| **First Contentful Paint** | \u003c1.5s | ~1.2s | Vercel edge caching |
| **Largest Contentful Paint** | \u003c2.5s | ~2.0s | Image optimization |
| **Time to Interactive** | \u003c3.5s | ~2.8s | Code splitting |
| **Bundle Size** | \u003c500KB | ~420KB | Tree shaking |

**Optimizations:**
- Next.js static generation (SSG) for marketing pages
- Client-side rendering (CSR) for authenticated pages
- Image optimization (next/image)
- Font optimization (next/font)
- Lazy loading (React.lazy)

### 8.2 Backend Performance

| Endpoint | Latency (p50) | Latency (p95) | Target |
|----------|---------------|---------------|--------|
| `/auth/login` | 150ms | 300ms | \u003c500ms |
| `/audit/trial-balance` (1K rows) | 800ms | 1.5s | \u003c2s |
| `/audit/trial-balance` (10K rows) | 2.2s | 4s | \u003c5s |
| `/audit/trial-balance` (50K rows) | 8s | 12s | \u003c15s |
| `/export/pdf` | 1.2s | 2.5s | \u003c3s |

**Scalability:**
- No in-process session state → horizontal scaling (add more instances)
- Database connection pooling (SQLAlchemy, max 10 connections/instance)
- Streaming processing prevents memory spikes

### 8.3 Database Performance

**Optimization strategies:**
- Indexes on foreign keys (`user_id`, `client_id`)
- Indexes on frequently queried fields (`timestamp DESC`)
- No joins on large tables (data is denormalized)
- Query result caching (future: Redis)

---

## 9. Development Workflow

### 9.1 Git Workflow

**Branching strategy:**
- `main` branch: Production
- `develop` branch: Staging (future)
- Feature branches: `feature/sprint-XX-description`

**Commit conventions:**
```
Sprint XX: [Brief Description]

- Change 1
- Change 2
- Change 3

Fixes: #issue-number (if applicable)
```

### 9.2 CI/CD Pipeline

**GitHub Actions workflow:**

```yaml
# .github/workflows/deploy.yml
name: Deploy

on:
  push:
    branches: [main]

jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v3
      - name: Run backend tests
        run: |
          cd backend
          pytest tests/
      - name: Run frontend build
        run: |
          cd frontend
          npm ci
          npm run build

  deploy:
    needs: test
    runs-on: ubuntu-latest
    steps:
      - name: Deploy to Vercel
        run: vercel --prod
      - name: Deploy to Render
        run: render deploy
```

---

## 10. Future Architecture

### 10.1 Planned Enhancements

| Feature | Priority | Timeline | Impact |
|---------|----------|----------|--------|
| **Redis caching** | High | Q2 2026 | Reduce DB load, faster responses |
| **WebSocket support** | Medium | Q3 2026 | Real-time updates |
| **Mobile app (React Native)** | Medium | Q4 2026 | Expand platform |
| **GraphQL API** | Low | 2027 | More flexible queries |
| **Multi-region deployment** | High | Q3 2026 | Lower latency globally |

### 10.2 Architectural Evolution

**Phase 1 (Current):** Monolithic backend, 18-tool suite, CI pipeline, structured logging
**Phase 2 (Q3 2026):** Multi-region, Redis caching
**Phase 3 (2027):** Microservices (audit engine, user service, client service)

---

## Appendices

### Appendix A: Technology Decision Log

| Decision | Reasoning | Alternatives Considered |
|----------|-----------|-------------------------|
| **Next.js over Create React App** | SSG/SSR capabilities, Vercel integration | CRA, Vite |
| **FastAPI over Flask** | Auto-generated docs, type safety, async | Flask, Django |
| **PostgreSQL over MongoDB** | Relational data model, ACID compliance | MongoDB, MySQL |
| **JWT access token + stored refresh token** | Short-lived access token checked without a database lookup; refresh tokens in the database so a sign-in can be revoked | Server sessions only, OAuth |
| **bcrypt over argon2** | Industry standard, mature | argon2, scrypt |

### Appendix B: Glossary

| Term | Definition |
|------|------------|
| **Zero-Storage** | Retired term (Sprint 841): it read as a promise about all data. See the approved statement in `frontend/src/content/storage-statement.ts` |
| **SSG** | Static Site Generation (Next.js pre-renders pages at build time) |
| **SSR** | Server-Side Rendering (pages rendered on-demand) |
| **CSR** | Client-Side Rendering (browser renders pages) |
| **ORM** | Object-Relational Mapping (SQLAlchemy) |
| **JWT** | JSON Web Token (authentication standard) |

---

**Document Version History:**

| Version | Date | Author | Changes |
|---------|------|--------|---------|
| 4.1 | 2026-12-23 | CTO | Auth section rewritten for HttpOnly cookies, 15-min access token and stored refresh tokens; hand-written schema replaced by pointers to models and Alembic; tenant isolation described as application-code scoping; test counts from `tools_registry.py`; Render/Neon/Render Key Value as the only production targets; no analytics provider |
| 4.0 | 2026-03-17 | CTO | Updated for v2.1.0 (12-tool suite, 35 routers, cohesion remediation, tech stack versions corrected) |
| 3.0 | 2026-02-16 | CTO | Updated for Phase XXXIV (11-tool suite, 30 routers, v1.3.0, 3,100+ tests, PyJWT, CSRF separation, CI pipeline, retention cleanup) |
| 2.0 | 2026-02-06 | CTO | Updated for Phase VII (5-tool suite, 17 routers, v0.70.0) |
| 1.0 | 2026-02-04 | CTO | Initial publication |

---

*Paciolus v2.1.0 — 18-Tool Professional Audit Intelligence Suite*
