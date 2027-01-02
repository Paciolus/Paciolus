"""
Journal Entry Testing Engine

Provides automated journal entry testing for general ledger data.
Parses GL files (CSV/Excel), detects columns, runs structural and
statistical tests, scores data quality, and detects multi-currency entries.

Scope:
- GL column detection, dual-date, JETestingConfig, data quality, multi-currency
- Tier 1 structural tests (T1-T5): Unbalanced, Missing, Duplicate, Round, Unusual

- T6: Benford's Law first-digit analysis with pre-check validation
- T7: Weekend/Holiday posting detection with amount weighting
- T8: Month-end clustering detection
- Scoring calibration fixtures for LOW/MODERATE/HIGH profiles

- Tier 2 tests (T9-T13): Single-User Volume, After-Hours, Numbering Gaps,
  Backdated Entries, Suspicious Keywords
- Configurable thresholds with Conservative/Standard/Permissive presets

- Tier 3 tests (T14-T18): Reciprocal Entries, Just-Below-Threshold,
  Account Frequency Anomaly, Description Length Anomaly, Unusual Account Combos
- Stratified sampling from a cryptographically random seed
- Preview strata + execute sampling; a recorded seed repeats its selection

- T19: Holiday Posting Detection (US federal holidays, 5 U.S.C. 6103; Paciolus convention)

ZERO-STORAGE COMPLIANCE:
- All GL files processed in-memory only
- Test results are ephemeral (computed on demand)
- No raw journal entry data is stored

PCAOB / ISA References:
- PCAOB AS 2315: Audit Sampling
- ISA 330: The Auditor's Responses to the Assessed Risks
- ISA 240: The Auditor's Responsibilities Relating to Fraud
- ISA 520: Analytical Procedures (Benford's Law as analytical procedure)
"""

import hashlib
import re
import secrets
import statistics
from bisect import bisect_left, bisect_right
from calendar import monthrange
from collections import Counter
from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import Decimal
from itertools import chain
from typing import Any, Optional

from engine_framework import AuditEngineBase
from shared.benford import BenfordAnalysis, analyze_benford, get_first_digit  # noqa: E402
from shared.column_detector import ColumnFieldConfig, detect_columns  # noqa: E402
from shared.data_quality import FieldQualityConfig  # noqa: E402
from shared.data_quality import assess_data_quality as _shared_assess_dq
from shared.flag_listing import (
    ROUND_AMOUNT_SELECTION,
    FlagRecord,
    build_listing,
    flag_records,
    representative_group,
    severity_counts,
)
from shared.holiday_calendar import COMMONLY_WORKED_HOLIDAYS, get_holiday_dates, holiday_base_name  # noqa: E402
from shared.methodology_record import MethodologyRecord, build_methodology_record
from shared.monetary import decimals_to_floats, quantize_monetary
from shared.parsing_helpers import (  # noqa: E402
    memoized_parse,
    parse_date,
    safe_decimal,
    safe_str,
    strptime_first,
    with_parse_memo,
)
from shared.plurals import counted
from shared.rule_basis import JE_TEST_PARAMETERS, config_parameters  # noqa: E402
from shared.test_aggregator import FLOOR_ELEVATED, FLOOR_MODERATE, apply_score_floor
from shared.test_aggregator import calculate_composite_score as _shared_calc_cs

# =============================================================================
# ENUMS (imported from shared)
# =============================================================================
from shared.testing_enums import (
    RiskTier,
    Severity,
    TestTier,
    leave_one_out_zscores,  # noqa: E402
    score_to_risk_tier,  # noqa: E402, F401 — re-export for backward compat
    zscore_to_severity,  # noqa: E402
)

# =============================================================================
# CONFIGURATION
# =============================================================================


@dataclass
class JETestingConfig:
    """Configurable thresholds for all JE tests.

    Defaults are sensible for most GL datasets.
    """

    # T1: Unbalanced Entries
    balance_tolerance: float = 0.01  # Rounding tolerance for debit/credit match

    # T4: Round Dollar Amounts
    round_amount_threshold: float = 10000.0  # Min amount for rounding check
    round_amount_max_flags: int = 50  # Max flags to return

    # T5: Unusual Amounts
    unusual_amount_stddev: float = 3.0  # Std devs from mean to flag
    unusual_amount_min_entries: int = 5  # Min entries per account for stats

    # T6: Benford's Law 300 is a Paciolus minimum, informed by Nigrini's (2012) guidance that Benford
    # analysis needs a sufficiently large population; Nigrini does not set this exact figure. The MAD
    # conformity bands themselves are Nigrini's (shared/benford.py).
    benford_min_entries: int = 300  # Paciolus minimum population for Benford analysis
    benford_min_magnitude_range: int = 2  # Min orders of magnitude ($10→$1,000+)
    benford_min_amount: float = 1.0  # Exclude sub-dollar entries

    # T7: Weekend posting
    weekend_posting_enabled: bool = True
    weekend_large_amount_threshold: float = 10000.0  # Amount weighting threshold

    # T8: Month-end clustering
    month_end_days: int = 3  # Last N days of month to check
    month_end_volume_multiplier: float = 2.0  # Flag if > Nx average daily
    # Compare each month with the client's own other months.
    month_end_baseline_min_months: int = 6  # Months needed before the comparison runs
    month_end_outlier_modified_z: float = 3.5  # Iglewicz & Hoaglin (1993) outlier cut-off
    month_end_outlier_min_gap: float = 0.05  # And at least 5 points above the client's median share

    # T9: Single-User High-Volume
    single_user_volume_pct: float = 0.25  # Flag users posting >25% of entries
    single_user_max_flags: int = 20  # Max flagged entries per high-volume user

    # T10: After-Hours Postings
    after_hours_enabled: bool = True
    after_hours_start: int = 18  # Business hours end (hour, 24h format)
    after_hours_end: int = 6  # Business hours start (hour, 24h format)
    after_hours_large_threshold: float = 10000.0  # Amount for high severity

    # T11: Sequential Numbering Gaps
    numbering_gap_enabled: bool = True
    numbering_gap_min_size: int = 2  # Minimum gap size to flag

    # T12: Backdated Entries
    backdate_enabled: bool = True
    backdate_days_threshold: int = 30  # Days difference to flag

    # T13: Suspicious Keywords
    suspicious_keyword_enabled: bool = True
    suspicious_keyword_threshold: float = 0.60  # Confidence threshold

    # T14: Reciprocal Entries
    reciprocal_enabled: bool = True
    reciprocal_days_window: int = 7  # Days window for matching pairs
    reciprocal_min_amount: float = 1000.0  # Min amount to check

    # T15: Just-Below-Threshold
    threshold_proximity_enabled: bool = True
    threshold_proximity_pct: float = 0.05  # 5% below threshold
    approval_thresholds: list[float] = field(default_factory=lambda: [5000.0, 10000.0, 25000.0, 50000.0, 100000.0])

    # T16: Account Frequency Anomaly
    frequency_anomaly_enabled: bool = True
    frequency_anomaly_stddev: float = 2.5  # Std devs from mean to flag
    frequency_anomaly_min_periods: int = 3  # Min periods per account

    # T17: Description Length Anomaly
    desc_length_enabled: bool = True
    desc_length_min_entries: int = 5  # Min entries per account for baseline
    desc_length_stddev: float = 2.0  # Std devs below mean to flag

    # T18: Unusual Account Combinations
    unusual_combo_enabled: bool = True
    unusual_combo_max_frequency: int = 2  # Flag combos seen <= this many times
    # 300 journal entries, the population minimum this tool also uses for Benford. Below it almost every
    # pairing is rare, so the flag rate would measure ledger size, not risk.
    unusual_combo_min_total_entries: int = 300  # Min journal entries (distinct entry_id) for analysis

    # T19: Holiday Postings (Paciolus convention; calendar per 5 U.S.C. 6103)
    holiday_posting_enabled: bool = True
    holiday_large_amount_threshold: float = 10000.0  # Amount weighting threshold
    # The auditor's calendar for this client.
    holiday_excluded_names: tuple[str, ...] = ()  # Statutory holidays the client works
    holiday_additional_dates: tuple[date, ...] = ()  # Client-specific closure days

    # Stratified Sampling
    sampling_default_rate: float = 0.10  # 10% default sample rate


# =============================================================================
# FIXED RULES
# =============================================================================
# The cut-offs no setting changes: severity bands and the small-population guards. They were
# literals inside the tests; named here so the tests and the methodology record (methodology.py)
# read the same value. All are Paciolus conventions. Changing one changes the methodology version.

UNBALANCED_HIGH_DIFFERENCE = 1000  # T1: HIGH above
UNBALANCED_MEDIUM_DIFFERENCE = 10  # T1: MEDIUM above
LARGE_AMOUNT_MEDIUM_DIVISOR = 5  # T7/T19: MEDIUM from the large-amount threshold divided by this
MONTH_END_MIN_MONTH_ENTRIES = 10  # T8: months with fewer entries are not analysed
MONTH_END_SEVERE_RATIO = 4  # T8: one severity higher above this multiple
SINGLE_USER_HIGH_SHARE = 0.50  # T9: HIGH above
AFTER_HOURS_MEDIUM_AMOUNT = 1000  # T10: MEDIUM above
NUMBERING_GAP_HIGH = 100  # T11: HIGH above
NUMBERING_GAP_MEDIUM = 10  # T11: MEDIUM above
BACKDATE_HIGH_DAYS = 90  # T12: HIGH above
BACKDATE_MEDIUM_DAYS = 30  # T12: MEDIUM above
KEYWORD_HIGH_CONFIDENCE = 0.85  # T13: HIGH needs this match weight ...
KEYWORD_HIGH_AMOUNT = 10000  # ... and an amount above this
KEYWORD_MEDIUM_CONFIDENCE = 0.70  # T13: MEDIUM from this match weight ...
KEYWORD_MEDIUM_AMOUNT = 5000  # ... or an amount above this
THRESHOLD_HIGH_LIMIT = 50000  # T15: HIGH when the approval threshold is at least this
FREQUENCY_HIGH_ZSCORE = 4  # T16: HIGH above
DESC_LENGTH_MIN_MEAN = 5  # T17: accounts whose mean description length is above this
DESC_LENGTH_SHORT_SHARE = 0.3  # T17: short means below this share of the account mean
UNUSUAL_COMBO_HIGH_AMOUNT = 10000  # T18: HIGH above (large populations only)


# =============================================================================
# GL COLUMN DETECTION
# =============================================================================

# Weighted regex patterns for GL column detection
# Format: (pattern, weight, is_exact)
GL_DATE_PATTERNS = [
    (r"^date$", 0.85, True),
    (r"^transaction\s*date$", 0.95, True),
    (r"^trans\s*date$", 0.90, True),
    (r"^journal\s*date$", 0.90, True),
    (r"^jnl\s*date$", 0.85, True),
    (r"^effective\s*date$", 0.85, True),
    (r"date", 0.50, False),
]

GL_ENTRY_DATE_PATTERNS = [
    (r"^entry\s*date$", 0.98, True),
    (r"^created\s*date$", 0.85, True),
    (r"^entered\s*date$", 0.90, True),
    (r"^input\s*date$", 0.80, True),
    (r"^original\s*date$", 0.80, True),
]

GL_POSTING_DATE_PATTERNS = [
    (r"^posting\s*date$", 0.98, True),
    (r"^post\s*date$", 0.95, True),
    (r"^posted\s*date$", 0.90, True),
    (r"^gl\s*date$", 0.85, True),
    (r"^period\s*date$", 0.80, True),
]

GL_ACCOUNT_PATTERNS = [
    (r"^account\s*name$", 1.0, True),
    (r"^account$", 0.95, True),
    (r"^gl\s*account$", 0.95, True),
    (r"^account\s*description$", 0.90, True),
    (r"^account\s*title$", 0.90, True),
    (r"^ledger\s*account$", 0.90, True),
    (r"^account\s*code$", 0.85, True),
    (r"^acct$", 0.80, True),
    (r"account", 0.60, False),
]

GL_DESCRIPTION_PATTERNS = [
    (r"^description$", 1.0, True),
    (r"^memo$", 0.95, True),
    (r"^narration$", 0.95, True),
    (r"^narrative$", 0.90, True),
    (r"^journal\s*description$", 0.95, True),
    (r"^line\s*description$", 0.90, True),
    (r"^comment$", 0.80, True),
    (r"^remarks$", 0.80, True),
    (r"^text$", 0.50, True),
    (r"description", 0.70, False),
    (r"memo", 0.65, False),
]

GL_DEBIT_PATTERNS = [
    (r"^debit$", 1.0, True),
    (r"^debits$", 0.98, True),
    (r"^dr$", 0.95, True),
    (r"^debit\s*amount$", 0.95, True),
    (r"debit", 0.80, False),
    (r"\bdr\b", 0.70, False),
]

GL_CREDIT_PATTERNS = [
    (r"^credit$", 1.0, True),
    (r"^credits$", 0.98, True),
    (r"^cr$", 0.95, True),
    (r"^credit\s*amount$", 0.95, True),
    (r"credit", 0.80, False),
    (r"\bcr\b", 0.70, False),
]

GL_AMOUNT_PATTERNS = [
    (r"^amount$", 0.95, True),
    (r"^journal\s*amount$", 0.90, True),
    (r"^line\s*amount$", 0.90, True),
    (r"^transaction\s*amount$", 0.90, True),
    (r"^value$", 0.60, True),
    (r"amount", 0.65, False),
]

GL_REFERENCE_PATTERNS = [
    (r"^reference$", 0.95, True),
    (r"^ref$", 0.90, True),
    (r"^document\s*number$", 0.90, True),
    (r"^doc\s*no$", 0.90, True),
    (r"^doc\s*number$", 0.90, True),
    (r"^voucher$", 0.85, True),
    (r"^voucher\s*number$", 0.90, True),
    (r"^journal\s*number$", 0.90, True),
    (r"^journal\s*no$", 0.85, True),
    (r"^jnl\s*no$", 0.85, True),
    (r"^batch\s*number$", 0.80, True),
    (r"^batch\s*no$", 0.80, True),
    (r"reference", 0.65, False),
    (r"voucher", 0.60, False),
]

GL_POSTED_BY_PATTERNS = [
    (r"^posted\s*by$", 0.98, True),
    (r"^entered\s*by$", 0.95, True),
    (r"^created\s*by$", 0.95, True),
    (r"^user$", 0.80, True),
    (r"^user\s*id$", 0.90, True),
    (r"^user\s*name$", 0.90, True),
    (r"^preparer$", 0.85, True),
    (r"posted.?by", 0.70, False),
    (r"entered.?by", 0.70, False),
    (r"created.?by", 0.70, False),
]

GL_SOURCE_PATTERNS = [
    (r"^source$", 0.95, True),
    (r"^source\s*module$", 0.95, True),
    (r"^module$", 0.85, True),
    (r"^journal\s*source$", 0.90, True),
    (r"^origin$", 0.80, True),
    (r"^system$", 0.70, True),
    (r"source", 0.60, False),
]

GL_CURRENCY_PATTERNS = [
    (r"^currency$", 0.98, True),
    (r"^currency\s*code$", 0.95, True),
    (r"^ccy$", 0.90, True),
    (r"^curr$", 0.85, True),
    (r"^fx\s*currency$", 0.90, True),
    (r"currency", 0.70, False),
]

GL_ENTRY_ID_PATTERNS = [
    (r"^entry\s*id$", 0.98, True),
    (r"^journal\s*id$", 0.95, True),
    (r"^je\s*id$", 0.95, True),
    (r"^journal\s*entry\s*id$", 0.98, True),
    (r"^transaction\s*id$", 0.90, True),
    (r"^trans\s*id$", 0.85, True),
    (r"^id$", 0.50, True),
    (r"entry.?id", 0.75, False),
]

