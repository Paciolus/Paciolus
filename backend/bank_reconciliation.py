"""
Bank Reconciliation Engine — Sprint 77

Reconciles bank statement transactions against general ledger entries.
Supports column auto-detection, exact matching (V1), and CSV export.

ZERO-STORAGE COMPLIANCE:
- All files processed in-memory only
- Reconciliation results are ephemeral (computed on demand)
- No raw transaction data is stored

Audit Standards References:
- ISA 500: Audit Evidence (reconciling the client's own bank and ledger records)
- ISA 330: The Auditor's Responses to the Assessed Risks
(Sprint 837: an unregistered PCAOB AS 2301 reference was removed. A bank
confirmation under ISA 505 / AS 2310 is a separate procedure, not this tool.)
"""

import heapq
import math
import re
from bisect import bisect_left, bisect_right
from collections.abc import Iterator
from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import Decimal, getcontext
from enum import Enum
from io import StringIO
from typing import Any, Optional

from shared.column_detector import ColumnFieldConfig, detect_columns
from shared.filenames import number_cell, safe_csv_writer, sanitize_csv_value
from shared.methodology_record import MethodologyRecord, build_methodology_record
from shared.monetary import quantize_monetary
from shared.parsing_helpers import parse_date, safe_decimal, safe_str, with_parse_memo
from shared.plurals import counted
from shared.testing_enums import score_to_risk_tier


def _money(value: Decimal | float | int | None) -> float:
    """Sprint 766: serialize a monetary value at the response boundary.

    Quantizes to 2dp ROUND_HALF_UP via ``quantize_monetary`` and returns a
    Python float so JSON wire format is unchanged.  Replaces the
    pre-existing ``round(value, 2)`` patterns which used Python's
    banker's rounding (HALF_EVEN) at the boundary.
    """
    if value is None:
        return 0.0
    return float(quantize_monetary(value))


# =============================================================================
# ENUMS & CONFIG
# =============================================================================


class MatchType(str, Enum):
    """Type of reconciliation match."""

    MATCHED = "matched"
    SPLIT = "split"  # Sprint 639: one bank txn → multiple ledger txns
    BANK_ONLY = "bank_only"
    LEDGER_ONLY = "ledger_only"


class SuggestedJEKind(str, Enum):
    """Sprint 639: Category of auto-proposed journal entry for unmatched bank items."""

    BANK_FEE = "bank_fee"
    INTEREST_INCOME = "interest_income"
    INTEREST_EXPENSE = "interest_expense"
    NSF_CHARGE = "nsf_charge"
    WIRE_FEE = "wire_fee"
    SERVICE_CHARGE = "service_charge"
    OVERDRAFT = "overdraft"
    OTHER = "other"


# Documented defaults for bank-rec thresholds.  Sprint 763: kept in module
# scope so callers can introspect what the engine treats as "no caller
# override supplied".  Values mirror the historical hard-codes — the
# remediation is exposing them, not changing them.
DEFAULT_AMOUNT_TOLERANCE: Decimal = Decimal("0.01")
DEFAULT_BANK_REC_MATERIALITY: Decimal = Decimal("50000.00")
DEFAULT_BANK_REC_PERFORMANCE_MATERIALITY: Decimal = Decimal("50000.00")

# Sprint 999 (pre-launch prompt 8, CHG-08): the same-day transfer pair test
# (``_test_interbank_transfers``). Both sides of a pair must be AT OR ABOVE the
# threshold (inclusive: a $10,000.00 pair is in scope), and the two amounts must
# agree within the pairing tolerance. The memo, the follow-up text, the CSV and
# the applied-thresholds object all read these. PACIOLUS CONVENTION.
DEFAULT_INTERBANK_TRANSFER_THRESHOLD: Decimal = Decimal("10000.00")
DEFAULT_INTERBANK_PAIR_TOLERANCE: Decimal = Decimal("1.00")
INTERBANK_THRESHOLD_COMPARISON: str = "at or above"


def meets_interbank_threshold(amount: Decimal, threshold: Decimal) -> bool:
    """The inclusive comparison the transfer pair test applies to each side."""
    return amount >= threshold


def dollars_text(value: Decimal) -> str:
    """``$10,000`` for a whole-dollar amount, ``$10,000.50`` otherwise."""
    value = safe_decimal(value)
    return f"${value:,.0f}" if value == value.to_integral_value() else f"${value:,.2f}"


def describe_interbank_scope(
    threshold: Decimal = DEFAULT_INTERBANK_TRANSFER_THRESHOLD,
    tolerance: Decimal = DEFAULT_INTERBANK_PAIR_TOLERANCE,
) -> str:
    """``at or above $10,000, with the two amounts agreeing within $1.00``."""
    return (
        f"{INTERBANK_THRESHOLD_COMPARISON} {dollars_text(threshold)}, "
        f"with the two amounts agreeing within ${safe_decimal(tolerance):,.2f}"
    )


def interbank_thresholds_applied(active_thresholds: Optional[dict]) -> tuple[Decimal, Decimal]:
    """``(threshold, tolerance)`` from a run's applied thresholds.

    A result exported before Sprint 999 has neither key; the engine applied the
    defaults then (they were hard-coded), so the defaults are what it used.
    """
    thresholds = active_thresholds or {}
    threshold = thresholds.get("interbank_transfer_threshold")
    tolerance = thresholds.get("interbank_pair_tolerance")
    return (
        safe_decimal(threshold) if threshold is not None else DEFAULT_INTERBANK_TRANSFER_THRESHOLD,
        safe_decimal(tolerance) if tolerance is not None else DEFAULT_INTERBANK_PAIR_TOLERANCE,
    )


# Sprint 833 (CEO decision 2, Sprint 815 item 2): the split-match pass
# combines 2-4 ledger items per bank item, so its cost grows with the fourth
# power of the candidate pool -- 80 same-day candidates took ~2s per bank
# item, 200 was 64.7M combinations. The pool is first narrowed losslessly
# (date window, same sign, no piece larger than the bank amount), then capped
# at this many candidates, nearest-dated first. 20 candidates is at most
# 6,175 combinations per bank item. PACIOLUS CONVENTION -- no auditing
# standard prescribes a search bound. A bank item whose pool exceeded the cap
# and found no split stays an open reconciling item and is counted in the
# result's ``split_search`` disclosure; nothing is cleared because of the cap.
DEFAULT_SPLIT_MATCH_MAX_CANDIDATES: int = 20

# Sprint 1098 (pre-launch order 22): rules no setting changes, named so the tests, the score and the
# methodology record read the same value. All are Paciolus conventions. Changing one changes the
# methodology version.
STALE_DEPOSIT_DAYS = 10
STALE_DEPOSIT_HIGH_DAYS = 30
STALE_CHECK_DAYS = 90
AGING_FIRST_DAYS = 10
AGING_SECOND_DAYS = 30
DIFFERENCE_TOLERANCE = Decimal("0.01")
OUTSTANDING_MANY_COUNT = 20
OUTSTANDING_SOME_COUNT = 10
# Points added to the diagnostic score (at most 100).
SCORE_POINTS: dict[str, int] = {
    "difference": 15,
    "difference_above_performance_materiality": 10,
    "outstanding_many": 8,
    "outstanding_some": 4,
    "stale_deposits": 6,
    "stale_checks": 4,
    "nsf_items": 10,
    "interbank_transfers": 15,
    "high_value_transactions": 5,
}
SCORE_MAX = 100


@dataclass
class BankRecConfig:
    """Configurable thresholds for bank reconciliation.

    Sprint 763 (RPT-10 finish): monetary fields are stored as ``Decimal``
    for precision-safe comparison.  The route layer still passes
    ``float`` from form fields; ``__post_init__`` coerces via
    ``safe_decimal`` for backward compatibility.
    """

    amount_tolerance: Decimal = field(default_factory=lambda: DEFAULT_AMOUNT_TOLERANCE)
    date_tolerance_days: int = 0
    materiality: Decimal = field(default_factory=lambda: DEFAULT_BANK_REC_MATERIALITY)
    performance_materiality: Decimal = field(default_factory=lambda: DEFAULT_BANK_REC_PERFORMANCE_MATERIALITY)
    # Sprint 833: candidate-pool cap for the split-match pass (see
    # DEFAULT_SPLIT_MATCH_MAX_CANDIDATES). The split date window is
    # ``date_tolerance_days`` -- 0 means same day, as in the one-to-one pass.
    split_match_max_candidates: int = DEFAULT_SPLIT_MATCH_MAX_CANDIDATES
    # Sprint 999: the same-day transfer pair test (see DEFAULT_INTERBANK_*).
    interbank_transfer_threshold: Decimal = field(default_factory=lambda: DEFAULT_INTERBANK_TRANSFER_THRESHOLD)
    interbank_pair_tolerance: Decimal = field(default_factory=lambda: DEFAULT_INTERBANK_PAIR_TOLERANCE)

    def __post_init__(self) -> None:
        # Coerce float / int / str inputs to Decimal so monetary
        # comparisons downstream stay in Decimal space.  Negative
        # thresholds are rejected explicitly — they would invert the
        # high-value test.
        self.amount_tolerance = safe_decimal(self.amount_tolerance)
        self.materiality = safe_decimal(self.materiality)
        self.performance_materiality = safe_decimal(self.performance_materiality)
        self.interbank_transfer_threshold = safe_decimal(self.interbank_transfer_threshold)
        self.interbank_pair_tolerance = safe_decimal(self.interbank_pair_tolerance)
        if self.interbank_transfer_threshold < 0 or self.interbank_pair_tolerance < 0:
            raise ValueError(
                "BankRecConfig interbank thresholds must be non-negative; got "
                f"interbank_transfer_threshold={self.interbank_transfer_threshold}, "
                f"interbank_pair_tolerance={self.interbank_pair_tolerance}"
            )
        if self.amount_tolerance < 0 or self.materiality < 0 or self.performance_materiality < 0:
            raise ValueError(
                "BankRecConfig thresholds must be non-negative; got "
                f"amount_tolerance={self.amount_tolerance}, "
                f"materiality={self.materiality}, "
                f"performance_materiality={self.performance_materiality}"
            )
        if self.split_match_max_candidates < 2:
            raise ValueError(f"split_match_max_candidates must be at least 2; got {self.split_match_max_candidates}")


# =============================================================================
# COLUMN DETECTION
# =============================================================================

# Weighted regex patterns: (pattern, weight, is_exact)

BANK_DATE_PATTERNS = [
    (r"^date$", 1.0, True),
    (r"^transaction\s*date$", 0.98, True),
    (r"^trans\s*date$", 0.95, True),
    (r"^posting\s*date$", 0.95, True),
    (r"^post\s*date$", 0.90, True),
    (r"^value\s*date$", 0.90, True),
    (r"^effective\s*date$", 0.88, True),
    (r"^entry\s*date$", 0.85, True),
    (r"^cleared\s*date$", 0.85, True),
    (r"^settlement\s*date$", 0.82, True),
    (r"^book\s*date$", 0.80, True),
    (r"^gl\s*date$", 0.80, True),
    (r"^journal\s*date$", 0.78, True),
    (r"date", 0.55, False),
]

BANK_AMOUNT_PATTERNS = [
    (r"^amount$", 0.95, True),
    (r"^transaction\s*amount$", 1.0, True),
    (r"^trans\s*amount$", 0.95, True),
    (r"^debit\s*amount$", 0.85, True),
    (r"^credit\s*amount$", 0.85, True),
    (r"^net\s*amount$", 0.90, True),
    (r"^total\s*amount$", 0.88, True),
    (r"^deposit$", 0.80, True),
    (r"^withdrawal$", 0.80, True),
    (r"^debit$", 0.78, True),
    (r"^credit$", 0.78, True),
    (r"amount", 0.55, False),
]

