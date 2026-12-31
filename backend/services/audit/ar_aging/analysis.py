"""
AR Aging Analysis Engine

Accounts receivable aging analysis: aging bucket analysis, allowance adequacy,
customer concentration. Accepts TB (for balance-level checks) + optional
AR sub-ledger (for aging detail). Runs a structural, statistical and advanced
battery; the test list and count are declared in tools_registry.py.

ZERO-STORAGE COMPLIANCE:
- All files processed in-memory only
- Test results are ephemeral (computed on demand)
- No raw AR data is stored

Audit Standards References:
- ISA 500: Audit Evidence
- ISA 540: Auditing Accounting Estimates and Related Disclosures (allowance for doubtful accounts)
- PCAOB AS 2501: Auditing Accounting Estimates (estimation uncertainty)

DUAL-INPUT ARCHITECTURE:
- TB file (required): balance-level AR, allowance, revenue accounts
- Sub-ledger file (optional): customer/invoice-level aging detail
- TB-only: AR01, AR02, AR07 and AR09 run; every sub-ledger test returns a
  skipped result, so the result slots are the same in both modes
- TB + sub-ledger: every test runs
"""

import re
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any, Optional

from shared.column_detector import ColumnFieldConfig, detect_columns, match_column
from shared.file_reading import apply_reading_rules
from shared.flag_listing import representative_group
from shared.methodology_record import MethodologyRecord, build_methodology_record
from shared.monetary import decimals_to_floats
from shared.parsing_helpers import parse_date, safe_decimal, safe_int, safe_str, with_parse_memo
from shared.plurals import counted
from shared.test_aggregator import calculate_composite_score as _shared_calc_cs
from shared.testing_enums import (
    SEVERITY_WEIGHTS,
    RiskTier,
    Severity,
    TestTier,
    score_to_risk_tier,  # noqa: F401 — re-export for backward compat
)

# =============================================================================
# CONFIGURATION
# =============================================================================


@dataclass
class ARAgingConfig:
    """Configurable thresholds for all AR aging tests."""

    # AR-01: Sign anomalies
    sign_anomaly_enabled: bool = True

    # AR-02: Missing allowance
    missing_allowance_enabled: bool = True

    # AR-03: Negative aging buckets
    negative_aging_enabled: bool = True

    # AR-04: Unreconciled AR detail
    reconciliation_threshold_pct: float = 0.01
    reconciliation_threshold_abs: float = 100.0

    # AR-05: Aging bucket concentration
    bucket_concentration_threshold: float = 0.60

    # AR-06: Past-due concentration
    past_due_days: int = 30
    past_due_threshold_pct: float = 0.25
    past_due_high_pct: float = 0.50

    # AR-07: Allowance adequacy ratio
    allowance_low_pct: float = 0.01
    allowance_high_pct: float = 0.10

    # AR-08: Large customer concentration
    customer_concentration_threshold: float = 0.20
    customer_concentration_high: float = 0.40

    # AR-09: DSO trend variance
    dso_variance_threshold: float = 0.20
    dso_high_threshold: float = 0.50
    prior_period_dso: Optional[float] = None
    days_in_period: int = 365

    # AR-10: Roll-forward reconciliation
    beginning_ar_balance: Optional[float] = None
    collections_total: Optional[float] = None
    rollforward_threshold_pct: float = 0.05

    # AR-11: Customer credit limit breaches
    credit_limit_enabled: bool = True
    credit_limit_high_pct: float = 1.50

    # Reference date for aging bucket computation (prevents date.today() fallback)
    as_of_date: Optional[str] = None


# Cut-offs no setting changes, named so the tests and the
# methodology record read the same value. All are Paciolus conventions. Changing one changes the
# methodology version.
SIGN_HIGH_AMOUNT = 10000  # AR-01 and AR-01b: HIGH above
RECONCILIATION_HIGH_SHARE = Decimal("0.05")
AGED_BUCKETS = ("91-120", "over_120")  # AR-05: HIGH when the concentration is in one of these
ROLLFORWARD_MIN_DIFFERENCE = Decimal("100")
ROLLFORWARD_HIGH_SHARE = Decimal("0.10")
MULTI_FLAG_MIN_FLAGS = 2
CLASSIFICATION_MIN_WEIGHT = 0.50
BUCKET_CURRENT_DAYS = 15  # days assumed for a "current" item that states only its bucket
MAX_BUCKET_LABEL_DAYS = 1500  # a larger number in a bucket label is a year, not an age
BUCKET_OPEN_ENDED_EXTRA_DAYS = 30  # and added to the lower bound of an open-ended bucket


# =============================================================================
# TB ACCOUNT CLASSIFICATION PATTERNS
# =============================================================================

AR_ACCOUNT_PATTERNS: list[tuple[str, float, bool]] = [
    (r"^accounts?\s*receivable$", 1.0, True),
    (r"^trade\s*receivable", 0.95, True),
    (r"^trade\s*debtor", 0.95, True),
    (r"^customer\s*receivable", 0.90, True),
    (r"^due\s*from\s*customer", 0.90, True),
    (r"^a/?r\b", 0.85, True),
    (r"^accts?\s*rec", 0.85, True),
    (r"receivable", 0.70, False),
    (r"trade\s*debtor", 0.70, False),
]

ALLOWANCE_PATTERNS: list[tuple[str, float, bool]] = [
    (r"^allowance\s*for\s*doubtful", 1.0, True),
    (r"^allowance\s*for\s*bad\s*debt", 1.0, True),
    (r"^provision\s*for\s*bad\s*debt", 0.95, True),
    (r"^provision\s*for\s*doubtful", 0.95, True),
    (r"^bad\s*debt\s*reserve", 0.90, True),
    (r"^expected\s*credit\s*loss", 0.95, True),
    (r"allowance\s*for\s*(doubtful|bad)", 0.85, False),
    (r"provision\s*for\s*(doubtful|bad)", 0.85, False),
    (r"credit\s*loss\s*(allowance|provision|reserve)", 0.80, False),
    (r"^allowance", 0.50, False),
]

REVENUE_ACCOUNT_PATTERNS: list[tuple[str, float, bool]] = [
    (r"^revenue$", 0.95, True),
    (r"^sales\s*revenue", 1.0, True),
    (r"^net\s*revenue", 0.95, True),
    (r"^service\s*(revenue|income)", 0.90, True),
    (r"^fee\s*income", 0.85, True),
    (r"^sales$", 0.80, True),
    (r"^net\s*sales", 0.85, True),
    (r"^turnover$", 0.75, True),
    (r"revenue", 0.60, False),
    (r"^sales", 0.55, False),
]


# =============================================================================
# TB COLUMN DETECTION PATTERNS
# =============================================================================

TB_ACCOUNT_NAME_PATTERNS: list[tuple[str, float, bool]] = [
    (r"^account\s*name$", 1.0, True),
    (r"^account\s*description$", 0.95, True),
    (r"^gl\s*description$", 0.90, True),
    (r"^description$", 0.65, True),
    (r"^name$", 0.60, True),
    (r"acct\s*name", 0.80, False),
    (r"account\s*name", 0.85, False),
]

TB_ACCOUNT_NUMBER_PATTERNS: list[tuple[str, float, bool]] = [
    (r"^account\s*number$", 1.0, True),
    (r"^account\s*(no|#|code)$", 0.95, True),
    (r"^acct\s*(no|#|code|number)$", 0.90, True),
    (r"^gl\s*(code|number|acct)$", 0.85, True),
    (r"account\s*(number|no|code)", 0.80, False),
]

TB_BALANCE_PATTERNS: list[tuple[str, float, bool]] = [
    (r"^ending\s*balance$", 1.0, True),
    (r"^net\s*balance$", 0.95, True),
    (r"^balance$", 0.90, True),
    (r"^amount$", 0.70, True),
    (r"^total$", 0.60, True),
    (r"balance", 0.55, False),
]

TB_DEBIT_PATTERNS: list[tuple[str, float, bool]] = [
    (r"^debit$", 1.0, True),
    (r"^dr\.?$", 0.90, True),
    (r"^debit\s*balance$", 0.95, True),
    (r"debit", 0.60, False),
]

TB_CREDIT_PATTERNS: list[tuple[str, float, bool]] = [
    (r"^credit$", 1.0, True),
    (r"^cr\.?$", 0.90, True),
    (r"^credit\s*balance$", 0.95, True),
    (r"credit", 0.60, False),
]


# =============================================================================
# SUB-LEDGER COLUMN DETECTION PATTERNS
# =============================================================================

SL_CUSTOMER_NAME_PATTERNS: list[tuple[str, float, bool]] = [
    (r"^customer\s*name$", 1.0, True),
    (r"^customer$", 0.90, True),
    (r"^client\s*name$", 0.90, True),
    (r"^debtor\s*name$", 0.90, True),
    (r"^party\s*name$", 0.80, True),
    (r"^name$", 0.55, True),
    (r"customer", 0.60, False),
    (r"debtor", 0.55, False),
]

SL_CUSTOMER_ID_PATTERNS: list[tuple[str, float, bool]] = [
    (r"^customer\s*(id|code|number|no)$", 1.0, True),
    (r"^debtor\s*(id|code|number|no)$", 0.90, True),
    (r"^party\s*(id|code)$", 0.80, True),
    (r"customer\s*(id|code|number)", 0.70, False),
]

SL_INVOICE_NUMBER_PATTERNS: list[tuple[str, float, bool]] = [
    (r"^invoice\s*(number|no|#|num)$", 1.0, True),
    (r"^inv\s*(no|#|number)$", 0.90, True),
    (r"^document\s*(number|no)$", 0.80, True),
    (r"^reference$", 0.55, True),
    (r"invoice", 0.60, False),
]

SL_INVOICE_DATE_PATTERNS: list[tuple[str, float, bool]] = [
    (r"^invoice\s*date$", 1.0, True),
    (r"^document\s*date$", 0.90, True),
    (r"^transaction\s*date$", 0.85, True),
    (r"^date$", 0.60, True),
    (r"invoice.*date", 0.75, False),
]

SL_DUE_DATE_PATTERNS: list[tuple[str, float, bool]] = [
    (r"^due\s*date$", 1.0, True),
    (r"^payment\s*due\s*date$", 0.95, True),
    (r"^maturity\s*date$", 0.85, True),
    (r"due.*date", 0.70, False),
]

SL_AMOUNT_PATTERNS: list[tuple[str, float, bool]] = [
    (r"^amount$", 0.90, True),
    (r"^balance$", 0.85, True),
    (r"^outstanding\s*(amount|balance)$", 1.0, True),
    (r"^open\s*(amount|balance)$", 0.95, True),
    (r"^invoice\s*amount$", 0.90, True),
    (r"^receivable\s*amount$", 0.90, True),
    (r"amount", 0.55, False),
    (r"balance", 0.50, False),
]