# Shared column detector configs (replaces GLColumnType enum + GL_COLUMN_PATTERNS)
# Priority ordering: most specific fields first to prevent greedy misassignment
GL_COLUMN_CONFIGS: list[ColumnFieldConfig] = [
    ColumnFieldConfig("entry_date_column", GL_ENTRY_DATE_PATTERNS, priority=5),
    ColumnFieldConfig("posting_date_column", GL_POSTING_DATE_PATTERNS, priority=10),
    ColumnFieldConfig("date_column", GL_DATE_PATTERNS, priority=15),
    ColumnFieldConfig("entry_id_column", GL_ENTRY_ID_PATTERNS, priority=20),
    ColumnFieldConfig("reference_column", GL_REFERENCE_PATTERNS, priority=25),
    ColumnFieldConfig(
        "account_column",
        GL_ACCOUNT_PATTERNS,
        required=True,
        missing_note="Could not identify an Account column",
        priority=30,
    ),
    ColumnFieldConfig("debit_column", GL_DEBIT_PATTERNS, priority=35),
    ColumnFieldConfig("credit_column", GL_CREDIT_PATTERNS, priority=40),
    ColumnFieldConfig("amount_column", GL_AMOUNT_PATTERNS, priority=45),
    ColumnFieldConfig("description_column", GL_DESCRIPTION_PATTERNS, priority=50),
    ColumnFieldConfig("posted_by_column", GL_POSTED_BY_PATTERNS, priority=55),
    ColumnFieldConfig("source_column", GL_SOURCE_PATTERNS, priority=60),
    ColumnFieldConfig("currency_column", GL_CURRENCY_PATTERNS, priority=65),
]


@dataclass
class GLColumnDetectionResult:
    """Result of GL column detection."""

    # Required columns
    date_column: Optional[str] = None
    account_column: Optional[str] = None
    debit_column: Optional[str] = None
    credit_column: Optional[str] = None
    amount_column: Optional[str] = None  # Alternative: single amount column

    # Optional columns
    entry_date_column: Optional[str] = None
    posting_date_column: Optional[str] = None
    description_column: Optional[str] = None
    reference_column: Optional[str] = None
    posted_by_column: Optional[str] = None
    source_column: Optional[str] = None
    currency_column: Optional[str] = None
    entry_id_column: Optional[str] = None

    # Metadata
    has_dual_dates: bool = False
    has_separate_debit_credit: bool = False
    overall_confidence: float = 0.0
    all_columns: list[str] = field(default_factory=list)
    detection_notes: list[str] = field(default_factory=list)
    # How the amounts were read, set by parse_gl_entries. Reported with the data quality, not here.
    reading_notes: list[str] = field(default_factory=list)

    @property
    def requires_mapping(self) -> bool:
        return self.overall_confidence < 0.70

    def to_dict(self) -> dict:
        return {
            "date_column": self.date_column,
            "account_column": self.account_column,
            "debit_column": self.debit_column,
            "credit_column": self.credit_column,
            "amount_column": self.amount_column,
            "entry_date_column": self.entry_date_column,
            "posting_date_column": self.posting_date_column,
            "description_column": self.description_column,
            "reference_column": self.reference_column,
            "posted_by_column": self.posted_by_column,
            "source_column": self.source_column,
            "currency_column": self.currency_column,
            "entry_id_column": self.entry_id_column,
            "has_dual_dates": self.has_dual_dates,
            "has_separate_debit_credit": self.has_separate_debit_credit,
            "overall_confidence": round(self.overall_confidence, 2),
            "requires_mapping": self.requires_mapping,
            "all_columns": self.all_columns,
            "detection_notes": self.detection_notes,
        }


def detect_gl_columns(column_names: list[str]) -> GLColumnDetectionResult:
    """Detect GL columns using shared column detector.

    Supports:
    - Dual date columns (entry_date + posting_date) or single date
    - Debit/credit pair or single amount column
    - Optional columns: description, reference, posted_by, source, currency, entry_id
    """
    detection = detect_columns(column_names, GL_COLUMN_CONFIGS)
    result = GLColumnDetectionResult(all_columns=detection.all_columns)
    notes: list[str] = []

    # --- Dual-date logic (JE-specific pair detection with threshold) ---
    entry_date_col = detection.get_column("entry_date_column")
    posting_date_col = detection.get_column("posting_date_column")
    generic_date_col = detection.get_column("date_column")
    entry_date_conf = detection.get_confidence("entry_date_column")
    posting_date_conf = detection.get_confidence("posting_date_column")

    if entry_date_col and posting_date_col and entry_date_conf >= 0.70 and posting_date_conf >= 0.70:
        result.entry_date_column = entry_date_col
        result.posting_date_column = posting_date_col
        result.date_column = posting_date_col  # Primary date = posting date
        result.has_dual_dates = True
        notes.append("Dual-date detected: entry_date + posting_date")
    elif generic_date_col:
        result.date_column = generic_date_col
    elif entry_date_col:
        result.date_column = entry_date_col
        result.entry_date_column = entry_date_col
    elif posting_date_col:
        result.date_column = posting_date_col
        result.posting_date_column = posting_date_col

    # --- Debit/Credit pair or single Amount (JE-specific pair detection) ---
    debit_col = detection.get_column("debit_column")
    credit_col = detection.get_column("credit_column")
    amount_col = detection.get_column("amount_column")

    if debit_col and credit_col:
        result.debit_column = debit_col
        result.credit_column = credit_col
        result.has_separate_debit_credit = True
    elif amount_col:
        result.amount_column = amount_col
    else:
        notes.append("Could not identify Debit/Credit or Amount columns")

    # --- Non-conflicting fields ---
    result.account_column = detection.get_column("account_column")
    result.entry_id_column = detection.get_column("entry_id_column")
    result.reference_column = detection.get_column("reference_column")
    result.description_column = detection.get_column("description_column")
    result.posted_by_column = detection.get_column("posted_by_column")
    result.source_column = detection.get_column("source_column")
    result.currency_column = detection.get_column("currency_column")

    # --- Overall confidence ---
    required_confidences: list[float] = []

    if result.date_column:
        if result.has_dual_dates:
            required_confidences.append(posting_date_conf)
        else:
            date_conf = max(
                detection.get_confidence("date_column"),
                detection.get_confidence("entry_date_column"),
                detection.get_confidence("posting_date_column"),
            )
            required_confidences.append(date_conf)
    else:
        required_confidences.append(0.0)
        notes.append("Could not identify a Date column")

    if result.account_column:
        required_confidences.append(detection.get_confidence("account_column"))
    else:
        required_confidences.append(0.0)
        if "Could not identify an Account column" not in notes:
            notes.append("Could not identify an Account column")

    if result.has_separate_debit_credit:
        required_confidences.append(
            min(
                detection.get_confidence("debit_column"),
                detection.get_confidence("credit_column"),
            )
        )
    elif result.amount_column:
        required_confidences.append(detection.get_confidence("amount_column"))
    else:
        required_confidences.append(0.0)

    result.overall_confidence = min(required_confidences) if required_confidences else 0.0
    result.detection_notes = notes + list(detection.detection_notes)
    return result


# =============================================================================
# DATA MODELS
# =============================================================================


@dataclass
class JournalEntry:
    """A single journal entry line from the GL."""

    entry_id: Optional[str] = None
    entry_date: Optional[str] = None
    posting_date: Optional[str] = None
    account: str = ""
    description: Optional[str] = None
    debit: Decimal = Decimal("0")
    credit: Decimal = Decimal("0")
    posted_by: Optional[str] = None
    source: Optional[str] = None
    reference: Optional[str] = None
    currency: Optional[str] = None
    row_number: int = 0

    def __post_init__(self) -> None:
        if isinstance(self.debit, (int, float)):
            self.debit = Decimal(str(self.debit))
        if isinstance(self.credit, (int, float)):
            self.credit = Decimal(str(self.credit))

    @property
    def net_amount(self) -> Decimal:
        return self.debit - self.credit

    @property
    def abs_amount(self) -> Decimal:
        return max(abs(self.debit), abs(self.credit))

    @property
    def is_debit(self) -> bool:
        """A debit line. Some ledgers post a reversal as a negative credit, which is a debit."""
        return self.debit > 0 or self.credit < 0

    @property
    def is_credit(self) -> bool:
        return self.credit > 0 or self.debit < 0

    def to_dict(self) -> dict:
        return {
            "entry_id": self.entry_id,
            "entry_date": self.entry_date,
            "posting_date": self.posting_date,
            "account": self.account,
            "description": self.description,
            "debit": self.debit,
            "credit": self.credit,
            "posted_by": self.posted_by,
            "source": self.source,
            "reference": self.reference,
            "currency": self.currency,
            "row_number": self.row_number,
        }


@dataclass
class FlaggedEntry:
    """An entry flagged by one or more tests."""

    entry: JournalEntry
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
class TestResult:
    """Result of a single test."""

    test_name: str
    test_key: str
    test_tier: TestTier
    entries_flagged: int
    total_entries: int
    flag_rate: float
    severity: Severity
    description: str
    flagged_entries: list[FlaggedEntry] = field(default_factory=list)
    # The thresholds this test ran with, from the run's config
    # (shared/rule_basis.py). Labelled strings: [{"label": ..., "value": ...}].
    parameters: list[dict[str, str]] = field(default_factory=list)

    # A test that did not run (disabled, a column it needs is
    # absent, or the population is below its minimum) says so, so no count
    # reports it as run and clear. ``skip_reason`` defaults to the description.
    skipped: bool = False
    skip_reason: Optional[str] = None
    # A pair test lists each group of rows that pair with
    # one another once, with the rule that rebuilds every pair from it.
    pair_groups: Optional[list[dict]] = None
    # A round-amount list cut at its cap says so, and keeps
    # one record per flag for the composite counts. ``uncapped_flags`` is never
    # serialized: the cap bounds the response.
    listing: Optional[dict[str, Any]] = None
    uncapped_flags: Optional[list[FlagRecord]] = field(default=None, repr=False, compare=False)
    # Groups of which only the largest few are flagged.
    representative: Optional[list[dict[str, Any]]] = None

    def __post_init__(self) -> None:
        if self.skipped and not self.skip_reason:
            self.skip_reason = self.description
        if not self.skipped:
            self.skip_reason = None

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
            **({"pair_groups": decimals_to_floats(self.pair_groups)} if self.pair_groups is not None else {}),
            **({"listing": self.listing} if self.listing is not None else {}),
            **({"representative": self.representative} if self.representative else {}),
            "parameters": list(self.parameters),
        }


@dataclass
class GLDataQuality:
    """Quality assessment of the GL data."""

    completeness_score: float  # 0-100
    field_fill_rates: dict[str, float] = field(default_factory=dict)
    detected_issues: list[str] = field(default_factory=list)
    total_rows: int = 0

    def to_dict(self) -> dict:
        return {
            "completeness_score": round(self.completeness_score, 1),
            "field_fill_rates": {k: round(v, 2) for k, v in self.field_fill_rates.items()},
            "detected_issues": self.detected_issues,
            "total_rows": self.total_rows,
        }


@dataclass
class MultiCurrencyWarning:
    """Warning when multiple currencies are detected in GL data."""

    currencies_found: list[str] = field(default_factory=list)
    primary_currency: Optional[str] = None
    entry_counts_by_currency: dict[str, int] = field(default_factory=dict)
    warning_message: str = ""

    def to_dict(self) -> dict:
        return {
            "currencies_found": self.currencies_found,
            "primary_currency": self.primary_currency,
            "entry_counts_by_currency": self.entry_counts_by_currency,
            "warning_message": self.warning_message,
        }


@dataclass
class CompositeScore:
    """Overall JE testing composite score."""

    score: float  # 0-100
    risk_tier: RiskTier
    tests_run: int
    total_entries: int
    total_flagged: int
    flag_rate: float
    flags_by_severity: dict[str, int] = field(default_factory=dict)
    top_findings: list[str] = field(default_factory=list)
    # Each flag with its tool and test identifiers.
    top_flags: list[dict] = field(default_factory=list)
    score_basis: list[str] = field(default_factory=list)  # Floors applied

    def to_dict(self) -> dict:
        return {
            "score": round(self.score, 1),
            "risk_tier": self.risk_tier.value,
            "tests_run": self.tests_run,
            "total_entries": self.total_entries,
            "total_flagged": self.total_flagged,
            "flag_rate": round(self.flag_rate, 4),
            "flags_by_severity": self.flags_by_severity,
            "top_findings": self.top_findings,
            "top_flags": self.top_flags,
            "score_basis": self.score_basis,
        }


# BenfordResult is an alias of BenfordAnalysis from shared.benford, with identical fields and to_dict()
# output
BenfordResult = BenfordAnalysis


@dataclass
@dataclass
class SamplingStratum:
    """A single stratum in stratified sampling."""

    name: str
    criteria: str  # e.g., "account=Cash", "amount=$1K-$10K"
    population_size: int
    sample_size: int
    sampled_rows: list[int] = field(default_factory=list)  # Row numbers

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "criteria": self.criteria,
            "population_size": self.population_size,
            "sample_size": self.sample_size,
            "sampled_rows": self.sampled_rows,
        }


@dataclass
class SamplingResult:
    """Result of stratified sampling."""

    total_population: int
    total_sampled: int
    strata: list[SamplingStratum] = field(default_factory=list)
    sampled_entries: list[JournalEntry] = field(default_factory=list)
    sampling_seed: str = ""  # 32 hex digits; the same file, strata and seed give the same selection
    parameters: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "total_population": self.total_population,
            "total_sampled": self.total_sampled,
            "strata": [s.to_dict() for s in self.strata],
            "sampled_entries": [e.to_dict() for e in self.sampled_entries],
            "sampling_seed": self.sampling_seed,
            "parameters": self.parameters,
        }


@dataclass
class JETestingResult:
    """Complete result of journal entry testing."""

    composite_score: CompositeScore
    test_results: list[TestResult] = field(default_factory=list)
    data_quality: Optional[GLDataQuality] = None
    multi_currency_warning: Optional[MultiCurrencyWarning] = None
    column_detection: Optional[GLColumnDetectionResult] = None
    benford_result: Optional[BenfordResult] = None
    sampling_result: Optional[SamplingResult] = None
    methodology: Optional[MethodologyRecord] = None  # What this run applied

    def to_dict(self) -> dict:
        return {
            "composite_score": self.composite_score.to_dict(),
            "test_results": [t.to_dict() for t in self.test_results],
            "data_quality": self.data_quality.to_dict() if self.data_quality else None,
            "multi_currency_warning": self.multi_currency_warning.to_dict() if self.multi_currency_warning else None,
            "column_detection": self.column_detection.to_dict() if self.column_detection else None,
            "benford_result": self.benford_result.to_dict() if self.benford_result else None,
            "sampling_result": self.sampling_result.to_dict() if self.sampling_result else None,
            **({"methodology": self.methodology.to_dict()} if self.methodology is not None else {}),
        }


# score_to_risk_tier is imported from shared.testing_enums


# =============================================================================
# GL PARSER
# =============================================================================


def _credits_are_written_as_negatives(entries: list[JournalEntry]) -> bool:
    """True when the file has negative credits, no positive credit and no negative debit.

    The minus sign then only repeats what the column says. With a positive credit in the file, a negative
    one is a reversal; with a negative debit, the file uses signs for reversals.
    """
    return any(e.credit < 0 for e in entries) and all(e.credit <= 0 and e.debit >= 0 for e in entries)