BANK_DESCRIPTION_PATTERNS = [
    (r"^description$", 1.0, True),
    (r"^transaction\s*description$", 0.98, True),
    (r"^trans\s*description$", 0.95, True),
    (r"^memo$", 0.90, True),
    (r"^narrative$", 0.90, True),
    (r"^narration$", 0.90, True),
    (r"^particulars$", 0.85, True),
    (r"^details$", 0.85, True),
    (r"^payee$", 0.80, True),
    (r"^remarks$", 0.78, True),
    (r"^comment$", 0.75, True),
    (r"description", 0.55, False),
    (r"memo", 0.50, False),
]

BANK_REFERENCE_PATTERNS = [
    (r"^reference$", 1.0, True),
    (r"^ref$", 0.95, True),
    (r"^ref\s*number$", 0.98, True),
    (r"^ref\s*no$", 0.95, True),
    (r"^reference\s*number$", 0.98, True),
    (r"^check\s*number$", 0.90, True),
    (r"^check\s*no$", 0.88, True),
    (r"^cheque\s*number$", 0.90, True),
    (r"^cheque\s*no$", 0.88, True),
    (r"^transaction\s*id$", 0.85, True),
    (r"^trans\s*id$", 0.82, True),
    (r"^document\s*number$", 0.80, True),
    (r"^doc\s*no$", 0.78, True),
    (r"reference", 0.55, False),
    (r"ref.?n", 0.50, False),
]

BANK_BALANCE_PATTERNS = [
    (r"^balance$", 1.0, True),
    (r"^running\s*balance$", 0.98, True),
    (r"^closing\s*balance$", 0.95, True),
    (r"^available\s*balance$", 0.92, True),
    (r"^ledger\s*balance$", 0.90, True),
    (r"^book\s*balance$", 0.88, True),
    (r"^ending\s*balance$", 0.88, True),
    (r"balance", 0.55, False),
]

# Column field configs for shared detector — priority ordering prevents
# generic patterns from stealing specific columns
BANK_COLUMN_CONFIGS = [
    ColumnFieldConfig("reference_column", BANK_REFERENCE_PATTERNS, priority=10),
    ColumnFieldConfig("balance_column", BANK_BALANCE_PATTERNS, priority=20),
    ColumnFieldConfig(
        "date_column", BANK_DATE_PATTERNS, required=True, missing_note="Could not identify a Date column", priority=30
    ),
    ColumnFieldConfig(
        "amount_column",
        BANK_AMOUNT_PATTERNS,
        required=True,
        missing_note="Could not identify an Amount column",
        priority=40,
    ),
    ColumnFieldConfig("description_column", BANK_DESCRIPTION_PATTERNS, priority=50),
]


@dataclass
class BankColumnDetectionResult:
    """Result of bank/ledger column detection."""

    date_column: Optional[str] = None
    amount_column: Optional[str] = None
    description_column: Optional[str] = None
    reference_column: Optional[str] = None
    balance_column: Optional[str] = None

    overall_confidence: float = 0.0
    all_columns: list[str] = field(default_factory=list)
    detection_notes: list[str] = field(default_factory=list)

    @property
    def requires_mapping(self) -> bool:
        return self.overall_confidence < 0.70

    def to_dict(self) -> dict:
        return {
            "date_column": self.date_column,
            "amount_column": self.amount_column,
            "description_column": self.description_column,
            "reference_column": self.reference_column,
            "balance_column": self.balance_column,
            "overall_confidence": round(self.overall_confidence, 2),
            "requires_mapping": self.requires_mapping,
            "all_columns": self.all_columns,
            "detection_notes": self.detection_notes,
        }


def detect_bank_columns(column_names: list[str]) -> BankColumnDetectionResult:
    """Detect bank/ledger columns using weighted pattern matching.

    Uses shared column detector with greedy assignment and specificity ordering.
    """
    detection = detect_columns(column_names, BANK_COLUMN_CONFIGS)

    result = BankColumnDetectionResult(all_columns=detection.all_columns)
    result.date_column = detection.get_column("date_column")
    result.amount_column = detection.get_column("amount_column")
    result.description_column = detection.get_column("description_column")
    result.reference_column = detection.get_column("reference_column")
    result.balance_column = detection.get_column("balance_column")

    # Calculate overall confidence (min of required-column confidences)
    required_confidences = [
        detection.get_confidence("date_column") if result.date_column else 0.0,
        detection.get_confidence("amount_column") if result.amount_column else 0.0,
    ]
    result.overall_confidence = min(required_confidences) if required_confidences else 0.0
    result.detection_notes = detection.detection_notes
    return result


# =============================================================================
# DATA MODELS
# =============================================================================


@dataclass
class BankTransaction:
    """A single transaction from the bank statement."""

    date: Optional[str] = None
    description: str = ""
    amount: Decimal = Decimal("0")
    reference: Optional[str] = None
    row_number: int = 0

    def __post_init__(self) -> None:
        if isinstance(self.amount, (int, float)):
            self.amount = Decimal(str(self.amount))

    def to_dict(self) -> dict:
        return {
            "date": self.date,
            "description": self.description,
            "amount": self.amount,
            "reference": self.reference,
            "row_number": self.row_number,
        }


@dataclass
class LedgerTransaction:
    """A single transaction from the general ledger."""

    date: Optional[str] = None
    description: str = ""
    amount: Decimal = Decimal("0")
    reference: Optional[str] = None
    row_number: int = 0

    def __post_init__(self) -> None:
        if isinstance(self.amount, (int, float)):
            self.amount = Decimal(str(self.amount))

    def to_dict(self) -> dict:
        return {
            "date": self.date,
            "description": self.description,
            "amount": self.amount,
            "reference": self.reference,
            "row_number": self.row_number,
        }


@dataclass
class ReconciliationMatch:
    """A single reconciliation match or unmatched item.

    Sprint 639: `ledger_txns` carries the list of ledger transactions
    when ``match_type`` is ``SPLIT`` (one bank txn → multiple ledger
    txns summing within tolerance). For the legacy one-to-one and
    unmatched cases it remains empty and ``ledger_txn`` is the single
    entry as before.
    """

    bank_txn: Optional[BankTransaction] = None
    ledger_txn: Optional[LedgerTransaction] = None
    match_type: MatchType = MatchType.MATCHED
    match_confidence: float = 0.0
    ledger_txns: list[LedgerTransaction] = field(default_factory=list)  # Sprint 639
    # Sprint 833: True on a BANK_ONLY item whose split-match candidate pool
    # exceeded ``split_match_max_candidates`` -- the 2-4 item split search
    # did not try every candidate, so a split may exist that was not found.
    split_search_limited: bool = False

    def to_dict(self) -> dict:
        result = {
            "bank_txn": self.bank_txn.to_dict() if self.bank_txn else None,
            "ledger_txn": self.ledger_txn.to_dict() if self.ledger_txn else None,
            "match_type": self.match_type.value,
            "match_confidence": round(self.match_confidence, 2),
        }
        if self.ledger_txns:
            result["ledger_txns"] = [t.to_dict() for t in self.ledger_txns]
        if self.split_search_limited:
            result["split_search_limited"] = True
        return result


@dataclass
class SuggestedJE:
    """Sprint 639: A suggested journal entry for an unmatched bank-only item.

    The engine classifies the bank description into a ``SuggestedJEKind``
    and proposes a debit / credit account pair. The engine does not book
    the JE — the practitioner reviews and posts. Proposed accounts are
    generic (e.g. "Bank Service Fees") so the caller can map to the
    client's chart of accounts.
    """

    bank_txn: BankTransaction
    kind: SuggestedJEKind
    debit_account: str
    credit_account: str
    amount: Decimal
    description: str
    confidence: float  # 0.0–1.0; non-monetary, stays float

    def __post_init__(self) -> None:
        # Sprint 766: coerce amount to Decimal (engine generators may
        # construct with float for legacy reasons).
        self.amount = safe_decimal(self.amount)

    def to_dict(self) -> dict:
        return {
            "bank_txn": self.bank_txn.to_dict(),
            "kind": self.kind.value,
            "debit_account": self.debit_account,
            "credit_account": self.credit_account,
            "amount": _money(self.amount),
            "description": self.description,
            "confidence": round(self.confidence, 2),
        }


@dataclass
class ReconciliationSummary:
    """Summary of reconciliation results.

    Sprint 766: monetary fields are stored as ``Decimal`` for
    precision-safe arithmetic.  ``__post_init__`` coerces float / int /
    str inputs via ``safe_decimal`` for backward compatibility with
    callers that still pass floats (e.g., the CSV-export route that
    rebuilds the summary from a JSON request body).
    """

    matched_count: int = 0
    matched_amount: Decimal = field(default_factory=lambda: Decimal("0"))
    bank_only_count: int = 0
    bank_only_amount: Decimal = field(default_factory=lambda: Decimal("0"))
    ledger_only_count: int = 0
    ledger_only_amount: Decimal = field(default_factory=lambda: Decimal("0"))
    reconciling_difference: Decimal = field(default_factory=lambda: Decimal("0"))
    total_bank: Decimal = field(default_factory=lambda: Decimal("0"))
    total_ledger: Decimal = field(default_factory=lambda: Decimal("0"))
    matches: list[ReconciliationMatch] = field(default_factory=list)

    def __post_init__(self) -> None:
        # Coerce any float / int / str inputs to Decimal so arithmetic
        # downstream (diagnostic score, CSV export) stays in Decimal space.
        self.matched_amount = safe_decimal(self.matched_amount)
        self.bank_only_amount = safe_decimal(self.bank_only_amount)
        self.ledger_only_amount = safe_decimal(self.ledger_only_amount)
        self.reconciling_difference = safe_decimal(self.reconciling_difference)
        self.total_bank = safe_decimal(self.total_bank)
        self.total_ledger = safe_decimal(self.total_ledger)

    def to_dict(self) -> dict:
        # Sprint 766: HALF_UP quantization at the wire boundary (was
        # round(x, 2) which is HALF_EVEN under Python's default).
        return {
            "matched_count": self.matched_count,
            "matched_amount": _money(self.matched_amount),
            "bank_only_count": self.bank_only_count,
            "bank_only_amount": _money(self.bank_only_amount),
            "ledger_only_count": self.ledger_only_count,
            "ledger_only_amount": _money(self.ledger_only_amount),
            "reconciling_difference": _money(self.reconciling_difference),
            "total_bank": _money(self.total_bank),
            "total_ledger": _money(self.total_ledger),
            "matches": [m.to_dict() for m in self.matches],
        }


@dataclass
class BankRecResult:
    """Complete result of bank reconciliation."""

    summary: ReconciliationSummary
    bank_column_detection: BankColumnDetectionResult
    ledger_column_detection: BankColumnDetectionResult
    rec_tests: list["RecTestResult"] = field(default_factory=list)
    outstanding_aging: list["OutstandingItemsAging"] = field(default_factory=list)
    composite_score: Optional[dict] = None
    suggested_journal_entries: list[SuggestedJE] = field(default_factory=list)  # Sprint 639
    # Sprint 763 (RPT-10 finish): the materiality / performance materiality
    # / amount tolerance the engine actually applied, plus a source tag
    # ("caller" | "default") so memos, PDFs, and audit workpapers can
    # disclose what shaped the high-value test and the diagnostic score.
    active_thresholds: Optional[dict] = None
    # Sprint 833: how the split-match search was bounded and how many open
    # bank items it could not search exhaustively. See split_search_disclosure.
    split_search: Optional[dict] = None
    methodology: Optional[MethodologyRecord] = None  # Sprint 1098: what this run applied

    def to_dict(self) -> dict:
        result: dict = {
            "summary": self.summary.to_dict(),
            "bank_column_detection": self.bank_column_detection.to_dict(),
            "ledger_column_detection": self.ledger_column_detection.to_dict(),
        }
        if self.rec_tests:
            result["rec_tests"] = [t.to_dict() for t in self.rec_tests]
        if self.outstanding_aging:
            result["outstanding_aging"] = [a.to_dict() for a in self.outstanding_aging]
        if self.composite_score is not None:
            result["composite_score"] = self.composite_score
        if self.suggested_journal_entries:
            result["suggested_journal_entries"] = [je.to_dict() for je in self.suggested_journal_entries]
        if self.active_thresholds is not None:
            result["active_thresholds"] = self.active_thresholds
        if self.split_search is not None:
            result["split_search"] = self.split_search
        if self.methodology is not None:
            result["methodology"] = self.methodology.to_dict()
        return result