SL_AGING_DAYS_PATTERNS: list[tuple[str, float, bool]] = [
    (r"^aging\s*days$", 1.0, True),
    (r"^days\s*outstanding$", 0.95, True),
    (r"^days\s*overdue$", 0.90, True),
    (r"^days\s*past\s*due$", 0.90, True),
    (r"^age$", 0.70, True),
    (r"aging", 0.60, False),
    (r"days\s*(outstanding|overdue|past)", 0.70, False),
]

SL_AGING_BUCKET_PATTERNS: list[tuple[str, float, bool]] = [
    (r"^aging\s*bucket$", 1.0, True),
    (r"^bucket$", 0.80, True),
    (r"^aging\s*category$", 0.90, True),
    (r"^age\s*range$", 0.85, True),
    (r"aging.*bucket", 0.70, False),
    (r"bucket", 0.50, False),
]

SL_CREDIT_LIMIT_PATTERNS: list[tuple[str, float, bool]] = [
    (r"^credit\s*limit$", 1.0, True),
    (r"^credit\s*line$", 0.90, True),
    (r"^approved\s*credit$", 0.85, True),
    (r"credit\s*limit", 0.80, False),
]


# =============================================================================
# AGING BUCKET DEFINITIONS
# =============================================================================

STANDARD_AGING_BUCKETS = [
    ("current", 0, 30),
    ("31-60", 31, 60),
    ("61-90", 61, 90),
    ("91-120", 91, 120),
    ("over_120", 121, 999999),
]


def classify_aging_bucket(days: int) -> str:
    """Classify aging days into standard bucket."""
    for bucket_name, low, high in STANDARD_AGING_BUCKETS:
        if low <= days <= high:
            return bucket_name
    return "over_120" if days > 120 else "current"


NOT_AGED = "Not aged"  # an item whose age the file does not give in a form that can be read


def _entry_bucket(entry: "ARSubledgerEntry") -> str:
    """The standard bucket of one item: from its age, not from how the file spells its bucket."""
    if entry.aging_days is not None:
        return classify_aging_bucket(entry.aging_days)
    return entry.aging_bucket if entry.aging_bucket in {name for name, _, _ in STANDARD_AGING_BUCKETS} else NOT_AGED


# =============================================================================
# DATA MODELS
# =============================================================================


@dataclass
class TBAccount:
    """A single account from the trial balance."""

    account_name: Optional[str] = None
    account_number: Optional[str] = None
    balance: Decimal = Decimal("0")
    classification: str = "other"  # "ar", "allowance", "revenue", "other"
    row_number: int = 0

    def __post_init__(self) -> None:
        if isinstance(self.balance, (int, float)):
            self.balance = Decimal(str(self.balance))

    def to_dict(self) -> dict:
        return {
            "account_name": self.account_name,
            "account_number": self.account_number,
            "balance": self.balance,
            "classification": self.classification,
            "row_number": self.row_number,
        }


@dataclass
class ARSubledgerEntry:
    """A single line from the AR sub-ledger."""

    customer_name: Optional[str] = None
    customer_id: Optional[str] = None
    invoice_number: Optional[str] = None
    invoice_date: Optional[str] = None
    due_date: Optional[str] = None
    amount: Decimal = Decimal("0")
    aging_days: Optional[int] = None
    aging_bucket: Optional[str] = None
    credit_limit: Optional[Decimal] = None
    row_number: int = 0
    # True when aging_days is age since invoice (no due date), which
    # is not days past due — past-due tests must not read it as delinquency.
    aged_from_invoice_date: bool = False

    def __post_init__(self) -> None:
        if isinstance(self.amount, (int, float)):
            self.amount = Decimal(str(self.amount))
        if isinstance(self.credit_limit, (int, float)):
            self.credit_limit = Decimal(str(self.credit_limit))

    def to_dict(self) -> dict:
        return {
            "customer_name": self.customer_name,
            "customer_id": self.customer_id,
            "invoice_number": self.invoice_number,
            "invoice_date": self.invoice_date,
            "due_date": self.due_date,
            "amount": self.amount,
            "aging_days": self.aging_days,
            "aging_bucket": self.aging_bucket,
            "credit_limit": self.credit_limit,
            "row_number": self.row_number,
        }


@dataclass
class AREntry:
    """Generic AR entry — can represent a TB account or sub-ledger line."""

    account_name: Optional[str] = None
    account_number: Optional[str] = None
    customer_name: Optional[str] = None
    invoice_number: Optional[str] = None
    date: Optional[str] = None
    amount: Decimal = Decimal("0")
    aging_days: Optional[int] = None
    row_number: int = 0
    entry_source: str = "tb"  # "tb" or "subledger"

    def __post_init__(self) -> None:
        if isinstance(self.amount, (int, float)):
            self.amount = Decimal(str(self.amount))

    def to_dict(self) -> dict:
        return {
            "account_name": self.account_name,
            "account_number": self.account_number,
            "customer_name": self.customer_name,
            "invoice_number": self.invoice_number,
            "date": self.date,
            "amount": self.amount,
            "aging_days": self.aging_days,
            "row_number": self.row_number,
            "entry_source": self.entry_source,
        }


@dataclass
class FlaggedAR:
    """An AR item flagged by a test."""

    entry: AREntry
    test_name: str
    test_key: str
    test_tier: TestTier
    severity: Severity
    issue: str
    confidence: float = 1.0
    details: Optional[dict] = None

    def to_dict(self) -> dict:
        return {
            "entry": self.entry.to_dict(),
            "test_name": self.test_name,
            "test_key": self.test_key,
            "test_tier": self.test_tier.value,
            "severity": self.severity.value,
            "issue": self.issue,
            "confidence": round(self.confidence, 2),
            "details": decimals_to_floats(self.details),
        }


@dataclass
class ARTestResult:
    """Result of a single AR aging test."""

    test_name: str
    test_key: str
    test_tier: TestTier
    entries_flagged: int
    total_entries: int
    flag_rate: float
    severity: Severity
    description: str
    flagged_entries: list[FlaggedAR] = field(default_factory=list)
    skipped: bool = False
    skip_reason: Optional[str] = None
    # Groups of which only the largest few are flagged.
    representative: Optional[list[dict[str, Any]]] = None

    def to_dict(self) -> dict:
        return {
            "test_name": self.test_name,
            "test_key": self.test_key,
            "test_tier": self.test_tier.value,
            "entries_flagged": self.entries_flagged,
            "total_entries": self.total_entries,
            "flag_rate": round(self.flag_rate, 4),
            "severity": self.severity.value,
            "description": self.description,
            "flagged_entries": [f.to_dict() for f in self.flagged_entries],
            "skipped": self.skipped,
            "skip_reason": self.skip_reason,
            **({"representative": self.representative} if self.representative else {}),
        }


@dataclass
class TBColumnDetection:
    """Result of TB column detection."""

    account_name_column: Optional[str] = None
    account_number_column: Optional[str] = None
    balance_column: Optional[str] = None
    debit_column: Optional[str] = None
    credit_column: Optional[str] = None

    overall_confidence: float = 0.0
    all_columns: list[str] = field(default_factory=list)
    detection_notes: list[str] = field(default_factory=list)

    @property
    def has_debit_credit(self) -> bool:
        return self.debit_column is not None and self.credit_column is not None

    def to_dict(self) -> dict:
        return {
            "account_name_column": self.account_name_column,
            "account_number_column": self.account_number_column,
            "balance_column": self.balance_column,
            "debit_column": self.debit_column,
            "credit_column": self.credit_column,
            "has_debit_credit": self.has_debit_credit,
            "overall_confidence": round(self.overall_confidence, 2),
            "all_columns": self.all_columns,
            "detection_notes": self.detection_notes,
        }


@dataclass
class SLColumnDetection:
    """Result of sub-ledger column detection."""

    customer_name_column: Optional[str] = None
    customer_id_column: Optional[str] = None
    invoice_number_column: Optional[str] = None
    invoice_date_column: Optional[str] = None
    due_date_column: Optional[str] = None
    amount_column: Optional[str] = None
    aging_days_column: Optional[str] = None
    aging_bucket_column: Optional[str] = None
    credit_limit_column: Optional[str] = None

    overall_confidence: float = 0.0
    all_columns: list[str] = field(default_factory=list)
    detection_notes: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "customer_name_column": self.customer_name_column,
            "customer_id_column": self.customer_id_column,
            "invoice_number_column": self.invoice_number_column,
            "invoice_date_column": self.invoice_date_column,
            "due_date_column": self.due_date_column,
            "amount_column": self.amount_column,
            "aging_days_column": self.aging_days_column,
            "aging_bucket_column": self.aging_bucket_column,
            "credit_limit_column": self.credit_limit_column,
            "overall_confidence": round(self.overall_confidence, 2),
            "all_columns": self.all_columns,
            "detection_notes": self.detection_notes,
        }


@dataclass
class ARDataQuality:
    """Quality assessment of the AR data."""

    completeness_score: float
    field_fill_rates: dict[str, float] = field(default_factory=dict)
    detected_issues: list[str] = field(default_factory=list)
    total_tb_accounts: int = 0
    total_subledger_entries: int = 0
    has_subledger: bool = False

    def to_dict(self) -> dict:
        return {
            "completeness_score": round(self.completeness_score, 1),
            "field_fill_rates": {k: round(v, 2) for k, v in self.field_fill_rates.items()},
            "detected_issues": self.detected_issues,
            "total_tb_accounts": self.total_tb_accounts,
            "total_subledger_entries": self.total_subledger_entries,
            "has_subledger": self.has_subledger,
        }


@dataclass
class ARCompositeScore:
    """Overall AR aging composite score."""

    score: float
    risk_tier: RiskTier
    tests_run: int
    tests_skipped: int
    total_flagged: int
    flags_by_severity: dict[str, int] = field(default_factory=dict)
    top_findings: list[str] = field(default_factory=list)
    # Each flag with its tool and test identifiers.
    top_flags: list[dict] = field(default_factory=list)
    score_basis: list[str] = field(default_factory=list)  # Floors applied
    has_subledger: bool = False

    def to_dict(self) -> dict:
        return {
            "score": round(self.score, 1),
            "risk_tier": self.risk_tier.value,
            "tests_run": self.tests_run,
            "tests_skipped": self.tests_skipped,
            "total_flagged": self.total_flagged,
            "flags_by_severity": self.flags_by_severity,
            "top_findings": self.top_findings,
            "top_flags": self.top_flags,
            "score_basis": self.score_basis,
            "has_subledger": self.has_subledger,
        }


