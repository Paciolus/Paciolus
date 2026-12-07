"""Intelligent CSV/Excel column identification with confidence scoring.

DEPRECATION NOTE (Sprint 416):
This module now delegates all detection to ``shared.column_detector``.
It preserves the legacy API surface (ColumnDetectionResult, ColumnMapping,
detect_columns) for backward compatibility with 5 consumers
(audit_engine, preflight_engine, expense_category_engine,
population_profile_engine, accrual_completeness_engine).
Direct use of ``shared.column_detector`` is preferred for new code.
Full removal deferred until next major version.
"""

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Optional, TypeVar

from shared.column_detector import ColumnFieldConfig
from shared.column_detector import detect_columns as _shared_detect
from shared.tb_layout import TBLayoutMode, detect_tb_layout


class ColumnType(Enum):
    """Types of columns we need to identify in a trial balance."""

    ACCOUNT = "account"
    DEBIT = "debit"
    CREDIT = "credit"
    UNKNOWN = "unknown"


@dataclass
class ColumnMatch:
    """Result of matching a column to a type."""

    column_name: str
    column_type: ColumnType
    confidence: float  # 0.0 to 1.0
    matched_pattern: Optional[str] = None


@dataclass
class ColumnDetectionResult:
    """Complete result of column detection for a file."""

    account_column: Optional[str]
    debit_column: Optional[str]
    credit_column: Optional[str]
    account_confidence: float
    debit_confidence: float
    credit_confidence: float
    overall_confidence: float
    all_columns: list[str]
    detection_notes: list[str]
    # Sprint 526: Additional column detection for classification pipeline
    account_type_column: Optional[str] = None
    account_type_confidence: float = 0.0
    account_name_column: Optional[str] = None
    account_name_confidence: float = 0.0
    # Sprint 669: TB layout (single_dr_cr / multi_column_adjusted /
    # net_balance_with_indicator). Default is single_dr_cr — every
    # historic Paciolus file uses this layout. The other two modes
    # carry supplementary metadata so downstream consumers can react.
    layout: str = "single_dr_cr"
    requires_confirmation: bool = False
    supplementary_balance_pairs: list[tuple[str, str]] = field(default_factory=list)
    indicator_column: Optional[str] = None

    @property
    def requires_mapping(self) -> bool:
        """Returns True if confidence is below threshold (80%)."""
        return self.overall_confidence < 0.80

    def to_dict(self) -> dict:
        """Convert to dictionary for API response."""
        result = {
            "account_column": self.account_column,
            "debit_column": self.debit_column,
            "credit_column": self.credit_column,
            "account_confidence": round(self.account_confidence, 2),
            "debit_confidence": round(self.debit_confidence, 2),
            "credit_confidence": round(self.credit_confidence, 2),
            "overall_confidence": round(self.overall_confidence, 2),
            "requires_mapping": self.requires_mapping,
            "all_columns": self.all_columns,
            "detection_notes": self.detection_notes,
            # Sprint 669: layout metadata
            "layout": self.layout,
            "requires_confirmation": self.requires_confirmation,
            "supplementary_balance_pairs": [{"debit": d, "credit": c} for d, c in self.supplementary_balance_pairs],
            "indicator_column": self.indicator_column,
        }
        # Sprint 526: Include supplementary column detection
        if self.account_type_column:
            result["account_type_column"] = self.account_type_column
            result["account_type_confidence"] = round(self.account_type_confidence, 2)
        if self.account_name_column:
            result["account_name_column"] = self.account_name_column
            result["account_name_confidence"] = round(self.account_name_confidence, 2)
        return result


# Weighted patterns for column detection
# Higher weight = more confident match
# Format: (pattern, weight, is_exact_match)

# Sprint 916: a code/number header outranks a name/description header for the
# account (key) column. The account column is assigned before the account-name
# column, so when a file has both — "Account Number" + "Account Name", the
# commonest export layout — the code must win here and the name is left for
# TB_ACCOUNT_NAME_CONFIG. Before, "Account Name" scored 1.0, took the key slot,
# the number column was dropped, and two accounts sharing a name ("1450
# Deposits" asset, "2450 Deposits" liability) were silently summed into one.
# A file with only a name column still keys on it (0.88, above the 0.80
# low-confidence line).
NAME_AS_ACCOUNT_WEIGHT = 0.88

