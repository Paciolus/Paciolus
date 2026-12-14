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
from decimal import ROUND_HALF_UP, Decimal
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


# ═══════════════════════════════════════════════════════════════
# Subtotal rows (Sprint 943, TB evaluation c21)
# ═══════════════════════════════════════════════════════════════
#
# Trial balances prepared in Excel (and Xero-style exports) carry section
# subtotals — "Total Current Assets", "Subtotal - Liabilities". Read as
# accounts they were summed with the detail and inflated every total. The
# Sprint 937 rule drops only a grand-totals row equal to the sums of every
# other row, so it never matches a subtotal.
#
# A row is dropped as a subtotal only when all of these hold:
#   1. its label reads like a subtotal (``is_subtotal_label``) and every other
#      account-identifier cell is blank — so it has no account number;
#   2. it has a non-zero amount;
#   3. its amounts equal the sum of the detail rows from a section start up to
#      the row just above it (``SubtotalDetector``). A section starts at the top
#      of the file (sheet), after a header or spacer row (no account number,
#      no amounts) and after a subtotal already dropped. Starts stay open, so a
#      "Total Assets" after "Total Current Assets" and "Total Fixed Assets"
#      matches the run from the top of the assets section (nested subtotals).
#
# Matching: first gross (debit total and credit total both equal, within the
# 0.01 tolerance); if the subtotal shows one figure in one column, also net
# (debit minus credit equal) — a section such as fixed assets is often
# subtotalled as one net figure ("Total Fixed Assets 48,000" for equipment
# 60,000 Dr and accumulated depreciation 12,000 Cr).
#
# Guard against a coincidence: the run must begin at a section start, not at
# any earlier row. A real account labelled "Total ..." with no number keeps its
# balance unless its amount happens to equal the whole section above it —
# never on the label alone. Each row costs O(1): prefix sums of the detail
# rows and a hash set of the prefix values at every section start.

_SUBTOTAL_LABEL_RE = re.compile(
    r"^(?:"
    r"sub[- ]?totals?(?:$|[\s:\-\u2013\u2014(].*)"  # Subtotal / Sub-total / Sub total [- Assets]
    r"|totals?(?: ?[:\-\u2013\u2014] ?| )[a-z0-9(].*"  # Total Current Assets / Total - Liabilities / Total: Revenue
    r")$"
)


def _normalise_label(value: Any) -> str:
    return " ".join(str(value).strip().lower().rstrip(":").split())


def is_subtotal_label(value: Any) -> bool:
    """True if a cell reads like a section subtotal.

    Recognised (case, spacing and a trailing colon ignored):
      - "Subtotal", "Sub-total", "Sub total", optionally followed by text
        ("Subtotal - Assets", "Sub-total: Payroll");
      - "Total" / "Totals" followed by words ("Total Current Assets",
        "Total Operating Expenses", "Total - Liabilities", "Total: Revenue",
        QuickBooks' "Total 1000 Checking").
    A grand-totals label ("Total", "Grand Total", "Total Debits/Credits",
    "Total for the Period" — :func:`is_total_label`) is not a subtotal; the
    Sprint 937 rule handles it.
    """
    if _is_blank(value):
        return False
    label = _normalise_label(value)
    if not label or is_total_label(label):
        return False
    return bool(_SUBTOTAL_LABEL_RE.match(label))


def subtotal_row_label(row: dict[str, Any], id_cols: list[str]) -> str | None:
    """The subtotal label of ``row`` when its identifier cells read as a subtotal row.

    At least one account-identifier cell is a subtotal label and every other
    one is blank (or the same kind of label) — a row carrying an account
    number is never a subtotal. Returns the label as written, else None.
    """
    if not id_cols:
        return None
    values = [row.get(col) for col in id_cols]
    label = next((v for v in values if is_subtotal_label(v)), None)
    if label is None:
        return None
    if not all(_is_blank(v) or is_subtotal_label(v) for v in values):
        return None
    return str(label).strip()