def compute_aging_schedule(sl_entries: list["ARSubledgerEntry"]) -> list[dict]:
    """Bucket all sub-ledger entries into standard aging schedule.

    Returns a list of dicts with bucket, count, amount, and percentage for each
    aging bucket: Current (0-30), 31-60, 61-90, 91-120, 120+. Items whose age
    could not be read are not guessed into a bucket: they have a "Not aged" row,
    present only when there are any, so the schedule still sums to the ledger.
    """
    bucket_labels = [
        ("Current (0-30)", 0, 30),
        ("31-60", 31, 60),
        ("61-90", 61, 90),
        ("91-120", 91, 120),
        ("120+", 121, 999999),
    ]

    # Initialize accumulators
    buckets: list[dict] = []
    for label, low, high in bucket_labels:
        buckets.append({"bucket": label, "low": low, "high": high, "count": 0, "amount": Decimal("0")})

    not_aged: dict = {"bucket": NOT_AGED, "count": 0, "amount": Decimal("0")}

    total_amount = Decimal("0")
    for entry in sl_entries:
        if entry.aging_days is None:
            not_aged["count"] += 1
            not_aged["amount"] += entry.amount
            total_amount += entry.amount
            continue
        days = entry.aging_days
        # An invoice not yet due has negative days past due. It belongs in Current, so the schedule sums to
        # the ledger and agrees with ar_summary.
        days = max(days, 0)
        total_amount += entry.amount
        for b in buckets:
            if b["low"] <= days <= b["high"]:
                b["count"] += 1
                b["amount"] += entry.amount
                break

    if not_aged["count"]:
        buckets.append(not_aged)

    # Build result with percentages
    schedule: list[dict] = []
    for b in buckets:
        pct = (b["amount"] / total_amount * 100) if total_amount != 0 else 0.0
        schedule.append(
            {
                "bucket": b["bucket"],
                "count": b["count"],
                "amount": round(b["amount"], 2),
                "percentage": round(pct, 1),
            }
        )

    return schedule


@dataclass
class ARAgingResult:
    """Complete result of AR aging analysis."""

    composite_score: ARCompositeScore
    test_results: list[ARTestResult] = field(default_factory=list)
    data_quality: Optional[ARDataQuality] = None
    tb_column_detection: Optional[TBColumnDetection] = None
    sl_column_detection: Optional[SLColumnDetection] = None
    ar_summary: Optional[dict] = None
    aging_schedule: Optional[list[dict]] = None
    methodology: Optional[MethodologyRecord] = None  # What this run applied

    def to_dict(self) -> dict:
        result = {
            "composite_score": self.composite_score.to_dict(),
            "test_results": [t.to_dict() for t in self.test_results],
            "data_quality": self.data_quality.to_dict() if self.data_quality else None,
            "tb_column_detection": self.tb_column_detection.to_dict() if self.tb_column_detection else None,
            "sl_column_detection": self.sl_column_detection.to_dict() if self.sl_column_detection else None,
            "ar_summary": self.ar_summary,
        }
        if self.aging_schedule is not None:
            result["aging_schedule"] = self.aging_schedule
        if self.methodology is not None:
            result["methodology"] = self.methodology.to_dict()
        return result


# =============================================================================
# SHARED COLUMN DETECTOR CONFIGS
# =============================================================================

TB_COLUMN_CONFIGS: list[ColumnFieldConfig] = [
    ColumnFieldConfig("account_name_column", TB_ACCOUNT_NAME_PATTERNS, priority=10),
    ColumnFieldConfig("account_number_column", TB_ACCOUNT_NUMBER_PATTERNS, priority=20),
    ColumnFieldConfig("balance_column", TB_BALANCE_PATTERNS, priority=30),
    ColumnFieldConfig("debit_column", TB_DEBIT_PATTERNS, priority=40),
    ColumnFieldConfig("credit_column", TB_CREDIT_PATTERNS, priority=50),
]

SL_COLUMN_CONFIGS: list[ColumnFieldConfig] = [
    ColumnFieldConfig(
        "amount_column",
        SL_AMOUNT_PATTERNS,
        required=True,
        missing_note="No amount column detected in sub-ledger",
        priority=10,
    ),
    ColumnFieldConfig("customer_name_column", SL_CUSTOMER_NAME_PATTERNS, priority=15),
    ColumnFieldConfig("customer_id_column", SL_CUSTOMER_ID_PATTERNS, priority=20),
    ColumnFieldConfig("invoice_number_column", SL_INVOICE_NUMBER_PATTERNS, priority=25),
    ColumnFieldConfig("invoice_date_column", SL_INVOICE_DATE_PATTERNS, priority=30),
    ColumnFieldConfig("due_date_column", SL_DUE_DATE_PATTERNS, priority=35),
    ColumnFieldConfig("aging_bucket_column", SL_AGING_BUCKET_PATTERNS, priority=40),
    ColumnFieldConfig("aging_days_column", SL_AGING_DAYS_PATTERNS, priority=45),
    ColumnFieldConfig("credit_limit_column", SL_CREDIT_LIMIT_PATTERNS, priority=50),
]


# =============================================================================
# TB COLUMN DETECTION
# =============================================================================


def detect_tb_columns(column_names: list[str]) -> TBColumnDetection:
    """Detect TB column roles using shared column detector."""
    det = detect_columns(column_names, TB_COLUMN_CONFIGS, min_confidence=0.50)
    detection = TBColumnDetection(all_columns=det.all_columns)

    detection.account_name_column = det.get_column("account_name_column")
    detection.account_number_column = det.get_column("account_number_column")
    detection.balance_column = det.get_column("balance_column")
    detection.debit_column = det.get_column("debit_column")
    detection.credit_column = det.get_column("credit_column")

    # Calculate confidence
    required_found = 0
    if detection.account_name_column or detection.account_number_column:
        required_found += 1
    if detection.balance_column or detection.has_debit_credit:
        required_found += 1

    detection.overall_confidence = required_found / 2.0

    if not detection.account_name_column and not detection.account_number_column:
        detection.detection_notes.append("No account name/number column detected")
    if not detection.balance_column and not detection.has_debit_credit:
        detection.detection_notes.append("No balance or debit/credit columns detected")

    return detection


# =============================================================================
# SUB-LEDGER COLUMN DETECTION
# =============================================================================


def detect_sl_columns(column_names: list[str]) -> SLColumnDetection:
    """Detect sub-ledger column roles using shared column detector."""
    det = detect_columns(column_names, SL_COLUMN_CONFIGS, min_confidence=0.50)
    detection = SLColumnDetection(all_columns=det.all_columns)

    field_names = [
        "customer_name_column",
        "customer_id_column",
        "invoice_number_column",
        "invoice_date_column",
        "due_date_column",
        "amount_column",
        "aging_days_column",
        "aging_bucket_column",
        "credit_limit_column",
    ]
    for field_name in field_names:
        col = det.get_column(field_name)
        if col:
            setattr(detection, field_name, col)

    # Confidence based on required columns
    required = 0
    if detection.amount_column:
        required += 1
    if detection.customer_name_column or detection.customer_id_column:
        required += 1

    detection.overall_confidence = required / 2.0
    detection.detection_notes = list(det.detection_notes)

    if not detection.customer_name_column and not detection.customer_id_column:
        detection.detection_notes.append("No customer identification column detected")

    return detection


# =============================================================================
# ACCOUNT CLASSIFICATION
# =============================================================================


_NON_TRADE_RECEIVABLE = re.compile(
    r"\b(notes?|loans?|officers?|employees?|shareholders?|stockholders?|related|intercompany|"
    r"interest|tax(es)?|vat|gst|insurance)\b"
)
_NOT_EARNED_REVENUE = re.compile(r"\b(deferred|unearned|payable|tax(es)?|cost\s+of)\b")


def _classify_account(account_name: str) -> tuple[str, float]:
    """Classify a TB account based on name. Returns (classification, confidence)."""
    if not account_name:
        return ("other", 0.0)

    name_lower = account_name.lower().strip()

    # Check allowance first (more specific, subset of receivable keywords)
    allowance_score = match_column(name_lower, ALLOWANCE_PATTERNS)
    ar_score = match_column(name_lower, AR_ACCOUNT_PATTERNS)
    revenue_score = match_column(name_lower, REVENUE_ACCOUNT_PATTERNS)
    # The unanchored "receivable" / "revenue" / leading "sales" patterns would also match balances that are
    # not trade AR or earned revenue. "Notes Receivable - Officer" would count as trade AR and "Deferred
    # Revenue" / "Sales Tax Payable" as revenue — on an otherwise clean TB a 5% allowance would read 0.91%
    # (HIGH) and a 36.5-day DSO 118 (HIGH).
    if _NON_TRADE_RECEIVABLE.search(name_lower):
        ar_score = 0.0
    if _NOT_EARNED_REVENUE.search(name_lower):
        revenue_score = 0.0

    best_class = "other"
    best_score = 0.0

    # Allowance takes priority over AR (since "Allowance for Doubtful Accounts" contains "account")
    if allowance_score > best_score:
        best_class = "allowance"
        best_score = allowance_score
    if ar_score > best_score:
        best_class = "ar"
        best_score = ar_score
    if revenue_score > best_score:
        best_class = "revenue"
        best_score = revenue_score

    return (best_class, best_score) if best_score >= CLASSIFICATION_MIN_WEIGHT else ("other", 0.0)


# =============================================================================
# TB PARSING
# =============================================================================


def parse_tb_accounts(
    rows: list[dict],
    detection: TBColumnDetection,
) -> list[TBAccount]:
    """Parse TB rows into classified account objects."""
    accounts: list[TBAccount] = []

    for i, row in enumerate(rows):
        acct_name = None
        acct_number = None
        balance = Decimal("0")

        if detection.account_name_column:
            raw = row.get(detection.account_name_column)
            acct_name = str(raw).strip() if raw is not None else None

        if detection.account_number_column:
            raw = row.get(detection.account_number_column)
            acct_number = str(raw).strip() if raw is not None else None

        if detection.balance_column:
            balance = safe_decimal(row.get(detection.balance_column))
        elif detection.has_debit_credit:
            debit = safe_decimal(row.get(detection.debit_column))
            credit = safe_decimal(row.get(detection.credit_column))
            balance = debit - credit

        # Skip rows with no identifying info
        if not acct_name and not acct_number:
            continue

        classification, _ = _classify_account(acct_name or "")

        accounts.append(
            TBAccount(
                account_name=acct_name,
                account_number=acct_number,
                balance=balance,
                classification=classification,
                row_number=i + 1,
            )
        )

    return accounts


# =============================================================================
# SUB-LEDGER PARSING
# =============================================================================


def _parse_date_to_str(val: object) -> Optional[str]:
    """Normalize a date value to string."""
    if val is None:
        return None
    return safe_str(val)