# =============================================================================
# =============================================================================
# PARSING
# =============================================================================


def parse_bank_transactions(
    rows: list[dict],
    detection: BankColumnDetectionResult,
) -> list[BankTransaction]:
    """Parse raw bank statement rows into BankTransaction objects."""
    transactions: list[BankTransaction] = []

    for idx, row in enumerate(rows):
        txn = BankTransaction(row_number=idx + 1)

        if detection.date_column:
            txn.date = safe_str(row.get(detection.date_column))
        if detection.amount_column:
            txn.amount = safe_decimal(row.get(detection.amount_column))
        if detection.description_column:
            txn.description = safe_str(row.get(detection.description_column)) or ""
        if detection.reference_column:
            txn.reference = safe_str(row.get(detection.reference_column))

        transactions.append(txn)

    return transactions


def parse_ledger_transactions(
    rows: list[dict],
    detection: BankColumnDetectionResult,
) -> list[LedgerTransaction]:
    """Parse raw ledger rows into LedgerTransaction objects."""
    transactions: list[LedgerTransaction] = []

    for idx, row in enumerate(rows):
        txn = LedgerTransaction(row_number=idx + 1)

        if detection.date_column:
            txn.date = safe_str(row.get(detection.date_column))
        if detection.amount_column:
            txn.amount = safe_decimal(row.get(detection.amount_column))
        if detection.description_column:
            txn.description = safe_str(row.get(detection.description_column)) or ""
        if detection.reference_column:
            txn.reference = safe_str(row.get(detection.reference_column))

        transactions.append(txn)

    return transactions


# =============================================================================
# MATCHING (V1 — Exact)
# =============================================================================


def _cent_key(amount: Decimal) -> int:
    """Whole cents of ``amount``, rounded half-up (the matching bucket key)."""
    return int(quantize_monetary(amount) * 100)


class _OpenLedgerRun:
    """Ledger entries of one cent bucket, date and sign, in the one-to-one pass's candidate order.

    Pre-launch order 15 (item 15B). Entries are sorted by (-abs(amount),
    ledger index), the order the old pass tried them in within a bucket, and
    stay in place when consumed: ``_next_open`` (union-find with path halving)
    jumps over consumed entries, so a run of consumed entries is crossed in
    near-constant time instead of one by one.

    Every entry has the same sign, so -abs(amount) order is amount order
    (descending for a non-negative run, ascending for a negative one). The
    entries passing ``abs(bank - ledger) <= tolerance`` (Decimal, rounding is
    monotone) are therefore one contiguous stretch of the run, and the first
    open entry at or after the stretch's start is the run's first passing
    entry, or there is none.
    """

    __slots__ = ("entries", "negative", "_parent")

    def __init__(self, entries: list[tuple[int, LedgerTransaction]], negative: bool) -> None:
        entries.sort(key=lambda e: (-abs(e[1].amount), e[0]))
        self.entries = entries
        self.negative = negative
        self._parent = list(range(len(entries) + 1))

    def _next_open(self, i: int) -> int:
        parent = self._parent
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    def consume(self, position: int) -> None:
        self._parent[position] = position + 1

    def first_passing(self, bank_amount: Decimal, tolerance: Decimal) -> Optional[int]:
        """Position of the first open entry within ``tolerance`` of ``bank_amount``, or None."""
        entries = self.entries

        def before_stretch(i: int) -> bool:
            # True on the run's leading entries that are too far on the run's
            # far side of the bank amount (too large when non-negative, too
            # negative when negative); monotone along the run.
            diff = bank_amount - entries[i][1].amount
            return diff > tolerance if self.negative else diff < -tolerance

        lo, hi = 0, len(entries)
        while lo < hi:
            mid = (lo + hi) // 2
            if before_stretch(mid):
                lo = mid + 1
            else:
                hi = mid
        position = self._next_open(lo)
        if position < len(entries) and not abs(bank_amount - entries[position][1].amount) > tolerance:
            return position
        return None


_ANY_DATE = object()  # run key for "every date" (used when the bank row has no date)


def _shift_date(day: date, days: int) -> date:
    """``day`` moved by ``days``, clamped to the representable range."""
    try:
        return day + timedelta(days=days)
    except OverflowError:
        return date.max if days > 0 else date.min


def match_transactions(
    bank_txns: list[BankTransaction],
    ledger_txns: list[LedgerTransaction],
    config: Optional[BankRecConfig] = None,
) -> list[ReconciliationMatch]:
    """Match bank transactions against ledger transactions.

    V1 Algorithm (Exact Matching):
    - Sort both lists by abs(amount) descending (greedy — largest first)
    - For each bank txn, find first unmatched ledger txn where:
      - Amount within tolerance
      - Dates match (within date_tolerance_days)
    - Remaining unmatched → BANK_ONLY / LEDGER_ONLY entries

    "First" is the candidate order the pass has always used: ledger entries
    whose half-up cent key is within ``ceil(tolerance * 100)`` cents of the
    bank amount's, by descending abs(amount), then cent key, then ledger
    order. Pre-launch order 15 (item 15B): the candidates are no longer
    copied and sorted per bank row. Unmatched ledger entries are indexed once
    by (cent key, date, sign) in that order (``_OpenLedgerRun``); each index
    run yields its first open entry within tolerance by binary search, and
    the bank row takes the earliest of those in the same order, which is the
    entry the old scan stopped at.
    """
    if config is None:
        config = BankRecConfig()

    matches: list[ReconciliationMatch] = []
    matched_ledger_indices: set[int] = set()
    matched_bank_indices: set[int] = set()

    # Pre-parse all dates once to avoid repeated parsing in the matching loop
    bank_dates: list[Optional[date]] = [parse_date(txn.date) for txn in bank_txns]
    ledger_dates: list[Optional[date]] = [parse_date(txn.date) for txn in ledger_txns]

    # Sprint 995: keys are cents rounded half-up (quantize_monetary). round()
    # was half-to-even, so 1250.005 and 1250.015 landed two cents apart and a
    # pair exactly one cent apart fell outside a one-cent probe.
    tolerance_cents = int(math.ceil(config.amount_tolerance * 100))
    tolerance = Decimal(str(config.amount_tolerance))
    date_tolerance = config.date_tolerance_days
    ledger_keys = [_cent_key(txn.amount) for txn in ledger_txns]

    # Runs per (cent key, date or None or _ANY_DATE, negative). Every entry is
    # in its own date's run and in the _ANY_DATE run of its bucket.
    grouped: dict[tuple[int, Any, bool], list[tuple[int, LedgerTransaction]]] = {}
    dates_by_key: dict[int, set[date]] = {}
    for ledger_idx, ledger_txn in enumerate(ledger_txns):
        key = ledger_keys[ledger_idx]
        negative = ledger_txn.amount < 0
        ledger_date = ledger_dates[ledger_idx]
        grouped.setdefault((key, ledger_date, negative), []).append((ledger_idx, ledger_txn))
        grouped.setdefault((key, _ANY_DATE, negative), []).append((ledger_idx, ledger_txn))
        if ledger_date is not None:
            dates_by_key.setdefault(key, set()).add(ledger_date)
    runs = {run_key: _OpenLedgerRun(entries, run_key[2]) for run_key, entries in grouped.items()}
    sorted_dates = {key: sorted(dates) for key, dates in dates_by_key.items()}
    # The cent keys that hold ledger entries; the probe range only visits these.
    ledger_key_list = sorted(set(ledger_keys))
    # Where each ledger entry sits, to consume it from both of its runs.
    placements: dict[int, list[tuple[_OpenLedgerRun, int]]] = {}
    for run in runs.values():
        for position, (ledger_idx, _txn) in enumerate(run.entries):
            placements.setdefault(ledger_idx, []).append((run, position))

    def eligible_runs(key: int, bank_date: Optional[date]) -> list[_OpenLedgerRun]:
        """Runs whose entries all pass the date check against ``bank_date``.

        No bank date, or no ledger date: the pair is allowed (dates not
        required). Otherwise a zero tolerance needs the same date and a
        positive one needs at most that many days apart (a negative one
        allows no dated pair).
        """
        found: list[_OpenLedgerRun] = []
        date_keys: list[Any]
        if bank_date is None:
            date_keys = [_ANY_DATE]
        else:
            date_keys = [None]
            dates = sorted_dates.get(key)
            if dates and date_tolerance >= 0:
                lo = bisect_left(dates, _shift_date(bank_date, -date_tolerance))
                hi = bisect_right(dates, _shift_date(bank_date, date_tolerance))
                date_keys.extend(dates[lo:hi])
        for date_key in date_keys:
            for negative in (False, True):
                run = runs.get((key, date_key, negative))
                if run is not None:
                    found.append(run)
        return found

    # Sort bank transactions by absolute amount descending (greedy — largest first)
    sorted_bank = sorted(
        enumerate(bank_txns),
        key=lambda x: abs(x[1].amount),
        reverse=True,
    )

    for bank_idx, bank_txn in sorted_bank:
        bank_date = bank_dates[bank_idx]
        target_cents = _cent_key(bank_txn.amount)

        best: Optional[tuple[tuple[Decimal, int, int], int]] = None
        first = bisect_left(ledger_key_list, target_cents - tolerance_cents)
        last = bisect_right(ledger_key_list, target_cents + tolerance_cents)
        for probe_key in ledger_key_list[first:last]:
            for run in eligible_runs(probe_key, bank_date):
                found_at = run.first_passing(bank_txn.amount, tolerance)
                if found_at is None:
                    continue
                ledger_idx, ledger_txn = run.entries[found_at]
                order = (-abs(ledger_txn.amount), probe_key, ledger_idx)
                if best is None or order < best[0]:
                    best = (order, ledger_idx)
        if best is None:
            continue

        ledger_idx = best[1]
        ledger_txn = ledger_txns[ledger_idx]
        matches.append(
            ReconciliationMatch(
                bank_txn=bank_txn,
                ledger_txn=ledger_txn,
                match_type=MatchType.MATCHED,
                match_confidence=1.0,
            )
        )
        matched_bank_indices.add(bank_idx)
        matched_ledger_indices.add(ledger_idx)
        for run, position in placements[ledger_idx]:
            run.consume(position)

    # Unmatched bank transactions → BANK_ONLY
    for bank_idx, bank_txn in enumerate(bank_txns):
        if bank_idx not in matched_bank_indices:
            matches.append(
                ReconciliationMatch(
                    bank_txn=bank_txn,
                    ledger_txn=None,
                    match_type=MatchType.BANK_ONLY,
                    match_confidence=0.0,
                )
            )

    # Unmatched ledger transactions → LEDGER_ONLY
    for ledger_idx, ledger_txn in enumerate(ledger_txns):
        if ledger_idx not in matched_ledger_indices:
            matches.append(
                ReconciliationMatch(
                    bank_txn=None,
                    ledger_txn=ledger_txn,
                    match_type=MatchType.LEDGER_ONLY,
                    match_confidence=0.0,
                )
            )

    # Sprint 639: Split-match pass — one bank txn ↔ multiple ledger txns.
    _split_match_pass(matches, config)

    return matches


# =============================================================================
# Sprint 639 — Split Matching (one bank txn → multiple ledger txns)
# =============================================================================