def parse_gl_entries(
    rows: list[dict],
    detection: GLColumnDetectionResult,
) -> list[JournalEntry]:
    """Parse raw GL rows into JournalEntry objects using detected columns.

    Args:
        rows: List of dicts (each row from CSV/Excel)
        detection: Column detection result mapping column names

    Returns:
        List of JournalEntry objects
    """
    entries: list[JournalEntry] = []

    for idx, row in enumerate(rows):
        entry = JournalEntry(row_number=idx + 1)

        # Date fields
        if detection.entry_date_column:
            entry.entry_date = safe_str(row.get(detection.entry_date_column))
        if detection.posting_date_column:
            entry.posting_date = safe_str(row.get(detection.posting_date_column))
        if detection.date_column and not entry.posting_date:
            entry.posting_date = safe_str(row.get(detection.date_column))
        if not entry.entry_date and detection.date_column:
            entry.entry_date = safe_str(row.get(detection.date_column))

        # Account
        if detection.account_column:
            entry.account = safe_str(row.get(detection.account_column)) or ""

        # Amounts
        if detection.has_separate_debit_credit:
            entry.debit = safe_decimal(row.get(detection.debit_column))
            entry.credit = safe_decimal(row.get(detection.credit_column))
        elif detection.amount_column:
            amt = safe_decimal(row.get(detection.amount_column))
            if amt >= 0:
                entry.debit = amt
            else:
                entry.credit = abs(amt)

        # Optional fields
        if detection.description_column:
            entry.description = safe_str(row.get(detection.description_column))
        if detection.reference_column:
            entry.reference = safe_str(row.get(detection.reference_column))
        if detection.posted_by_column:
            entry.posted_by = safe_str(row.get(detection.posted_by_column))
        if detection.source_column:
            entry.source = safe_str(row.get(detection.source_column))
        if detection.currency_column:
            entry.currency = safe_str(row.get(detection.currency_column))
        if detection.entry_id_column:
            entry.entry_id = safe_str(row.get(detection.entry_id_column))

        entries.append(entry)

    detection.reading_notes = []
    if detection.has_separate_debit_credit and _credits_are_written_as_negatives(entries):
        for entry in entries:
            entry.credit = abs(entry.credit)
        detection.reading_notes.append(
            f"Every amount in “{detection.credit_column}” is zero or negative and no debit is negative, so each "
            "negative amount there is read as a credit, not as a reversal: -500.00 is a credit of 500.00."
        )

    return entries


# =============================================================================
# DATA QUALITY SCORING
# =============================================================================


def assess_data_quality(
    entries: list[JournalEntry],
    detection: GLColumnDetectionResult,
) -> GLDataQuality:
    """Assess the quality and completeness of GL data.

    Checks fill rates for all detected columns and flags issues
    like blank descriptions, missing references, etc.

    Delegates to shared data quality engine.
    """
    # Build field configs based on detected columns
    configs: list[FieldQualityConfig] = [
        FieldQualityConfig(
            "date",
            lambda e: e.posting_date or e.entry_date,
            weight=0.30,
            issue_threshold=0.95,
            issue_template="Missing dates on {unfilled} entries",
        ),
        FieldQualityConfig(
            "account",
            lambda e: e.account,
            weight=0.30,
            issue_threshold=0.95,
            issue_template="Missing account on {unfilled} entries",
        ),
        FieldQualityConfig(
            "amount",
            lambda e: e.debit != 0 or e.credit != 0,
            weight=0.25,
            issue_threshold=0.90,
            issue_template="{unfilled} entries have zero amount (both debit and credit are 0)",
        ),
    ]

    if detection.description_column:
        configs.append(
            FieldQualityConfig(
                "description",
                lambda e: e.description,
                issue_threshold=0.80,
                issue_template="Low description fill rate: {fill_pct} ({unfilled} blank)",
            )
        )
    if detection.reference_column:
        configs.append(
            FieldQualityConfig(
                "reference",
                lambda e: e.reference,
                issue_threshold=0.80,
                issue_template="Low reference fill rate: {fill_pct}",
            )
        )
    if detection.posted_by_column:
        configs.append(
            FieldQualityConfig(
                "posted_by",
                lambda e: e.posted_by,
                issue_threshold=0.50,
                issue_template="Low posted_by fill rate: {fill_pct}",
            )
        )
    if detection.entry_id_column:
        configs.append(FieldQualityConfig("entry_id", lambda e: e.entry_id))
    if detection.source_column:
        configs.append(FieldQualityConfig("source", lambda e: e.source))

    result = _shared_assess_dq(entries, configs, optional_weight_pool=0.15, domain="je_testing")

    return GLDataQuality(
        completeness_score=result.completeness_score,
        field_fill_rates=result.field_fill_rates,
        detected_issues=[*detection.reading_notes, *result.detected_issues],
        total_rows=result.total_rows,
    )


# =============================================================================
# MULTI-CURRENCY DETECTION
# =============================================================================


def detect_multi_currency(entries: list[JournalEntry]) -> Optional[MultiCurrencyWarning]:
    """Detect if GL contains multiple currencies. Warn only — no conversion.

    Returns None if no currency column detected or only one currency present.
    """
    currencies: dict[str, int] = {}
    for e in entries:
        if e.currency:
            cur = e.currency.upper().strip()
            if cur:
                currencies[cur] = currencies.get(cur, 0) + 1

    if len(currencies) <= 1:
        return None

    # Find primary currency (most entries)
    primary = max(currencies, key=currencies.get)  # type: ignore[arg-type]
    sorted_currencies = sorted(currencies.keys())

    return MultiCurrencyWarning(
        currencies_found=sorted_currencies,
        primary_currency=primary,
        entry_counts_by_currency=currencies,
        warning_message=(
            f"Multi-currency GL detected ({len(currencies)} currencies: "
            f"{', '.join(sorted_currencies)}). "
            f"Results may be affected by exchange rate differences. "
            f"Primary currency: {primary} ({currencies[primary]} entries)."
        ),
    )


# =============================================================================
# TIER 1 TESTS — STRUCTURAL
# =============================================================================

# Rounding patterns for T4 — imported from shared
from shared.round_amounts import ROUND_AMOUNT_PATTERNS_3TIER as ROUND_AMOUNT_PATTERNS  # noqa: E402
from shared.round_amounts import keep_most_severe, match_round_amount  # noqa: E402


def test_unbalanced_entries(
    entries: list[JournalEntry],
    config: JETestingConfig,
) -> TestResult:
    """T1: Flag journal entries where total debits != total credits.

    Groups entries by entry_id (or reference as fallback).
    An unbalanced entry is a serious structural issue.
    """
    # Group by entry_id or reference
    groups: dict[str, list[JournalEntry]] = {}
    ungrouped: list[JournalEntry] = []

    for e in entries:
        key = e.entry_id or e.reference
        if key:
            groups.setdefault(key, []).append(e)
        else:
            ungrouped.append(e)

    flagged: list[FlaggedEntry] = []

    for group_key, group_entries in groups.items():
        total_debit = sum((e.debit for e in group_entries), Decimal("0"))
        total_credit = sum((e.credit for e in group_entries), Decimal("0"))
        diff = abs(total_debit - total_credit)

        if diff > config.balance_tolerance:
            severity = (
                Severity.HIGH
                if diff > UNBALANCED_HIGH_DIFFERENCE
                else (Severity.MEDIUM if diff > UNBALANCED_MEDIUM_DIFFERENCE else Severity.LOW)
            )
            for e in group_entries:
                flagged.append(
                    FlaggedEntry(
                        entry=e,
                        test_name="Unbalanced Entries",
                        test_key="unbalanced_entries",
                        test_tier=TestTier.STRUCTURAL,
                        severity=severity,
                        issue=f"Entry {group_key}: debits ({total_debit:,.2f}) != credits ({total_credit:,.2f}), difference: {diff:,.2f}",
                        details={
                            "group_key": group_key,
                            "total_debit": total_debit,
                            "total_credit": total_credit,
                            "difference": diff,
                        },
                    )
                )

    flag_rate = len(flagged) / max(len(entries), 1)
    return TestResult(
        test_name="Unbalanced Entries",
        test_key="unbalanced_entries",
        test_tier=TestTier.STRUCTURAL,
        entries_flagged=len(flagged),
        total_entries=len(entries),
        flag_rate=flag_rate,
        severity=Severity.HIGH,
        description="Flags journal entries where total debits do not equal total credits (grouped by entry ID or reference).",
        flagged_entries=flagged,
    )


def test_missing_fields(
    entries: list[JournalEntry],
    config: JETestingConfig,
) -> TestResult:
    """T2: Flag entries with blank required fields (account, date, amount)."""
    flagged: list[FlaggedEntry] = []

    for e in entries:
        missing = []
        if not e.account:
            missing.append("account")
        if not e.posting_date and not e.entry_date:
            missing.append("date")
        if e.debit == 0 and e.credit == 0:
            missing.append("amount")

        if missing:
            flagged.append(
                FlaggedEntry(
                    entry=e,
                    test_name="Missing Fields",
                    test_key="missing_fields",
                    test_tier=TestTier.STRUCTURAL,
                    severity=Severity.MEDIUM if "account" in missing or "date" in missing else Severity.LOW,
                    issue=f"Missing required fields: {', '.join(missing)}",
                    details={"missing_fields": missing},
                )
            )

    flag_rate = len(flagged) / max(len(entries), 1)
    return TestResult(
        test_name="Missing Fields",
        test_key="missing_fields",
        test_tier=TestTier.STRUCTURAL,
        entries_flagged=len(flagged),
        total_entries=len(entries),
        flag_rate=flag_rate,
        severity=Severity.MEDIUM,
        description="Flags entries with blank account, date, or amount fields.",
        flagged_entries=flagged,
    )


def test_duplicate_entries(
    entries: list[JournalEntry],
    config: JETestingConfig,
) -> TestResult:
    """T3: Flag exact duplicate entries (same date + account + amount + description)."""
    seen: dict[tuple, list[int]] = {}

    for idx, e in enumerate(entries):
        key = (
            e.posting_date or e.entry_date or "",
            e.account.lower().strip(),
            round(e.debit, 2),
            round(e.credit, 2),
            (e.description or "").lower().strip(),
        )
        seen.setdefault(key, []).append(idx)

    flagged: list[FlaggedEntry] = []
    for key, indices in seen.items():
        if len(indices) > 1:
            for idx in indices:
                e = entries[idx]
                flagged.append(
                    FlaggedEntry(
                        entry=e,
                        test_name="Duplicate Entries",
                        test_key="duplicate_entries",
                        test_tier=TestTier.STRUCTURAL,
                        severity=Severity.MEDIUM,
                        issue=f"Duplicate entry: {len(indices)} identical entries found (date={key[0]}, account={key[1]}, amount={key[2] or key[3]:.2f})",
                        confidence=0.90,
                        details={
                            "duplicate_count": len(indices),
                            "row_numbers": [entries[i].row_number for i in indices],
                        },
                    )
                )

    flag_rate = len(flagged) / max(len(entries), 1)
    return TestResult(
        test_name="Duplicate Entries",
        test_key="duplicate_entries",
        test_tier=TestTier.STRUCTURAL,
        entries_flagged=len(flagged),
        total_entries=len(entries),
        flag_rate=flag_rate,
        severity=Severity.MEDIUM,
        description="Flags exact duplicate entries with matching date, account, amount, and description.",
        flagged_entries=flagged,
    )


def test_round_amounts(
    entries: list[JournalEntry],
    config: JETestingConfig,
) -> TestResult:
    """T4: Flag entries at round dollar amounts ($X,000 or $X0,000).

    Reuses the shared rounding detection pattern.
    """
    flagged: list[FlaggedEntry] = []

    for e in entries:
        amt = e.abs_amount
        if float(amt) < config.round_amount_threshold:
            continue

        match = match_round_amount(amt, ROUND_AMOUNT_PATTERNS)  # largest pattern only
        if match is None:
            continue
        divisor, name, severity = match
        flagged.append(
            FlaggedEntry(
                entry=e,
                test_name="Round Dollar Amounts",
                test_key="round_amounts",
                test_tier=TestTier.STRUCTURAL,
                severity=severity,
                issue=f"Round amount: ${amt:,.0f} (divisible by ${divisor:,.0f})",
                confidence=0.70,
                details={"amount": amt, "pattern": name, "divisor": divisor},
            )
        )

    # Count every round amount, keep the most severe then the largest.
    all_flags = flagged
    flagged, total_flagged = keep_most_severe(
        all_flags,
        severity_of=lambda f: f.severity,
        amount_of=lambda f: f.entry.abs_amount,
        cap=config.round_amount_max_flags,
    )
    # A cut list says how many it shows of how many, and
    # keeps a record of every flag for the composite counts.
    uncapped = (
        flag_records(
            all_flags,
            row_of=lambda f: f.entry.row_number,
            severity_of=lambda f: f.severity.value,
            amount_of=lambda f: f.entry.abs_amount,
        )
        if total_flagged > len(flagged)
        else None
    )
    listing = build_listing(
        shown=len(flagged),
        flagged=total_flagged,
        cap=config.round_amount_max_flags,
        selection=ROUND_AMOUNT_SELECTION,
        by_severity=severity_counts(uncapped) if uncapped is not None else None,
    )

    flag_rate = total_flagged / max(len(entries), 1)
    return TestResult(
        test_name="Round Dollar Amounts",
        test_key="round_amounts",
        test_tier=TestTier.STRUCTURAL,
        entries_flagged=total_flagged,
        total_entries=len(entries),
        flag_rate=flag_rate,
        severity=Severity.LOW,
        description="Flags entries at round dollar amounts that may indicate estimates or manipulation.",
        flagged_entries=flagged,
        listing=listing,
        uncapped_flags=uncapped,
    )


def test_unusual_amounts(
    entries: list[JournalEntry],
    config: JETestingConfig,
) -> TestResult:
    """T5: Flag entries exceeding N standard deviations from account mean.

    Groups entries by account, calculates mean and stddev per account,
    then flags entries that are statistical outliers.
    """
    # Group amounts by account
    account_amounts: dict[str, list[Decimal]] = {}
    account_entries: dict[str, list[JournalEntry]] = {}

    for e in entries:
        acct = e.account.lower().strip()
        if not acct:
            continue
        amt = e.abs_amount
        if amt == 0:
            continue
        account_amounts.setdefault(acct, []).append(amt)
        account_entries.setdefault(acct, []).append(e)

    flagged: list[FlaggedEntry] = []

    for acct, amounts in account_amounts.items():
        if len(amounts) < config.unusual_amount_min_entries:
            continue

        if len(amounts) < 2:
            continue
        if statistics.stdev(amounts) == 0:
            continue

        # Each entry is measured against the rest of its account.
        for e, (z_score, mean, stdev) in zip(account_entries[acct], leave_one_out_zscores(amounts)):
            amt = e.abs_amount
            threshold = mean + config.unusual_amount_stddev * stdev
            if z_score > config.unusual_amount_stddev:
                flagged.append(
                    FlaggedEntry(
                        entry=e,
                        test_name="Unusual Amounts",
                        test_key="unusual_amounts",
                        test_tier=TestTier.STRUCTURAL,
                        severity=zscore_to_severity(z_score),
                        issue=f"Amount ${amt:,.2f} is {z_score:.1f} standard deviations from account mean (${mean:,.2f})",
                        confidence=min(
                            0.50 + (z_score - config.unusual_amount_stddev) * 0.10,
                            1.0,
                        ),
                        details={
                            "amount": amt,
                            "account_mean": round(mean, 2),
                            "account_stdev": round(stdev, 2),
                            "z_score": round(z_score, 2),
                            "threshold": round(threshold, 2),
                        },
                    )
                )

    flag_rate = len(flagged) / max(len(entries), 1)
    return TestResult(
        test_name="Unusual Amounts",
        test_key="unusual_amounts",
        test_tier=TestTier.STRUCTURAL,
        entries_flagged=len(flagged),
        total_entries=len(entries),
        flag_rate=flag_rate,
        severity=Severity.MEDIUM,
        description=f"Flags entries exceeding {config.unusual_amount_stddev}x standard deviations from the account's typical posting amount.",
        flagged_entries=flagged,
    )