_REFERENCE_DATE_FORMATS = ("%Y-%m-%d", "%m/%d/%Y", "%d/%m/%Y")


def _compute_aging_days(due_date_str: Optional[str], reference_date_str: Optional[str] = None) -> Optional[int]:
    """Compute aging days from due date. Positive = past due.

    There is no fallback to ``date.today()``: the output would not be reproducible (a TB uploaded in April
    for a December year-end would report aging ~120 days too high across every bucket).  Deterministic
    policy:

        * If ``reference_date_str`` is provided and parseable → use it.
        * If ``reference_date_str`` is provided but unparseable → raise
          ValueError (callers are expected to validate at the route layer).
        * If ``reference_date_str`` is None → return ``None`` (caller
          requested aging without supplying the reference date; no
          reproducible answer is possible).

    The route layer enforces explicit ``as_of_date`` when a sub-ledger is
    uploaded, converting this to an HTTP 400 for the caller.
    """
    if not due_date_str:
        return None

    try:
        # The shared parser. It tries the same six date formats in the same order, then the datetime forms —
        # so an Excel date cell ("2025-06-01 00:00:00") is aged. None would put the invoice in Current.
        due = parse_date(due_date_str)
        if due is None:
            return None

        ref = None
        if reference_date_str:
            # Narrower than the shared default on purpose: the error below names
            # exactly these three forms.
            ref = parse_date(reference_date_str, formats=_REFERENCE_DATE_FORMATS)
            if ref is None:
                # An as_of_date was supplied but no format matched — surface
                # the problem rather than silently shifting to today().
                raise ValueError(
                    f"AR aging reference date '{reference_date_str}' is not in a supported "
                    "format (expected YYYY-MM-DD, MM/DD/YYYY, or DD/MM/YYYY)."
                )

        if ref is None:
            # No reference date and none was supplied — aging is undefined.
            # Returning None is safer than using today(); the bucket assignment
            # logic downstream shows None as "Not aged" and callers who
            # need aging should supply as_of_date at the route.
            return None

        return (ref - due).days
    except (TypeError, AttributeError):
        return None


_BUCKET_RANGE = re.compile(r"(\d+)\s*(?:days?\s*)?(?:[-\u2010-\u2015\u2212]|to|thru|through)\s*(\d+)")
_BUCKET_OPEN_ENDED = re.compile(r"over|above|older|more than|greater|beyond|>|\+|\bplus\b|(?:and|&|or)\s*(?:up|more)\b")
_BUCKET_UP_TO = re.compile(r"under|below|less|within|up to|no more|not over|at most|<")
_BUCKET_OTHER_UNIT = re.compile(r"week|month|quarter|year")
_BUCKET_NOT_DUE = re.compile(r"(?<!non-)(?<!non )(?<!not )\bcurrent\b|\bnot\s+(?:yet\s+)?due\b")


def _parse_aging_bucket_to_days(bucket_str: Optional[str]) -> Optional[int]:
    """Estimate aging days from a bucket label such as '31-60', '31 to 60 days' or 'Over 120'.

    None when the label does not say an age: the item is then shown as not aged.
    """
    if not bucket_str:
        return None
    s = bucket_str.lower().strip()
    not_due = _BUCKET_NOT_DUE.search(s) is not None
    if _BUCKET_OTHER_UNIT.search(s):  # the numbers are not days
        return BUCKET_CURRENT_DAYS if not_due else None

    m = _BUCKET_RANGE.search(s)
    if m:
        low, high = int(m.group(1)), int(m.group(2))
        if low > high or low > MAX_BUCKET_LABEL_DAYS:  # a date, not a range of days
            return None
        return (low + high) // 2
    if not_due:
        return BUCKET_CURRENT_DAYS
    number = re.search(r"\d+", s)
    if number is None or int(number.group()) > MAX_BUCKET_LABEL_DAYS:
        return None
    # "30 or less" is an upper bound; "over 120" and "120+" are lower ones.
    if _BUCKET_UP_TO.search(s):
        return int(number.group()) // 2
    if _BUCKET_OPEN_ENDED.search(s):
        return int(number.group()) + BUCKET_OPEN_ENDED_EXTRA_DAYS
    return None


def parse_sl_entries(
    rows: list[dict],
    detection: SLColumnDetection,
    reference_date_str: Optional[str] = None,
) -> list[ARSubledgerEntry]:
    """Parse sub-ledger rows into entry objects."""
    entries: list[ARSubledgerEntry] = []
    aged_from_invoice_date = 0

    for i, row in enumerate(rows):
        customer_name = None
        customer_id = None
        invoice_number = None
        invoice_date = None
        due_date = None
        amount = Decimal("0")
        aging_days = None
        aging_bucket = None
        credit_limit = None

        if detection.customer_name_column:
            raw = row.get(detection.customer_name_column)
            customer_name = str(raw).strip() if raw is not None else None

        if detection.customer_id_column:
            raw = row.get(detection.customer_id_column)
            customer_id = str(raw).strip() if raw is not None else None

        if detection.invoice_number_column:
            raw = row.get(detection.invoice_number_column)
            invoice_number = str(raw).strip() if raw is not None else None

        if detection.invoice_date_column:
            invoice_date = _parse_date_to_str(row.get(detection.invoice_date_column))

        if detection.due_date_column:
            due_date = _parse_date_to_str(row.get(detection.due_date_column))

        if detection.amount_column:
            amount = safe_decimal(row.get(detection.amount_column))

        if detection.aging_days_column:
            aging_days = safe_int(row.get(detection.aging_days_column))

        if detection.aging_bucket_column:
            raw = row.get(detection.aging_bucket_column)
            aging_bucket = str(raw).strip() if raw is not None else None

        if detection.credit_limit_column:
            raw_limit = safe_decimal(row.get(detection.credit_limit_column))
            credit_limit = raw_limit if raw_limit > 0 else None

        # Compute aging_days if not provided
        if aging_days is None and due_date:
            aging_days = _compute_aging_days(due_date, reference_date_str)
        # A sub-ledger with only an invoice date has no due date to age from. Age it from the invoice date,
        # and say so (age since invoice is not days past due).
        invoice_aged = False
        if aging_days is None and not due_date and not aging_bucket and invoice_date:
            aging_days = _compute_aging_days(invoice_date, reference_date_str)
            if aging_days is not None:
                aged_from_invoice_date += 1
                invoice_aged = True
        if aging_days is None and aging_bucket:
            aging_days = _parse_aging_bucket_to_days(aging_bucket)

        # Assign bucket if not provided
        if aging_bucket is None and aging_days is not None:
            aging_bucket = classify_aging_bucket(aging_days)

        # Skip empty rows
        if amount == 0.0 and not customer_name and not customer_id:
            continue

        entries.append(
            ARSubledgerEntry(
                customer_name=customer_name,
                customer_id=customer_id,
                invoice_number=invoice_number,
                invoice_date=invoice_date,
                due_date=due_date,
                amount=amount,
                aging_days=aging_days,
                aging_bucket=aging_bucket,
                credit_limit=credit_limit,
                row_number=i + 1,
                aged_from_invoice_date=invoice_aged,
            )
        )

    if aged_from_invoice_date:
        detection.detection_notes.append(
            f"No due date column: {counted(aged_from_invoice_date, 'invoice')} aged from the invoice date, so the "
            "buckets show age since invoice rather than days past due."
        )
    return entries


# =============================================================================
# DATA QUALITY ASSESSMENT
# =============================================================================


def assess_data_quality(
    accounts: list[TBAccount],
    sl_entries: list[ARSubledgerEntry],
    has_subledger: bool,
) -> ARDataQuality:
    """Assess quality of the provided data."""
    issues: list[str] = []
    fill_rates: dict[str, float] = {}

    # TB fill rates
    if accounts:
        n = len(accounts)
        fill_rates["account_name"] = sum(1 for a in accounts if a.account_name) / n
        fill_rates["account_number"] = sum(1 for a in accounts if a.account_number) / n

        ar_count = sum(1 for a in accounts if a.classification == "ar")
        if ar_count == 0:
            issues.append("No accounts receivable accounts detected in trial balance")

    # Sub-ledger fill rates
    if has_subledger and sl_entries:
        n = len(sl_entries)
        fill_rates["customer_name"] = sum(1 for e in sl_entries if e.customer_name) / n
        fill_rates["amount"] = sum(1 for e in sl_entries if e.amount != 0) / n
        fill_rates["aging_days"] = sum(1 for e in sl_entries if e.aging_days is not None) / n
        fill_rates["due_date"] = sum(1 for e in sl_entries if e.due_date) / n
        fill_rates["credit_limit"] = sum(1 for e in sl_entries if e.credit_limit is not None) / n

        if fill_rates.get("aging_days", 0) < 0.5 and fill_rates.get("due_date", 0) < 0.5:
            issues.append("Sub-ledger lacks aging days and due dates — aging analysis limited")
        not_aged = sum(1 for e in sl_entries if e.aging_days is None)
        if not_aged:
            issues.append(
                f"{counted(not_aged, 'sub-ledger item')} without a readable due date, aging days or aging bucket: "
                f'shown as "{NOT_AGED}" in the aging schedule and not counted as past due'
            )

    # Completeness score
    if fill_rates:
        completeness = (sum(fill_rates.values()) / len(fill_rates)) * 100
    else:
        completeness = 0.0

    return ARDataQuality(
        completeness_score=completeness,
        field_fill_rates=fill_rates,
        detected_issues=issues,
        total_tb_accounts=len(accounts),
        total_subledger_entries=len(sl_entries),
        has_subledger=has_subledger,
    )


# =============================================================================
# HELPER: Convert TB account to AREntry
# =============================================================================


def _tb_to_entry(acct: TBAccount) -> AREntry:
    return AREntry(
        account_name=acct.account_name,
        account_number=acct.account_number,
        amount=acct.balance,
        row_number=acct.row_number,
        entry_source="tb",
    )


def _sl_to_entry(e: ARSubledgerEntry) -> AREntry:
    return AREntry(
        customer_name=e.customer_name,
        invoice_number=e.invoice_number,
        date=e.invoice_date or e.due_date,
        amount=e.amount,
        aging_days=e.aging_days,
        row_number=e.row_number,
        entry_source="subledger",
    )


# =============================================================================
# TEST BATTERY — TIER 1: STRUCTURAL
# =============================================================================