# Max number of ledger entries to combine into a single split match. Larger
# values explode the combinatorial search without improving precision.
_MAX_SPLIT_SET_SIZE = 4


def _sums_are_exact(amounts: list[Decimal]) -> bool:
    """True when every sum of these amounts is exact in the current Decimal context.

    All finite, and the largest possible sum (of every magnitude) spans fewer
    digits, from its leading digit down to the finest exponent present, than
    the context precision: then no addition among them rounds.
    """
    if not all(a.is_finite() for a in amounts):
        return False
    finest = min(int(a.as_tuple().exponent) for a in amounts)
    largest = sum((abs(a) for a in amounts), Decimal("0"))
    if largest == 0:
        return True
    return largest.adjusted() - finest + 1 < getcontext().prec


def _find_split_subset(
    target_amount: Decimal,
    candidates: list[tuple[int, LedgerTransaction]],
    tolerance: Decimal,
    max_size: int = _MAX_SPLIT_SET_SIZE,
) -> list[tuple[int, LedgerTransaction]] | None:
    """Find a subset of ``candidates`` summing to ``target_amount`` within tolerance.

    ``candidates`` is at most ``split_match_max_candidates`` long (Sprint
    830) -- the caller narrows and caps the pool -- so brute-force
    combinations up to ``max_size`` stay bounded. Returns None when no
    subset reconciles.

    The answer is the first subset in the order of ``itertools.combinations``
    over sizes 2, 3, 4. Pre-launch order 15 (item 15C): when every amount has
    one sign and every sum is exact (``_sums_are_exact``), the same order is
    walked depth-first and a prefix is skipped when no completion can land in
    [target - tolerance, target + tolerance]: its partial magnitude is already
    above the range's far end (each further piece only adds magnitude), or it
    plus the largest magnitudes still available cannot reach the near end.
    Every subset reached is checked in the old order, so the first in range is
    the old answer. Otherwise the old exhaustive loop runs.
    """
    amounts = [c[1].amount for c in candidates]
    lo, hi = target_amount - tolerance, target_amount + tolerance
    n = len(candidates)
    positive = all(a > 0 for a in amounts)
    negative = not positive and all(a < 0 for a in amounts)
    if n and (positive or negative) and _sums_are_exact(amounts + [lo, hi]):
        # Work with magnitudes; a negative split mirrors the range.
        mags = amounts if positive else [-a for a in amounts]
        low, high = (lo, hi) if positive else (-hi, -lo)
        # best[i][k]: the k largest magnitudes among positions >= i, summed.
        best: list[list[Decimal]] = []
        for i in range(n + 1):
            top = sorted(mags[i:], reverse=True)
            sums = [Decimal("0")]
            for m in top[:max_size]:
                sums.append(sums[-1] + m)
            best.append(sums)

        def first(start: int, remaining: int, partial: Decimal, chosen: list[int]) -> list[int] | None:
            for i in range(start, n - remaining + 1):
                total = partial + mags[i]
                if remaining == 1:
                    if low <= total <= high:
                        return [*chosen, i]
                    continue
                if total > high:
                    continue  # every completion only grows
                rest = best[i + 1]
                if len(rest) <= remaining - 1 or total + rest[remaining - 1] < low:
                    continue  # even the largest pieces left cannot reach the range
                found = first(i + 1, remaining - 1, total, [*chosen, i])
                if found is not None:
                    return found
            return None

        for size in range(2, min(max_size, n) + 1):
            picked = first(0, size, Decimal("0"), [])
            if picked is not None:
                return [candidates[i] for i in picked]
        return None

    from itertools import combinations

    for size in range(2, min(max_size, len(candidates)) + 1):
        for combo in combinations(range(len(candidates)), size):
            total = sum((amounts[i] for i in combo), Decimal("0"))
            if lo <= total <= hi:
                return [candidates[i] for i in combo]
    return None


def _run_items(keys: list[tuple[Decimal, int]], txns: list[LedgerTransaction], start: int) -> Iterator[tuple]:
    """(key, transaction) pairs of a split-index run from ``start`` on."""
    for k in range(start, len(keys)):
        yield keys[k], txns[k]


class _SplitCandidateIndex:
    """Open LEDGER_ONLY entries for the split pass, by sign and date, each run in (-abs(amount), position) order.

    Pre-launch order 15 (item 15C). The old pass walked every LEDGER_ONLY
    entry for every BANK_ONLY entry and then sorted the eligible ones. Here a
    bank entry reads only what can be eligible:

    - sign: a piece has the bank amount's sign and is never zero, so only the
      run for that sign is read (zero amounts are not indexed);
    - amount: a piece is at most abs(bank) + tolerance, and in -abs order the
      entries at or under that bound are one contiguous tail of the run
      (found by binary search);
    - date: with a bank date, only the undated run and the runs whose date is
      within ``date_tolerance_days`` (none when it is negative) are read;
      without one, the run holding every date.

    Each run is kept in the order the old pass ranked candidates by when the
    pool was over the cap (nearest date first, then larger pieces, then
    ledger order), so the first ``cap`` by that rank are read off the front of
    the runs, nearest dates first, without sorting the pool. Consumed entries
    are deleted from their runs.
    """

    def __init__(self, ledger_only: list[tuple[int, LedgerTransaction]], dates: dict[int, Optional[date]]) -> None:
        self._dates = dates
        self._runs: dict[tuple[bool, Any], tuple[list[tuple[Decimal, int]], list[LedgerTransaction]]] = {}
        grouped: dict[tuple[bool, Any], list[tuple[Decimal, int, LedgerTransaction]]] = {}
        dated: dict[bool, set[date]] = {False: set(), True: set()}
        self._where: dict[int, list[tuple[bool, Any]]] = {}
        for match_idx, ltx in ledger_only:
            if ltx.amount == 0:
                continue  # never a piece
            negative = ltx.amount < 0
            ldate = dates[match_idx]
            entry = (-abs(ltx.amount), match_idx, ltx)
            for run_key in ((negative, ldate), (negative, _ANY_DATE)):
                grouped.setdefault(run_key, []).append(entry)
            self._where[match_idx] = [(negative, ldate), (negative, _ANY_DATE)]
            if ldate is not None:
                dated[negative].add(ldate)
        for run_key, entries in grouped.items():
            entries.sort(key=lambda e: (e[0], e[1]))
            self._runs[run_key] = ([(e[0], e[1]) for e in entries], [e[2] for e in entries])
        self._sorted_dates = {sign: sorted(days) for sign, days in dated.items()}

    def remove(self, match_idx: int, amount: Decimal) -> None:
        key = (-abs(amount), match_idx)
        for run_key in self._where.pop(match_idx, ()):
            keys, txns = self._runs[run_key]
            k = bisect_left(keys, key)
            del keys[k]
            del txns[k]

    def _tail(self, run_key: tuple[bool, Any], limit: Decimal) -> tuple[int, list[tuple[Decimal, int]], list]:
        """Start of the run's entries with abs(amount) <= ``limit``, and the run."""
        run = self._runs.get(run_key)
        if run is None:
            return 0, [], []
        keys, txns = run
        # (-limit, -1) sorts before every (-limit, position): the first entry
        # with -abs(amount) >= -limit, i.e. abs(amount) <= limit.
        return bisect_left(keys, (-limit, -1)), keys, txns

    def candidates(
        self,
        target: Decimal,
        bank_date: Optional[date],
        limit: Decimal,
        date_tolerance: int,
        cap: int,
    ) -> tuple[list[tuple[int, LedgerTransaction]], bool]:
        """The old pass's candidate list for one bank entry, and whether the cap bit.

        At most ``cap`` eligible: all of them in ledger order. More: the first
        ``cap`` by the old rank (nearest date, undated last; larger pieces;
        ledger order).
        """
        negative = target < 0
        # Date-groups in rank order: (distance, [run keys at that distance]).
        groups: list[tuple[int, list[Any]]] = []
        if bank_date is None:
            groups.append((10**9, [_ANY_DATE]))
        else:
            if date_tolerance >= 0:
                days = self._sorted_dates[negative]
                lo = bisect_left(days, _shift_date(bank_date, -date_tolerance))
                hi = bisect_right(days, _shift_date(bank_date, date_tolerance))
                # Walk outward from the bank date: nearest first, both sides
                # of one distance together.
                mid = bisect_left(days, bank_date, lo, hi)
                left, right = mid - 1, mid
                while left >= lo or right < hi:
                    dl = (bank_date - days[left]).days if left >= lo else None
                    dr = (days[right] - bank_date).days if right < hi else None
                    distance = min(d for d in (dl, dr) if d is not None)
                    at: list[Any] = []
                    if dl == distance:
                        at.append(days[left])
                        left -= 1
                    if dr == distance:
                        at.append(days[right])
                        right += 1
                    groups.append((distance, at))
            groups.append((10**9, [None]))  # undated pieces pass the date filter and rank last

        tails = [[(date_key, *self._tail((negative, date_key), limit)) for date_key in keys] for _, keys in groups]
        total = sum(len(keys) - start for group in tails for _, start, keys, _ in group)
        if total <= cap:
            pool = [
                (keys[k][1], txns[k])
                for group in tails
                for _, start, keys, txns in group
                for k in range(start, len(keys))
            ]
            pool.sort(key=lambda pair: pair[0])
            return pool, False
        chosen: list[tuple[int, LedgerTransaction]] = []
        for group in tails:
            # Same distance: merge the runs by (-abs(amount), position).
            merged = heapq.merge(
                *(_run_items(keys, txns, start) for _, start, keys, txns in group),
                key=lambda item: item[0],
            )
            for (_neg_abs, match_idx), ltx in merged:
                chosen.append((match_idx, ltx))
                if len(chosen) == cap:
                    return chosen, True
        return chosen, True


def _split_match_pass(
    matches: list[ReconciliationMatch],
    config: BankRecConfig,
) -> None:
    """Convert BANK_ONLY + LEDGER_ONLY items into SPLIT matches where possible.

    Mutates ``matches`` in place. A BANK_ONLY entry converts to SPLIT
    when 2–4 LEDGER_ONLY entries sum to within ``amount_tolerance`` of
    the bank amount and fall within the bank's date window.

    Sprint 833: the per-bank-item pool is capped at
    ``config.split_match_max_candidates`` (a Paciolus convention). When the
    cap bites and no split is found, the BANK_ONLY entry is flagged
    ``split_search_limited`` -- it stays an open reconciling item, never
    cleared, and the result discloses the count.

    Eligible pieces (Sprint 829/833): the bank amount's sign and never zero;
    each at most abs(bank) + tolerance; with a bank date, undated or within
    ``date_tolerance_days`` of it (0 = same day). Pre-launch order 15 (item
    15C): the pool comes from ``_SplitCandidateIndex`` instead of a walk over
    every LEDGER_ONLY entry; the pool, its order and the cap are unchanged.
    """
    tolerance = Decimal(str(config.amount_tolerance))
    bank_only: list[tuple[int, ReconciliationMatch]] = [
        (i, m) for i, m in enumerate(matches) if m.match_type == MatchType.BANK_ONLY
    ]
    ledger_only: list[tuple[int, ReconciliationMatch]] = [
        (i, m) for i, m in enumerate(matches) if m.match_type == MatchType.LEDGER_ONLY
    ]
    if not bank_only or not ledger_only:
        return

    ledger_entries = [(i, m.ledger_txn) for i, m in ledger_only if m.ledger_txn is not None]
    index = _SplitCandidateIndex(ledger_entries, {i: parse_date(ltx.date) for i, ltx in ledger_entries})

    consumed_ledger_indices: set[int] = set()

    for _match_idx, bank_match in bank_only:
        bank_txn = bank_match.bank_txn
        if bank_txn is None:
            continue
        target = bank_txn.amount
        if target == 0:
            continue  # no piece can have the sign of zero
        candidates, limited = index.candidates(
            target,
            parse_date(bank_txn.date),
            abs(target) + tolerance,
            config.date_tolerance_days,
            config.split_match_max_candidates,
        )
        if len(candidates) < 2:
            continue

        subset = _find_split_subset(target, candidates, tolerance)
        if subset is None:
            if limited:
                bank_match.split_search_limited = True
            continue

        # Apply: bank_only entry becomes SPLIT; ledger_only siblings removed.
        bank_match.match_type = MatchType.SPLIT
        bank_match.match_confidence = 0.85
        bank_match.ledger_txns = [pair[1] for pair in subset]
        bank_match.ledger_txn = subset[0][1]  # keep first for legacy consumers
        for ledger_match_idx, ledger_txn in subset:
            consumed_ledger_indices.add(ledger_match_idx)
            index.remove(ledger_match_idx, ledger_txn.amount)

    # Remove consumed ledger_only rows (in reverse order so indices stay valid).
    for idx in sorted(consumed_ledger_indices, reverse=True):
        del matches[idx]


