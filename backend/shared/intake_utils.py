"""Intake utilities shared between the preflight and diagnostic pipelines.

Sprint 666 introduces row reconciliation + totals-row exclusion + zero-row
blocking across both pipelines. Before this sprint:

- Totals rows (blank account name, populated debit AND credit) were counted
  as data rows, doubling the reported variance on out-of-balance files and
  creating false null-value warnings on clean files.
- Zero-row ingestion (e.g., tb_no_headers.csv where pandas inferred data row 1
  as the header and then failed column detection) silently returned a
  "balanced / low risk / no exceptions" report.
- Raw row counts were not reconciled against parsed row counts, so rows lost
  to pandas header inference were silently dropped.

This module is the single source of truth for those three behaviors. Both
`preflight_engine.run_preflight` and `audit.pipeline.audit_trial_balance_streaming`
import from here; do not duplicate the heuristics elsewhere.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any

from shared.parsing_helpers import parse_amount
from shared.text_encoding import decode_text

# ═══════════════════════════════════════════════════════════════
# Row reconciliation
# ═══════════════════════════════════════════════════════════════


@dataclass
class IntakeSummary:
    """Reconciles every raw row against its disposition in the pipeline.

    Invariant: rows_submitted == rows_accepted + rows_rejected + rows_excluded.
    If the invariant does not hold, downstream analysis is running on an
    unaccounted-for row set and the mismatch must be surfaced to the user.

    `notes` is a list of human-readable strings explaining specific row
    dispositions ("Row 41 excluded as totals row", "Row 1 consumed as header
    row because no valid header was detected", etc.) suitable for the
    PreFlight Memo Data Intake Summary section.
    """

    rows_submitted: int
    rows_accepted: int
    rows_rejected: int = 0
    rows_excluded: int = 0
    notes: list[str] = field(default_factory=list)

    def reconciles(self) -> bool:
        return self.rows_submitted == (self.rows_accepted + self.rows_rejected + self.rows_excluded)

    def to_dict(self) -> dict[str, Any]:
        return {
            "rows_submitted": self.rows_submitted,
            "rows_accepted": self.rows_accepted,
            "rows_rejected": self.rows_rejected,
            "rows_excluded": self.rows_excluded,
            "reconciles": self.reconciles(),
            "notes": list(self.notes),
        }


def count_raw_data_rows(file_bytes: bytes, filename: str | None) -> int | None:
    """Count non-empty lines in a raw text file (header inclusive).

    For CSV / TSV / TXT: returns the total non-empty line count.
    For other formats (XLSX, PDF, DOCX, ODS, ...): returns None because the
    raw byte count does not correspond to rows in a meaningful way.

    The caller is responsible for deciding whether to subtract one for a
    header line, because that decision depends on whether column detection
    confirmed real headers. For a file like ``tb_no_headers.csv`` the
    "header" line is actually a data row that pandas has consumed; treating
    it as a header would silently drop it from the reconciliation. See
    ``run_preflight`` for the caller-side header adjustment logic.

    A return value of None means "reconciliation is trivial — submitted and
    accepted are equal by definition." A return value of 0 means "the file
    is empty," which is a blocking condition downstream.
    """
    if not filename or "." not in filename:
        return None
    ext = filename.rsplit(".", 1)[-1].lower()
    if ext not in ("csv", "tsv", "txt"):
        return None

    # Sprint 925 (QE-6): a UTF-16/32 byte-order mark decides the encoding.
    text = decode_text(file_bytes)
    if text is None:
        return None

    non_empty = [line for line in text.splitlines() if line.strip()]
    return len(non_empty)


# ═══════════════════════════════════════════════════════════════
# Totals-row detection
# ═══════════════════════════════════════════════════════════════


# "<na>" is how pandas' missing-value marker (pd.NA) prints.
_BLANK_VALUES = frozenset({"", "nan", "none", "null", "n/a", "na", "<na>"})


def _is_blank(value: Any) -> bool:
    """True if the value is null, missing, or a whitespace/blank string.

    Pandas to_dict("records") emits NaN as float('nan') which is tricky to
    compare. We coerce to string and lowercase then match against a
    canonical blank-value set.
    """
    if value is None:
        return True
    try:
        if isinstance(value, float) and value != value:  # NaN
            return True
    except (TypeError, ValueError):
        pass
    s = str(value).strip().lower()
    return s in _BLANK_VALUES


def _collect_account_identifier_columns(column_names: list[str]) -> list[str]:
    """Return every column name that looks like an account identifier.

    Matches on `account`, `acct`, `gl`, or combinations thereof. The totals-row
    detector needs ALL account-identifier columns to be blank on a candidate
    row (not just the primary one), otherwise a legitimate data row with a
    blank Account Name but a populated Account No would be misidentified as
    a totals row.
    """
    hits: list[str] = []
    for col in column_names:
        if col is None:
            continue
        lower = str(col).lower().strip()
        if not lower:
            continue
        if any(token in lower for token in ("account", "acct", "gl ", "gl\t", "ledger")):
            hits.append(col)
        elif lower in {"code", "no", "no.", "number", "name"}:
            # Standalone "Code" / "No" / "Name" columns are typically account
            # identifiers when present in a TB context. Include them.
            hits.append(col)
    return hits


# Sprint 883 (review ST-02): this module is the single owner of the totals-row
# rule. Preflight applies it to the whole row list; the streaming auditor holds
# back candidate rows until it knows the file's last rows, then asks
# ``select_totals_row`` — so both exclude the same row wherever chunk
# boundaries fall.

TOTALS_ROW_WINDOW = 3
"""A totals row is only recognised among the file's last this-many rows."""


def account_identifier_columns(column_names: list[str]) -> list[str]:
    """The columns whose blankness the totals-row rule checks (all of them)."""
    return _collect_account_identifier_columns(column_names)


def is_totals_row_candidate(
    row: dict[str, Any],
    id_cols: list[str],
    debit_col: str | None,
    credit_col: str | None,
) -> bool:
    """True if ``row`` has the shape of a totals row, wherever it sits.

    Every account-identifier column is blank and both the debit and the credit
    read (under the shared amount policy) as non-zero. A legitimate data row may
    have a blank Account Name (e.g., account code 6055 with no name in
    tb_unusual_accounts.csv) but it keeps its code, and a genuine account with
    both a debit and a credit keeps its identifier. Position is decided
    separately by :func:`select_totals_row`.
    """
    if not id_cols or not debit_col or not credit_col:
        return False
    if not all(_is_blank(row.get(col)) for col in id_cols):
        return False
    return parse_amount(row.get(debit_col)) != 0 and parse_amount(row.get(credit_col)) != 0


# Sprint 917 (MP-11): labels of a totals row that carries a label instead of blanks.
_TOTAL_LABELS = frozenset(
    {
        "total",
        "totals",
        "grand total",
        "grand totals",
        "total trial balance",
        "trial balance total",
        "trial balance totals",
        "tb total",
    }
)


# Sprint 937 (evaluation P2-13): "Total Debits/Credits", "Total Debits", "Net Total" and "Report
# Total" were not recognised, so the totals row was read as an account and every total doubled
# ($684,000 on a $342,000 TB, still "BALANCED"). A row is dropped only when its amounts equal the
# sums of every other row, so a subtotal or a real account with such a name keeps its balance.
_TOTAL_LABEL_RE = re.compile(
    r"^(?:grand |report |net |overall )?totals?"
    r"(?: (?:debits?(?: ?(?:/|&|and|,) ?credits?)?|credits?|amounts?|balances?|for (?:the )?(?:period|report|year))"
    r")?$"
)


def is_total_label(value: Any) -> bool:
    """True if a cell reads TOTAL / Totals / Grand Total / Total Debits/Credits (case, a trailing colon ignored)."""
    if _is_blank(value):
        return False
    label = " ".join(str(value).strip().lower().rstrip(":").split())
    return label in _TOTAL_LABELS or bool(_TOTAL_LABEL_RE.match(label))


def is_labelled_totals_row_candidate(
    row: dict[str, Any],
    id_cols: list[str],
    debit_col: str | None,
    credit_col: str | None,
) -> bool:
    """True if ``row`` is labelled as a totals row (Sprint 917, MP-11).

    At least one account-identifier column reads TOTAL / Totals / Grand Total,
    every other identifier is blank, and an amount is non-zero. Whether it is
    dropped is decided by the caller: only when its amounts equal the sums of
    every other row (``totals_row_matches_sums``) — a real account named
    "Totals" keeps its balance.
    """
    if not id_cols or not debit_col or not credit_col:
        return False
    labels = [row.get(col) for col in id_cols]
    if not any(is_total_label(v) for v in labels):
        return False
    if not all(_is_blank(v) or is_total_label(v) for v in labels):
        return False
    return parse_amount(row.get(debit_col)) != 0 or parse_amount(row.get(credit_col)) != 0


TOTALS_MATCH_TOLERANCE = Decimal("0.01")


def totals_row_matches_sums(row_debit: Decimal, row_credit: Decimal, sum_debits: Decimal, sum_credits: Decimal) -> bool:
    """A labelled totals row is dropped only when it restates the column sums of the other rows."""
    return (
        abs(row_debit - sum_debits) < TOTALS_MATCH_TOLERANCE and abs(row_credit - sum_credits) < TOTALS_MATCH_TOLERANCE
    )


def select_totals_row(candidate_positions: list[int], row_count: int) -> int | None:
    """Pick the totals row from candidate positions in a file of ``row_count`` rows.

    Only a candidate among the last ``TOTALS_ROW_WINDOW`` rows qualifies (some
    exports put a separator or signature line after the Grand Total); of those,
    the last one is the totals row. Returns its 0-based position, or None.
    """
    in_window = [p for p in candidate_positions if row_count - TOTALS_ROW_WINDOW <= p < row_count]
    return max(in_window) if in_window else None


def detect_totals_row(
    rows: list[dict[str, Any]],
    column_names: list[str],
    debit_col: str | None,
    credit_col: str | None,
) -> int | None:
    """Detect the summary/totals row of a TB given as a complete row list.

    The row is a totals-row candidate (:func:`is_totals_row_candidate`) and is
    the last candidate in the final ``TOTALS_ROW_WINDOW`` rows
    (:func:`select_totals_row`). Returns its index, or None.
    """
    if not rows:
        return None
    id_cols = account_identifier_columns(column_names)
    n = len(rows)
    candidates = [
        idx
        for idx in range(max(0, n - TOTALS_ROW_WINDOW), n)
        if is_totals_row_candidate(rows[idx], id_cols, debit_col, credit_col)
    ]
    selected = select_totals_row(candidates, n)
    if selected is not None or not debit_col or not credit_col:
        return selected

    # Sprint 917 (MP-11): a row labelled TOTAL / Grand Total among the last rows,
    # dropped only when it restates the sums of every other row (the streaming
    # auditor applies the same rule, so preflight and analysis agree).
    for idx in range(n - 1, max(0, n - TOTALS_ROW_WINDOW) - 1, -1):
        if not is_labelled_totals_row_candidate(rows[idx], id_cols, debit_col, credit_col):
            continue
        sum_debits = sum((parse_amount(r.get(debit_col)) for i, r in enumerate(rows) if i != idx), Decimal("0"))
        sum_credits = sum((parse_amount(r.get(credit_col)) for i, r in enumerate(rows) if i != idx), Decimal("0"))
        if totals_row_matches_sums(
            parse_amount(rows[idx].get(debit_col)), parse_amount(rows[idx].get(credit_col)), sum_debits, sum_credits
        ):
            return idx
    return None


def exclude_totals_row(
    rows: list[dict[str, Any]],
    column_names: list[str],
    debit_col: str | None,
    credit_col: str | None,
) -> tuple[list[dict[str, Any]], int | None]:
    """Convenience wrapper: detect and remove the totals row in one call.

    Returns `(filtered_rows, excluded_index)`. If no totals row is detected,
    returns the original list and None. The original `rows` list is never
    mutated.
    """
    idx = detect_totals_row(rows, column_names, debit_col, credit_col)
    if idx is None:
        return rows, None
    return rows[:idx] + rows[idx + 1 :], idx
