"""Row limits per tool: the one source (pre-launch order 20, 13A).

Every upload parser, the trial-balance ingestion, the preflight and the upload-capabilities
endpoint read the limits from here, and the frontend reads them from that endpoint (its
defaults file is the endpoint's own response). Nothing else holds a copy.

The numbers come from the 2 GiB load test (pre-launch orders 19 and 39,
``tasks/prelaunch/reports/39-p38-response-phase-fixes-and-re-measure.md``): each measured tool
sits one step below the largest size that passed with two analyses at once. Tools that load
test did not measure take ``DEFAULT_MAX_ROWS`` until a later one covers them. Owner approval
2026-12-24.

A limit is counted on the file's data rows (the header row excluded). Each file of a
two- or three-file tool (bank reconciliation, three-way match, AR aging) has the limit on its
own. A trial balance's limit is counted across every sheet selected for the analysis.
"""

from __future__ import annotations

from typing import Final

from fastapi import HTTPException

TRIAL_BALANCE: Final = "trial_balance"

# Every ledger tool not listed in MAX_ROWS_BY_TOOL.
DEFAULT_MAX_ROWS: Final = 25_000

MAX_ROWS_BY_TOOL: dict[str, int] = {
    TRIAL_BALANCE: 50_000,  # across the selected sheets
    "journal_entry_testing": 50_000,
    "ap_testing": 150_000,
    "payroll_testing": 150_000,
    "bank_reconciliation": 75_000,  # per file: bank and ledger each
    "three_way_match": 25_000,  # per file: purchase orders, invoices, receipts each
}

# The tools that read an uploaded file on the server, in the order the capabilities list
# them. TB-derived analyses (preflight, population profile, expense category, accrual
# completeness, flux) read a trial balance and take the trial-balance limit.
UPLOAD_TOOLS: Final[tuple[str, ...]] = (
    TRIAL_BALANCE,
    "journal_entry_testing",
    "ap_testing",
    "payroll_testing",
    "revenue_testing",
    "ar_aging",
    "fixed_asset_testing",
    "inventory_testing",
    "bank_reconciliation",
    "three_way_match",
    "statistical_sampling",
)

# How the limit is counted, as the capabilities endpoint and the published copy say it.
SCOPE_ACROSS_SHEETS: Final = "across the selected sheets"
SCOPE_PER_FILE: Final = "per file"

TRIAL_BALANCE_ADVICE: Final = (
    "A trial balance lists each account once; if this is a general ledger or journal "
    "export, use Journal Entry Testing, or summarize it to account balances first."
)
LEDGER_ADVICE: Final = "Please split the file into smaller files or export a shorter period."
GENERIC_ADVICE: Final = "Please reduce the file size or split into smaller files."


def _require_upload_tool(tool: str) -> None:
    if tool not in UPLOAD_TOOLS:
        raise ValueError(f"{tool!r} has no row limit: it is not a tool that reads an uploaded file")


def max_rows_for(tool: str) -> int:
    """The row limit for ``tool`` (a ``tools_registry`` slug)."""
    _require_upload_tool(tool)
    return MAX_ROWS_BY_TOOL.get(tool, DEFAULT_MAX_ROWS)


def scope_for(tool: str) -> str:
    _require_upload_tool(tool)
    return SCOPE_ACROSS_SHEETS if tool == TRIAL_BALANCE else SCOPE_PER_FILE


def tool_label(tool: str) -> str:
    from tools_registry import TOOLS_BY_SLUG

    _require_upload_tool(tool)
    return TOOLS_BY_SLUG[tool].display_name


def row_limit_message(max_rows: int, tool: str | None = None) -> str:
    """The one refusal message for a file over its row limit.

    It states the limit and that the file has more rows than it. The full count of an
    oversized file is never known: every read stops one row past the limit.
    """
    if tool == TRIAL_BALANCE:
        return f"The file has more than {max_rows:,} rows, the limit for a trial balance. {TRIAL_BALANCE_ADVICE}"
    if tool is not None:
        return f"The file has more than {max_rows:,} rows, the limit for {tool_label(tool)}. {LEDGER_ADVICE}"
    return f"The file has more than {max_rows:,} rows, the maximum. {GENERIC_ADVICE}"


def refuse_rows_over(rows: int, max_rows: int | None, tool: str | None = None) -> None:
    """Raise the row-limit refusal (400) when ``rows`` is over ``max_rows``."""
    if max_rows is not None and rows > max_rows:
        raise HTTPException(status_code=400, detail=row_limit_message(max_rows, tool))


def enforce_tool_row_limit(rows: int, tool: str) -> None:
    """Refuse ``rows`` over ``tool``'s limit."""
    refuse_rows_over(rows, max_rows_for(tool), tool)


def capabilities_rows() -> list[dict[str, object]]:
    """One entry per upload tool, for ``GET /upload/capabilities``."""
    return [
        {"tool": tool, "label": tool_label(tool), "max_rows": max_rows_for(tool), "scope": scope_for(tool)}
        for tool in UPLOAD_TOOLS
    ]


def _join_and(items: list[str]) -> str:
    return items[0] if len(items) == 1 else f"{', '.join(items[:-1])} and {items[-1]}"


def published_limits_summary(max_file_size_mb: int) -> str:
    """The statement of the upload limits that the user guide carries (§2.2).

    The same sentence the pricing FAQ writes from the capabilities response
    (``uploadLimitsSummary`` in ``frontend/src/utils/fileFormats.ts``).
    """
    groups: dict[int, list[str]] = {}
    for tool in UPLOAD_TOOLS:
        rows = max_rows_for(tool)
        if tool == TRIAL_BALANCE or rows == DEFAULT_MAX_ROWS:
            continue
        groups.setdefault(rows, []).append(tool_label(tool))
    per_file = [f"{rows:,} for {_join_and(labels)}" for rows, labels in groups.items()]
    per_file.append(f"{DEFAULT_MAX_ROWS:,} for every other tool")
    return (
        f"Files can be up to {max_file_size_mb} MB. A trial balance can have up to "
        f"{max_rows_for(TRIAL_BALANCE):,} rows, counted across the sheets you select. "
        "Other tools count rows in each file (each file separately where a tool takes more than one): "
        f"{_join_and(per_file)}."
    )