def split_search_disclosure(matches: list[ReconciliationMatch], config: BankRecConfig) -> dict:
    """Describe the bounds the split-match search ran under (Sprint 833).

    Always emitted, so a reader can see the search was bounded even when the
    bound changed nothing. The bounds are Paciolus conventions.
    """
    limited = sum(1 for m in matches if m.match_type == MatchType.BANK_ONLY and m.split_search_limited)
    window = config.date_tolerance_days
    window_text = (
        "dated the same day as the bank item" if window == 0 else f"dated within ±{window} days of the bank item"
    )
    note = (
        f"Split matching (one bank item to 2–{_MAX_SPLIT_SET_SIZE} ledger items) searched ledger items "
        f"{window_text} (undated items were not date-filtered), at most "
        f"{config.split_match_max_candidates} candidates per bank item. "
    )
    if limited == 1:
        note += "1 bank item was not searched exhaustively; it remains an open reconciling item for investigation. "
    elif limited:
        note += (
            f"{limited} bank items were not searched exhaustively; they remain open reconciling items "
            "for investigation. "
        )
    else:
        note += "No open bank item exceeded the candidate limit. "
    note += "These search limits are a Paciolus convention, not a requirement of any auditing standard."
    return {
        "date_window_days": window,
        "max_candidates": config.split_match_max_candidates,
        "max_set_size": _MAX_SPLIT_SET_SIZE,
        "limited_count": limited,
        "note": note,
    }


# =============================================================================
# Sprint 639 — Suggested Journal Entries for BANK_ONLY items
# =============================================================================


# Keyword -> (kind, debit_account, credit_account, base_confidence).
# The debit account defaults reflect the typical accounting for each kind;
# callers remap to the client's chart. Credit account is always "Cash /
# Bank" for withdrawals (negative amounts) — for interest income (positive)
# the flow reverses and the engine swaps debit / credit.
_JE_CLASSIFIERS: tuple[tuple[tuple[str, ...], SuggestedJEKind, str, str, float], ...] = (
    (
        ("nsf", "non-sufficient", "non sufficient", "returned item", "returned check"),
        SuggestedJEKind.NSF_CHARGE,
        "Bank Service Fees / NSF Charges",
        "Cash / Bank",
        0.95,
    ),
    (
        ("wire fee", "wire transfer fee", "wire charge"),
        SuggestedJEKind.WIRE_FEE,
        "Bank Service Fees / Wire Transfer Fees",
        "Cash / Bank",
        0.92,
    ),
    (
        ("overdraft", "od fee"),
        SuggestedJEKind.OVERDRAFT,
        "Bank Service Fees / Overdraft Charges",
        "Cash / Bank",
        0.92,
    ),
    (
        ("service charge", "service fee", "monthly fee", "account analysis"),
        SuggestedJEKind.SERVICE_CHARGE,
        "Bank Service Fees",
        "Cash / Bank",
        0.90,
    ),
    (
        ("interest income", "interest earned", "credit interest", "int earned"),
        SuggestedJEKind.INTEREST_INCOME,
        "Cash / Bank",
        "Interest Income",
        0.92,
    ),
    (
        ("interest charge", "interest expense", "loan interest", "int chg"),
        SuggestedJEKind.INTEREST_EXPENSE,
        "Interest Expense",
        "Cash / Bank",
        0.90,
    ),
    (
        ("bank fee", "bank charge", "atm fee", "maintenance fee"),
        SuggestedJEKind.BANK_FEE,
        "Bank Service Fees",
        "Cash / Bank",
        0.85,
    ),
)


def _keyword_hits(keyword: str, haystack: str) -> bool:
    """Substring match with word-boundary guard for very short tokens.

    "nsf" substring-matches "tra*nsf*er" which is the wrong intent.
    Keywords of 4 characters or fewer are matched on word boundaries;
    longer keywords use plain substring containment since phrases like
    "interest charge" don't need boundary guards.
    """
    if len(keyword) <= 4:
        # Surround the haystack with spaces so boundary matches work at
        # start / end of the string.
        return f" {keyword} " in f" {haystack} "
    return keyword in haystack


def _classify_bank_only(txn: BankTransaction) -> Optional[SuggestedJE]:
    """Inspect the description and return a SuggestedJE, or None if uncategorised."""
    description_raw = (txn.description or "").lower()
    # Also scan the reference so NSF check numbers with no description classify.
    ref_raw = (txn.reference or "").lower()
    haystack = f"{description_raw} {ref_raw}"
    for keywords, kind, debit, credit, confidence in _JE_CLASSIFIERS:
        if any(_keyword_hits(kw, haystack) for kw in keywords):
            amount = float(abs(txn.amount))
            return SuggestedJE(
                bank_txn=txn,
                kind=kind,
                debit_account=debit,
                credit_account=credit,
                amount=amount,
                description=(
                    f"{kind.value.replace('_', ' ').title()} — posted per bank statement "
                    f"({txn.description or txn.reference or 'no description'})"
                ),
                confidence=confidence,
            )
    return None


def generate_suggested_journal_entries(
    matches: list[ReconciliationMatch],
) -> list[SuggestedJE]:
    """Sprint 639: Scan BANK_ONLY matches and propose JEs for common items.

    Only BANK_ONLY items are considered — LEDGER_ONLY items have already
    been booked and are likely outstanding checks or deposits in transit.
    """
    suggestions: list[SuggestedJE] = []
    for match in matches:
        if match.match_type != MatchType.BANK_ONLY:
            continue
        if match.bank_txn is None:
            continue
        je = _classify_bank_only(match.bank_txn)
        if je is not None:
            suggestions.append(je)
    return suggestions


# =============================================================================
# SUMMARY
# =============================================================================


def calculate_summary(matches: list[ReconciliationMatch]) -> ReconciliationSummary:
    """Calculate reconciliation summary from matches."""
    matched_count = 0
    matched_amount = Decimal("0")
    bank_only_count = 0
    bank_only_amount = Decimal("0")
    ledger_only_count = 0
    ledger_only_amount = Decimal("0")
    total_bank = Decimal("0")
    total_ledger = Decimal("0")

    for m in matches:
        if m.match_type == MatchType.MATCHED:
            matched_count += 1
            if m.bank_txn:
                matched_amount += abs(m.bank_txn.amount)
                total_bank += m.bank_txn.amount
            if m.ledger_txn:
                total_ledger += m.ledger_txn.amount
        elif m.match_type == MatchType.SPLIT:
            # Sprint 829: a split is a match — one bank line against several
            # ledger lines. It fell through every branch, so a reconciliation
            # cleared entirely by splits reported 0 matched and $0 on both sides.
            matched_count += 1
            if m.bank_txn:
                matched_amount += abs(m.bank_txn.amount)
                total_bank += m.bank_txn.amount
            for ltx in m.ledger_txns or ([m.ledger_txn] if m.ledger_txn else []):
                total_ledger += ltx.amount
        elif m.match_type == MatchType.BANK_ONLY:
            bank_only_count += 1
            if m.bank_txn:
                bank_only_amount += abs(m.bank_txn.amount)
                total_bank += m.bank_txn.amount
        elif m.match_type == MatchType.LEDGER_ONLY:
            ledger_only_count += 1
            if m.ledger_txn:
                ledger_only_amount += abs(m.ledger_txn.amount)
                total_ledger += m.ledger_txn.amount

    reconciling_difference = total_bank - total_ledger

    # Sprint 766: keep aggregates in Decimal end-to-end.  Quantization to
    # 2dp HALF_UP happens at the response boundary (``to_dict``) — no more
    # float round-trip eroding precision before storage.
    return ReconciliationSummary(
        matched_count=matched_count,
        matched_amount=matched_amount,
        bank_only_count=bank_only_count,
        bank_only_amount=bank_only_amount,
        ledger_only_count=ledger_only_count,
        ledger_only_amount=ledger_only_amount,
        reconciling_difference=reconciling_difference,
        total_bank=total_bank,
        total_ledger=total_ledger,
        matches=matches,
    )


# =============================================================================
# CSV EXPORT
# =============================================================================