# =============================================================================
# TIER 1 TESTS — STATISTICAL
# =============================================================================

# Re-export for backward compatibility with test files
_get_first_digit = get_first_digit

# Benford constants re-exported from shared.benford for any direct importers
from shared.benford import BENFORD_EXPECTED  # noqa: E402, F401


def test_benford_law(
    entries: list[JournalEntry],
    config: JETestingConfig,
) -> tuple[TestResult, BenfordResult]:
    """T6: Benford's Law first-digit distribution analysis.

    Pre-checks:
    - Minimum entry count (default 500)
    - Minimum magnitude range (2+ orders of magnitude)
    - Exclude sub-dollar amounts

    Returns both a TestResult and a detailed BenfordResult.
    Delegates statistical analysis to shared.benford.analyze_benford().
    """
    total_count = len(entries)

    # Extract eligible amounts (>= min_amount, non-zero) + parallel entry list
    amounts: list[float] = []
    amount_entries: list[JournalEntry] = []
    for e in entries:
        amt = e.abs_amount
        if float(amt) >= config.benford_min_amount:
            amounts.append(float(amt))
            amount_entries.append(e)

    # Run shared Benford analysis
    benford = analyze_benford(
        amounts,
        total_count=total_count,
        min_entries=config.benford_min_entries,
        min_amount=config.benford_min_amount,
        min_magnitude_range=config.benford_min_magnitude_range,
    )

    if not benford.passed_prechecks:
        return TestResult(
            test_name="Benford's Law",
            test_key="benford_law",
            test_tier=TestTier.STATISTICAL,
            entries_flagged=0,
            total_entries=total_count,
            flag_rate=0.0,
            severity=Severity.LOW,
            skipped=True,
            description=benford.precheck_message or "Benford prechecks failed.",
            flagged_entries=[],
        ), benford

    # Build entry-to-digit map for flagging
    entry_by_first_digit: dict[int, list[JournalEntry]] = {d: [] for d in range(1, 10)}
    for benford_amt, entry in zip(amounts, amount_entries):
        digit = get_first_digit(benford_amt)
        if digit and 1 <= digit <= 9:
            entry_by_first_digit[digit].append(entry)

    # Flag entries from most-deviated digit buckets
    flagged: list[FlaggedEntry] = []
    conformity = benford.conformity_level
    if conformity in ("marginally_acceptable", "nonconforming"):
        for digit in benford.most_deviated_digits:
            dev_pct = benford.deviation_by_digit[digit]
            if dev_pct > 0:
                for e in entry_by_first_digit[digit]:
                    flagged.append(
                        FlaggedEntry(
                            entry=e,
                            test_name="Benford's Law",
                            test_key="benford_law",
                            test_tier=TestTier.STATISTICAL,
                            severity=Severity.MEDIUM if conformity == "nonconforming" else Severity.LOW,
                            issue=f"First digit {digit} is overrepresented ({benford.actual_distribution[digit]:.1%} vs expected {benford.expected_distribution[digit]:.1%})",
                            confidence=min(abs(dev_pct) / 0.05, 1.0),
                            details={
                                "first_digit": digit,
                                "actual_pct": round(benford.actual_distribution[digit], 4),
                                "expected_pct": round(benford.expected_distribution[digit], 4),
                                "deviation": round(dev_pct, 4),
                            },
                        )
                    )

    flag_rate = len(flagged) / max(total_count, 1)

    # Determine overall severity
    if conformity == "nonconforming":
        severity = Severity.HIGH
    elif conformity == "marginally_acceptable":
        severity = Severity.MEDIUM
    else:
        severity = Severity.LOW

    return TestResult(
        test_name="Benford's Law",
        test_key="benford_law",
        test_tier=TestTier.STATISTICAL,
        entries_flagged=len(flagged),
        total_entries=total_count,
        flag_rate=flag_rate,
        severity=severity,
        description=f"First-digit distribution analysis (MAD={benford.mad:.4f}, {conformity}).",
        flagged_entries=flagged,
    ), benford


def test_weekend_postings(
    entries: list[JournalEntry],
    config: JETestingConfig,
) -> TestResult:
    """T7: Flag entries posted on Saturday/Sunday.

    ISA 240 and AS 2401 discuss entries made at unusual times as a
    characteristic that may warrant attention; they do not name weekend
    postings, so this test and its amount weighting are a Paciolus convention.

    Weights by amount: large weekend entries get higher severity.
    Configurable via config.weekend_posting_enabled.
    """
    if not config.weekend_posting_enabled:
        return TestResult(
            test_name="Weekend Postings",
            test_key="weekend_postings",
            test_tier=TestTier.STATISTICAL,
            entries_flagged=0,
            total_entries=len(entries),
            flag_rate=0.0,
            severity=Severity.LOW,
            skipped=True,
            description="Weekend posting test disabled.",
        )

    flagged: list[FlaggedEntry] = []

    for e in entries:
        d = parse_date(e.posting_date) or parse_date(e.entry_date)
        if d is None:
            continue
        weekday = d.weekday()  # 0=Mon, 5=Sat, 6=Sun
        if weekday >= 5:
            day_name = "Saturday" if weekday == 5 else "Sunday"
            amt = e.abs_amount
            # Weight by amount
            if amt >= config.weekend_large_amount_threshold:
                severity = Severity.HIGH
            elif amt >= config.weekend_large_amount_threshold / LARGE_AMOUNT_MEDIUM_DIVISOR:
                severity = Severity.MEDIUM
            else:
                severity = Severity.LOW

            flagged.append(
                FlaggedEntry(
                    entry=e,
                    test_name="Weekend Postings",
                    test_key="weekend_postings",
                    test_tier=TestTier.STATISTICAL,
                    severity=severity,
                    issue=f"Entry posted on {day_name} ({d.isoformat()}), amount: ${amt:,.2f}",
                    confidence=0.80,
                    details={
                        "day_of_week": day_name,
                        "date": d.isoformat(),
                        "amount": amt,
                    },
                )
            )

    flag_rate = len(flagged) / max(len(entries), 1)
    return TestResult(
        test_name="Weekend Postings",
        test_key="weekend_postings",
        test_tier=TestTier.STATISTICAL,
        entries_flagged=len(flagged),
        total_entries=len(entries),
        flag_rate=flag_rate,
        severity=Severity.LOW,
        description=(
            "Flags entries posted on Saturday or Sunday, weighted by amount. A Paciolus convention, "
            "not a test named by ISA 240 or AS 2401."
        ),
        flagged_entries=flagged,
    )


def _month_end_outlier_months(
    month_shares: dict[tuple[int, int], float],
    config: JETestingConfig,
) -> dict[tuple[int, int], float]:
    """Months whose month-end share stands out from the client's own other months.

    A fixed threshold would flag 7 of 12 months of a normal close, because every close is concentrated at
    month-end. This asks whether one month is unusual *for this client*. Each month is compared with the
    median of the other months (leave-one-out) using the modified z-score of Iglewicz & Hoaglin (1993),
    0.6745 x (share - median) / MAD, with their customary 3.5 cut-off, plus a minimum gap of 5 percentage
    points so a client with near-identical months is not flagged over a fraction of a point. The statistic
    is published; applying it here, and the 5-point gap, are Paciolus conventions. Returns {month: median
    share of the other months}.
    """
    outliers: dict[tuple[int, int], float] = {}
    if len(month_shares) < config.month_end_baseline_min_months:
        return outliers
    for month, share in month_shares.items():
        others = [v for k, v in month_shares.items() if k != month]
        median = statistics.median(others)
        if share - median < config.month_end_outlier_min_gap:
            continue
        mad = statistics.median(abs(v - median) for v in others)
        modified_z = float("inf") if mad == 0 else 0.6745 * (share - median) / mad
        if modified_z >= config.month_end_outlier_modified_z:
            outliers[month] = median
    return outliers


def test_month_end_clustering(
    entries: list[JournalEntry],
    config: JETestingConfig,
) -> TestResult:
    """T8: Flag unusual concentration of entries in last N days of month.

    Two views, both reported under T8:

    - **Fixed threshold** (unchanged detection): last-N-day daily volume above
      Nx the month's average daily volume. A normal close trips this most
      months, so these flags are LOW, or MEDIUM when the concentration exceeds 4x.
    - **Client baseline**: a month whose month-end share is an outlier against
      the client's own other months (``_month_end_outlier_months``). These
      flags are MEDIUM, or HIGH when the month also exceeds 4x. Needs
      ``month_end_baseline_min_months`` months of data; with fewer, only the
      fixed view runs and the description says so.

    ISA 240 and PCAOB AS 2401 name entries made at the end of a period as a
    characteristic of fraudulent journal entries; the thresholds are Paciolus
    conventions.
    """
    # Parse dates and group by month
    monthly_entries: dict[tuple[int, int], list[tuple[date, JournalEntry]]] = {}

    for e in entries:
        d = parse_date(e.posting_date) or parse_date(e.entry_date)
        if d is None:
            continue
        month_key = (d.year, d.month)
        monthly_entries.setdefault(month_key, []).append((d, e))

    # Per month: month-end entries, their share of the month, the fixed-threshold
    # ratio, average daily volume and month-end daily volume.
    month_stats: dict[tuple[int, int], tuple[list[tuple[date, JournalEntry]], float, float, float, float]] = {}
    for (year, month), dated_entries in monthly_entries.items():
        total_in_month = len(dated_entries)
        if total_in_month < MONTH_END_MIN_MONTH_ENTRIES:
            continue  # Too few entries for meaningful analysis

        days_in_month = monthrange(year, month)[1]
        avg_daily = total_in_month / days_in_month

        # Count entries in last N days
        cutoff_day = days_in_month - config.month_end_days + 1
        month_end_entries = [(d, e) for d, e in dated_entries if d.day >= cutoff_day]
        month_end_daily = len(month_end_entries) / config.month_end_days
        ratio = month_end_daily / avg_daily if avg_daily > 0 else 0
        share = len(month_end_entries) / total_in_month
        month_stats[(year, month)] = (month_end_entries, share, ratio, avg_daily, month_end_daily)

    outliers = _month_end_outlier_months({k: v[1] for k, v in month_stats.items()}, config)

    flagged: list[FlaggedEntry] = []
    for (year, month), (month_end_entries, share, ratio, avg_daily, month_end_daily) in sorted(month_stats.items()):
        is_outlier = (year, month) in outliers
        if not (ratio > config.month_end_volume_multiplier or is_outlier):
            continue

        month_label = f"{year}-{month:02d}"
        month_end_count = len(month_end_entries)
        if is_outlier:
            severity = Severity.HIGH if ratio > MONTH_END_SEVERE_RATIO else Severity.MEDIUM
            reason = f"unusual for this client: {share:.0%} of the month's entries vs a typical {outliers[(year, month)]:.0%}"
        else:
            severity = Severity.MEDIUM if ratio > MONTH_END_SEVERE_RATIO else Severity.LOW
            reason = f"{ratio:.1f}x avg daily volume"
        for d, e in month_end_entries:
            flagged.append(
                FlaggedEntry(
                    entry=e,
                    test_name="Month-End Clustering",
                    test_key="month_end_clustering",
                    test_tier=TestTier.STATISTICAL,
                    severity=severity,
                    issue=f"Month-end entry ({d.isoformat()}): {month_end_count} entries in last {config.month_end_days} days of {month_label} ({reason})",
                    confidence=min(ratio / 5.0, 1.0),
                    details={
                        "month": month_label,
                        "month_end_count": month_end_count,
                        "avg_daily": round(avg_daily, 1),
                        "month_end_daily": round(month_end_daily, 1),
                        "ratio": round(ratio, 2),
                        "month_end_share": round(share, 4),
                        "client_baseline_outlier": is_outlier,
                    },
                )
            )

    if len(month_stats) < config.month_end_baseline_min_months:
        baseline_note = (
            f" Client-baseline comparison not run: {counted(len(month_stats), 'month')} with enough entries "
            f"(needs {config.month_end_baseline_min_months})."
        )
    else:
        baseline_note = f" Also compares each month with the client's own other months ({len(outliers)} unusual)."

    flag_rate = len(flagged) / max(len(entries), 1)
    return TestResult(
        test_name="Month-End Clustering",
        test_key="month_end_clustering",
        test_tier=TestTier.STATISTICAL,
        entries_flagged=len(flagged),
        total_entries=len(entries),
        flag_rate=flag_rate,
        severity=Severity.MEDIUM if outliers else Severity.LOW,
        description=(
            f"Flags months with >{config.month_end_volume_multiplier}x average daily volume in last "
            f"{config.month_end_days} days.{baseline_note}"
        ),
        flagged_entries=flagged,
    )


# =============================================================================
# TIER 2 — USER / TIME / PATTERN TESTS (T9-T13)
# =============================================================================

# Suspicious keyword list for T13.
# Format: (keyword, weight, is_phrase)
SUSPICIOUS_KEYWORDS: list[tuple[str, float, bool]] = [
    # Manual override / correction indicators
    ("manual adjustment", 0.90, True),
    ("manual entry", 0.85, True),
    ("manual", 0.60, False),
    ("adjusting entry", 0.85, True),
    ("adjustment", 0.70, False),
    ("error correction", 0.90, True),
    ("correction", 0.75, False),
    ("reclassification", 0.80, False),
    ("reclass", 0.75, False),
    ("reversal", 0.80, False),
    ("reverse", 0.70, False),
    ("override", 0.85, False),
    ("write-off", 0.80, True),
    ("write off", 0.80, True),
    # Placeholder / test indicators
    ("test entry", 0.90, True),
    ("dummy", 0.85, False),
    ("placeholder", 0.85, False),
    ("tbd", 0.75, False),
    ("to be determined", 0.80, True),
    # Unusual activity
    ("related party", 0.90, True),
    ("intercompany", 0.60, False),
    ("personal", 0.70, False),
    ("loan to officer", 0.90, True),
    ("cash advance", 0.75, True),
]


def _extract_time(date_str: Optional[str]) -> Optional[tuple[int, int, int]]:
    """(hour, minute, second) of a datetime string, or None if date-only."""
    if not date_str:
        return None
    return memoized_parse("time", date_str, _extract_time_uncached)


_TIME_FORMATS = (
    "%Y-%m-%d %H:%M:%S",
    "%Y-%m-%d %H:%M:%S.%f",
    "%Y-%m-%dT%H:%M:%S.%f",
    "%Y-%m-%dT%H:%M:%SZ",
    "%m/%d/%Y %I:%M %p",
    "%m/%d/%Y %I:%M:%S %p",
    "%m/%d/%Y %H:%M:%S",
    "%Y-%m-%dT%H:%M:%S",
    "%d/%m/%Y %H:%M:%S",
    "%Y-%m-%d %H:%M",
    "%m/%d/%Y %H:%M",
)


def _extract_time_uncached(date_str: str) -> Optional[tuple[int, int, int]]:
    # strptime_first skips formats the string cannot match.
    dt = strptime_first(date_str, _TIME_FORMATS)
    return (dt.hour, dt.minute, dt.second) if dt is not None else None


def _extract_number(entry_id: Optional[str]) -> Optional[int]:
    """Extract the numeric portion from an entry ID string."""
    if not entry_id:
        return None
    # Strip common prefixes like JE-, JV-, GJ-, #
    cleaned = re.sub(r"^[A-Za-z#\-]+", "", entry_id.strip())
    # Extract leading digits
    match = re.match(r"(\d+)", cleaned)
    if match:
        return int(match.group(1))
    return None