ACCOUNT_PATTERNS = [
    # Exact matches (highest confidence)
    (r"^account\s*name$", NAME_AS_ACCOUNT_WEIGHT, True),
    (r"^account$", 0.95, True),
    (r"^gl\s*account$", 0.95, True),
    (r"^account\s*code$", 0.95, True),
    (r"^account\s*number$", 0.95, True),
    (r"^account\s*id$", 0.95, True),
    (r"^acct$", 0.95, True),
    (r"^acct\s*no\.?$", 0.95, True),
    (r"^acct\s*number$", 0.95, True),
    (r"^acct\s*name$", NAME_AS_ACCOUNT_WEIGHT, True),
    (r"^acct\s*code$", 0.95, True),
    (r"^gl\s*code$", 0.95, True),
    (r"^gl\s*account\s*number$", 0.95, True),
    (r"^code$", 0.90, True),
    (r"^account\s*description$", NAME_AS_ACCOUNT_WEIGHT, True),
    (r"^account\s*title$", NAME_AS_ACCOUNT_WEIGHT, True),
    (r"^ledger\s*account$", 0.90, True),
    # Common variations with separators (underscores, hyphens)
    (r"^account[_\-\s]*(code|number|num|no|id)\.?$", 0.95, True),
    (r"^acct[_\-\s]*(code|number|num|no|id)\.?$", 0.95, True),
    (r"^account[_\-\s]*(name|desc|description)$", NAME_AS_ACCOUNT_WEIGHT, True),
    (r"^acct[_\-\s]*(name|desc|description)$", NAME_AS_ACCOUNT_WEIGHT, True),
    (r"^gl[_\-\s]*(code|number|num|no|id|account)$", 0.95, True),
    # Partial matches (medium confidence)
    (r"account", 0.70, False),
    (r"^acct", 0.65, False),
    (r"name", 0.50, False),
    (r"description", 0.45, False),
    (r"ledger", 0.40, False),
    (r"gl", 0.35, False),
    (r"item", 0.30, False),
]

DEBIT_PATTERNS = [
    # Exact matches (highest confidence)
    (r"^debit$", 1.0, True),
    (r"^debits$", 0.98, True),
    (r"^dr$", 0.95, True),
    (r"^debit\s*amount$", 0.95, True),
    (r"^debit\s*balance$", 0.90, True),
    # Partial matches (medium confidence)
    (r"debit", 0.80, False),
    (r"\bdr\b", 0.70, False),
    (r"amount.*dr", 0.65, False),
    (r"dr.*amount", 0.65, False),
]

CREDIT_PATTERNS = [
    # Exact matches (highest confidence)
    (r"^credit$", 1.0, True),
    (r"^credits$", 0.98, True),
    (r"^cr$", 0.95, True),
    (r"^credit\s*amount$", 0.95, True),
    (r"^credit\s*balance$", 0.90, True),
    # Partial matches (medium confidence)
    (r"credit", 0.80, False),
    (r"\bcr\b", 0.70, False),
    (r"amount.*cr", 0.65, False),
    (r"cr.*amount", 0.65, False),
]

# Sprint 526: Account Type column patterns (Fix 2 — classification pipeline)
ACCOUNT_TYPE_PATTERNS = [
    (r"^account[_\-\s]*type$", 1.0, True),
    (r"^acct[_\-\s]*type$", 0.95, True),
    (r"^account[_\-\s]*category$", 0.95, True),
    (r"^acct[_\-\s]*category$", 0.90, True),
    (r"^classification$", 0.85, True),
    (r"^account[_\-\s]*class(ification)?$", 0.90, True),
    (r"^type$", 0.70, True),
    (r"^category$", 0.65, True),
    (r"^class$", 0.55, True),
]

# Sprint 526: Account Name column patterns (Fix 2 — separate from account code)
ACCOUNT_NAME_PATTERNS = [
    (r"^account[_\-\s]*name$", 1.0, True),
    (r"^acct[_\-\s]*name$", 0.95, True),
    (r"^account[_\-\s]*desc(ription)?$", 0.95, True),
    (r"^acct[_\-\s]*desc(ription)?$", 0.90, True),
    (r"^description$", 0.75, True),
    (r"^name$", 0.65, True),
    (r"^account[_\-\s]*title$", 0.90, True),
]


# --- Shared detector configs wrapping the legacy patterns ---