def test_ar_sign_anomalies(
    accounts: list[TBAccount],
    config: ARAgingConfig,
) -> ARTestResult:
    """T1-AR01: Flag AR accounts with credit (negative) balances."""
    ar_accounts = [a for a in accounts if a.classification == "ar"]
    flagged: list[FlaggedAR] = []

    if config.sign_anomaly_enabled:
        for acct in ar_accounts:
            # AR should have debit (positive) balance; credit = anomaly
            if acct.balance < 0:
                severity = Severity.HIGH if abs(acct.balance) > SIGN_HIGH_AMOUNT else Severity.MEDIUM
                flagged.append(
                    FlaggedAR(
                        entry=_tb_to_entry(acct),
                        test_name="AR Balance Sign Anomalies",
                        test_key="ar_sign_anomalies",
                        test_tier=TestTier.STRUCTURAL,
                        severity=severity,
                        issue=f"AR account has credit balance of {acct.balance:,.2f} — expected debit",
                        details={"balance": acct.balance},
                    )
                )

    total = len(ar_accounts)
    return ARTestResult(
        test_name="AR Balance Sign Anomalies",
        test_key="ar_sign_anomalies",
        test_tier=TestTier.STRUCTURAL,
        entries_flagged=len(flagged),
        total_entries=total,
        flag_rate=len(flagged) / total if total > 0 else 0.0,
        severity=max((f.severity for f in flagged), default=Severity.LOW, key=lambda s: SEVERITY_WEIGHTS[s]),
        description="AR accounts with credit balances indicating potential misclassification, overpayment, or contra-AR entries",
        flagged_entries=flagged,
    )


def test_ar_sl_negative_invoice(
    sl_entries: list[ARSubledgerEntry],
    config: ARAgingConfig,
) -> ARTestResult:
    """AR-01b: Flag sub-ledger invoices with negative ``amount``.

    Complement to ``test_ar_sign_anomalies``, which
    checks the **TB-level** AR account for a credit balance. A negative
    invoice amount in the sub-ledger is a different assertion — the TB
    may still be balanced (if offsets exist), but the individual invoice
    is a credit-memo / reversal / data-entry error that the TB-level
    test cannot see.

    Why split rather than widen AR-01:
      * TB-level sign anomaly = asset account with credit balance (a
        misclassification / overpayment pattern).
      * SL-level negative invoice = individual invoice with negative
        amount (a credit-memo or reversal that wasn't reconciled).

    Two separate auditor-facing assertions; a memo with one finding
    combining both would muddy the auditor's follow-up.
    """
    flagged: list[FlaggedAR] = []

    if config.sign_anomaly_enabled:
        for entry in sl_entries:
            # Credit-memo invoices are conventionally flagged in SL with
            # a negative ``amount``. Auditor needs visibility: was this
            # an approved credit memo, or a data-entry error?
            if entry.amount < 0:
                severity = Severity.HIGH if abs(entry.amount) > SIGN_HIGH_AMOUNT else Severity.MEDIUM
                flagged.append(
                    FlaggedAR(
                        # The response's entry shape, like every other sub-ledger test (the raw row failed
                        # response validation).
                        entry=_sl_to_entry(entry),
                        test_name="AR Sub-ledger Negative Invoice",
                        test_key="ar_sl_negative_invoice",
                        test_tier=TestTier.STRUCTURAL,
                        severity=severity,
                        issue=(
                            f"Sub-ledger invoice has negative amount "
                            f"{entry.amount:,.2f} — credit memo or data-entry "
                            "error requiring auditor confirmation."
                        ),
                        details={"amount": entry.amount},
                    )
                )

    total = len(sl_entries)
    return ARTestResult(
        test_name="AR Sub-ledger Negative Invoice",
        test_key="ar_sl_negative_invoice",
        test_tier=TestTier.STRUCTURAL,
        entries_flagged=len(flagged),
        total_entries=total,
        flag_rate=len(flagged) / total if total > 0 else 0.0,
        severity=max(
            (f.severity for f in flagged),
            default=Severity.LOW,
            key=lambda s: SEVERITY_WEIGHTS[s],
        ),
        description=(
            "Sub-ledger invoices with negative amounts — credit memos or "
            "reversal entries that the TB-level AR sign check cannot see."
        ),
        flagged_entries=flagged,
    )


def test_missing_allowance(
    accounts: list[TBAccount],
    config: ARAgingConfig,
) -> ARTestResult:
    """T1-AR02: Check if an Allowance for Doubtful Accounts exists."""
    ar_accounts = [a for a in accounts if a.classification == "ar"]
    allowance_accounts = [a for a in accounts if a.classification == "allowance"]
    flagged: list[FlaggedAR] = []

    if config.missing_allowance_enabled and ar_accounts and not allowance_accounts:
        # Flag the largest AR account as the representative flag
        largest_ar = max(ar_accounts, key=lambda a: abs(a.balance))
        flagged.append(
            FlaggedAR(
                entry=_tb_to_entry(largest_ar),
                test_name="Missing Contra-Account",
                test_key="missing_allowance",
                test_tier=TestTier.STRUCTURAL,
                severity=Severity.HIGH,
                issue=(
                    "No Allowance for Doubtful Accounts detected in trial balance — IFRS 9/ASC 326 require "
                    "expected credit losses to be recognised; confirm how they are recorded"
                ),
                confidence=0.90,
                details={"total_ar": sum(a.balance for a in ar_accounts)},
            )
        )

    total = len(ar_accounts)
    return ARTestResult(
        test_name="Missing Contra-Account",
        test_key="missing_allowance",
        test_tier=TestTier.STRUCTURAL,
        entries_flagged=len(flagged),
        total_entries=total,
        flag_rate=1.0 if flagged else 0.0,
        severity=Severity.HIGH if flagged else Severity.LOW,
        description="Check for existence of Allowance for Doubtful Accounts (contra-AR account)",
        flagged_entries=flagged,
    )


def test_negative_aging(
    sl_entries: list[ARSubledgerEntry],
    config: ARAgingConfig,
) -> ARTestResult:
    """T1-AR03: Flag sub-ledger entries with negative aging days (date logic errors).

    Negative days past due on an invoice with a due date is an
    invoice not yet due — normal, and every open sub-ledger has them. Only a
    negative age with no due date behind it (supplied directly, or measured
    from an invoice dated after the as-of date) is a date error.
    """
    flagged: list[FlaggedAR] = []

    if config.negative_aging_enabled:
        for e in sl_entries:
            if e.aging_days is not None and e.aging_days < 0 and not e.due_date:
                flagged.append(
                    FlaggedAR(
                        entry=_sl_to_entry(e),
                        test_name="Negative Aging Buckets",
                        test_key="negative_aging",
                        test_tier=TestTier.STRUCTURAL,
                        severity=Severity.MEDIUM,
                        issue=f"Aging days is negative ({e.aging_days}) — due date is in the future or date logic error",
                        details={"aging_days": e.aging_days, "due_date": e.due_date},
                    )
                )

    total = len(sl_entries)
    return ARTestResult(
        test_name="Negative Aging Buckets",
        test_key="negative_aging",
        test_tier=TestTier.STRUCTURAL,
        entries_flagged=len(flagged),
        total_entries=total,
        flag_rate=len(flagged) / total if total > 0 else 0.0,
        severity=max((f.severity for f in flagged), default=Severity.LOW, key=lambda s: SEVERITY_WEIGHTS[s]),
        description="Sub-ledger entries with negative aging days indicating date logic errors",
        flagged_entries=flagged,
    )


def test_unreconciled_detail(
    accounts: list[TBAccount],
    sl_entries: list[ARSubledgerEntry],
    config: ARAgingConfig,
) -> ARTestResult:
    """T1-AR04: Check if sub-ledger total matches TB AR balance."""
    ar_accounts = [a for a in accounts if a.classification == "ar"]
    tb_ar_total = sum((a.balance for a in ar_accounts), Decimal("0"))
    sl_total = sum((e.amount for e in sl_entries), Decimal("0"))
    flagged: list[FlaggedAR] = []

    difference = abs(tb_ar_total - sl_total)
    threshold = max(
        abs(tb_ar_total) * Decimal(str(config.reconciliation_threshold_pct)),
        Decimal(str(config.reconciliation_threshold_abs)),
    )

    if difference > threshold and tb_ar_total != 0:
        severity = Severity.HIGH if difference > abs(tb_ar_total) * RECONCILIATION_HIGH_SHARE else Severity.MEDIUM
        # Flag the difference as a conceptual entry
        flagged.append(
            FlaggedAR(
                entry=AREntry(
                    account_name="Reconciliation Difference",
                    amount=Decimal(tb_ar_total - sl_total),
                    entry_source="reconciliation",
                ),
                test_name="Unreconciled AR Detail",
                test_key="unreconciled_detail",
                test_tier=TestTier.STRUCTURAL,
                severity=severity,
                issue=f"Sub-ledger total ({sl_total:,.2f}) differs from TB AR balance ({tb_ar_total:,.2f}) by {difference:,.2f}",
                details={"tb_ar_total": tb_ar_total, "sl_total": sl_total, "difference": difference},
            )
        )

    total = len(ar_accounts) + len(sl_entries)
    return ARTestResult(
        test_name="Unreconciled AR Detail",
        test_key="unreconciled_detail",
        test_tier=TestTier.STRUCTURAL,
        entries_flagged=len(flagged),
        total_entries=total,
        flag_rate=1.0 if flagged else 0.0,
        severity=Severity.HIGH
        if flagged and flagged[0].severity == Severity.HIGH
        else (Severity.MEDIUM if flagged else Severity.LOW),
        description="Reconciliation of sub-ledger detail to TB AR balance",
        flagged_entries=flagged,
    )


# =============================================================================
# TEST BATTERY — TIER 2: STATISTICAL
# =============================================================================


# How many of a group's largest items four tests flag as
# representative of the group (unchanged; named so the outputs can say so).
BUCKET_TOP_N = 5
PAST_DUE_TOP_N = 10
CUSTOMER_TOP_N = 3
CREDIT_LIMIT_TOP_N = 3


