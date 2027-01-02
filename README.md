# Paciolus

**18-Tool AI-Powered Audit Intelligence Suite for Financial Professionals**

Paciolus is an 18-tool AI-powered audit intelligence suite for financial professionals. Upload a trial balance, general ledger, payment register, or bank statement. Get structured, standards-referenced diagnostics and report-ready exports that hold up under professional review. Your uploaded files are processed in memory and not kept after analysis.

## Key Features

- **18 Audit Tools** — Trial Balance Diagnostics, Multi-Period Comparison, Bank Reconciliation, Three-Way Match, Journal Entry Testing, AP Payment Testing, Revenue Testing, AR Aging, Payroll Testing, Fixed Assets, Inventory Testing, Statistical Sampling, Segregation of Duties, Intercompany Elimination, W-2 / W-3 Reconciliation, 1099 Vendor Threshold Review, Book-to-Tax Reconciliation and Cash Flow Projector. Canonical list: [`backend/tools_registry.py`](./backend/tools_registry.py)
- **Uploads not kept** — Your uploaded files are processed in memory and not kept after analysis. We save your account, client list, analysis summaries and anything you enter in an engagement. Details: [`docs/04-compliance/DATA_HANDLING_ARCHITECTURE.md`](./docs/04-compliance/DATA_HANDLING_ARCHITECTURE.md)
- **Intelligent Classification** — 80+ keyword rules automatically categorize accounts (Assets, Liabilities, Equity, Revenue, Expenses)
- **Anomaly Detection** — Identifies sign errors, unusual balances, and classification mismatches
- **Ratio Intelligence** — 17 core ratios + 8 industry ratios with DuPont decomposition and trend analysis
- **10 File Formats** — CSV, Excel (.xlsx/.xls), TSV, TXT, Word (.docx tables), OFX, QBO, IIF and PDF (ODS is off by default; see `FORMAT_ODS_ENABLED`)
- **Professional Exports** — PDF diagnostic memos, Excel workpapers, and CSV exports with Oat & Obsidian branding

## Quick Start

### Prerequisites
- Python 3.12+ (production and CI run 3.15)
- Node.js 22+
- npm or yarn

### Backend Setup
```bash
cd backend
cp .env.example .env
# Edit .env with your configuration
pip install -r requirements.txt
python main.py
```

### Frontend Setup
```bash
cd frontend
cp .env.example .env.local
npm install
npm run dev
```

### Docker (Recommended)
```bash
docker-compose up --build
```
- Frontend: http://localhost:3000
- Backend API: http://localhost:8000
- API Docs: http://localhost:8000/docs

## Architecture

```
paciolus/
├── backend/                 # FastAPI Python backend
│   ├── main.py             # API endpoints
│   ├── audit_engine.py     # Core diagnostic logic
│   ├── flux_engine.py      # Compatibility shim (flux analysis)
│   ├── recon_engine.py     # Compatibility shim (reconciliation scoring)
│   ├── services/audit/flux/ # Flux and reconciliation implementations
│   ├── ratio_engine.py     # Financial ratio calculations
│   └── models.py           # SQLAlchemy models
├── frontend/               # Next.js React frontend
│   ├── src/app/           # App router pages
│   ├── src/components/    # Reusable UI components
│   ├── src/hooks/         # Custom React hooks
│   └── src/contexts/      # React context providers
└── docs/                   # Additional documentation
```

## Documentation

- [CLAUDE.md](./CLAUDE.md) — Development protocol and project state
- [DEPLOYMENT_ARCHITECTURE.md](./docs/02-technical/DEPLOYMENT_ARCHITECTURE.md) — Production deployment guide
- [tasks/todo.md](./tasks/todo.md) — Sprint planning and progress
- [tasks/lessons.md](./tasks/lessons.md) — Development patterns and learnings

## Tech Stack

| Layer | Technology |
|-------|------------|
| Frontend | Next.js 16, React, TypeScript, Tailwind CSS, Framer Motion |
| Backend | FastAPI, Python 3.15, SQLAlchemy, Pandas |
| Database | SQLite (dev), PostgreSQL (prod) |
| Auth | JWT with bcrypt password hashing |
| Exports | ReportLab (PDF), openpyxl (Excel) |

## Design System: Oat & Obsidian

Paciolus uses a distinctive premium fintech aesthetic:

| Color | Hex | Usage |
|-------|-----|-------|
| Obsidian | `#212121` | Backgrounds, headers |
| Oatmeal | `#EBE9E4` | Light text, secondary elements |
| Sage | `#4A7C59` | Success states, income |
| Clay | `#BC4749` | Error states, expenses |

Typography: Merriweather (headers), Lato (body), JetBrains Mono (financial data)

## License

Proprietary — All rights reserved.

---

*"Without double entry, businessmen would not sleep at night."* — Luca Pacioli, 1494