# Sprint 526: Detect account_type and account_name BEFORE account (lower priority number = first)
TB_ACCOUNT_TYPE_CONFIG = ColumnFieldConfig(
    field_name="account_type_column",
    patterns=ACCOUNT_TYPE_PATTERNS,
    required=False,
    priority=5,
)
TB_ACCOUNT_CONFIG = ColumnFieldConfig(
    field_name="account_column",
    patterns=ACCOUNT_PATTERNS,
    required=False,
    priority=8,
)
TB_ACCOUNT_NAME_CONFIG = ColumnFieldConfig(
    field_name="account_name_column",
    patterns=ACCOUNT_NAME_PATTERNS,
    required=False,
    priority=12,
)
TB_DEBIT_CONFIG = ColumnFieldConfig(
    field_name="debit_column",
    patterns=DEBIT_PATTERNS,
    required=True,
    missing_note="Could not identify Debit column",
    priority=20,
)
TB_CREDIT_CONFIG = ColumnFieldConfig(
    field_name="credit_column",
    patterns=CREDIT_PATTERNS,
    required=True,
    missing_note="Could not identify Credit column",
    priority=30,
)
TB_COLUMN_CONFIGS = [
    TB_ACCOUNT_TYPE_CONFIG,
    TB_ACCOUNT_NAME_CONFIG,
    TB_ACCOUNT_CONFIG,
    TB_DEBIT_CONFIG,
    TB_CREDIT_CONFIG,
]


def detect_columns(column_names: list[str]) -> ColumnDetectionResult:
    """Detect Account, Debit, and Credit columns using weighted pattern matching.

    Delegates to shared.column_detector for detection, then maps the result
    back into the legacy ColumnDetectionResult shape with TB-specific logic
    (account fallback, low-confidence notes, overall confidence).

    Sprint 526: Also detects account_type and account_name columns for
    classification pipeline support.

    Sprint 669: Calls detect_tb_layout() first. When a non-default layout
    is recognised, the canonical Debit/Credit assignments come from the
    layout detector rather than the generic pattern match — so a multi-
    column adjusted TB picks the Ending Balance pair as primary, and a
    net-balance + Dr/Cr indicator file surfaces both columns as Found
    instead of the indicator column being reported as "missing credit."
    The layout itself is stored on the result so downstream consumers
    can branch on it.
    """
    shared_result = _shared_detect(column_names, TB_COLUMN_CONFIGS)
    layout = detect_tb_layout(column_names)

    account_col = shared_result.get_column("account_column")
    account_conf = shared_result.get_confidence("account_column")
    debit_col = shared_result.get_column("debit_column")
    debit_conf = shared_result.get_confidence("debit_column")
    credit_col = shared_result.get_column("credit_column")
    credit_conf = shared_result.get_confidence("credit_column")

    # Sprint 669: Override the generic debit/credit assignments with the
    # layout-aware result when a special layout is detected. The shared
    # pattern-based detector picks the first matching pair alphabetically,
    # which on a multi-column adjusted TB is "Adjustments Debit" /
    # "Adjustments Credit" — wrong for downstream calculations. Layout
    # detection prefers the Ending Balance pair, which is correct.
    if layout.mode != TBLayoutMode.SINGLE_DR_CR:
        if layout.debit_column is not None:
            debit_col = layout.debit_column
            debit_conf = 0.95  # layout-derived match is high confidence
        if layout.credit_column is not None:
            credit_col = layout.credit_column
            credit_conf = 0.95

    # Sprint 526: Extract supplementary columns
    account_type_col = shared_result.get_column("account_type_column")
    account_type_conf = shared_result.get_confidence("account_type_column")
    account_name_col = shared_result.get_column("account_name_column")
    account_name_conf = shared_result.get_confidence("account_name_column")

    notes = list(shared_result.detection_notes)

    # Preserve legacy fallback: if no account found, use first column
    if account_col is None and shared_result.all_columns:
        # Sprint 526: Skip columns already assigned to type/name roles
        assigned = {account_type_col, account_name_col, debit_col, credit_col}
        for col in shared_result.all_columns:
            if col not in assigned:
                account_col = col
                account_conf = 0.30
                notes.append(f"Using first unassigned column '{account_col}' as Account (fallback)")
                break

    # Preserve legacy low-confidence notes
    if account_col and account_conf < 0.80:
        notes.append(f"Account column '{account_col}' has low confidence ({account_conf:.0%})")
    if debit_col and debit_conf < 0.80:
        notes.append(f"Debit column '{debit_col}' has low confidence ({debit_conf:.0%})")
    if credit_col and credit_conf < 0.80:
        notes.append(f"Credit column '{credit_col}' has low confidence ({credit_conf:.0%})")

    # Sprint 526: Note detected supplementary columns
    if account_type_col:
        notes.append(f"Account type column detected: '{account_type_col}' ({account_type_conf:.0%})")
    if account_name_col:
        notes.append(f"Account name column detected: '{account_name_col}' ({account_name_conf:.0%})")

    # Overall = min of required (debit/credit) confidences
    required = []
    if debit_col:
        required.append(debit_conf)
    if credit_col:
        required.append(credit_conf)
    overall = min(required) if required else 0.0
    if not required:
        notes.append("Cannot process file: missing required Debit/Credit columns")

    # Sprint 669: surface layout notes
    if layout.mode != TBLayoutMode.SINGLE_DR_CR:
        notes.extend(layout.notes)

    return ColumnDetectionResult(
        account_column=account_col,
        debit_column=debit_col,
        credit_column=credit_col,
        account_confidence=account_conf,
        debit_confidence=debit_conf,
        credit_confidence=credit_conf,
        overall_confidence=overall,
        all_columns=shared_result.all_columns,
        detection_notes=notes,
        account_type_column=account_type_col,
        account_type_confidence=account_type_conf,
        account_name_column=account_name_col,
        account_name_confidence=account_name_conf,
        layout=layout.mode.value,
        requires_confirmation=layout.requires_confirmation,
        supplementary_balance_pairs=layout.supplementary_pairs,
        indicator_column=layout.indicator_column,
    )