def test_bucket_concentration(
    sl_entries: list[ARSubledgerEntry],
    config: ARAgingConfig,
) -> ARTestResult:
    """T2-AR05: Flag when >60% of AR is concentrated in a single aging bucket."""
    flagged: list[FlaggedAR] = []
    representative: list[dict[str, Any]] = []
    total_ar = sum(e.amount for e in sl_entries)

    if total_ar <= 0:
        return ARTestResult(
            test_name="Aging Bucket Concentration",
            test_key="bucket_concentration",
            test_tier=TestTier.STATISTICAL,
            entries_flagged=0,
            total_entries=len(sl_entries),
            flag_rate=0.0,
            severity=Severity.LOW,
            description="Concentration of AR balance across aging buckets",
        )

    # Group by bucket
    bucket_totals: dict[str, Decimal] = {}
    bucket_entries: dict[str, list[ARSubledgerEntry]] = {}
    for e in sl_entries:
        bucket = _entry_bucket(e)
        bucket_totals[bucket] = bucket_totals.get(bucket, Decimal("0")) + e.amount
        bucket_entries.setdefault(bucket, []).append(e)

    for bucket, amount in bucket_totals.items():
        pct = amount / total_ar
        if pct > config.bucket_concentration_threshold:
            # Concentration in old buckets is worse
            is_old = bucket in AGED_BUCKETS
            severity = Severity.HIGH if is_old else Severity.MEDIUM

            # Flag representative entries from this bucket (top 5 by amount)
            top_entries = sorted(bucket_entries[bucket], key=lambda x: abs(x.amount), reverse=True)[:BUCKET_TOP_N]
            group = representative_group(
                shown=len(top_entries),
                of=len(bucket_entries[bucket]),
                unit="sub-ledger items",
                group=f"in aging bucket '{bucket}'",
            )
            if group is not None:
                representative.append(group)
            for entry in top_entries:
                flagged.append(
                    FlaggedAR(
                        entry=_sl_to_entry(entry),
                        test_name="Aging Bucket Concentration",
                        test_key="bucket_concentration",
                        test_tier=TestTier.STATISTICAL,
                        severity=severity,
                        issue=f"Bucket '{bucket}' holds {pct:.1%} of total AR ({amount:,.2f} of {total_ar:,.2f})",
                        details={"bucket": bucket, "bucket_pct": round(pct, 4), "bucket_total": amount},
                    )
                )

    total = len(sl_entries)
    return ARTestResult(
        test_name="Aging Bucket Concentration",
        test_key="bucket_concentration",
        test_tier=TestTier.STATISTICAL,
        entries_flagged=len(flagged),
        total_entries=total,
        flag_rate=len(flagged) / total if total > 0 else 0.0,
        severity=max((f.severity for f in flagged), default=Severity.LOW, key=lambda s: SEVERITY_WEIGHTS[s]),
        description="Concentration of AR balance across aging buckets",
        flagged_entries=flagged,
        representative=representative or None,
    )


def test_past_due_concentration(
    sl_entries: list[ARSubledgerEntry],
    config: ARAgingConfig,
) -> ARTestResult:
    """T2-AR06: Flag when >25% of AR is past due (>30 days)."""
    flagged: list[FlaggedAR] = []
    representative: list[dict[str, Any]] = []
    total_ar = sum(e.amount for e in sl_entries)

    if total_ar <= 0:
        return ARTestResult(
            test_name="Past-Due Concentration",
            test_key="past_due_concentration",
            test_tier=TestTier.STATISTICAL,
            entries_flagged=0,
            total_entries=len(sl_entries),
            flag_rate=0.0,
            severity=Severity.LOW,
            description="Concentration of AR balance in past-due categories",
        )

    # Age since invoice is not delinquency: an invoice on net-90 terms aged 59
    # days from its invoice date is not past due.
    past_due = [
        e
        for e in sl_entries
        if e.aging_days is not None and e.aging_days > config.past_due_days and not e.aged_from_invoice_date
    ]
    past_due_total = sum(e.amount for e in past_due)
    past_due_pct = past_due_total / total_ar

    if past_due_pct > config.past_due_threshold_pct:
        severity = Severity.HIGH if past_due_pct > config.past_due_high_pct else Severity.MEDIUM

        # Flag top past-due entries
        top_entries = sorted(past_due, key=lambda x: abs(x.amount), reverse=True)[:PAST_DUE_TOP_N]
        group = representative_group(
            shown=len(top_entries),
            of=len(past_due),
            unit="sub-ledger items",
            group=f"past due more than {config.past_due_days} days",
        )
        if group is not None:
            representative.append(group)
        for entry in top_entries:
            flagged.append(
                FlaggedAR(
                    entry=_sl_to_entry(entry),
                    test_name="Past-Due Concentration",
                    test_key="past_due_concentration",
                    test_tier=TestTier.STATISTICAL,
                    severity=severity,
                    issue=f"Past-due {entry.aging_days} days — {past_due_pct:.1%} of AR is past due (>{config.past_due_days} days)",
                    details={"aging_days": entry.aging_days, "past_due_pct": round(past_due_pct, 4)},
                )
            )

    total = len(sl_entries)
    return ARTestResult(
        test_name="Past-Due Concentration",
        test_key="past_due_concentration",
        test_tier=TestTier.STATISTICAL,
        entries_flagged=len(flagged),
        total_entries=total,
        flag_rate=len(flagged) / total if total > 0 else 0.0,
        severity=max((f.severity for f in flagged), default=Severity.LOW, key=lambda s: SEVERITY_WEIGHTS[s]),
        description="Concentration of AR balance in past-due categories",
        flagged_entries=flagged,
        representative=representative or None,
    )


def test_allowance_adequacy(
    accounts: list[TBAccount],
    config: ARAgingConfig,
) -> ARTestResult:
    """T2-AR07: Check if allowance/AR ratio is within reasonable range."""
    ar_accounts = [a for a in accounts if a.classification == "ar"]
    allowance_accounts = [a for a in accounts if a.classification == "allowance"]
    flagged: list[FlaggedAR] = []

    total_ar = sum((a.balance for a in ar_accounts), Decimal("0"))
    # Allowance is typically a credit (negative) balance in TB
    total_allowance = abs(sum((a.balance for a in allowance_accounts), Decimal("0")))

    if total_ar > 0 and allowance_accounts:
        ratio = total_allowance / total_ar

        if ratio < config.allowance_low_pct:
            flagged.append(
                FlaggedAR(
                    entry=AREntry(
                        account_name="Allowance Adequacy",
                        amount=Decimal(total_allowance),
                        entry_source="analysis",
                    ),
                    test_name="Allowance Adequacy Ratio",
                    test_key="allowance_adequacy",
                    test_tier=TestTier.STATISTICAL,
                    severity=Severity.HIGH,
                    issue=f"Allowance/AR ratio is {ratio:.2%} — below {config.allowance_low_pct:.0%} threshold (potential under-provisioning)",
                    details={"ratio": round(ratio, 4), "total_ar": total_ar, "total_allowance": total_allowance},
                )
            )
        elif ratio > config.allowance_high_pct:
            flagged.append(
                FlaggedAR(
                    entry=AREntry(
                        account_name="Allowance Adequacy",
                        amount=Decimal(total_allowance),
                        entry_source="analysis",
                    ),
                    test_name="Allowance Adequacy Ratio",
                    test_key="allowance_adequacy",
                    test_tier=TestTier.STATISTICAL,
                    severity=Severity.MEDIUM,
                    issue=f"Allowance/AR ratio is {ratio:.2%} — above {config.allowance_high_pct:.0%} threshold (potential over-provisioning)",
                    details={"ratio": round(ratio, 4), "total_ar": total_ar, "total_allowance": total_allowance},
                )
            )

    total = len(ar_accounts)
    return ARTestResult(
        test_name="Allowance Adequacy Ratio",
        test_key="allowance_adequacy",
        test_tier=TestTier.STATISTICAL,
        entries_flagged=len(flagged),
        total_entries=total,
        flag_rate=1.0 if flagged else 0.0,
        severity=max((f.severity for f in flagged), default=Severity.LOW, key=lambda s: SEVERITY_WEIGHTS[s]),
        description="Ratio of allowance for doubtful accounts to total AR balance",
        flagged_entries=flagged,
    )


def test_customer_concentration(
    sl_entries: list[ARSubledgerEntry],
    config: ARAgingConfig,
) -> ARTestResult:
    """T2-AR08: Flag when a single customer exceeds 20% of total AR."""
    flagged: list[FlaggedAR] = []
    representative: list[dict[str, Any]] = []

    # Group by customer
    customer_totals: dict[str, Decimal] = {}
    customer_entries: dict[str, list[ARSubledgerEntry]] = {}
    for e in sl_entries:
        key = e.customer_name or e.customer_id or "Unknown"
        customer_totals[key] = customer_totals.get(key, Decimal("0")) + e.amount
        customer_entries.setdefault(key, []).append(e)

    # The base is what customers owe — customers in credit are not
    # receivables. Netting a $4,000 credit balance into the total would make four
    # $2,500 customers look like 41.7% each (HIGH) instead of 25%.
    total_ar = sum((v for v in customer_totals.values() if v > 0), Decimal("0"))

    if total_ar <= 0:
        return ARTestResult(
            test_name="Customer Concentration",
            test_key="customer_concentration",
            test_tier=TestTier.STATISTICAL,
            entries_flagged=0,
            total_entries=len(sl_entries),
            flag_rate=0.0,
            severity=Severity.LOW,
            description="Concentration of AR balance by customer",
        )

    for customer, amount in customer_totals.items():
        pct = amount / total_ar
        if pct > config.customer_concentration_threshold:
            severity = Severity.HIGH if pct > config.customer_concentration_high else Severity.MEDIUM

            # Flag representative entries
            top = sorted(customer_entries[customer], key=lambda x: abs(x.amount), reverse=True)[:CUSTOMER_TOP_N]
            group = representative_group(
                shown=len(top),
                of=len(customer_entries[customer]),
                unit="sub-ledger items",
                group=f"for customer '{customer}'",
            )
            if group is not None:
                representative.append(group)
            for entry in top:
                flagged.append(
                    FlaggedAR(
                        entry=_sl_to_entry(entry),
                        test_name="Customer Concentration",
                        test_key="customer_concentration",
                        test_tier=TestTier.STATISTICAL,
                        severity=severity,
                        issue=f"Customer '{customer}' holds {pct:.1%} of total AR ({amount:,.2f} of {total_ar:,.2f})",
                        details={"customer": customer, "customer_pct": round(pct, 4), "customer_total": amount},
                    )
                )

    total = len(sl_entries)
    return ARTestResult(
        test_name="Customer Concentration",
        test_key="customer_concentration",
        test_tier=TestTier.STATISTICAL,
        entries_flagged=len(flagged),
        total_entries=total,
        flag_rate=len(flagged) / total if total > 0 else 0.0,
        severity=max((f.severity for f in flagged), default=Severity.LOW, key=lambda s: SEVERITY_WEIGHTS[s]),
        description="Concentration of AR balance by customer",
        flagged_entries=flagged,
        representative=representative or None,
    )


