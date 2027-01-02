"""Centralized configuration for the Paciolus overnight agent system."""

import datetime
import os
import sys
from pathlib import Path

# ── Load environment early ─────────────────────────────────────────────────
# This ensures env vars are available whether running from orchestrator or standalone.
try:
    from dotenv import load_dotenv
    _project = Path("D:/Dev/Paciolus")
    _overnight_env = _project / ".env.overnight"
    if _overnight_env.exists():
        load_dotenv(_overnight_env, override=True)
    _backend_env = _project / "backend" / ".env"
    if _backend_env.exists():
        load_dotenv(_backend_env, override=False)
except ImportError:
    pass

# ── Paths ──────────────────────────────────────────────────────────────────
PROJECT_ROOT = Path("D:/Dev/Paciolus")
BACKEND_ROOT = PROJECT_ROOT / "backend"
FRONTEND_ROOT = PROJECT_ROOT / "frontend"
PYTHON_BIN = PROJECT_ROOT / "backend/venv/Scripts/python.exe"
# The venv is the canonical environment — it installs from
# backend/requirements.txt (matches production on Render) and holds every dep
# including the Anthropic SDK. SYSTEM_PYTHON is retained as a degraded fallback
# for fresh-checkout environments where `python -m venv` hasn't run yet; agents
# that need to invoke pytest / scan deps should prefer PYTHON_BIN first.
SYSTEM_PYTHON = Path("C:/Python312/python.exe")
REPORTS_DIR = PROJECT_ROOT / "reports/nightly"
BASELINE_FILE = REPORTS_DIR / ".baseline.json"

REQUIREMENTS_FILE = BACKEND_ROOT / "requirements.txt"
# The nightly syncs from the dev file (it `-r`-includes
# requirements.txt and adds pytest & co, which the agents need).
REQUIREMENTS_DEV_FILE = BACKEND_ROOT / "requirements-dev.txt"

# ── Date tokens ────────────────────────────────────────────────────────────
TODAY = datetime.date.today().isoformat()
REPORT_PATH = REPORTS_DIR / f"{TODAY}.md"
RUN_MANIFEST_PATH = REPORTS_DIR / f".run_manifest_{TODAY}.json"
PREFLIGHT_PATH = REPORTS_DIR / f".env_preflight_{TODAY}.json"


def git_head_sha(cwd: Path = PROJECT_ROOT) -> str | None:
    """HEAD of the repo at `cwd`, or None if git cannot be read."""
    import subprocess

    try:
        completed = subprocess.run(
            ["git", "rev-parse", "HEAD"], capture_output=True, text=True,
            check=True, cwd=cwd, timeout=30,
        )
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired, OSError):
        return None
    return completed.stdout.strip() or None


def run_stamp() -> dict:
    """What tree an agent tested, and when — recorded as the agent runs.

    The brief is compiled at 04:00 but the suites run at 02:00-03:00, so HEAD at compile time is not the
    tested commit. Each test-running agent stamps its own sentinel at the moment it starts.
    """
    return {
        "tested_sha": git_head_sha(),
        "tested_at": datetime.datetime.now().isoformat(timespec="seconds"),
    }

# ── API credentials ────────────────────────────────────────────────────────
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")
REDDIT_CLIENT_ID = os.getenv("REDDIT_CLIENT_ID", "")
REDDIT_CLIENT_SECRET = os.getenv("REDDIT_CLIENT_SECRET", "")
REDDIT_USER_AGENT = os.getenv("REDDIT_USER_AGENT", "paciolus-scout/1.0")

# Claude model for API calls
CLAUDE_MODEL = "claude-sonnet-4-20250514"


def require_anthropic_key() -> str:
    """Return the Anthropic API key or exit with a clear error."""
    if not ANTHROPIC_API_KEY:
        print(
            "ERROR: ANTHROPIC_API_KEY not set. "
            "Set it in .env.overnight or export it before running.",
            file=sys.stderr,
        )
        sys.exit(1)
    return ANTHROPIC_API_KEY


# ── Known bugs tracker ─────────────────────────────────────────────────────
KNOWN_BUGS = {
    "BUG-001": "Suggested procedures rotation bug — procedures repeat rather than rotate across reports",
    "BUG-002": "Hardcoded risk tier labels — labels do not reflect dynamic risk scoring",
    "BUG-003": "PDF cell overflow — long text overflows table cells in generated PDFs",
    "BUG-004": "Orphaned ASC 250-10 references — appear in reports where not applicable",
    "BUG-005": "PP&E ampersand escaping — & renders as &amp; in PDF output",
    "BUG-006": "Identical data quality scores — multiple reports return same score regardless of input",
    "BUG-007": "Empty drill-down stubs — drill-down sections render with no content",
}

BUG_KEYWORDS = {
    # Keywords target the specific ANTI-PATTERNS that indicate the bug is present.
    # Never use fix-code patterns (e.g., the function/param the fix introduced)
    # or domain terms that legitimately appear in the codebase after a fix.
    "BUG-001": ["if not alts:\n        return primary"],
    "BUG-002": ['config.risk_assessments["low"]'],
    "BUG-003": ["doc_width / n_cols"],
    # BUG-004: "ASC 250-10" legitimately appears in allowlisted YAML. The anti-pattern is unconditional
    # inclusion — detect the old import path instead.
    "BUG-004": ["fasb_250_10_unguarded"],
    "BUG-005": ["raw &", "unescaped ampersand"],
    # BUG-006: "domain_offset"/"domain_hash" ARE the fix code. The anti-pattern is identical score
    # regardless of domain — detect the old pattern.
    "BUG-006": ["score = round(weighted_score, 1)\n    return"],
    # BUG-007: "suppress_empty: bool = True" IS the fix parameter. The anti-pattern is unconditional stub
    # rendering — detect old pattern.
    "BUG-007": ["build_drill_down_stub"],
}