# ─────────────────────────────────────────────────────────────────────
# Sprint 916: account key + name for code-keyed files
# ─────────────────────────────────────────────────────────────────────
# When a file has both a code column and a name column ("Account Number" +
# "Account Name"), ``account_column`` is the code and ``account_name_column``
# the name. A consumer that keys on ``account_column`` alone sees bare numbers:
# keyword classification ("Salaries", "Accrued", "Lease") then has nothing to
# read. These helpers give every consumer the TB path's convention — key on the
# code (so two codes that share a name stay two accounts) and label each account
# "{code} — {name}", the display ``StreamingAuditor`` shows and classifies on.
# Files with one account column are unchanged: no names, label == key.

ACCOUNT_DISPLAY_SEPARATOR = " — "

_BLANK_NAMES = ("", "nan", "none")

_V = TypeVar("_V")


def account_display_name(account_key: str, account_name: Optional[str]) -> str:
    """'{code} — {name}' when the account has a distinct name, else the key."""
    if account_name and account_name != account_key:
        return f"{account_key}{ACCOUNT_DISPLAY_SEPARATOR}{account_name}"
    return account_key


def collect_account_names(
    rows: list[dict[str, Any]],
    account_column: Optional[str],
    account_name_column: Optional[str],
) -> dict[str, str]:
    """{account key: account name} from the name column (last non-blank name wins).

    Same rule as ``StreamingAuditor.provided_account_names``. Empty when the
    file has no separate name column.
    """
    if not account_column or not account_name_column or account_name_column == account_column:
        return {}
    names: dict[str, str] = {}
    for row in rows:
        key = row.get(account_column)
        name = row.get(account_name_column)
        if key is None or name is None:
            continue
        key_str = str(key).strip()
        name_str = str(name).strip()
        if key_str and name_str.lower() not in _BLANK_NAMES:
            names[key_str] = name_str
    return names


def key_by_display_name(balances: dict[str, _V], names: dict[str, str]) -> dict[str, _V]:
    """Re-key code-keyed per-account data by '{code} — {name}'.

    Accounts stay separate (one entry per code); only the label gains the name,
    so name-keyword engines can read it. Identity when ``names`` is empty.
    """
    if not names:
        return balances
    return {account_display_name(key, names.get(key)): value for key, value in balances.items()}


@dataclass
class ColumnMapping:
    """User-provided column mapping to override auto-detection."""

    account_column: str
    debit_column: str
    credit_column: str
    # Sprint 918: optional second identifier column. A file whose headers say nothing
    # ("Col A, Col B, ...") still has a code and a name; mapping only one lost the other.
    account_name_column: str = ""

    @classmethod
    def from_dict(cls, data: dict) -> "ColumnMapping":
        """Create from dictionary (API input)."""
        return cls(
            account_column=data.get("account_column", ""),
            debit_column=data.get("debit_column", ""),
            credit_column=data.get("credit_column", ""),
            account_name_column=data.get("account_name_column", "") or "",
        )

    def is_valid(self, available_columns: list[str]) -> tuple[bool, list[str]]:
        """Validate that all mapped columns exist in the file."""
        errors = []
        normalized_available = [c.strip().lower() for c in available_columns]

        if self.account_column.strip().lower() not in normalized_available:
            errors.append(f"Account column '{self.account_column}' not found in file")
        if self.debit_column.strip().lower() not in normalized_available:
            errors.append(f"Debit column '{self.debit_column}' not found in file")
        if self.credit_column.strip().lower() not in normalized_available:
            errors.append(f"Credit column '{self.credit_column}' not found in file")
        if self.account_name_column and self.account_name_column.strip().lower() not in normalized_available:
            errors.append(f"Account name column '{self.account_name_column}' not found in file")

        return len(errors) == 0, errors