def export_reconciliation_csv(summary: ReconciliationSummary) -> str:
    """Export reconciliation results as CSV string.

    Sections: MATCHED ITEMS, SPLIT MATCHES, OUTSTANDING DEPOSITS (BANK ONLY),
    OUTSTANDING CHECKS (LEDGER ONLY), SUMMARY.

    Sprint 838: split matches (one bank line cleared by 2-4 ledger lines)
    appeared in no section, and the Sprint 833 ``split_search_limited`` flag
    on open bank items was not carried, so the export under-reported what
    cleared and over-stated how exhaustively the open items were searched.
    Every caller-supplied text cell (dates included) goes through
    ``sanitize_csv_value`` (CWE-1236).
    """
    output = StringIO()
    writer = safe_csv_writer(output)

    # Section 1: Matched Items
    writer.writerow(["MATCHED ITEMS"])
    writer.writerow(
        [
            "Bank Date",
            "Bank Description",
            "Bank Amount",
            "Bank Reference",
            "Ledger Date",
            "Ledger Description",
            "Ledger Amount",
            "Ledger Reference",
            "Confidence",
        ]
    )

    matched = [m for m in summary.matches if m.match_type == MatchType.MATCHED]
    for m in matched:
        bank = m.bank_txn
        ledger = m.ledger_txn
        writer.writerow(
            [
                sanitize_csv_value(bank.date) if bank else "",
                sanitize_csv_value(bank.description) if bank else "",
                number_cell(bank.amount, ".2f") if bank else "",
                sanitize_csv_value(bank.reference) if bank else "",
                sanitize_csv_value(ledger.date) if ledger else "",
                sanitize_csv_value(ledger.description) if ledger else "",
                number_cell(ledger.amount, ".2f") if ledger else "",
                sanitize_csv_value(ledger.reference) if ledger else "",
                number_cell(m.match_confidence, ".2f"),
            ]
        )

    writer.writerow([])

    # Section 2: Split Matches (Sprint 838). One group per bank line: the bank
    # columns are filled on the group's first row only, so summing the Bank
    # Amount column counts each bank line once; every ledger piece gets a row.
    writer.writerow(["SPLIT MATCHES (ONE BANK ITEM TO MULTIPLE LEDGER ITEMS)"])
    writer.writerow(
        [
            "Split Group",
            "Bank Date",
            "Bank Description",
            "Bank Amount",
            "Bank Reference",
            "Ledger Date",
            "Ledger Description",
            "Ledger Amount",
            "Ledger Reference",
            "Confidence",
        ]
    )

    splits = [m for m in summary.matches if m.match_type == MatchType.SPLIT]
    for group_no, m in enumerate(splits, start=1):
        bank = m.bank_txn
        pieces = list(m.ledger_txns) or ([m.ledger_txn] if m.ledger_txn else [])
        bank_cells = [
            sanitize_csv_value(bank.date) if bank else "",
            sanitize_csv_value(bank.description) if bank else "",
            number_cell(bank.amount, ".2f") if bank else "",
            sanitize_csv_value(bank.reference) if bank else "",
        ]
        if not pieces:
            writer.writerow([group_no, *bank_cells, "", "", "", "", number_cell(m.match_confidence, ".2f")])
            continue
        for idx, ledger in enumerate(pieces):
            writer.writerow(
                [
                    group_no,
                    *(bank_cells if idx == 0 else ["", "", "", ""]),
                    sanitize_csv_value(ledger.date),
                    sanitize_csv_value(ledger.description),
                    number_cell(ledger.amount, ".2f"),
                    sanitize_csv_value(ledger.reference),
                    number_cell(m.match_confidence, ".2f") if idx == 0 else "",
                ]
            )

    writer.writerow([])

    # Section 3: Outstanding Deposits (Bank Only)
    writer.writerow(["OUTSTANDING DEPOSITS (BANK ONLY)"])
    writer.writerow(["Date", "Description", "Amount", "Reference", "Split Search"])

    bank_only = [m for m in summary.matches if m.match_type == MatchType.BANK_ONLY]
    limited_count = 0
    for m in bank_only:
        txn = m.bank_txn
        if txn:
            if m.split_search_limited:
                limited_count += 1
            writer.writerow(
                [
                    sanitize_csv_value(txn.date),
                    sanitize_csv_value(txn.description),
                    number_cell(txn.amount, ".2f"),
                    sanitize_csv_value(txn.reference or ""),
                    SPLIT_SEARCH_LIMITED_CSV_NOTE if m.split_search_limited else "",
                ]
            )

    writer.writerow([])

    # Section 4: Outstanding Checks (Ledger Only)
    writer.writerow(["OUTSTANDING CHECKS (LEDGER ONLY)"])
    writer.writerow(["Date", "Description", "Amount", "Reference"])

    ledger_only = [m for m in summary.matches if m.match_type == MatchType.LEDGER_ONLY]
    for m in ledger_only:
        ledger_txn = m.ledger_txn
        if ledger_txn:
            writer.writerow(
                [
                    sanitize_csv_value(ledger_txn.date),
                    sanitize_csv_value(ledger_txn.description),
                    number_cell(ledger_txn.amount, ".2f"),
                    sanitize_csv_value(ledger_txn.reference or ""),
                ]
            )

    writer.writerow([])

    # Section 5: Summary
    writer.writerow(["SUMMARY"])
    writer.writerow(["Matched Items", summary.matched_count])
    writer.writerow(["Split Matches (included in Matched Items)", len(splits)])
    writer.writerow(["Matched Amount", number_cell(summary.matched_amount, ".2f")])
    writer.writerow(["Bank Only Items", summary.bank_only_count])
    writer.writerow(["Bank Only Items Not Searched Exhaustively for Splits", limited_count])
    writer.writerow(["Bank Only Amount", number_cell(summary.bank_only_amount, ".2f")])
    writer.writerow(["Ledger Only Items", summary.ledger_only_count])
    writer.writerow(["Ledger Only Amount", number_cell(summary.ledger_only_amount, ".2f")])
    writer.writerow(["Reconciling Difference", number_cell(summary.reconciling_difference, ".2f")])
    writer.writerow(["Total Bank", number_cell(summary.total_bank, ".2f")])
    writer.writerow(["Total Ledger", number_cell(summary.total_ledger, ".2f")])

    return output.getvalue()


# Sprint 886 (OUT-10/16): the labels every bank rec export uses, matching the screen.
NOT_AVAILABLE = "Not available"
AGING_CATEGORY_LABELS = {"bank_only": "Bank only", "ledger_only": "Ledger only"}
THRESHOLD_SOURCE_LABELS = {"caller": "Entered for this run", "default": "Paciolus default"}


def threshold_source(thresholds: dict, key: str) -> str:
    """Where one bank rec threshold came from: its own source, else the run's."""
    sources = thresholds.get("threshold_sources") or {}
    return str(sources.get(key) or thresholds.get("materiality_source") or "")


def export_reconciliation_results_csv(
    rec_tests: Optional[list[dict]],
    outstanding_aging: Optional[list[dict]],
    composite_score: Optional[dict],
    active_thresholds: Optional[dict],
) -> str:
    """The run's tests, aging, score and thresholds as CSV sections (Sprint 886, OUT-10).

    Appended after ``export_reconciliation_csv``. A block the request did not
    carry is written as "Not available" — never as zero or a LOW tier.
    """
    output = StringIO()
    writer = safe_csv_writer(output)

    writer.writerow([])
    writer.writerow(["RECONCILIATION TESTS"])
    writer.writerow(["Test", "Items Flagged", "Severity"])
    if rec_tests is None:
        writer.writerow([NOT_AVAILABLE])
    for t in rec_tests or []:
        writer.writerow([t["test_name"], t["flagged_count"], str(t.get("severity", "")).upper()])

    # Sprint 1004: a pair test's groups (each transaction once), so every pair can be rebuilt.
    for t in rec_tests or []:
        groups = t.get("pair_groups")
        if not groups:
            continue
        writer.writerow([])
        writer.writerow([f"{str(t['test_name']).upper()}: PAIR GROUPS"])
        writer.writerow(["Rule", sanitize_csv_value(str(groups[0].get("rule", "")))])
        writer.writerow(["Group", "Date", "Lowest Amount", "Highest Amount", "Tolerance", "Transactions", "Pairs"])
        for g in groups:
            writer.writerow(
                [
                    sanitize_csv_value(str(g.get("group_id", ""))),
                    g.get("date", ""),
                    number_cell(g.get("amount_min", 0), ".2f"),
                    number_cell(g.get("amount_max", 0), ".2f"),
                    number_cell(g.get("tolerance", 0), ".2f"),
                    len(g.get("members") or []),
                    g.get("pair_count", 0),
                ]
            )
        writer.writerow([])
        writer.writerow([f"{str(t['test_name']).upper()}: PAIR GROUP TRANSACTIONS"])
        writer.writerow(["Group", "Source", "Row", "Side", "Amount", "Partners", "Description"])
        partners = {
            (str((i.get("details") or {}).get("source")), (i.get("details") or {}).get("row_number")): (
                i.get("details") or {}
            ).get("partner_count", "")
            for i in t.get("flagged_items") or []
        }
        for g in groups:
            for m in g.get("members") or []:
                writer.writerow(
                    [
                        sanitize_csv_value(str(g.get("group_id", ""))),
                        m.get("source", ""),
                        m.get("row_number", ""),
                        m.get("side", ""),
                        number_cell(m.get("amount", 0), ".2f"),
                        partners.get((str(m.get("source")), m.get("row_number")), ""),
                        sanitize_csv_value(str(m.get("description", ""))),
                    ]
                )

    writer.writerow([])
    writer.writerow(["OUTSTANDING ITEMS AGING"])
    writer.writerow(
        ["Category", "Items", "Over 10 Days", "Over 30 Days", "Oldest (Days)", "Oldest Date", "Oldest Amount"]
    )
    if outstanding_aging is None:
        writer.writerow([NOT_AVAILABLE])
    for a in outstanding_aging or []:
        amount = a.get("oldest_item_amount")
        writer.writerow(
            [
                AGING_CATEGORY_LABELS.get(a["category"], a["category"]),
                a["total_count"],
                a["over_10_days"],
                a["over_30_days"],
                a.get("oldest_item_days") if a.get("oldest_item_days") is not None else "",
                a.get("oldest_item_date") or "",
                number_cell(amount, ".2f") if amount is not None else "",
            ]
        )

    writer.writerow([])
    writer.writerow(["DIAGNOSTIC SCORE"])
    writer.writerow(["Metric", "Value"])
    if composite_score is None:
        writer.writerow(["Composite Diagnostic Score", NOT_AVAILABLE])
        writer.writerow(["Diagnostic Tier", NOT_AVAILABLE])
    else:
        writer.writerow(["Composite Diagnostic Score", number_cell(composite_score["score"], ".1f")])
        writer.writerow(["Diagnostic Tier", str(composite_score["risk_tier"]).upper()])
        writer.writerow(["Items Flagged (one per flag)", composite_score["total_flagged"]])

    writer.writerow([])
    writer.writerow(["THRESHOLDS APPLIED"])
    writer.writerow(["Threshold", "Amount", "Source"])
    if active_thresholds is None:
        writer.writerow(["Thresholds", NOT_AVAILABLE])
    else:
        for label, key in (
            ("Materiality (overall)", "materiality"),
            ("Performance materiality", "performance_materiality"),
        ):
            writer.writerow(
                [
                    label,
                    number_cell(active_thresholds[key], ".2f"),
                    THRESHOLD_SOURCE_LABELS.get(threshold_source(active_thresholds, key), NOT_AVAILABLE),
                ]
            )
        if active_thresholds.get("amount_tolerance") is not None:
            writer.writerow(
                ["Amount tolerance", number_cell(active_thresholds["amount_tolerance"], ".2f"), "Paciolus default"]
            )
        if active_thresholds.get("date_tolerance_days") is not None:
            writer.writerow(["Date tolerance (days)", active_thresholds["date_tolerance_days"], "Paciolus default"])
        # Sprint 999: the transfer pair test's threshold (inclusive) and pairing tolerance.
        interbank_threshold, interbank_tolerance = interbank_thresholds_applied(active_thresholds)
        writer.writerow(
            [
                f"Same-day transfer pairs: each side {INTERBANK_THRESHOLD_COMPARISON}",
                number_cell(interbank_threshold, ".2f"),
                "Paciolus default",
            ]
        )
        writer.writerow(
            ["Same-day transfer pairs: pairing tolerance", number_cell(interbank_tolerance, ".2f"), "Paciolus default"]
        )

    return output.getvalue()


# Sprint 838: per-row note on a BANK_ONLY item whose split-match candidate
# pool exceeded the cap (Sprint 833) -- mirrors the UI badge wording intent.
SPLIT_SEARCH_LIMITED_CSV_NOTE = (
    "Limited - candidate pool exceeded the split-search cap; a split may exist that was not found"
)


# =============================================================================
# RECONCILIATION TESTS (CONTENT-03)
# =============================================================================


@dataclass
class RecFlaggedItem:
    """A single item flagged by a reconciliation test."""

    test_name: str
    description: str
    amount: Decimal = field(default_factory=lambda: Decimal("0"))
    date: Optional[str] = None
    reference: Optional[str] = None
    severity: str = "medium"
    details: Optional[dict] = None

    def __post_init__(self) -> None:
        # Sprint 766: coerce float / int / str amount inputs to Decimal.
        self.amount = safe_decimal(self.amount)

    def to_dict(self) -> dict:
        result: dict = {
            "test_name": self.test_name,
            "description": self.description,
            "amount": _money(self.amount),
            "severity": self.severity,
        }
        if self.date:
            result["date"] = self.date
        if self.reference:
            result["reference"] = self.reference
        if self.details:
            result["details"] = self.details
        return result


@dataclass
class RecTestResult:
    """Result of a single reconciliation test."""

    test_name: str
    flagged_count: int = 0
    severity: str = "low"  # "low", "medium", "high"
    # Sprint 887 (OUT-17): the identifier the procedure library is keyed by.
    test_key: str = ""
    flagged_items: list[RecFlaggedItem] = field(default_factory=list)
    # Sprint 1004: a pair test (same-day transfers) lists each transaction once
    # in ``flagged_items`` and each group of transactions that pair with one
    # another once here, with the rule that rebuilds every pair. ``flagged_count``
    # stays the number of pairs, and ``pair_flags_by_severity`` the flags the
    # pairs stand for (one per pair), which the score's severity counts read.
    pair_groups: Optional[list[dict]] = None
    pair_flags_by_severity: Optional[dict[str, int]] = None

    def to_dict(self) -> dict:
        result: dict = {
            "test_name": self.test_name,
            "test_key": self.test_key,
            "flagged_count": self.flagged_count,
            "severity": self.severity,
            "flagged_items": [item.to_dict() for item in self.flagged_items],
        }
        if self.pair_groups is not None:
            result["pair_groups"] = [
                {
                    **g,
                    "amount_min": _money(g["amount_min"]),
                    "amount_max": _money(g["amount_max"]),
                    "threshold": _money(g["threshold"]),
                    "tolerance": _money(g["tolerance"]),
                    "members": [{**m, "amount": _money(m["amount"])} for m in g["members"]],
                }
                for g in self.pair_groups
            ]
            result["pair_flags_by_severity"] = self.pair_flags_by_severity
        return result