_SERIES_ID = re.compile(r"^(.*?)(\d+)\s*$")


def _extract_series(entry_id: Optional[str]) -> Optional[tuple[str, int]]:
    """Split an entry ID into (series prefix, trailing sequence number).

    The sequence is the trailing digits; everything before them names the series, and each series is
    numbered on its own. Reading the *leading* digits would number every entry of a year-prefixed ID
    ("JE-2025-0001") 2025 and hide its gaps.
    """
    if not entry_id:
        return None
    m = _SERIES_ID.match(entry_id.strip())
    if m:
        return m.group(1).upper(), int(m.group(2))
    num = _extract_number(entry_id)  # e.g. "JE001-A": no trailing digits
    return ("", num) if num is not None else None


def test_single_user_high_volume(
    entries: list[JournalEntry],
    config: JETestingConfig,
) -> TestResult:
    """T9: Flag users who posted a disproportionate share of entries.

    Opt-in: requires posted_by column data. A concentration of postings in one
    user may point to segregation-of-duties questions; the share threshold
    (config.single_user_volume_pct) is a Paciolus convention, not a figure set
    by any auditing standard.
    """
    entries_with_user = [e for e in entries if e.posted_by]
    if not entries_with_user:
        return TestResult(
            test_name="Single-User High Volume",
            test_key="single_user_high_volume",
            test_tier=TestTier.STATISTICAL,
            entries_flagged=0,
            total_entries=len(entries),
            flag_rate=0.0,
            severity=Severity.LOW,
            skipped=True,
            description="Requires posted_by column (not available).",
            flagged_entries=[],
        )

    total = len(entries_with_user)
    user_counts: dict[str, int] = {}
    for e in entries_with_user:
        user = (e.posted_by or "").strip().lower()
        if user:
            user_counts[user] = user_counts.get(user, 0) + 1

    flagged: list[FlaggedEntry] = []
    high_volume_users: list[tuple[str, int, float]] = []

    for user, count in user_counts.items():
        pct = count / total
        if pct > config.single_user_volume_pct:
            high_volume_users.append((user, count, pct))

    # For each high-volume user, flag their top entries by amount
    representative: list[dict[str, Any]] = []
    for user, count, pct in high_volume_users:
        user_entries = sorted(
            [e for e in entries_with_user if (e.posted_by or "").strip().lower() == user],
            key=lambda e: e.abs_amount,
            reverse=True,
        )
        severity = Severity.HIGH if pct > SINGLE_USER_HIGH_SHARE else Severity.MEDIUM
        group = representative_group(
            shown=min(len(user_entries), config.single_user_max_flags),
            of=len(user_entries),
            unit="entries",
            group=f"posted by user '{user}'",
        )
        if group is not None:
            representative.append(group)
        for e in user_entries[: config.single_user_max_flags]:
            flagged.append(
                FlaggedEntry(
                    entry=e,
                    test_name="Single-User High Volume",
                    test_key="single_user_high_volume",
                    test_tier=TestTier.STATISTICAL,
                    severity=severity,
                    issue=f"User '{user}' posted {pct:.0%} of entries ({count}/{total})",
                    confidence=min(pct / config.single_user_volume_pct, 1.0),
                    details={"user": user, "count": count, "total": total, "pct": round(pct, 4)},
                )
            )

    flag_rate = len(flagged) / max(len(entries), 1)
    return TestResult(
        test_name="Single-User High Volume",
        test_key="single_user_high_volume",
        test_tier=TestTier.STATISTICAL,
        entries_flagged=len(flagged),
        total_entries=len(entries),
        flag_rate=flag_rate,
        severity=Severity.MEDIUM,
        description=f"Flags users posting >{config.single_user_volume_pct * 100:g}% of all entries.",
        flagged_entries=flagged,
        representative=representative or None,
    )


def test_after_hours_postings(
    entries: list[JournalEntry],
    config: JETestingConfig,
) -> TestResult:
    """T10: Flag entries posted outside business hours.

    Opt-in: requires timestamp data (not just date). Entries with date-only
    fields are skipped. Business hours default to 06:00-18:00. ISA 240 and
    AS 2401 do not name after-hours postings; the test and its default hours
    are a Paciolus convention.
    """
    if not config.after_hours_enabled:
        return TestResult(
            test_name="After-Hours Postings",
            test_key="after_hours_postings",
            test_tier=TestTier.STATISTICAL,
            entries_flagged=0,
            total_entries=len(entries),
            flag_rate=0.0,
            severity=Severity.LOW,
            skipped=True,
            description="Test disabled.",
            flagged_entries=[],
        )

    flagged: list[FlaggedEntry] = []
    entries_with_time = 0

    # An Excel date cell reads back as "2025-06-01 00:00:00". When every timestamp in the file is exactly
    # midnight there is no time data, so none is flagged as a 00:00 posting. A real midnight posting among
    # genuine timestamps is still tested. Decided per column, so a date-only posting column does not hide
    # genuine timestamps in entry_date.
    def _column_has_time(attr: str) -> bool:
        return any((t := _extract_time(getattr(e, attr))) is not None and t != (0, 0, 0) for e in entries)

    columns = [a for a in ("posting_date", "entry_date") if _column_has_time(a)]
    times: list[tuple[JournalEntry, tuple[int, int, int]]] = []
    for e in entries:
        for attr in columns:
            t = _extract_time(getattr(e, attr))
            if t is not None:
                times.append((e, t))
                break

    for e, t in times:
        hour = t[0]
        entries_with_time += 1

        # Within business hours: after_hours_end <= hour < after_hours_start
        if config.after_hours_end <= hour < config.after_hours_start:
            continue  # Normal hours

        amt = e.abs_amount
        if amt > config.after_hours_large_threshold:
            severity = Severity.HIGH
        elif amt > AFTER_HOURS_MEDIUM_AMOUNT:
            severity = Severity.MEDIUM
        else:
            severity = Severity.LOW

        flagged.append(
            FlaggedEntry(
                entry=e,
                test_name="After-Hours Postings",
                test_key="after_hours_postings",
                test_tier=TestTier.STATISTICAL,
                severity=severity,
                issue=f"Entry posted at {hour:02d}:00 (outside {config.after_hours_end:02d}:00-{config.after_hours_start:02d}:00 business hours)",
                confidence=0.8 if amt > config.after_hours_large_threshold else 0.6,
                details={"hour": hour, "amount": amt},
            )
        )

    if entries_with_time == 0:
        return TestResult(
            test_name="After-Hours Postings",
            test_key="after_hours_postings",
            test_tier=TestTier.STATISTICAL,
            entries_flagged=0,
            total_entries=len(entries),
            flag_rate=0.0,
            severity=Severity.LOW,
            skipped=True,
            description="Requires timestamp data (date fields have no time component).",
            flagged_entries=[],
        )

    flag_rate = len(flagged) / max(len(entries), 1)
    return TestResult(
        test_name="After-Hours Postings",
        test_key="after_hours_postings",
        test_tier=TestTier.STATISTICAL,
        entries_flagged=len(flagged),
        total_entries=len(entries),
        flag_rate=flag_rate,
        severity=Severity.MEDIUM,
        description=(
            f"Flags entries posted outside {config.after_hours_end:02d}:00-{config.after_hours_start:02d}:00. "
            "A Paciolus convention, not a test named by ISA 240 or AS 2401."
        ),
        flagged_entries=flagged,
    )


def test_numbering_gaps(
    entries: list[JournalEntry],
    config: JETestingConfig,
) -> TestResult:
    """T11: Flag gaps in sequential entry numbering.

    Opt-in: requires entry_id column with numeric component.
    Gaps may indicate deleted or unrecorded entries.
    """
    if not config.numbering_gap_enabled:
        return TestResult(
            test_name="Sequential Numbering Gaps",
            test_key="numbering_gaps",
            test_tier=TestTier.STATISTICAL,
            entries_flagged=0,
            total_entries=len(entries),
            flag_rate=0.0,
            severity=Severity.LOW,
            skipped=True,
            description="Test disabled.",
            flagged_entries=[],
        )

    series: dict[str, list[tuple[int, JournalEntry]]] = {}
    for e in entries:
        parsed = _extract_series(e.entry_id)
        if parsed is not None:
            series.setdefault(parsed[0], []).append((parsed[1], e))

    if sum(len(v) for v in series.values()) < 2:
        return TestResult(
            test_name="Sequential Numbering Gaps",
            test_key="numbering_gaps",
            test_tier=TestTier.STATISTICAL,
            entries_flagged=0,
            total_entries=len(entries),
            flag_rate=0.0,
            severity=Severity.LOW,
            skipped=True,
            description="Requires entry_id column with numeric sequence (not available or insufficient data).",
            flagged_entries=[],
        )

    flagged: list[FlaggedEntry] = []

    pairs_in_order: list[tuple[int, int, JournalEntry]] = []
    for numbered in series.values():
        numbered.sort(key=lambda x: x[0])
        for i in range(1, len(numbered)):
            pairs_in_order.append((numbered[i - 1][0], numbered[i][0], numbered[i][1]))

    for prev_num, curr_num, curr_entry in pairs_in_order:
        gap = curr_num - prev_num

        if gap >= config.numbering_gap_min_size:
            if gap > NUMBERING_GAP_HIGH:
                severity = Severity.HIGH
            elif gap > NUMBERING_GAP_MEDIUM:
                severity = Severity.MEDIUM
            else:
                severity = Severity.LOW

            flagged.append(
                FlaggedEntry(
                    entry=curr_entry,
                    test_name="Sequential Numbering Gaps",
                    test_key="numbering_gaps",
                    test_tier=TestTier.STATISTICAL,
                    severity=severity,
                    issue=f"Gap of {gap - 1} missing entries before #{curr_num} (previous: #{prev_num})",
                    confidence=min(gap / 100.0, 1.0),
                    details={"gap_size": gap - 1, "prev_number": prev_num, "curr_number": curr_num},
                )
            )

    flag_rate = len(flagged) / max(len(entries), 1)
    return TestResult(
        test_name="Sequential Numbering Gaps",
        test_key="numbering_gaps",
        test_tier=TestTier.STATISTICAL,
        entries_flagged=len(flagged),
        total_entries=len(entries),
        flag_rate=flag_rate,
        severity=Severity.MEDIUM,
        description="Flags gaps in sequential entry numbering that may indicate deleted entries.",
        flagged_entries=flagged,
    )


def test_backdated_entries(
    entries: list[JournalEntry],
    config: JETestingConfig,
) -> TestResult:
    """T12: Flag entries where posting_date significantly differs from entry_date.

    Opt-in: requires dual dates (both posting_date and entry_date).
    Large discrepancies may indicate period manipulation.
    """
    if not config.backdate_enabled:
        return TestResult(
            test_name="Backdated Entries",
            test_key="backdated_entries",
            test_tier=TestTier.STATISTICAL,
            entries_flagged=0,
            total_entries=len(entries),
            flag_rate=0.0,
            severity=Severity.LOW,
            skipped=True,
            description="Test disabled.",
            flagged_entries=[],
        )

    flagged: list[FlaggedEntry] = []
    dual_date_count = 0

    for e in entries:
        if not e.posting_date or not e.entry_date:
            continue

        posting = parse_date(e.posting_date)
        entry = parse_date(e.entry_date)
        if not posting or not entry:
            continue

        dual_date_count += 1
        days_diff = abs((posting - entry).days)

        if days_diff >= config.backdate_days_threshold:
            if days_diff > BACKDATE_HIGH_DAYS:
                severity = Severity.HIGH
            elif days_diff > BACKDATE_MEDIUM_DAYS:
                severity = Severity.MEDIUM
            else:
                severity = Severity.LOW

            flagged.append(
                FlaggedEntry(
                    entry=e,
                    test_name="Backdated Entries",
                    test_key="backdated_entries",
                    test_tier=TestTier.STATISTICAL,
                    severity=severity,
                    issue=f"Posting date differs from entry date by {days_diff} days (posting: {e.posting_date}, entered: {e.entry_date})",
                    confidence=min(days_diff / 90.0, 1.0),
                    details={"days_diff": days_diff, "posting_date": e.posting_date, "entry_date": e.entry_date},
                )
            )

    if dual_date_count == 0:
        return TestResult(
            test_name="Backdated Entries",
            test_key="backdated_entries",
            test_tier=TestTier.STATISTICAL,
            entries_flagged=0,
            total_entries=len(entries),
            flag_rate=0.0,
            severity=Severity.LOW,
            skipped=True,
            description="Requires dual dates (posting_date and entry_date, not available).",
            flagged_entries=[],
        )

    flag_rate = len(flagged) / max(len(entries), 1)
    return TestResult(
        test_name="Backdated Entries",
        test_key="backdated_entries",
        test_tier=TestTier.STATISTICAL,
        entries_flagged=len(flagged),
        total_entries=len(entries),
        flag_rate=flag_rate,
        severity=Severity.MEDIUM,
        description=f"Flags entries where posting date differs from entry date by >{config.backdate_days_threshold} days.",
        flagged_entries=flagged,
    )


def test_suspicious_keywords(
    entries: list[JournalEntry],
    config: JETestingConfig,
) -> TestResult:
    """T13: Flag entries with suspicious description keywords.

    Scans description field for keywords associated with manual adjustments,
    overrides, corrections, and other audit-sensitive language.
    Reuses weighted-keyword pattern from classification_rules.py.
    """
    if not config.suspicious_keyword_enabled:
        return TestResult(
            test_name="Suspicious Keywords",
            test_key="suspicious_keywords",
            test_tier=TestTier.STATISTICAL,
            entries_flagged=0,
            total_entries=len(entries),
            flag_rate=0.0,
            severity=Severity.LOW,
            skipped=True,
            description="Test disabled.",
            flagged_entries=[],
        )

    flagged: list[FlaggedEntry] = []
    entries_with_desc = 0

    for e in entries:
        if not e.description:
            continue
        entries_with_desc += 1

        desc_lower = e.description.lower().strip()
        best_confidence = 0.0
        matched_keyword = ""

        for keyword, weight, is_phrase in SUSPICIOUS_KEYWORDS:
            if is_phrase:
                if keyword in desc_lower:
                    if weight > best_confidence:
                        best_confidence = weight
                        matched_keyword = keyword
            else:
                if keyword in desc_lower:
                    if weight > best_confidence:
                        best_confidence = weight
                        matched_keyword = keyword

        if best_confidence >= config.suspicious_keyword_threshold:
            amt = e.abs_amount
            # Severity based on confidence + amount
            if best_confidence >= KEYWORD_HIGH_CONFIDENCE and amt > KEYWORD_HIGH_AMOUNT:
                severity = Severity.HIGH
            elif best_confidence >= KEYWORD_MEDIUM_CONFIDENCE or amt > KEYWORD_MEDIUM_AMOUNT:
                severity = Severity.MEDIUM
            else:
                severity = Severity.LOW

            flagged.append(
                FlaggedEntry(
                    entry=e,
                    test_name="Suspicious Keywords",
                    test_key="suspicious_keywords",
                    test_tier=TestTier.STATISTICAL,
                    severity=severity,
                    issue=f"Description contains '{matched_keyword}' (confidence: {best_confidence:.0%})",
                    confidence=best_confidence,
                    details={"matched_keyword": matched_keyword, "amount": amt},
                )
            )

    if entries_with_desc == 0:
        return TestResult(
            test_name="Suspicious Keywords",
            test_key="suspicious_keywords",
            test_tier=TestTier.STATISTICAL,
            entries_flagged=0,
            total_entries=len(entries),
            flag_rate=0.0,
            severity=Severity.LOW,
            skipped=True,
            description="No entries have description data.",
            flagged_entries=[],
        )

    flag_rate = len(flagged) / max(len(entries), 1)
    return TestResult(
        test_name="Suspicious Keywords",
        test_key="suspicious_keywords",
        test_tier=TestTier.STATISTICAL,
        entries_flagged=len(flagged),
        total_entries=len(entries),
        flag_rate=flag_rate,
        severity=Severity.MEDIUM,
        description="Flags entries with descriptions containing audit-sensitive keywords.",
        flagged_entries=flagged,
    )


