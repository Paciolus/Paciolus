"""No customer-facing source states a row limit of its own (pre-launch order 20, 13D).

Row limits live in ``backend/shared/row_limits.py`` and reach customers through
``GET /upload/capabilities`` (the frontend's defaults file is that response). This check
scans the frontend's application source, the user-facing docs and the email templates for a
number written next to "rows", a ``MAX_..._ROWS = <number>`` constant, or "rows ... up to /
limit of / maximum <number>", and fails on any hit that is not in ``ALLOWED`` with a reason.

The user guide's row-limits block is allowed: ``test_pricing_copy_consistency`` checks it
equals ``row_limits.published_limits_summary()``.
"""

from __future__ import annotations

import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]

_NUM = r"(?:\d{1,3}(?:,\d{3})+|\d{1,3}(?:_\d{3})+|\d{4,}|\d+(?:\.\d+)?\s?[kK])"
PATTERNS = (
    re.compile(_NUM + r"(?:\\n|\s|-)*rows?\b", re.IGNORECASE),  # "500,000 rows", "250_000-row", "10K rows"
    re.compile(r"\brows?\s*\(\s*" + _NUM + r"\s*\)", re.IGNORECASE),  # "row (500,000)"
    re.compile(r"MAX_\w*ROWS?\w*\s*=\s*[\d_]+"),  # MAX_ROWS = 250_000
    re.compile(
        r"\brows?\b[^.\n]{0,40}?(?:up to|limit(?:ed)? (?:of|to)|maximum(?: of)?|max\.?|at most|cap(?:ped)? (?:of|at)?)\s*"
        + _NUM,
        re.IGNORECASE,
    ),
)

# (repo-relative path, matched text) → why it may stay.
ALLOWED: dict[tuple[str, str], str] = {
    ("frontend/src/content/policies.generated.ts", "row (500,000)"): (
        "Security Policy text (docs/04-compliance/SECURITY_POLICY.md, published at /security). Policy text "
        "is not edited without the owner: corrected wording proposed in the order 20 report."
    ),
    ("frontend/src/content/policies.generated.ts", "500,000\\n   rows"): (
        "Data Handling Architecture text (docs/04-compliance/DATA_HANDLING_ARCHITECTURE.md, published at "
        "/data-handling). Policy text: corrected wording proposed in the order 20 report."
    ),
    ("frontend/src/utils/constants.ts", "10K rows"): (
        "A comment citing the performance target in DEPLOYMENT_ARCHITECTURE.md, not an upload limit."
    ),
    ("frontend/src/utils/constants.ts", "MAX_ROWS = 10_000"): (
        "ANALYSIS_MAX_ROWS is the row count behind the speed claim, not an upload limit."
    ),
    ("frontend/src/components/intercompany/parseCsv.ts", "MAX_ROWS = 250_000"): (
        "Intercompany is a JSON tool: the browser parses the CSV and posts entries; its caps are the "
        "request schema's, not a file row limit. Listed for the owner in the order 20 report."
    ),
    ("frontend/src/components/sod/parseCsv.ts", "MAX_USER_ROWS = 10_000"): (
        "Segregation of Duties is a JSON tool; mirrors routes/sod.py's request-schema cap."
    ),
    ("frontend/src/components/sod/parseCsv.ts", "MAX_ROLE_ROWS = 2_000"): (
        "Segregation of Duties is a JSON tool; mirrors routes/sod.py's request-schema cap."
    ),
}

_GUIDE_BLOCK = re.compile(r"<!-- row-limits:start -->.*?<!-- row-limits:end -->")


def _customer_facing_files() -> list[Path]:
    files = [
        p
        for p in (REPO / "frontend" / "src").rglob("*")
        if p.suffix in (".ts", ".tsx")
        and "__tests__" not in p.parts
        and "test-utils" not in p.parts
        and ".test." not in p.name
    ]
    files += list((REPO / "docs" / "07-user-facing").rglob("*.md"))
    files += [p for p in (REPO / "backend" / "templates").rglob("*") if p.is_file()]
    return files


def _hits(text: str) -> list[tuple[int, str]]:
    hits = []
    for number, line in enumerate(text.splitlines(), 1):
        line = _GUIDE_BLOCK.sub("", line)
        for pattern in PATTERNS:
            hits += [(number, m.group(0)) for m in pattern.finditer(line)]
    return hits


def test_no_customer_facing_source_hard_codes_a_row_limit():
    found = []
    seen_allowed = set()
    for path in _customer_facing_files():
        rel = path.relative_to(REPO).as_posix()
        for line, match in _hits(path.read_text(encoding="utf-8", errors="replace")):
            if (rel, match) in ALLOWED:
                seen_allowed.add((rel, match))
                continue
            found.append(f"{rel}:{line}: {match!r}")
    assert not found, (
        "A customer-facing source states a row limit of its own. Read it from the upload capabilities "
        "(frontend/src/utils/fileFormats.ts: maxRowsFor, rowLimitLabel, uploadLimitsSummary) instead:\n"
        + "\n".join(found)
    )
    stale = set(ALLOWED) - seen_allowed
    assert not stale, f"allowed entries no longer found; remove them: {sorted(stale)}"


def test_the_check_catches_the_old_statements():
    for text in (
        "Files can be up to 100 MB and 500,000 rows.",
        "Maximum file size is 100 MB (500,000 rows).",
        "const MAX_ROWS = 25_000",
        "Row (100,000) limits",
        "a trial balance can have rows up to 50,000",
        "up to 100k rows",
    ):
        assert _hits(text), text
    for text in ("up to {upload.rowLimitLabel('trial_balance')}", "$500,000 of book income", "rows: 3"):
        assert _hits(text) == [], text