@dataclass
class OutstandingItemsAging:
    """Aging statistics for outstanding (unmatched) items."""

    category: str  # "bank_only" or "ledger_only"
    total_count: int = 0
    over_10_days: int = 0
    over_30_days: int = 0
    oldest_item_days: Optional[int] = None
    oldest_item_date: Optional[str] = None
    oldest_item_amount: Decimal = field(default_factory=lambda: Decimal("0"))

    def __post_init__(self) -> None:
        # Sprint 766: coerce float / int / str inputs to Decimal.
        self.oldest_item_amount = safe_decimal(self.oldest_item_amount)

    def to_dict(self) -> dict:
        return {
            "category": self.category,
            "total_count": self.total_count,
            "over_10_days": self.over_10_days,
            "over_30_days": self.over_30_days,
            "oldest_item_days": self.oldest_item_days,
            "oldest_item_date": self.oldest_item_date,
            "oldest_item_amount": _money(self.oldest_item_amount),
        }


def _compute_item_age_days(date_str: Optional[str], reference_date: Optional[date] = None) -> Optional[int]:
    """Compute age in days from a date string relative to reference date."""
    if not date_str:
        return None
    parsed = parse_date(date_str)
    if not parsed:
        return None
    ref = reference_date or date.today()
    return (ref - parsed).days


def _test_stale_deposits(
    ledger_only_items: list[ReconciliationMatch],
    reference_date: Optional[date] = None,
) -> RecTestResult:
    """Flag deposits in transit older than 10 days.

    Sprint 829: a deposit in transit is a receipt in the books that the bank
    has not yet credited — a LEDGER-only receipt. The test read BANK-only
    items (bank activity missing from the books: fees, interest, returned
    items), so it never saw a deposit in transit and called bank credits
    "deposits outstanding".
    """
    flagged: list[RecFlaggedItem] = []
    for m in ledger_only_items:
        txn = m.ledger_txn
        if not txn or txn.amount <= 0:
            continue
        age = _compute_item_age_days(txn.date, reference_date)
        if age is not None and age > STALE_DEPOSIT_DAYS:
            item_severity = "high" if age > STALE_DEPOSIT_HIGH_DAYS else "medium"
            flagged.append(
                RecFlaggedItem(
                    test_name="Stale Deposits",
                    description=f"Deposit outstanding {age} days: {txn.description[:50]}",
                    amount=float(txn.amount),
                    date=txn.date,
                    reference=txn.reference,
                    severity=item_severity,
                    details={"age_days": age},
                )
            )

    # Overall severity: highest individual item severity
    has_high = any(f.severity == "high" for f in flagged)
    severity = "high" if has_high else ("medium" if len(flagged) > 0 else "low")
    return RecTestResult(
        test_name="Stale Deposits (>10 days)",
        test_key="stale_deposits",
        flagged_count=len(flagged),
        severity=severity,
        flagged_items=flagged,
    )


def _test_stale_checks(
    ledger_only_items: list[ReconciliationMatch],
    reference_date: Optional[date] = None,
) -> RecTestResult:
    """Flag outstanding checks (ledger-only payments) older than 90 days.

    Sprint 829: receipts are deposits in transit (above), not checks.
    """
    flagged: list[RecFlaggedItem] = []
    for m in ledger_only_items:
        txn = m.ledger_txn
        if not txn or txn.amount >= 0:
            continue
        age = _compute_item_age_days(txn.date, reference_date)
        if age is not None and age > STALE_CHECK_DAYS:
            flagged.append(
                RecFlaggedItem(
                    test_name="Stale Checks",
                    description=f"Check outstanding {age} days: {txn.description[:50]}",
                    amount=float(txn.amount),
                    date=txn.date,
                    reference=txn.reference,
                    severity="medium",
                    details={"age_days": age},
                )
            )

    severity = "medium" if len(flagged) > 0 else "low"
    return RecTestResult(
        test_name="Stale Checks (>90 days)",
        test_key="stale_checks",
        flagged_count=len(flagged),
        severity=severity,
        flagged_items=flagged,
    )


_NSF_WORDS = (
    "nsf",
    "return",
    "returned",
    "bounced",
    "insufficient",
    "r01",
    "r02",
    "chargeback",
    r"charge\s*back",
    "reversed",
    "dishono[u]?red",
)
_NSF_KEYWORDS = re.compile(rf"\b({'|'.join(_NSF_WORDS)})\b", re.IGNORECASE)


def _test_nsf_items(
    all_items: list[ReconciliationMatch],
) -> RecTestResult:
    """Flag items with NSF/returned/bounced/chargeback keywords in descriptions."""
    flagged: list[RecFlaggedItem] = []
    for m in all_items:
        for txn_source, txn in [("bank", m.bank_txn), ("ledger", m.ledger_txn)]:
            if not txn:
                continue
            if _NSF_KEYWORDS.search(txn.description):
                flagged.append(
                    RecFlaggedItem(
                        test_name="NSF/Returned Items",
                        description=f"NSF keyword in {txn_source}: {txn.description[:60]}",
                        amount=float(txn.amount),
                        date=txn.date,
                        reference=txn.reference,
                        severity="high",
                        details={"source": txn_source},
                    )
                )

    severity = "high" if len(flagged) > 0 else "low"
    return RecTestResult(
        test_name="NSF / Returned Items",
        test_key="nsf_items",
        flagged_count=len(flagged),
        severity=severity,
        flagged_items=flagged,
    )


# The rule that rebuilds every pair of a same-day transfer group from its members.
INTERBANK_PAIR_RULE = (
    "On the group's date, a debit member and a credit member pair when their amounts "
    "agree within the tolerance (each side {comparison} the threshold)."
)


def _test_interbank_transfers(
    all_items: list[ReconciliationMatch],
    threshold: Decimal = DEFAULT_INTERBANK_TRANSFER_THRESHOLD,
    tolerance: Decimal = DEFAULT_INTERBANK_PAIR_TOLERANCE,
) -> RecTestResult:
    """Flag same-day debit/credit pairs with both sides at or above ``threshold``
    whose amounts agree within ``tolerance`` (potential interbank transfers).

    Sprint 1004 (pre-launch prompt 9B): transactions from both sources are
    considered, as before. Each transaction that pairs is reported once with its
    partner count, and each date's transactions are split into groups wherever
    two neighbouring amounts are further apart than the tolerance (no pair can
    cross such a gap), so a group lists its members once and every pair follows
    from them and the rule. Partners are counted by binary search on the sorted
    amounts: cost and output grow with transactions, not pairs (300 + 300 rows
    of one amount built 90,000 flags before). ``flagged_count`` is still the
    number of pairs.
    """
    threshold = safe_decimal(threshold)
    tolerance = safe_decimal(tolerance)
    flagged: list[RecFlaggedItem] = []
    groups: list[dict] = []
    pair_total = 0

    # Collect all transactions with dates
    txns_by_date: dict[str, list[tuple[str, BankTransaction | LedgerTransaction]]] = {}
    for m in all_items:
        for source, txn in [("bank", m.bank_txn), ("ledger", m.ledger_txn)]:
            if txn and txn.date:
                txns_by_date.setdefault(txn.date, []).append((source, txn))

    for txn_date, day_txns in txns_by_date.items():
        # (absolute amount, side, source, txn) of each in-scope transaction.
        debits = [
            (abs(t.amount), "debit", s, t)
            for s, t in day_txns
            if t.amount < 0 and meets_interbank_threshold(abs(t.amount), threshold)
        ]
        credits = [
            (t.amount, "credit", s, t)
            for s, t in day_txns
            if t.amount > 0 and meets_interbank_threshold(t.amount, threshold)
        ]
        if not debits or not credits or tolerance < 0:
            continue
        debit_amounts = sorted(a for a, *_ in debits)
        credit_amounts = sorted(a for a, *_ in credits)

        def partners(amount: Decimal, side: str) -> int:
            others = credit_amounts if side == "debit" else debit_amounts
            return bisect_right(others, amount + tolerance) - bisect_left(others, amount - tolerance)

        counted = [(a, side, s, t, partners(a, side)) for a, side, s, t in debits + credits]
        paired = sorted(
            (c for c in counted if c[4] > 0),
            key=lambda c: (c[0], 0 if c[1] == "debit" else 1),
        )
        # Split where neighbouring amounts are further apart than the tolerance.
        runs: list[list[tuple]] = []
        for c in paired:
            if runs and c[0] - runs[-1][-1][0] <= tolerance:
                runs[-1].append(c)
            else:
                runs.append([c])
        for run in runs:
            group_id = f"T{len(groups) + 1}"
            members = []
            group_pairs = 0
            for amount, side, source, txn, n in run:
                if side == "debit":
                    group_pairs += n
                flagged.append(
                    RecFlaggedItem(
                        test_name="Interbank Transfers",
                        description=(
                            f"Same-day {side} on {txn_date}: ${amount:,.2f} ({source} row {txn.row_number}) "
                            f"with {n} {'partner' if n == 1 else 'partners'} in group {group_id}"
                        ),
                        amount=amount,
                        date=txn_date,
                        reference=txn.reference,
                        severity="high",
                        details={
                            "source": source,
                            "row_number": txn.row_number,
                            "side": side,
                            "partner_count": n,
                            "pair_group": group_id,
                            "description": txn.description[:40],
                        },
                    )
                )
                members.append(
                    {
                        "source": source,
                        "row_number": txn.row_number,
                        "side": side,
                        "amount": amount,
                        "description": txn.description[:40],
                    }
                )
            pair_total += group_pairs
            groups.append(
                {
                    "group_id": group_id,
                    "date": txn_date,
                    "amount_min": run[0][0],
                    "amount_max": run[-1][0],
                    "threshold": threshold,
                    "tolerance": tolerance,
                    "rule": INTERBANK_PAIR_RULE.format(comparison=INTERBANK_THRESHOLD_COMPARISON),
                    "members": members,
                    "pair_count": group_pairs,
                }
            )

    severity = "high" if pair_total > 0 else "low"
    return RecTestResult(
        test_name="Interbank Transfers",
        test_key="interbank_transfers",
        flagged_count=pair_total,
        severity=severity,
        flagged_items=flagged,
        pair_groups=groups,
        pair_flags_by_severity={"high": pair_total, "medium": 0, "low": 0},
    )


def _test_high_value_transactions(
    all_items: list[ReconciliationMatch],
    materiality: Decimal = DEFAULT_BANK_REC_MATERIALITY,
) -> RecTestResult:
    """Flag single transactions exceeding the materiality threshold."""
    materiality_d = safe_decimal(materiality)
    flagged: list[RecFlaggedItem] = []
    for m in all_items:
        for source, txn in [("bank", m.bank_txn), ("ledger", m.ledger_txn)]:
            if not txn:
                continue
            if abs(txn.amount) >= materiality_d:
                flagged.append(
                    RecFlaggedItem(
                        test_name="High Value Transactions",
                        description=f"{source.title()} txn >= materiality: {txn.description[:50]}",
                        amount=float(txn.amount),
                        date=txn.date,
                        reference=txn.reference,
                        severity="medium",
                        details={"source": source, "materiality": float(materiality_d)},
                    )
                )

    severity = "medium" if len(flagged) > 0 else "low"
    return RecTestResult(
        test_name="High Value (>Materiality)",
        test_key="high_value_transactions",
        flagged_count=len(flagged),
        severity=severity,
        flagged_items=flagged,
    )