def _holiday_description(config: JETestingConfig) -> str:
    """T19 description, naming the auditor's calendar changes when there are any."""
    text = (
        "Flags entries posted on US federal holidays (calendar per 5 U.S.C. 6103). Testing postings made "
        "when offices are normally closed is a Paciolus convention, not a test named by ISA 240 or AS 2401. "
        "Columbus Day and Veterans Day are flagged LOW."
    )
    if config.holiday_excluded_names:
        text += f" Excluded by the auditor: {', '.join(config.holiday_excluded_names)}."
    if config.holiday_additional_dates:
        text += f" Client closure days added: {len(config.holiday_additional_dates)}."
    return text


# =============================================================================
# T19 — HOLIDAY POSTINGS (Paciolus convention)
# =============================================================================


def test_holiday_postings(
    entries: list[JournalEntry],
    config: JETestingConfig,
) -> TestResult:
    """T19: Flag entries posted on public holidays.

    Complements T7 (Weekend Postings). Postings made when offices are
    normally closed may warrant scrutiny; ISA 240 and AS 2401 do not name
    holiday postings specifically, so this test is a Paciolus convention.

    Detects the period year(s) from entry dates and generates the US federal
    holiday calendar (5 U.S.C. 6103). Weights severity by amount (same
    pattern as T7).

    Columbus Day and Veterans Day postings are flagged LOW whatever the amount, because most businesses are
    open on them. The auditor's calendar for the client applies on top: excluded holidays are not flagged,
    added closure days are flagged like a holiday.
    """
    if not config.holiday_posting_enabled:
        return TestResult(
            test_name="Holiday Postings",
            test_key="holiday_postings",
            test_tier=TestTier.STATISTICAL,
            entries_flagged=0,
            total_entries=len(entries),
            flag_rate=0.0,
            severity=Severity.LOW,
            skipped=True,
            description="Holiday posting test disabled.",
        )

    # Detect year(s) from entry dates
    years: set[int] = set()
    for e in entries:
        d = parse_date(e.posting_date) or parse_date(e.entry_date)
        if d is not None:
            years.add(d.year)

    if not years:
        return TestResult(
            test_name="Holiday Postings",
            test_key="holiday_postings",
            test_tier=TestTier.STATISTICAL,
            entries_flagged=0,
            total_entries=len(entries),
            flag_rate=0.0,
            severity=Severity.LOW,
            skipped=True,
            description="No parseable dates found — holiday test skipped.",
        )

    # Generate holiday calendar for detected years, then apply the auditor's calendar
    excluded = set(config.holiday_excluded_names)
    holidays = {d: n for d, n in get_holiday_dates(years).items() if holiday_base_name(n) not in excluded}
    for closure in config.holiday_additional_dates:
        holidays.setdefault(closure, "Client closure day")

    flagged: list[FlaggedEntry] = []
    for e in entries:
        d = parse_date(e.posting_date) or parse_date(e.entry_date)
        if d is None:
            continue
        holiday_name = holidays.get(d)
        if holiday_name is None:
            continue

        amt = e.abs_amount
        commonly_worked = holiday_base_name(holiday_name) in COMMONLY_WORKED_HOLIDAYS
        if commonly_worked:
            severity = Severity.LOW
        elif amt >= config.holiday_large_amount_threshold:
            severity = Severity.HIGH
        elif amt >= config.holiday_large_amount_threshold / LARGE_AMOUNT_MEDIUM_DIVISOR:
            severity = Severity.MEDIUM
        else:
            severity = Severity.LOW

        flagged.append(
            FlaggedEntry(
                entry=e,
                test_name="Holiday Postings",
                test_key="holiday_postings",
                test_tier=TestTier.STATISTICAL,
                severity=severity,
                issue=(
                    f"Entry posted on {holiday_name} ({d.isoformat()}), amount: ${amt:,.2f}"
                    + (" (most businesses are open on this holiday)" if commonly_worked else "")
                ),
                confidence=0.5 if commonly_worked else 0.85,
                details={
                    "holiday": holiday_name,
                    "date": d.isoformat(),
                    "amount": amt,
                    "commonly_worked_holiday": commonly_worked,
                },
            )
        )

    flag_rate = len(flagged) / max(len(entries), 1)
    return TestResult(
        test_name="Holiday Postings",
        test_key="holiday_postings",
        test_tier=TestTier.STATISTICAL,
        entries_flagged=len(flagged),
        total_entries=len(entries),
        flag_rate=flag_rate,
        severity=Severity.LOW,
        description=_holiday_description(config),
        flagged_entries=flagged,
    )


# =============================================================================
# TIER 3 — ADVANCED / FRAUD INDICATORS (T14-T18)
# =============================================================================


def _categorize_reversal(
    first_date: date,
    second_date: date,
    cross_account: bool,
) -> tuple[str, Severity, float, str]:
    """Classify a reciprocal pair by timing relative to the
    period boundary and return (category, severity, confidence, note).

    Three tiers:
      * ``same_period``: both dates in the same calendar month — no period
        boundary crossed. Round-tripping indicator, high suspicion.
      * ``accrual_reversal``: second entry lands on day 1 of the month
        immediately after the first entry's month. Matches the standard
        accrual-reversal convention (post Dec 31, reverse Jan 1). Low
        suspicion; flagged as informational.
      * ``cross_month``: any other cross-month reversal — suggests
        backdating or manual adjustments that cross a close boundary.
        Medium suspicion.

    Cross-account pairs upgrade severity by one tier because posting an
    offsetting entry to a different account is a stronger round-tripping
    indicator than a self-reversal.
    """
    early, late = sorted((first_date, second_date))

    same_month = early.year == late.year and early.month == late.month
    # Day 1 of the month right after ``early`` — wrap across year boundary.
    next_month = early.month + 1 if early.month < 12 else 1
    next_year = early.year if early.month < 12 else early.year + 1
    is_next_month_day_one = late.year == next_year and late.month == next_month and late.day == 1

    if same_month:
        category = "same_period"
        severity = Severity.HIGH if cross_account else Severity.MEDIUM
        confidence = 0.9 if cross_account else 0.7
        note = "same-period" + (" cross-account" if cross_account else "")
    elif is_next_month_day_one:
        category = "accrual_reversal"
        # Accrual reversals are standard bookkeeping; low-suspicion unless
        # also cross-account (then bump to medium as a softer flag than
        # a same-period cross-account pair).
        severity = Severity.MEDIUM if cross_account else Severity.LOW
        confidence = 0.55 if cross_account else 0.35
        note = "next-month day-1 accrual reversal"
    else:
        category = "cross_month"
        severity = Severity.HIGH if cross_account else Severity.MEDIUM
        confidence = 0.8 if cross_account else 0.6
        note = "cross-month" + (" cross-account" if cross_account else "")

    return category, severity, confidence, note


def test_reciprocal_entries(
    entries: list[JournalEntry],
    config: JETestingConfig,
) -> TestResult:
    """T14: Flag matching debit/credit pairs posted close together.

    Detects potential round-tripping: a debit to Account A followed by
    a credit of the same amount within a configurable time window.
    Enhanced: detects cross-account patterns.

    Categorizes pairs by period boundary position so that
    standard accrual reversals (day 1 of the following month) are not
    treated with the same weight as same-period round-tripping. Output
    carries a ``reversal_category`` field for downstream risk scoring.
    """
    if not config.reciprocal_enabled:
        return TestResult(
            test_name="Reciprocal Entries",
            test_key="reciprocal_entries",
            test_tier=TestTier.ADVANCED,
            entries_flagged=0,
            total_entries=len(entries),
            flag_rate=0.0,
            severity=Severity.LOW,
            skipped=True,
            description="Test disabled.",
            flagged_entries=[],
        )

    # Index entries by absolute amount, rounded half-up to the cent (built-in round() is half-to-even, so
    # 1250.005 would miss the 1250.01 bucket).
    amount_buckets: dict[Decimal, list[JournalEntry]] = {}
    for e in entries:
        amt = quantize_monetary(e.abs_amount)
        if float(amt) < config.reciprocal_min_amount:
            continue
        amount_buckets.setdefault(amt, []).append(e)

    # One flagged entry per row, with its partners through a pair group listed once on the result, so memory
    # and response size grow with rows, not pairs (340 same-day entries make 230,520 pair flags).
    flagged: list[FlaggedEntry] = []
    pair_groups: list[dict] = []
    window = config.reciprocal_days_window

    for amt, bucket in amount_buckets.items():
        if len(bucket) < 2:
            continue
        group_id = f"R{len(pair_groups) + 1}"
        rows = _reciprocal_rows(bucket, window)
        if not rows:
            continue
        group_pairs = 0
        members: list[dict] = []
        for entry, e_date, side, classes, days_min in rows:
            partners = sum(n for n in classes.values())
            group_pairs += partners
            breakdown = [
                {
                    "reversal_category": category,
                    "cross_account": cross,
                    "severity": severity.value,
                    "confidence": confidence,
                    "pairs": n,
                }
                for (category, cross, severity, confidence), n in sorted(
                    classes.items(), key=lambda kv: (-_SEVERITY_RANK[kv[0][2]], -kv[0][3], kv[0][0], kv[0][1])
                )
            ]
            top = breakdown[0]
            by_severity = {s.value: 0 for s in (Severity.HIGH, Severity.MEDIUM, Severity.LOW)}
            for b in breakdown:
                by_severity[b["severity"]] += b["pairs"]
            cross_partners = sum(b["pairs"] for b in breakdown if b["cross_account"])
            classes_text = ", ".join(
                f"{b['pairs']} {b['reversal_category'].replace('_', '-')}{' cross-account' if b['cross_account'] else ''}"
                for b in breakdown
            )
            flagged.append(
                FlaggedEntry(
                    entry=entry,
                    test_name="Reciprocal Entries",
                    test_key="reciprocal_entries",
                    test_tier=TestTier.ADVANCED,
                    severity=Severity(top["severity"]),
                    issue=(
                        f"Matching pairs: ${amt:,.2f} with {partners} partner"
                        f"{'' if partners == 1 else 's'} within {window} days in group {group_id} ({classes_text})"
                    ),
                    confidence=top["confidence"],
                    details={
                        "matched_amount": amt,
                        "pair_group": group_id,
                        "partner_count": partners,
                        "days_apart": days_min,
                        "cross_account": cross_partners > 0,
                        "cross_account_partners": cross_partners,
                        "reversal_category": top["reversal_category"],
                        "pairs_by_category": breakdown,
                        # The composite score, its severity counts and the memo's preparer table count two
                        # flags per pair (one on each row); they read this figure.
                        "pair_flags_by_severity": by_severity,
                    },
                )
            )
            members.append(
                {
                    "row_number": entry.row_number,
                    "side": side,
                    "date": e_date.isoformat(),
                    "entry_id": entry.entry_id or None,
                    "account": entry.account,
                }
            )
        # Each pair is counted once from each of its two rows.
        pair_groups.append(
            {
                "group_id": group_id,
                "amount": amt,
                "window_days": window,
                "dates": sorted({m["date"] for m in members}),
                "rule": RECIPROCAL_PAIR_RULE.format(window=window),
                "members": members,
                "pair_count": group_pairs // 2,
            }
        )

    # Count rows, not pairs (each flagged row appears once).
    rows_flagged = len(flagged)
    flag_rate = rows_flagged / max(len(entries), 1)
    return TestResult(
        test_name="Reciprocal Entries",
        test_key="reciprocal_entries",
        test_tier=TestTier.ADVANCED,
        entries_flagged=rows_flagged,
        total_entries=len(entries),
        flag_rate=flag_rate,
        severity=Severity.HIGH,
        description=(
            f"Flags matching debit/credit pairs within {config.reciprocal_days_window} days "
            "(round-tripping indicator). Each pair is categorized by timing: same period, "
            "accrual reversal or cross-month."
        ),
        flagged_entries=flagged,
        pair_groups=pair_groups,
    )


_SEVERITY_RANK = {Severity.HIGH: 3, Severity.MEDIUM: 2, Severity.LOW: 1}

# The rule that rebuilds every pair of a reciprocal group from its member list.
RECIPROCAL_PAIR_RULE = (
    "A debit member and a credit member pair when they are different rows, are not the two sides "
    "of one entry (same entry ID), and their dates are at most {window} days apart. A member on "
    "both sides pairs either way, once."
)


def _reciprocal_rows(
    bucket: list[JournalEntry], window: int
) -> list[tuple[JournalEntry, date, str, Counter[tuple[str, bool, Severity, float]], int]]:
    """Rows of one amount bucket that have reciprocal partners, without listing pairs.

    For each row: (entry, date, side, partner counts by (category, cross_account, severity, confidence),
    fewest days to a partner). A pair is a debit line and a credit line of the bucket that are different
    rows, not two sides of one entry ID, both dated, at most ``window`` days apart. Partners are counted per
    date from per-date tallies by account and entry ID, so cost grows with rows x dates in the window, never
    with pairs. Rows are assumed to have distinct row numbers (the parser numbers them); a bucket where they
    don't falls back to comparing every debit with every credit.
    """
    dated: list[tuple[JournalEntry, date]] = []
    for e in bucket:
        d = parse_date(e.posting_date or e.entry_date)
        if d:
            dated.append((e, d))
    if window < 0 or len(dated) < 2:
        return []
    if len({e.row_number for e, _ in dated}) != len(dated):
        return _reciprocal_rows_by_comparison(dated, window)

    # Tallies per side set: "debit" lines, "credit" lines, and lines on both.
    def tally(selected: list[tuple[JournalEntry, date]]) -> dict[date, tuple[int, Counter, Counter, Counter]]:
        out: dict[date, tuple[int, Counter, Counter, Counter]] = {}
        for e, d in selected:
            total, by_acct, by_eid, by_eid_acct = out.get(d) or (0, Counter(), Counter(), Counter())
            by_acct[e.account] += 1
            if e.entry_id:
                by_eid[e.entry_id] += 1
                by_eid_acct[(e.entry_id, e.account)] += 1
            out[d] = (total + 1, by_acct, by_eid, by_eid_acct)
        return out

    debit_t = tally([(e, d) for e, d in dated if e.is_debit])
    credit_t = tally([(e, d) for e, d in dated if e.is_credit])
    both_t = tally([(e, d) for e, d in dated if e.is_debit and e.is_credit])
    all_dates = sorted(set(debit_t) | set(credit_t))

    def partners_on(
        t: dict[date, tuple[int, Counter, Counter, Counter]], e: JournalEntry, d: date, other: date, member: bool
    ) -> tuple[int, int]:
        """(partners, same-account partners) of ``e`` among one tally's lines on ``other``."""
        cell = t.get(other)
        if cell is None:
            return 0, 0
        total, by_acct, by_eid, by_eid_acct = cell
        n = total
        same = by_acct.get(e.account, 0)
        if e.entry_id:
            n -= by_eid.get(e.entry_id, 0)
            same -= by_eid_acct.get((e.entry_id, e.account), 0)
        elif member and other == d:
            # The line itself (no entry ID removed it above).
            n -= 1
            same -= 1
        return n, same

    result = []
    for e, d in dated:
        is_d = e.is_debit
        is_c = e.is_credit
        if not (is_d or is_c):
            continue
        classes: Counter[tuple[str, bool, Severity, float]] = Counter()
        days_min: Optional[int] = None
        lo = bisect_left(all_dates, d - timedelta(days=window))
        hi = bisect_right(all_dates, d + timedelta(days=window))
        for other in all_dates[lo:hi]:
            n = same = 0
            if is_d:
                a, b = partners_on(credit_t, e, d, other, is_c)
                n, same = n + a, same + b
            if is_c:
                a, b = partners_on(debit_t, e, d, other, is_d)
                n, same = n + a, same + b
            if is_d and is_c:
                # A two-sided partner is counted from both tallies; it is one pair.
                a, b = partners_on(both_t, e, d, other, True)
                n, same = n - a, same - b
            if n <= 0:
                continue
            days = abs((other - d).days)
            days_min = days if days_min is None else min(days_min, days)
            cross = n - same
            for is_cross, count in ((True, cross), (False, same)):
                if count:
                    category, severity, confidence, _note = _categorize_reversal(d, other, is_cross)
                    classes[(category, is_cross, severity, confidence)] += count
        if classes and days_min is not None:
            side = "both" if (is_d and is_c) else ("debit" if is_d else "credit")
            result.append((e, d, side, classes, days_min))
    return result