def subtotal_id_columns(column_names: list[str], *detected: str | None) -> list[str]:
    """The identifier columns checked for a subtotal row: the header-name ones plus the detected ones.

    Codex #439: ``account_identifier_columns`` knows headers by name, so an account number
    under a header it does not list (``GL_Code``, or a user-mapped ``ID``) was not checked,
    and a numbered account named "Total Return Swap Receivable" could be dropped as a
    subtotal. The columns the detector (or the user's mapping) chose are always included,
    so a row with an account number is never a subtotal.
    """
    cols = account_identifier_columns(column_names)
    for col in detected:
        if col and col in column_names and col not in cols:
            cols.append(col)
    return cols


def _cents(value: Decimal) -> Decimal:
    return value.quantize(TOTALS_MATCH_TOLERANCE, rounding=ROUND_HALF_UP)


class SubtotalDetector:
    """Decides, row by row in file order, whether a subtotal-labelled row restates the detail above it.

    Feed every row in order: :meth:`section_start` for a header or spacer row,
    :meth:`is_subtotal` for a row with a subtotal label (it adds the row as
    detail itself when it does not match), :meth:`add_detail` for every other
    row. State is a pair of running sums and two hash sets, so a file of any
    length streams through in O(1) per row and chunk boundaries do not matter.
    """

    def __init__(self) -> None:
        self._debits = Decimal("0")
        self._credits = Decimal("0")
        self._gross_starts: set[tuple[Decimal, Decimal]] = set()
        self._net_starts: set[Decimal] = set()
        self.section_start()

    def section_start(self) -> None:
        """A section may begin here (top of file, header or spacer row, after a subtotal)."""
        self._gross_starts.add((_cents(self._debits), _cents(self._credits)))
        self._net_starts.add(_cents(self._debits - self._credits))

    def add_detail(self, debit: Decimal, credit: Decimal) -> None:
        self._debits += debit
        self._credits += credit

    def add_details(self, debit_total: Decimal, credit_total: Decimal) -> None:
        """Several detail rows at once (their column sums)."""
        self.add_detail(debit_total, credit_total)

    def is_subtotal(self, debit: Decimal, credit: Decimal) -> bool:
        """True (and a new section starts) if the amounts equal the run since a section start.

        Gross match first; a one-column figure is also tried as a net figure.
        When it does not match the row is an ordinary account and is added as
        detail.
        """
        if debit == 0 and credit == 0:
            self.add_detail(debit, credit)
            return False
        matched = (_cents(self._debits - debit), _cents(self._credits - credit)) in self._gross_starts
        if not matched and (debit == 0 or credit == 0):
            matched = _cents((self._debits - self._credits) - (debit - credit)) in self._net_starts
        if matched:
            self.section_start()
            return True
        self.add_detail(debit, credit)
        return False


SUBTOTAL_ROWS_REPORTED = 200
"""At most this many dropped subtotal rows are named in the response (all are counted)."""


def subtotal_row_entry(label: str, debit: Decimal, credit: Decimal) -> dict[str, str]:
    """How a dropped subtotal row is reported: its label and amounts."""
    return {"label": label, "debit": f"{_cents(debit):.2f}", "credit": f"{_cents(credit):.2f}"}


def detect_subtotal_rows(
    rows: list[dict[str, Any]],
    column_names: list[str],
    debit_col: str | None,
    credit_col: str | None,
    number_col: str | None = None,
    account_cols: tuple[str | None, ...] = (),
) -> list[int]:
    """Indices of the subtotal rows of a TB given as a complete row list (preflight).

    ``number_col`` is the account-number column when the file also has a
    separate name column; a header or spacer row is one with no amounts and
    a blank number (any row with no amounts when there is no number column).
    The streaming auditor applies the same rule chunk by chunk. ``account_cols`` are the
    detected account-number and account-name columns (see :func:`subtotal_id_columns`).
    """
    if not rows or not debit_col or not credit_col:
        return []
    id_cols = subtotal_id_columns(column_names, number_col, *account_cols)
    if not id_cols:
        return []
    detector = SubtotalDetector()
    found: list[int] = []
    for idx, row in enumerate(rows):
        debit = parse_amount(row.get(debit_col))
        credit = parse_amount(row.get(credit_col))
        if subtotal_row_label(row, id_cols) is not None:
            if detector.is_subtotal(debit, credit):
                found.append(idx)
            continue
        if debit == 0 and credit == 0 and (number_col is None or _is_blank(row.get(number_col))):
            detector.section_start()
            continue
        detector.add_detail(debit, credit)
    return found