def test_dso_trend(
    accounts: list[TBAccount],
    config: ARAgingConfig,
) -> ARTestResult:
    """T2-AR09: Check DSO trend variance against prior period."""
    ar_accounts = [a for a in accounts if a.classification == "ar"]
    revenue_accounts = [a for a in accounts if a.classification == "revenue"]
    flagged: list[FlaggedAR] = []

    total_ar = sum((a.balance for a in ar_accounts), Decimal("0"))
    # Revenue is typically credit (negative) in TB
    total_revenue = abs(sum((a.balance for a in revenue_accounts), Decimal("0")))

    current_dso: Decimal | None = None
    if total_revenue > 0:
        current_dso = (total_ar / total_revenue) * config.days_in_period

    if current_dso is not None and config.prior_period_dso is not None and config.prior_period_dso > 0:
        change = (current_dso - Decimal(str(config.prior_period_dso))) / Decimal(str(config.prior_period_dso))

        if abs(change) > Decimal(str(config.dso_variance_threshold)):
            severity = Severity.HIGH if abs(change) > Decimal(str(config.dso_high_threshold)) else Severity.MEDIUM
            direction = "increased" if change > 0 else "decreased"

            flagged.append(
                FlaggedAR(
                    entry=AREntry(
                        account_name="DSO Trend Analysis",
                        amount=Decimal(total_ar),
                        entry_source="analysis",
                    ),
                    test_name="DSO Trend Variance",
                    test_key="dso_trend",
                    test_tier=TestTier.STATISTICAL,
                    severity=severity,
                    issue=f"DSO {direction} {abs(change):.1%}: current {current_dso:.1f} days vs prior {config.prior_period_dso:.1f} days",
                    details={
                        "current_dso": round(current_dso, 1),
                        "prior_dso": config.prior_period_dso,
                        "change_pct": round(change, 4),
                        "total_ar": total_ar,
                        "total_revenue": total_revenue,
                    },
                )
            )

    total = len(ar_accounts)
    return ARTestResult(
        test_name="DSO Trend Variance",
        test_key="dso_trend",
        test_tier=TestTier.STATISTICAL,
        entries_flagged=len(flagged),
        total_entries=total,
        flag_rate=1.0 if flagged else 0.0,
        severity=max((f.severity for f in flagged), default=Severity.LOW, key=lambda s: SEVERITY_WEIGHTS[s]),
        description="Days Sales Outstanding trend analysis vs prior period",
        flagged_entries=flagged,
        skipped=config.prior_period_dso is None,
        skip_reason="No prior period DSO provided" if config.prior_period_dso is None else None,
    )


# =============================================================================
# TEST BATTERY — TIER 3: ADVANCED
# =============================================================================


def test_rollforward_reconciliation(
    accounts: list[TBAccount],
    sl_entries: list[ARSubledgerEntry],
    config: ARAgingConfig,
) -> ARTestResult:
    """T3-AR10: Validate AR roll-forward (beginning + sales - collections ≈ ending)."""
    ar_accounts = [a for a in accounts if a.classification == "ar"]
    revenue_accounts = [a for a in accounts if a.classification == "revenue"]
    flagged: list[FlaggedAR] = []

    ending_ar = sum((a.balance for a in ar_accounts), Decimal("0"))
    total_revenue = abs(sum((a.balance for a in revenue_accounts), Decimal("0")))

    if config.beginning_ar_balance is not None and config.collections_total is not None:
        expected_ending = (
            Decimal(str(config.beginning_ar_balance)) + total_revenue - Decimal(str(config.collections_total))
        )
        difference = abs(ending_ar - expected_ending)
        threshold = max(abs(ending_ar) * Decimal(str(config.rollforward_threshold_pct)), ROLLFORWARD_MIN_DIFFERENCE)

        if difference > threshold:
            severity = Severity.HIGH if difference > abs(ending_ar) * ROLLFORWARD_HIGH_SHARE else Severity.MEDIUM
            flagged.append(
                FlaggedAR(
                    entry=AREntry(
                        account_name="Roll-Forward Reconciliation",
                        amount=Decimal(difference),
                        entry_source="analysis",
                    ),
                    test_name="Roll-Forward Reconciliation",
                    test_key="rollforward_reconciliation",
                    test_tier=TestTier.ADVANCED,
                    severity=severity,
                    issue=(
                        f"Roll-forward difference: {difference:,.2f}. "
                        f"Beginning ({config.beginning_ar_balance:,.2f}) + Revenue ({total_revenue:,.2f}) "
                        f"- Collections ({config.collections_total:,.2f}) = {expected_ending:,.2f} "
                        f"vs Ending AR ({ending_ar:,.2f})"
                    ),
                    details={
                        "beginning_ar": config.beginning_ar_balance,
                        "revenue": total_revenue,
                        "collections": config.collections_total,
                        "expected_ending": expected_ending,
                        "actual_ending": ending_ar,
                        "difference": difference,
                    },
                )
            )

    skipped = config.beginning_ar_balance is None or config.collections_total is None
    total = len(ar_accounts)
    return ARTestResult(
        test_name="Roll-Forward Reconciliation",
        test_key="rollforward_reconciliation",
        test_tier=TestTier.ADVANCED,
        entries_flagged=len(flagged),
        total_entries=total,
        flag_rate=1.0 if flagged else 0.0,
        severity=max((f.severity for f in flagged), default=Severity.LOW, key=lambda s: SEVERITY_WEIGHTS[s]),
        description="AR roll-forward: beginning balance + sales - collections = ending balance",
        flagged_entries=flagged,
        skipped=skipped,
        skip_reason="Beginning AR balance or collections total not provided" if skipped else None,
    )


def test_credit_limit_breaches(
    sl_entries: list[ARSubledgerEntry],
    config: ARAgingConfig,
) -> ARTestResult:
    """T3-AR11: Flag customers whose total AR exceeds their credit limit."""
    flagged: list[FlaggedAR] = []
    representative: list[dict[str, Any]] = []

    if not config.credit_limit_enabled:
        return ARTestResult(
            test_name="Credit Limit Breaches",
            test_key="credit_limit_breaches",
            test_tier=TestTier.ADVANCED,
            entries_flagged=0,
            total_entries=len(sl_entries),
            flag_rate=0.0,
            severity=Severity.LOW,
            description="Customer AR balances exceeding approved credit limits",
            skipped=True,
            skip_reason="Credit limit testing disabled",
        )

    # Group by customer and check limits
    customer_totals: dict[str, Decimal] = {}
    customer_limits: dict[str, Decimal] = {}
    customer_entries: dict[str, list[ARSubledgerEntry]] = {}

    for e in sl_entries:
        key = e.customer_name or e.customer_id or "Unknown"
        customer_totals[key] = customer_totals.get(key, Decimal("0")) + e.amount
        customer_entries.setdefault(key, []).append(e)
        if e.credit_limit is not None:
            customer_limits[key] = e.credit_limit

    if not customer_limits:
        return ARTestResult(
            test_name="Credit Limit Breaches",
            test_key="credit_limit_breaches",
            test_tier=TestTier.ADVANCED,
            entries_flagged=0,
            total_entries=len(sl_entries),
            flag_rate=0.0,
            severity=Severity.LOW,
            description="Customer AR balances exceeding approved credit limits",
            skipped=True,
            skip_reason="No credit limit data in sub-ledger",
        )

    for customer, total in customer_totals.items():
        limit = customer_limits.get(customer)
        if limit is None or limit <= 0:
            continue
        if total > limit:
            ratio = total / limit
            severity = Severity.HIGH if ratio > config.credit_limit_high_pct else Severity.MEDIUM

            top = sorted(customer_entries[customer], key=lambda x: abs(x.amount), reverse=True)[:CREDIT_LIMIT_TOP_N]
            group = representative_group(
                shown=len(top),
                of=len(customer_entries[customer]),
                unit="sub-ledger items",
                group=f"for customer '{customer}'",
            )
            if group is not None:
                representative.append(group)
            for entry in top:
                flagged.append(
                    FlaggedAR(
                        entry=_sl_to_entry(entry),
                        test_name="Credit Limit Breaches",
                        test_key="credit_limit_breaches",
                        test_tier=TestTier.ADVANCED,
                        severity=severity,
                        issue=f"Customer '{customer}' AR ({total:,.2f}) exceeds credit limit ({limit:,.2f}) — {ratio:.0%} utilized",
                        details={
                            "customer": customer,
                            "total_ar": total,
                            "credit_limit": limit,
                            "utilization": round(ratio, 2),
                        },
                    )
                )

    total_sl = len(sl_entries)
    return ARTestResult(
        test_name="Credit Limit Breaches",
        test_key="credit_limit_breaches",
        test_tier=TestTier.ADVANCED,
        entries_flagged=len(flagged),
        total_entries=total_sl,
        flag_rate=len(flagged) / total_sl if total_sl > 0 else 0.0,
        severity=max((f.severity for f in flagged), default=Severity.LOW, key=lambda s: SEVERITY_WEIGHTS[s]),
        description="Customer AR balances exceeding approved credit limits",
        flagged_entries=flagged,
        representative=representative or None,
    )


# =============================================================================
# SKIPPED TEST RESULT FACTORY
# =============================================================================


def _skipped_result(
    test_name: str,
    test_key: str,
    test_tier: TestTier,
    description: str,
    reason: str,
) -> ARTestResult:
    """Create a skipped test result when sub-ledger is not provided."""
    return ARTestResult(
        test_name=test_name,
        test_key=test_key,
        test_tier=test_tier,
        entries_flagged=0,
        total_entries=0,
        flag_rate=0.0,
        severity=Severity.LOW,
        description=description,
        skipped=True,
        skip_reason=reason,
    )


# =============================================================================
# TEST BATTERY ORCHESTRATOR
# =============================================================================