@with_parse_memo
def run_reconciliation_tests(
    matches: list[ReconciliationMatch],
    materiality: Decimal = DEFAULT_BANK_REC_MATERIALITY,
    reference_date: Optional[date] = None,
    interbank_threshold: Decimal = DEFAULT_INTERBANK_TRANSFER_THRESHOLD,
    interbank_tolerance: Decimal = DEFAULT_INTERBANK_PAIR_TOLERANCE,
) -> list[RecTestResult]:
    """Run all 5 reconciliation tests on the match results."""
    ledger_only = [m for m in matches if m.match_type == MatchType.LEDGER_ONLY]

    return [
        _test_stale_deposits(ledger_only, reference_date),
        _test_stale_checks(ledger_only, reference_date),
        _test_nsf_items(matches),
        _test_interbank_transfers(matches, interbank_threshold, interbank_tolerance),
        _test_high_value_transactions(matches, materiality),
    ]


def compute_outstanding_items_aging(
    matches: list[ReconciliationMatch],
    reference_date: Optional[date] = None,
) -> list[OutstandingItemsAging]:
    """Compute aging statistics for bank-only and ledger-only items."""
    results: list[OutstandingItemsAging] = []

    for category, match_type, txn_attr in [
        ("bank_only", MatchType.BANK_ONLY, "bank_txn"),
        ("ledger_only", MatchType.LEDGER_ONLY, "ledger_txn"),
    ]:
        items = [m for m in matches if m.match_type == match_type]
        aging = OutstandingItemsAging(category=category, total_count=len(items))

        oldest_days: Optional[int] = None
        for m in items:
            txn = getattr(m, txn_attr)
            if not txn:
                continue
            age = _compute_item_age_days(txn.date, reference_date)
            if age is None:
                continue
            if age > AGING_FIRST_DAYS:
                aging.over_10_days += 1
            if age > AGING_SECOND_DAYS:
                aging.over_30_days += 1
            if oldest_days is None or age > oldest_days:
                oldest_days = age
                aging.oldest_item_days = age
                aging.oldest_item_date = txn.date
                aging.oldest_item_amount = float(txn.amount)

        results.append(aging)

    return results


# =============================================================================
# DIAGNOSTIC SCORING
# =============================================================================


def compute_bank_rec_diagnostic_score(
    rec_tests: list[RecTestResult],
    summary: ReconciliationSummary,
    performance_materiality: Decimal = DEFAULT_BANK_REC_PERFORMANCE_MATERIALITY,
) -> dict:
    """Compute composite diagnostic score for bank reconciliation.

    Returns dict with score, risk_tier, total_flagged, flags_by_severity,
    flag_rate, tests_run, and top_findings.
    """
    score = 0.0
    pm_d = safe_decimal(performance_materiality)
    # Sprint 766: ``summary.reconciling_difference`` is now Decimal end
    # to end — no coercion needed (kept ``safe_decimal`` for legacy
    # float-typed callers that bypass ``calculate_summary``).
    reconciling_diff = safe_decimal(summary.reconciling_difference)

    has_diff = abs(reconciling_diff) > DIFFERENCE_TOLERANCE
    if has_diff:
        score += SCORE_POINTS["difference"]
        if abs(reconciling_diff) > pm_d:
            score += SCORE_POINTS["difference_above_performance_materiality"]

    total_outstanding = summary.bank_only_count + summary.ledger_only_count
    if total_outstanding > OUTSTANDING_MANY_COUNT:
        score += SCORE_POINTS["outstanding_many"]
    elif total_outstanding > OUTSTANDING_SOME_COUNT:
        score += SCORE_POINTS["outstanding_some"]

    # Count stale items from test results
    stale_deposit_count = 0
    stale_check_count = 0
    nsf_detected = False
    kiting_detected = False
    high_value_count = 0

    for t in rec_tests:
        if "Stale Deposits" in t.test_name:
            stale_deposit_count = t.flagged_count
        elif "Stale Checks" in t.test_name:
            stale_check_count = t.flagged_count
        elif "NSF" in t.test_name:
            nsf_detected = t.flagged_count > 0
        elif "Interbank" in t.test_name:
            kiting_detected = t.flagged_count > 0
        elif "High Value" in t.test_name:
            high_value_count = t.flagged_count

    if stale_deposit_count > 0:
        score += SCORE_POINTS["stale_deposits"]
    if stale_check_count > 0:
        score += SCORE_POINTS["stale_checks"]
    if nsf_detected:
        score += SCORE_POINTS["nsf_items"]
    if kiting_detected:
        score += SCORE_POINTS["interbank_transfers"]
    if high_value_count > 0:
        score += SCORE_POINTS["high_value_transactions"]

    score = min(score, SCORE_MAX)

    # Risk tier (the shared bands, Sprint 999)
    tier = score_to_risk_tier(score).value

    # Aggregate severity counts
    high_sev = 0
    med_sev = 0
    low_sev = 0
    total_flagged = 0
    top_findings: list[str] = []

    for t in rec_tests:
        total_flagged += t.flagged_count
        if t.flagged_count > 0:
            top_findings.append(f"{t.test_name}: {counted(t.flagged_count, 'item')} flagged")
        if t.pair_flags_by_severity is not None:
            # Sprint 1004: one flag per pair, as before the items became transactions.
            high_sev += t.pair_flags_by_severity.get("high", 0)
            med_sev += t.pair_flags_by_severity.get("medium", 0)
            low_sev += t.pair_flags_by_severity.get("low", 0)
            continue
        for item in t.flagged_items:
            sev = item.severity if hasattr(item, "severity") else "medium"
            if sev == "high":
                high_sev += 1
            elif sev == "medium":
                med_sev += 1
            else:
                low_sev += 1

    total_txns = summary.matched_count + summary.bank_only_count + summary.ledger_only_count
    flag_rate = total_flagged / total_txns if total_txns > 0 else 0.0

    return {
        "score": round(score, 1),
        "risk_tier": tier,
        "total_flagged": total_flagged,
        "flag_rate": flag_rate,
        "flags_by_severity": {"high": high_sev, "medium": med_sev, "low": low_sev},
        # Sprint 886 (OUT-10): the tests this run actually ran (was a hard-coded 8).
        "tests_run": len(rec_tests),
        "total_entries": total_txns,
        "top_findings": top_findings,
    }


# =============================================================================
# MAIN ENTRY POINT
# =============================================================================


@with_parse_memo
def reconcile_bank_statement(
    bank_rows: list[dict],
    ledger_rows: list[dict],
    bank_columns: list[str],
    ledger_columns: list[str],
    config: Optional[BankRecConfig] = None,
    bank_mapping: Optional[dict] = None,
    ledger_mapping: Optional[dict] = None,
    materiality_source: str = "default",
) -> BankRecResult:
    """Run the complete bank reconciliation pipeline.

    Args:
        bank_rows: List of dicts (raw bank statement rows)
        ledger_rows: List of dicts (raw ledger rows)
        bank_columns: Column headers from bank file
        ledger_columns: Column headers from ledger file
        config: Optional reconciliation configuration
        bank_mapping: Optional manual column mapping for bank file
        ledger_mapping: Optional manual column mapping for ledger file
        materiality_source: ``"caller"`` when materiality / performance
            materiality were supplied by the request layer, ``"default"``
            when the engine fell back to documented defaults.  Surfaced in
            ``BankRecResult.active_thresholds`` for auditability.

    Returns:
        BankRecResult with summary, column detection results
    """
    if config is None:
        config = BankRecConfig()
    if materiality_source not in ("caller", "default"):
        raise ValueError(f"materiality_source must be 'caller' or 'default'; got {materiality_source!r}")

    # 1. Detect columns for both files
    bank_detection = detect_bank_columns(bank_columns)
    ledger_detection = detect_bank_columns(ledger_columns)

    # Apply manual overrides if provided
    if bank_mapping:
        if "date_column" in bank_mapping:
            bank_detection.date_column = bank_mapping["date_column"]
        if "amount_column" in bank_mapping:
            bank_detection.amount_column = bank_mapping["amount_column"]
        if "description_column" in bank_mapping:
            bank_detection.description_column = bank_mapping["description_column"]
        if "reference_column" in bank_mapping:
            bank_detection.reference_column = bank_mapping["reference_column"]
        if "balance_column" in bank_mapping:
            bank_detection.balance_column = bank_mapping["balance_column"]
        bank_detection.overall_confidence = 1.0

    if ledger_mapping:
        if "date_column" in ledger_mapping:
            ledger_detection.date_column = ledger_mapping["date_column"]
        if "amount_column" in ledger_mapping:
            ledger_detection.amount_column = ledger_mapping["amount_column"]
        if "description_column" in ledger_mapping:
            ledger_detection.description_column = ledger_mapping["description_column"]
        if "reference_column" in ledger_mapping:
            ledger_detection.reference_column = ledger_mapping["reference_column"]
        if "balance_column" in ledger_mapping:
            ledger_detection.balance_column = ledger_mapping["balance_column"]
        ledger_detection.overall_confidence = 1.0

    # 2. Parse transactions
    bank_txns = parse_bank_transactions(bank_rows, bank_detection)
    ledger_txns = parse_ledger_transactions(ledger_rows, ledger_detection)

    # 3. Match transactions
    matches = match_transactions(bank_txns, ledger_txns, config)

    # 4. Calculate summary
    summary = calculate_summary(matches)

    # Sprint 829: outstanding items are aged to the statement's closing date,
    # not the day the file is processed — a December reconciliation reviewed
    # in March had every reconciling item reported as months stale.
    statement_dates = [d for d in (parse_date(t.date) for t in bank_txns) if d]
    statement_end = max(statement_dates) if statement_dates else None

    # 5. Run reconciliation tests
    rec_tests = run_reconciliation_tests(
        matches,
        materiality=config.materiality,
        reference_date=statement_end,
        interbank_threshold=config.interbank_transfer_threshold,
        interbank_tolerance=config.interbank_pair_tolerance,
    )

    # 6. Compute outstanding items aging
    outstanding_aging = compute_outstanding_items_aging(matches, reference_date=statement_end)

    # 7. Compute composite diagnostic score
    composite_score = compute_bank_rec_diagnostic_score(
        rec_tests, summary, performance_materiality=config.performance_materiality
    )

    # 8. Sprint 639: Propose JEs for common BANK_ONLY items (fees, interest, NSF)
    suggested_jes = generate_suggested_journal_entries(matches)

    # Sprint 763: emit the thresholds the engine actually applied so memos
    # and PDFs can disclose them.  Decimals serialize to strings to
    # preserve precision through JSON.
    active_thresholds = {
        "materiality": str(config.materiality),
        "performance_materiality": str(config.performance_materiality),
        "amount_tolerance": str(config.amount_tolerance),
        "date_tolerance_days": config.date_tolerance_days,
        "split_match_max_candidates": config.split_match_max_candidates,
        "interbank_transfer_threshold": str(config.interbank_transfer_threshold),
        "interbank_pair_tolerance": str(config.interbank_pair_tolerance),
        "materiality_source": materiality_source,
    }

    from shared.methodology_specs import SPECS  # the specs read the engines' constants

    return BankRecResult(
        summary=summary,
        bank_column_detection=bank_detection,
        ledger_column_detection=ledger_detection,
        rec_tests=rec_tests,
        outstanding_aging=outstanding_aging,
        composite_score=composite_score,
        suggested_journal_entries=suggested_jes,
        active_thresholds=active_thresholds,
        split_search=split_search_disclosure(matches, config),
        methodology=build_methodology_record(SPECS["bank_reconciliation"], config, rec_tests),
    )