def _reciprocal_rows_by_comparison(
    dated: list[tuple[JournalEntry, date]], window: int
) -> list[tuple[JournalEntry, date, str, Counter[tuple[str, bool, Severity, float]], int]]:
    """The old debit x credit loop, kept for a bucket with repeated row numbers.

    Pairs are keyed by row-number pair ; each row
    number is reported once (its first line). Not reached for parsed uploads.
    """
    seen: set[tuple[int, int]] = set()
    by_row: dict[int, tuple[JournalEntry, date, set[str], Counter, int]] = {}
    for d_entry, d_date in dated:
        if not d_entry.is_debit:
            continue
        for c_entry, c_date in dated:
            if not c_entry.is_credit or d_entry.row_number == c_entry.row_number:
                continue
            if d_entry.entry_id and d_entry.entry_id == c_entry.entry_id:
                continue
            key = (min(d_entry.row_number, c_entry.row_number), max(d_entry.row_number, c_entry.row_number))
            if key in seen:
                continue
            days = abs((d_date - c_date).days)
            if days > window:
                continue
            seen.add(key)
            cross = d_entry.account != c_entry.account
            category, severity, confidence, _note = _categorize_reversal(d_date, c_date, cross)
            for entry, e_date, side in ((d_entry, d_date, "debit"), (c_entry, c_date, "credit")):
                rec = by_row.get(entry.row_number)
                if rec is None:
                    rec = (entry, e_date, set(), Counter(), days)
                    by_row[entry.row_number] = rec
                rec[2].add(side)
                rec[3][(category, cross, severity, confidence)] += 1
                if days < rec[4]:
                    by_row[entry.row_number] = (rec[0], rec[1], rec[2], rec[3], days)
    out = []
    for entry, e_date, _sides, classes, days_min in by_row.values():
        side = "both" if (entry.is_debit and entry.is_credit) else ("debit" if entry.is_debit else "credit")
        out.append((entry, e_date, side, classes, days_min))
    return out


# A split is HIGH only when it has at most this many pieces, each at
# least this share of the threshold (Paciolus convention).
_SPLIT_MAX_PIECES = 5
_SPLIT_MIN_PIECE_SHARE = Decimal("0.10")


def test_just_below_threshold(
    entries: list[JournalEntry],
    config: JETestingConfig,
) -> TestResult:
    """T15: Flag entries just below common approval thresholds.

    Entries clustering just below $5K, $10K, $25K, $50K, $100K may indicate
    intentional structuring to avoid approval requirements.
    Enhanced: detects split transactions to same account summing above threshold.
    """
    if not config.threshold_proximity_enabled:
        return TestResult(
            test_name="Just-Below-Threshold",
            test_key="just_below_threshold",
            test_tier=TestTier.ADVANCED,
            entries_flagged=0,
            total_entries=len(entries),
            flag_rate=0.0,
            severity=Severity.LOW,
            skipped=True,
            description="Test disabled.",
            flagged_entries=[],
        )

    flagged: list[FlaggedEntry] = []
    margin = config.threshold_proximity_pct

    for e in entries:
        amt = e.abs_amount
        if amt == 0:
            continue

        for threshold in config.approval_thresholds:
            t = Decimal(str(threshold))
            lower_bound = t * (1 - Decimal(str(margin)))
            if lower_bound <= amt < t:
                severity = Severity.HIGH if threshold >= THRESHOLD_HIGH_LIMIT else Severity.MEDIUM
                flagged.append(
                    FlaggedEntry(
                        entry=e,
                        test_name="Just-Below-Threshold",
                        test_key="just_below_threshold",
                        test_tier=TestTier.ADVANCED,
                        severity=severity,
                        issue=f"Amount ${amt:,.2f} is {((t - amt) / t):.1%} below ${t:,.0f} threshold",
                        confidence=0.8,
                        details={
                            "amount": float(amt),
                            "threshold": float(t),
                            "gap_pct": float(round((t - amt) / t, 4)),
                        },
                    )
                )
                break  # Only flag once per entry (closest threshold)

    # Enhanced: detect split transactions, grouped by side. Summing a day's debits and credits to one
    # account together would call a $6K debit and its $6K reversal a $12K split.
    account_daily: dict[tuple[str, str, str], list[JournalEntry]] = {}
    for e in entries:
        d = e.posting_date or e.entry_date or ""
        if d and e.account and e.abs_amount > 0:
            side = "debit" if e.is_debit else "credit"
            key = (e.account.lower(), d, side)
            account_daily.setdefault(key, []).append(e)

    for (acct, day, _side), day_entries in account_daily.items():
        if len(day_entries) < 2:
            continue
        total = sum(e.abs_amount for e in day_entries)
        for threshold in config.approval_thresholds:
            if total > threshold and all(e.abs_amount < threshold for e in day_entries):
                # Split detected: individual entries below threshold, total above.
                # Severity follows the structuring pattern — a few
                # pieces, each a meaningful part of the limit. A busy account's
                # routine volume (fourteen $100-$1,500 cash entries in a day)
                # meets the same arithmetic and stays flagged, at MEDIUM. The
                # split heuristic and both cut-offs are Paciolus conventions.
                looks_structured = len(day_entries) <= _SPLIT_MAX_PIECES and all(
                    e.abs_amount >= Decimal(str(threshold)) * _SPLIT_MIN_PIECE_SHARE for e in day_entries
                )
                split_severity = Severity.HIGH if looks_structured else Severity.MEDIUM
                for e in day_entries:
                    flagged.append(
                        FlaggedEntry(
                            entry=e,
                            test_name="Just-Below-Threshold",
                            test_key="just_below_threshold",
                            test_tier=TestTier.ADVANCED,
                            severity=split_severity,
                            issue=f"Potential split: {len(day_entries)} entries to '{acct}' on {day} total ${total:,.2f} (>${threshold:,.0f} threshold)",
                            confidence=0.85,
                            details={
                                "split_total": total,
                                "threshold": threshold,
                                "entry_count": len(day_entries),
                                "date": day,
                            },
                        )
                    )
                break

    # A row both just below a threshold and part of a split carries two flags; count rows, not flags, or
    # flag_rate could exceed 1.
    rows_flagged = len({f.entry.row_number for f in flagged})
    flag_rate = rows_flagged / max(len(entries), 1)
    return TestResult(
        test_name="Just-Below-Threshold",
        test_key="just_below_threshold",
        test_tier=TestTier.ADVANCED,
        entries_flagged=rows_flagged,
        total_entries=len(entries),
        flag_rate=flag_rate,
        severity=Severity.HIGH,
        description="Flags entries just below approval thresholds and split transactions.",
        flagged_entries=flagged,
    )


def test_account_frequency_anomaly(
    entries: list[JournalEntry],
    config: JETestingConfig,
) -> TestResult:
    """T16: Flag accounts receiving entries at unusual frequency.

    Calculates monthly posting frequency per account and flags
    months where frequency deviates significantly from the norm.
    """
    if not config.frequency_anomaly_enabled:
        return TestResult(
            test_name="Account Frequency Anomaly",
            test_key="account_frequency_anomaly",
            test_tier=TestTier.ADVANCED,
            entries_flagged=0,
            total_entries=len(entries),
            flag_rate=0.0,
            severity=Severity.LOW,
            skipped=True,
            description="Test disabled.",
            flagged_entries=[],
        )

    # Group entries by (account, month)
    account_months: dict[str, dict[str, list[JournalEntry]]] = {}
    for e in entries:
        if not e.account:
            continue
        d = parse_date(e.posting_date or e.entry_date)
        if not d:
            continue
        month_key = f"{d.year}-{d.month:02d}"
        acct = e.account.lower()
        account_months.setdefault(acct, {}).setdefault(month_key, []).append(e)

    flagged: list[FlaggedEntry] = []

    for acct, months in account_months.items():
        if len(months) < config.frequency_anomaly_min_periods:
            continue

        counts = [len(entries_list) for entries_list in months.values()]
        if len(counts) < 2:
            continue

        mean_freq = statistics.mean(counts)
        stdev_freq = statistics.stdev(counts) if len(counts) > 1 else 0

        if stdev_freq == 0:
            continue

        threshold = mean_freq + (config.frequency_anomaly_stddev * stdev_freq)

        for month_key, month_entries in months.items():
            count = len(month_entries)
            if count > threshold:
                z_score = (count - mean_freq) / stdev_freq
                severity = Severity.HIGH if z_score > FREQUENCY_HIGH_ZSCORE else Severity.MEDIUM
                # Flag the largest entry in the anomalous month as representative
                representative = max(month_entries, key=lambda e: e.abs_amount)
                flagged.append(
                    FlaggedEntry(
                        entry=representative,
                        test_name="Account Frequency Anomaly",
                        test_key="account_frequency_anomaly",
                        test_tier=TestTier.ADVANCED,
                        severity=severity,
                        issue=f"Account '{acct}' had {count} entries in {month_key} (avg: {mean_freq:.1f}, z-score: {z_score:.1f})",
                        confidence=min(z_score / 5.0, 1.0),
                        details={
                            "account": acct,
                            "month": month_key,
                            "count": count,
                            "mean": round(mean_freq, 1),
                            "z_score": round(z_score, 2),
                        },
                    )
                )

    flag_rate = len(flagged) / max(len(entries), 1)
    return TestResult(
        test_name="Account Frequency Anomaly",
        test_key="account_frequency_anomaly",
        test_tier=TestTier.ADVANCED,
        entries_flagged=len(flagged),
        total_entries=len(entries),
        flag_rate=flag_rate,
        severity=Severity.MEDIUM,
        description=f"Flags accounts with monthly posting frequency >{config.frequency_anomaly_stddev:g} std devs above normal.",
        flagged_entries=flagged,
    )


def test_description_length_anomaly(
    entries: list[JournalEntry],
    config: JETestingConfig,
) -> TestResult:
    """T17: Flag entries with unusually short or blank descriptions.

    Calculates average description length per account and flags entries
    that are significantly shorter than the account norm.
    """
    if not config.desc_length_enabled:
        return TestResult(
            test_name="Description Length Anomaly",
            test_key="description_length_anomaly",
            test_tier=TestTier.ADVANCED,
            entries_flagged=0,
            total_entries=len(entries),
            flag_rate=0.0,
            severity=Severity.LOW,
            skipped=True,
            description="Test disabled.",
            flagged_entries=[],
        )

    # Group description lengths by account
    account_desc: dict[str, list[tuple[int, JournalEntry]]] = {}
    entries_with_desc = 0
    for e in entries:
        if not e.account:
            continue
        acct = e.account.lower()
        desc_len = len((e.description or "").strip())
        if e.description is not None:
            entries_with_desc += 1
        account_desc.setdefault(acct, []).append((desc_len, e))

    if entries_with_desc == 0:
        return TestResult(
            test_name="Description Length Anomaly",
            test_key="description_length_anomaly",
            test_tier=TestTier.ADVANCED,
            entries_flagged=0,
            total_entries=len(entries),
            flag_rate=0.0,
            severity=Severity.LOW,
            skipped=True,
            description="No entries have description data.",
            flagged_entries=[],
        )

    flagged: list[FlaggedEntry] = []

    for acct, desc_entries in account_desc.items():
        if len(desc_entries) < config.desc_length_min_entries:
            continue

        lengths = [d for d, _ in desc_entries]
        non_zero_lengths = [l for l in lengths if l > 0]

        if len(non_zero_lengths) < 2:
            continue

        mean_len = statistics.mean(non_zero_lengths)
        stdev_len = statistics.stdev(non_zero_lengths) if len(non_zero_lengths) > 1 else 0

        # Flag blank descriptions when account typically has them
        if mean_len > DESC_LENGTH_MIN_MEAN:
            for desc_len, e in desc_entries:
                if desc_len == 0:
                    flagged.append(
                        FlaggedEntry(
                            entry=e,
                            test_name="Description Length Anomaly",
                            test_key="description_length_anomaly",
                            test_tier=TestTier.ADVANCED,
                            severity=Severity.MEDIUM,
                            issue=f"Blank description for account '{acct}' (avg length: {mean_len:.0f} chars)",
                            confidence=0.8,
                            details={"account": acct, "desc_length": 0, "mean_length": round(mean_len, 1)},
                        )
                    )
                elif stdev_len > 0:
                    z_score = (mean_len - desc_len) / stdev_len
                    if z_score > config.desc_length_stddev and desc_len < mean_len * DESC_LENGTH_SHORT_SHARE:
                        flagged.append(
                            FlaggedEntry(
                                entry=e,
                                test_name="Description Length Anomaly",
                                test_key="description_length_anomaly",
                                test_tier=TestTier.ADVANCED,
                                severity=Severity.LOW,
                                issue=f"Short description ({desc_len} chars) for account '{acct}' (avg: {mean_len:.0f} chars)",
                                confidence=min(z_score / 4.0, 1.0),
                                details={
                                    "account": acct,
                                    "desc_length": desc_len,
                                    "mean_length": round(mean_len, 1),
                                    "z_score": round(z_score, 2),
                                },
                            )
                        )

    flag_rate = len(flagged) / max(len(entries), 1)
    return TestResult(
        test_name="Description Length Anomaly",
        test_key="description_length_anomaly",
        test_tier=TestTier.ADVANCED,
        entries_flagged=len(flagged),
        total_entries=len(entries),
        flag_rate=flag_rate,
        severity=Severity.MEDIUM,
        description="Flags entries with unusually short or blank descriptions vs account norms.",
        flagged_entries=flagged,
    )


_UNUSUAL_COMBO_HIGH_MIN_ENTRIES = 100  # Journal entries needed before a rare pairing can be HIGH