@with_parse_memo
def run_ar_test_battery(
    accounts: list[TBAccount],
    sl_entries: list[ARSubledgerEntry],
    config: ARAgingConfig,
    has_subledger: bool,
) -> list[ARTestResult]:
    """Run the AR aging battery (one result slot per test in tools_registry.py)."""
    results: list[ARTestResult] = []

    # T1 — Structural (always run AR01, AR02; sub-ledger for AR03, AR04)
    results.append(test_ar_sign_anomalies(accounts, config))
    results.append(test_missing_allowance(accounts, config))

    if has_subledger:
        # Sub-ledger negative invoices (distinct assertion from AR-01 TB-level sign). Only runs when
        # sub-ledger present; the TB-level check above runs regardless.
        results.append(test_ar_sl_negative_invoice(sl_entries, config))
        results.append(test_negative_aging(sl_entries, config))
        results.append(test_unreconciled_detail(accounts, sl_entries, config))
    else:
        # Keep the test-slot count stable across has_subledger branches.
        # Downstream consumers (dashboards, CSV exports) assume one slot
        # per test, so each sub-ledger-dependent test emits a skipped
        # result when the sub-ledger is absent.
        results.append(
            _skipped_result(
                "AR Sub-ledger Negative Invoice",
                "ar_sl_negative_invoice",
                TestTier.STRUCTURAL,
                "Sub-ledger invoices with negative amounts",
                "Requires sub-ledger file",
            )
        )
        results.append(
            _skipped_result(
                "Negative Aging Buckets",
                "negative_aging",
                TestTier.STRUCTURAL,
                "Sub-ledger entries with negative aging days",
                "Requires sub-ledger file",
            )
        )
        results.append(
            _skipped_result(
                "Unreconciled AR Detail",
                "unreconciled_detail",
                TestTier.STRUCTURAL,
                "Reconciliation of sub-ledger to TB",
                "Requires sub-ledger file",
            )
        )

    # T2 — Statistical (AR05, AR06, AR08 need sub-ledger; AR07, AR09 are TB-only)
    if has_subledger:
        results.append(test_bucket_concentration(sl_entries, config))
        results.append(test_past_due_concentration(sl_entries, config))
    else:
        results.append(
            _skipped_result(
                "Aging Bucket Concentration",
                "bucket_concentration",
                TestTier.STATISTICAL,
                "Concentration of AR balance across aging buckets",
                "Requires sub-ledger file",
            )
        )
        results.append(
            _skipped_result(
                "Past-Due Concentration",
                "past_due_concentration",
                TestTier.STATISTICAL,
                "Concentration of AR balance in past-due categories",
                "Requires sub-ledger file",
            )
        )

    results.append(test_allowance_adequacy(accounts, config))

    if has_subledger:
        results.append(test_customer_concentration(sl_entries, config))
    else:
        results.append(
            _skipped_result(
                "Customer Concentration",
                "customer_concentration",
                TestTier.STATISTICAL,
                "Concentration of AR balance by customer",
                "Requires sub-ledger file",
            )
        )

    results.append(test_dso_trend(accounts, config))

    # T3 — Advanced (AR10, AR11 need sub-ledger)
    if has_subledger:
        results.append(test_rollforward_reconciliation(accounts, sl_entries, config))
        results.append(test_credit_limit_breaches(sl_entries, config))
    else:
        results.append(
            _skipped_result(
                "Roll-Forward Reconciliation",
                "rollforward_reconciliation",
                TestTier.ADVANCED,
                "AR roll-forward reconciliation",
                "Requires sub-ledger file",
            )
        )
        results.append(
            _skipped_result(
                "Credit Limit Breaches",
                "credit_limit_breaches",
                TestTier.ADVANCED,
                "Customer credit limit breach detection",
                "Requires sub-ledger file",
            )
        )

    return results


# =============================================================================
# AR SUMMARY
# =============================================================================


def build_ar_summary(
    accounts: list[TBAccount],
    sl_entries: list[ARSubledgerEntry],
    has_subledger: bool,
) -> dict:
    """Build a summary of the AR data for the response."""
    ar_accounts = [a for a in accounts if a.classification == "ar"]
    allowance_accounts = [a for a in accounts if a.classification == "allowance"]
    revenue_accounts = [a for a in accounts if a.classification == "revenue"]

    total_ar = sum((a.balance for a in ar_accounts), Decimal("0"))
    total_allowance = abs(sum((a.balance for a in allowance_accounts), Decimal("0")))
    total_revenue = abs(sum((a.balance for a in revenue_accounts), Decimal("0")))

    summary: dict = {
        "total_ar_balance": round(total_ar, 2),
        "ar_account_count": len(ar_accounts),
        "total_allowance": round(total_allowance, 2),
        "allowance_account_count": len(allowance_accounts),
        "total_revenue": round(total_revenue, 2),
        "has_subledger": has_subledger,
    }

    if total_revenue > 0:
        summary["dso"] = round((total_ar / total_revenue) * 365, 1)

    if total_ar > 0 and total_allowance > 0:
        summary["allowance_ratio"] = round(total_allowance / total_ar, 4)

    if has_subledger and sl_entries:
        summary["subledger_entry_count"] = len(sl_entries)
        summary["subledger_total"] = round(sum(e.amount for e in sl_entries), 2)

        # Aging distribution
        bucket_dist: dict[str, Decimal] = {}
        for e in sl_entries:
            bucket = _entry_bucket(e)
            bucket_dist[bucket] = bucket_dist.get(bucket, Decimal("0")) + e.amount
        summary["aging_distribution"] = {k: round(v, 2) for k, v in sorted(bucket_dist.items())}

        # Customer count
        customers = set()
        for e in sl_entries:
            key = e.customer_name or e.customer_id
            if key:
                customers.add(key)
        summary["unique_customers"] = len(customers)

    return summary


# =============================================================================
# COMPOSITE SCORING
# =============================================================================

# score_to_risk_tier is imported from shared.testing_enums


def calculate_ar_composite_score(
    test_results: list[ARTestResult],
    has_subledger: bool,
) -> ARCompositeScore:
    """Calculate composite score from test results.

    AR-specific: pre-filters skipped tests, uses multi_flag_threshold=2,
    computes total_entries from active results sum. Delegates core scoring
    to shared test aggregator.
    """
    active_results = [r for r in test_results if not r.skipped]
    skipped_count = sum(1 for r in test_results if r.skipped)

    if not active_results:
        return ARCompositeScore(
            score=0.0,
            risk_tier=RiskTier.LOW,
            tests_run=0,
            tests_skipped=len(test_results),
            total_flagged=0,
            has_subledger=has_subledger,
        )

    total_entries = max(sum(tr.total_entries for tr in active_results), 1)

    result = _shared_calc_cs(
        active_results,
        total_entries,
        multi_flag_threshold=MULTI_FLAG_MIN_FLAGS,
        row_accessor=lambda fe: fe.entry.row_number if fe.entry.row_number > 0 else id(fe),
        entity_label="items",
    )

    # AR uses different top_findings format: sorted by entries_flagged, "{name}: N flagged"
    top_findings: list[str] = []
    top_flags: list[dict] = []
    for tr in sorted(active_results, key=lambda r: r.entries_flagged, reverse=True):
        if tr.entries_flagged > 0 and len(top_findings) < 5:
            top_findings.append(f"{tr.test_name}: {tr.entries_flagged} flagged")
            top_flags.append({"tool": "ar_aging", "test_key": tr.test_key, "text": top_findings[-1]})

    return ARCompositeScore(
        score=result.score,
        risk_tier=result.risk_tier,
        tests_run=len(active_results),
        tests_skipped=skipped_count,
        total_flagged=result.total_flagged,
        flags_by_severity=result.flags_by_severity,
        top_findings=top_findings,
        top_flags=top_flags,
        has_subledger=has_subledger,
        score_basis=result.score_basis,
    )


# =============================================================================
# MAIN ENTRY POINT
# =============================================================================


@with_parse_memo
def run_ar_aging(
    tb_rows: list[dict],
    tb_columns: list[str],
    sl_rows: Optional[list[dict]] = None,
    sl_columns: Optional[list[str]] = None,
    config: Optional[ARAgingConfig] = None,
    tb_column_mapping: Optional[dict] = None,
    sl_column_mapping: Optional[dict] = None,
) -> ARAgingResult:
    """Run the complete AR aging analysis pipeline.

    Args:
        tb_rows: Trial balance data rows (required).
        tb_columns: TB column names.
        sl_rows: Sub-ledger data rows (optional).
        sl_columns: Sub-ledger column names.
        config: Test configuration overrides.
        tb_column_mapping: Manual TB column mapping.
        sl_column_mapping: Manual sub-ledger column mapping.

    Returns:
        ARAgingResult with composite score, test results, and data quality.
    """
    if config is None:
        config = ARAgingConfig()

    # 1. Detect TB columns
    tb_detection = detect_tb_columns(tb_columns)
    if tb_column_mapping:
        for attr in ("account_name_column", "account_number_column", "balance_column", "debit_column", "credit_column"):
            if attr in tb_column_mapping:
                setattr(tb_detection, attr, tb_column_mapping[attr])
        tb_detection.overall_confidence = 1.0

    # 2. Parse and classify TB accounts
    notes = apply_reading_rules(tb_rows, tb_detection, "Trial balance")
    accounts = parse_tb_accounts(tb_rows, tb_detection)

    # 3. Parse sub-ledger (if provided)
    has_subledger = sl_rows is not None and len(sl_rows) > 0
    sl_detection = None
    sl_entries: list[ARSubledgerEntry] = []

    if has_subledger:
        sl_detection = detect_sl_columns(sl_columns or [])
        if sl_column_mapping:
            for attr in (
                "customer_name_column",
                "customer_id_column",
                "invoice_number_column",
                "invoice_date_column",
                "due_date_column",
                "amount_column",
                "aging_days_column",
                "aging_bucket_column",
                "credit_limit_column",
            ):
                if attr in sl_column_mapping:
                    setattr(sl_detection, attr, sl_column_mapping[attr])
            sl_detection.overall_confidence = 1.0

        notes += apply_reading_rules(sl_rows or [], sl_detection, "Sub-ledger")
        sl_entries = parse_sl_entries(sl_rows or [], sl_detection, config.as_of_date)

    # 4. Assess data quality
    data_quality = assess_data_quality(accounts, sl_entries, has_subledger)
    data_quality.detected_issues = [*notes, *data_quality.detected_issues]

    # 5. Run test battery
    test_results = run_ar_test_battery(accounts, sl_entries, config, has_subledger)

    # 6. Build AR summary
    ar_summary = build_ar_summary(accounts, sl_entries, has_subledger)

    # 7. Compute aging schedule (requires sub-ledger)
    aging_schedule = compute_aging_schedule(sl_entries) if has_subledger and sl_entries else None

    # 8. Calculate composite score
    composite = calculate_ar_composite_score(test_results, has_subledger)

    from shared.methodology_specs import SPECS  # the specs read the engines' constants

    return ARAgingResult(
        composite_score=composite,
        test_results=test_results,
        data_quality=data_quality,
        tb_column_detection=tb_detection,
        sl_column_detection=sl_detection,
        ar_summary=ar_summary,
        aging_schedule=aging_schedule,
        methodology=build_methodology_record(SPECS["ar_aging"], config, test_results),
    )


# =============================================================================
# Anomaly-framework contract registration
# =============================================================================
from shared.engine_contract import DetectionPreconditions, EngineInputContract

ENGINE_CONTRACT = EngineInputContract(
    tool="ar_aging",
    required_columns=frozenset({"Account", "Debit", "Credit"}),
    optional_columns=frozenset(
        {"Account Name", "Customer ID", "Customer Name", "Invoice Number", "Amount", "Invoice Date"}
    ),
    entry_point="ar_aging_engine.run_ar_aging",
    detection_targets={
        "ar_sl_negative_invoice": DetectionPreconditions(
            requires_columns=frozenset({"Amount"}),
            scope="sub_ledger",
            description=(
                "Sprint 702: AR-01b — sub-ledger invoice with amount < 0. "
                "Distinct from AR-01 (TB credit balance on asset account)."
            ),
            emits_fields=frozenset({"entries_flagged", "flagged_entries"}),
        ),
    },
)