def test_unusual_account_combinations(
    entries: list[JournalEntry],
    config: JETestingConfig,
) -> TestResult:
    """T18: Flag rarely-seen debit/credit account pairings.

    Groups entries by entry_id to identify which accounts appear together
    in journal entries, then flags rare combinations.
    """
    if not config.unusual_combo_enabled:
        return TestResult(
            test_name="Unusual Account Combinations",
            test_key="unusual_account_combinations",
            test_tier=TestTier.ADVANCED,
            entries_flagged=0,
            total_entries=len(entries),
            flag_rate=0.0,
            severity=Severity.LOW,
            skipped=True,
            description="Test disabled.",
            flagged_entries=[],
        )

    # Group entries by entry_id
    id_groups: dict[str, list[JournalEntry]] = {}
    for e in entries:
        if e.entry_id:
            id_groups.setdefault(e.entry_id.strip(), []).append(e)

    if len(id_groups) < config.unusual_combo_min_total_entries:
        return TestResult(
            test_name="Unusual Account Combinations",
            test_key="unusual_account_combinations",
            test_tier=TestTier.ADVANCED,
            entries_flagged=0,
            total_entries=len(entries),
            flag_rate=0.0,
            severity=Severity.LOW,
            skipped=True,
            description=(
                f"Population too small: needs at least {config.unusual_combo_min_total_entries} "
                f"journal entries with an entry ID; found {len(id_groups)}. In a smaller ledger almost every "
                "account pairing is rare, so flags would reflect size, not risk."
            ),
            flagged_entries=[],
        )

    # Count account pair frequencies. Each pair records the journal
    # IDs it appears in, not every line of those journals — a compound journal
    # of g lines held ~g³/4 line references (250 MiB at 500 lines). Lines are
    # resolved from id_groups only for the rare pairs.
    pair_counts: dict[tuple[str, str], int] = {}
    pair_groups: dict[tuple[str, str], list[str]] = {}

    for entry_id, group in id_groups.items():
        debit_accounts = sorted(set(e.account.lower() for e in group if e.is_debit and e.account))
        credit_accounts = sorted(set(e.account.lower() for e in group if e.is_credit and e.account))

        for da in debit_accounts:
            for ca in credit_accounts:
                pair = (da, ca)
                pair_counts[pair] = pair_counts.get(pair, 0) + 1
                pair_groups.setdefault(pair, []).append(entry_id)

    flagged: list[FlaggedEntry] = []
    flagged_rows: set[int] = set()
    large_population = len(id_groups) >= _UNUSUAL_COMBO_HIGH_MIN_ENTRIES

    # A journal whose lines have all been visited has every row in flagged_rows,
    # so a later rare pair from it adds nothing; skip it rather than rescan.
    visited_groups: set[str] = set()

    for pair, count in pair_counts.items():
        if count <= config.unusual_combo_max_frequency:
            gids = [gid for gid in pair_groups[pair] if gid not in visited_groups]
            visited_groups.update(gids)
            for e in chain.from_iterable(id_groups[gid] for gid in gids):
                if e.row_number in flagged_rows:
                    continue
                flagged_rows.add(e.row_number)
                # Rarity only means something in a population large
                # enough for pairings to repeat; below that every pairing is
                # "rare", so large ones stay MEDIUM (Paciolus convention).
                severity = (
                    Severity.HIGH if e.abs_amount > UNUSUAL_COMBO_HIGH_AMOUNT and large_population else Severity.MEDIUM
                )
                flagged.append(
                    FlaggedEntry(
                        entry=e,
                        test_name="Unusual Account Combinations",
                        test_key="unusual_account_combinations",
                        test_tier=TestTier.ADVANCED,
                        severity=severity,
                        issue=f"Rare account pairing: DR '{pair[0]}' / CR '{pair[1]}' (seen {count}x)",
                        confidence=0.7 if count == 1 else 0.5,
                        details={"debit_account": pair[0], "credit_account": pair[1], "pair_frequency": count},
                    )
                )

    flag_rate = len(flagged) / max(len(entries), 1)
    return TestResult(
        test_name="Unusual Account Combinations",
        test_key="unusual_account_combinations",
        test_tier=TestTier.ADVANCED,
        entries_flagged=len(flagged),
        total_entries=len(entries),
        flag_rate=flag_rate,
        severity=Severity.MEDIUM,
        description=f"Flags journal entries with account pairings seen <={config.unusual_combo_max_frequency} times.",
        flagged_entries=flagged,
    )


# =============================================================================
# STRATIFIED SAMPLING ENGINE
# =============================================================================


def _amount_range_label(amt: float) -> str:
    """Classify amount into a range bucket for stratification."""
    if amt < 100:
        return "$0-$100"
    elif amt < 1000:
        return "$100-$1K"
    elif amt < 10000:
        return "$1K-$10K"
    elif amt < 100000:
        return "$10K-$100K"
    else:
        return "$100K+"


def preview_sampling_strata(
    entries: list[JournalEntry],
    stratify_by: list[str],
) -> list[dict]:
    """Preview stratum counts without running sampling.

    Args:
        entries: Parsed journal entries
        stratify_by: List of criteria: "account", "amount_range", "period", "user"

    Returns list of strata dicts with name, criteria, and population_size.
    """
    strata: dict[str, list[JournalEntry]] = {}

    for e in entries:
        keys = []
        for criterion in stratify_by:
            if criterion == "account":
                keys.append(e.account or "Unknown")
            elif criterion == "amount_range":
                keys.append(_amount_range_label(float(e.abs_amount)))
            elif criterion == "period":
                d = parse_date(e.posting_date or e.entry_date)
                keys.append(f"{d.year}-{d.month:02d}" if d else "Unknown")
            elif criterion == "user":
                keys.append(e.posted_by or "Unknown")

        stratum_key = " | ".join(keys) if keys else "All"
        strata.setdefault(stratum_key, []).append(e)

    return [
        {"name": key, "criteria": " & ".join(stratify_by), "population_size": len(group)}
        for key, group in sorted(strata.items(), key=lambda x: -len(x[1]))
    ]


def _selection_rank(seed: str, row_number: int) -> bytes:
    """A line's place in the draw: the SHA-256 digest of "seed:row number"."""
    return hashlib.sha256(f"{seed}:{row_number}".encode()).digest()


def run_stratified_sampling(
    entries: list[JournalEntry],
    stratify_by: list[str],
    sample_rate: float = 0.10,
    fixed_per_stratum: Optional[int] = None,
    seed: Optional[str] = None,
) -> SamplingResult:
    """Run stratified random sampling from a recorded seed.

    Each line is ranked by the SHA-256 digest of the seed and its row number, and each stratum's sample is
    its lowest-ranked lines. The seed is cryptographically random, so the draw is random; given the seed, it
    can be repeated here or re-performed with any tool that computes SHA-256.

    Args:
        entries: Full population of journal entries
        stratify_by: Stratification criteria
        sample_rate: Percentage to sample (0.0-1.0), used if fixed_per_stratum is None
        fixed_per_stratum: Fixed count per stratum (overrides sample_rate)
        seed: The seed of an earlier run, to repeat its selection; a new one is drawn when None

    Returns SamplingResult with strata and sampled entries.
    """
    sampling_seed = seed.lower() if seed else secrets.token_hex(16)

    # Build strata
    strata_groups: dict[str, list[JournalEntry]] = {}
    for e in entries:
        keys = []
        for criterion in stratify_by:
            if criterion == "account":
                keys.append(e.account or "Unknown")
            elif criterion == "amount_range":
                keys.append(_amount_range_label(float(e.abs_amount)))
            elif criterion == "period":
                d = parse_date(e.posting_date or e.entry_date)
                keys.append(f"{d.year}-{d.month:02d}" if d else "Unknown")
            elif criterion == "user":
                keys.append(e.posted_by or "Unknown")
        stratum_key = " | ".join(keys) if keys else "All"
        strata_groups.setdefault(stratum_key, []).append(e)

    strata_results: list[SamplingStratum] = []
    all_sampled: list[JournalEntry] = []

    for stratum_name, population in sorted(strata_groups.items()):
        pop_size = len(population)
        if fixed_per_stratum is not None:
            sample_size = min(fixed_per_stratum, pop_size)
        else:
            sample_size = max(1, round(pop_size * sample_rate))
            sample_size = min(sample_size, pop_size)

        sampled = sorted(population, key=lambda e: _selection_rank(sampling_seed, e.row_number))[:sample_size]
        sampled_rows = [e.row_number for e in sampled]

        strata_results.append(
            SamplingStratum(
                name=stratum_name,
                criteria=" & ".join(stratify_by),
                population_size=pop_size,
                sample_size=sample_size,
                sampled_rows=sampled_rows,
            )
        )
        all_sampled.extend(sampled)

    return SamplingResult(
        total_population=len(entries),
        total_sampled=len(all_sampled),
        strata=strata_results,
        sampled_entries=all_sampled,
        sampling_seed=sampling_seed,
        parameters={
            "stratify_by": stratify_by,
            "sample_rate": sample_rate,
            "fixed_per_stratum": fixed_per_stratum,
        },
    )


# =============================================================================
# TEST BATTERY
# =============================================================================


@with_parse_memo
def run_test_battery(
    entries: list[JournalEntry],
    config: Optional[JETestingConfig] = None,
) -> tuple[list[TestResult], Optional[BenfordResult]]:
    """Run all structural + statistical tests on the entries.

    Returns (test_results, benford_result).
    Benford result is separate because it contains detailed distribution data.
    """
    if config is None:
        config = JETestingConfig()

    results = [
        # Tier 1 — Structural (T1-T5)
        test_unbalanced_entries(entries, config),
        test_missing_fields(entries, config),
        test_duplicate_entries(entries, config),
        test_round_amounts(entries, config),
        test_unusual_amounts(entries, config),
    ]

    # Tier 1 — Statistical (T6-T8)
    benford_test_result, benford_data = test_benford_law(entries, config)
    results.append(benford_test_result)
    results.append(test_weekend_postings(entries, config))
    results.append(test_month_end_clustering(entries, config))

    # Tier 2 — User / Time / Pattern (T9-T13)
    results.append(test_single_user_high_volume(entries, config))
    results.append(test_after_hours_postings(entries, config))
    results.append(test_numbering_gaps(entries, config))
    results.append(test_backdated_entries(entries, config))
    results.append(test_suspicious_keywords(entries, config))

    # T19 — Holiday Postings (Paciolus convention)
    results.append(test_holiday_postings(entries, config))

    # Tier 3 — Advanced / Fraud Indicators (T14-T18)
    results.append(test_reciprocal_entries(entries, config))
    results.append(test_just_below_threshold(entries, config))
    results.append(test_account_frequency_anomaly(entries, config))
    results.append(test_description_length_anomaly(entries, config))
    results.append(test_unusual_account_combinations(entries, config))

    # Each result carries the thresholds it ran with.
    for tr in results:
        tr.parameters = config_parameters(JE_TEST_PARAMETERS, tr.test_key, config)

    return results, benford_data


def _je_test_weight_severity(tr: TestResult) -> str:
    """Severity used to weight a test in the composite average.

    A test that flags no entries is weighted as LOW. Benford's Law reports HIGH test severity on a
    nonconforming distribution even when no entry is flagged; weighting it HIGH would enlarge only the
    denominator and *lower* the score. The failure is scored by its own floor below instead.
    """
    return tr.severity.value if tr.flagged_entries else Severity.LOW.value


def calculate_composite_score(
    test_results: list[TestResult],
    total_entries: int,
) -> CompositeScore:
    """Calculate the composite diagnostic score from test results.

    Delegates to shared test aggregator, which applies the
    HIGH-severity floors. JE adds two structural floors.
    The score is a Paciolus convention — see ``shared/test_aggregator.py``.
    """
    result = _shared_calc_cs(test_results, total_entries, test_severity_accessor=_je_test_weight_severity)
    score = result.score
    basis = list(result.score_basis)

    # A ledger whose entries do not balance is a structural failure, but the flag-rate average would dilute
    # one unbalanced entry across 19 tests and rate a GL with a $250K out-of-balance entry LOW. Unbalanced
    # entries floor the score: any at all → Moderate, any over $1,000 (HIGH) → Elevated.
    unbalanced = next((tr for tr in test_results if tr.test_key == "unbalanced_entries"), None)
    if unbalanced is not None and unbalanced.flagged_entries:
        if any(fe.severity == Severity.HIGH for fe in unbalanced.flagged_entries):
            score = apply_score_floor(
                score,
                FLOOR_ELEVATED,
                "Raised to Elevated: at least one entry is out of balance by more than $1,000.",
                basis,
            )
        else:
            score = apply_score_floor(
                score, FLOOR_MODERATE, "Raised to Moderate: at least one entry is out of balance.", basis
            )

    # A nonconforming first-digit distribution (Nigrini 2012 MAD
    # bands) is a population-level indicator that may flag no single entry.
    benford = next((tr for tr in test_results if tr.test_key == "benford_law"), None)
    if benford is not None and benford.severity == Severity.HIGH:
        score = apply_score_floor(
            score,
            FLOOR_MODERATE,
            "Raised to Moderate: the first-digit distribution does not conform to Benford's Law.",
            basis,
        )

    return CompositeScore(
        score=score,
        risk_tier=score_to_risk_tier(score),
        tests_run=result.tests_run,
        total_entries=result.total_entries,
        total_flagged=result.total_flagged,
        flag_rate=result.flag_rate,
        flags_by_severity=result.flags_by_severity,
        top_findings=result.top_findings,
        top_flags=[{**f, "tool": "journal_entry_testing"} for f in result.top_flags],
        score_basis=basis,
    )


# =============================================================================
# ENGINE CLASS
# =============================================================================


class JETestingEngine(AuditEngineBase):
    """Journal Entry testing engine — extends AuditEngineBase."""

    def __init__(self, config: Optional[JETestingConfig] = None):
        super().__init__(config or JETestingConfig())

    def detect_columns(self, column_names: list[str]) -> Any:
        return detect_gl_columns(column_names)

    OVERRIDABLE_COLUMNS = (
        "date_column",
        "account_column",
        "debit_column",
        "credit_column",
        "amount_column",
        "description_column",
        "reference_column",
        "posted_by_column",
        "entry_id_column",
        "currency_column",
        "source_column",
        "entry_date_column",
        "posting_date_column",
    )

    def after_column_overrides(self, detection: Any, column_mapping: dict) -> None:
        # A mapped single amount column wins over mapped debit/credit columns.
        if "amount_column" in column_mapping:
            detection.has_separate_debit_credit = False
        elif "debit_column" in column_mapping or "credit_column" in column_mapping:
            detection.has_separate_debit_credit = True
        # Auto-detection sets this when it finds both dates; a hand mapping of both must set it here.
        if detection.entry_date_column and detection.posting_date_column:
            detection.has_dual_dates = True

    def parse_data(self, rows: list[dict], detection: Any) -> list:
        return parse_gl_entries(rows, detection)

    def run_quality_checks(self, entries: list, detection: Any) -> Any:
        return assess_data_quality(entries, detection)

    def enrich(self, entries: list) -> Any:
        return detect_multi_currency(entries)

    def run_tests(self, entries: list) -> Any:
        return run_test_battery(entries, self.config)

    def extract_test_results(self, test_output: Any) -> list:
        # run_test_battery returns (test_results, benford_data)
        return list(test_output[0])

    def methodology(self, test_results: list) -> MethodologyRecord:
        from shared.methodology_je_testing import JE_METHODOLOGY  # reads this module's constants

        return build_methodology_record(JE_METHODOLOGY, self.config, test_results)

    def compute_score(self, test_results: list, entry_count: int) -> Any:
        return calculate_composite_score(test_results, entry_count)

    def build_result(
        self,
        composite: Any,
        test_output: Any,
        data_quality: Any,
        detection: Any,
        entries: list,
        enrichment: Any,
    ) -> Any:
        test_results, benford_data = test_output
        return JETestingResult(
            composite_score=composite,
            test_results=test_results,
            data_quality=data_quality,
            multi_currency_warning=enrichment,
            column_detection=detection,
            benford_result=benford_data,
        )


# =============================================================================
# MAIN ENTRY POINT
# =============================================================================


@with_parse_memo
def run_je_testing(
    rows: list[dict],
    column_names: list[str],
    config: Optional[JETestingConfig] = None,
    column_mapping: Optional[dict] = None,
) -> JETestingResult:
    """Run the complete JE testing pipeline.

    Args:
        rows: List of dicts (raw GL data rows)
        column_names: List of column header names
        config: Optional testing configuration
        column_mapping: Optional manual column mapping override

    Returns:
        JETestingResult with composite score, test results, data quality, etc.
    """
    engine = JETestingEngine(config)
    result: JETestingResult = engine.run_pipeline(rows, column_names, column_mapping)
    return result
