"""
AP Testing Engine (Duplicate Payment Detection) - Sprint 73-74

Provides automated accounts payable testing for payment data.
Parses AP files (CSV/Excel), detects columns, runs structural tests,
statistical analysis, and fraud indicator detection.

Sprint 73: AP column detection, dual-date, APTestingConfig, data quality,
  Tier 1 structural tests (AP-T1 to AP-T5)
Sprint 74: Tier 2 statistical tests (AP-T6 to AP-T10),
  Tier 3 fraud indicators (AP-T11 to AP-T13), API endpoint

ZERO-STORAGE COMPLIANCE:
- All AP files processed in-memory only
- Test results are ephemeral (computed on demand)
- No raw payment data is stored

Audit Standards References:
- ISA 240: The Auditor's Responsibilities Relating to Fraud
- ISA 500: Audit Evidence (duplicate payments as overstatement risk)
- PCAOB AS 2401: Consideration of Fraud
"""

import re
import statistics
from bisect import bisect_left, bisect_right
from collections import Counter
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from typing import Any, Optional

import standards_registry
from engine_framework import AuditEngineBase
from shared.column_detector import ColumnFieldConfig, detect_columns
from shared.data_quality import FieldQualityConfig
from shared.data_quality import assess_data_quality as _shared_assess_dq
from shared.flag_listing import ROUND_AMOUNT_SELECTION, FlagRecord, build_listing, flag_records, severity_counts
from shared.fuzzy_match import pairs_that_flag
from shared.methodology_record import MethodologyRecord
from shared.monetary import decimals_to_floats, quantize_monetary
from shared.parsing_helpers import parse_date, safe_decimal, safe_str, with_parse_memo
from shared.test_aggregator import calculate_composite_score as _shared_calc_cs

# =============================================================================
# ENUMS (imported from shared — Sprint 90)
# =============================================================================
from shared.testing_enums import (
    RiskTier,
    Severity,
    TestTier,
    leave_one_out_zscores,
    score_to_risk_tier,  # noqa: F401 — re-export for backward compat
    zscore_to_severity,  # noqa: E402
)

# =============================================================================
# CONFIGURATION
# =============================================================================


@dataclass
class APTestingConfig:
    """Configurable thresholds for all AP tests.

    Defaults are sensible for most AP datasets.
    """

    # AP-T1: Exact Duplicate Payments
    duplicate_tolerance: float = 0.01  # Amount match tolerance

    # AP-T3: Check Number Gaps
    check_number_gap_enabled: bool = True
    check_number_gap_min_size: int = 2

    # AP-T4: Round Dollar Amounts
    round_amount_threshold: float = 10000.0
    round_amount_max_flags: int = 50

    # AP-T5: Payment Before Invoice
    payment_before_invoice_enabled: bool = True

    # AP-T6: Fuzzy Duplicate Payments
    duplicate_days_window: int = 30

    # AP-T7: Invoice Number Reuse
    invoice_reuse_check: bool = True

    # AP-T8: Unusual Payment Amounts
    unusual_amount_stddev: float = 3.0
    unusual_amount_min_payments: int = 5

    # AP-T9: Weekend Payments
    weekend_payment_enabled: bool = True
    weekend_large_amount_threshold: float = 10000.0

    # AP-T10: High-Frequency Vendors
    high_frequency_vendor_enabled: bool = True
    high_frequency_vendor_daily_threshold: int = 5

    # AP-T11: Vendor Name Variations
    vendor_variation_enabled: bool = True
    vendor_variation_threshold: float = 0.85

    # AP-T12: Just-Below-Threshold
    threshold_proximity_enabled: bool = True
    threshold_proximity_pct: float = 0.05
    approval_thresholds: list[float] = field(default_factory=lambda: [5000.0, 10000.0, 25000.0, 50000.0, 100000.0])

    # AP-T13: Suspicious Descriptions
    suspicious_keyword_enabled: bool = True
    suspicious_keyword_threshold: float = 0.60


# Sprint 1091 (pre-launch order 22): cut-offs no setting changes. They were literals inside the
# tests; named here so the tests and the methodology record read the same value. All are Paciolus
# conventions. Changing one changes the methodology version.
CHECK_GAP_HIGH = 100
CHECK_GAP_MEDIUM = 10
EARLY_PAYMENT_HIGH_DAYS = 30
EARLY_PAYMENT_MEDIUM_DAYS = 7
FUZZY_HIGH_AMOUNT = 10000
HIGH_FREQUENCY_HIGH_COUNT = 10
VENDOR_VARIATION_HIGH_AMOUNT = 50000
THRESHOLD_HIGH_LIMIT = 50000
KEYWORD_HIGH_WEIGHT = 0.85
KEYWORD_HIGH_AMOUNT = 10000
KEYWORD_MEDIUM_WEIGHT = 0.75
NO_PO_HIGH_MULTIPLE = 5


# =============================================================================
# AP COLUMN DETECTION
# =============================================================================


# Weighted regex patterns for AP column detection
# Format: (pattern, weight, is_exact)

AP_INVOICE_NUMBER_PATTERNS = [
    (r"^invoice\s*number$", 1.0, True),
    (r"^invoice\s*no$", 0.98, True),
    (r"^invoice\s*#$", 0.95, True),
    (r"^inv\s*no$", 0.90, True),
    (r"^inv\s*number$", 0.90, True),
    (r"^invoice\s*num$", 0.90, True),
    (r"^bill\s*number$", 0.85, True),
    (r"^bill\s*no$", 0.85, True),
    (r"^document\s*number$", 0.80, True),
    (r"^doc\s*no$", 0.75, True),
    (r"invoice.?n", 0.65, False),
]

# Sprint 682: PO Number column patterns for AP-T14 (Invoice Without PO).
AP_PO_NUMBER_PATTERNS = [
    (r"^po\s*number$", 1.0, True),
    (r"^po\s*no$", 0.98, True),
    (r"^po\s*#$", 0.95, True),
    (r"^purchase\s*order$", 0.95, True),
    (r"^purchase\s*order\s*number$", 0.98, True),
    (r"^purchase\s*order\s*no$", 0.95, True),
    (r"^order\s*number$", 0.80, True),
    (r"\bpo\b", 0.60, False),
    (r"purchase.?order", 0.70, False),
]

AP_INVOICE_DATE_PATTERNS = [
    (r"^invoice\s*date$", 1.0, True),
    (r"^inv\s*date$", 0.95, True),
    (r"^bill\s*date$", 0.90, True),
    (r"^document\s*date$", 0.85, True),
    (r"^doc\s*date$", 0.80, True),
    (r"invoice.?date", 0.70, False),
]

AP_PAYMENT_DATE_PATTERNS = [
    (r"^payment\s*date$", 1.0, True),
    (r"^pay\s*date$", 0.95, True),
    (r"^paid\s*date$", 0.95, True),
    (r"^check\s*date$", 0.90, True),
    (r"^cheque\s*date$", 0.90, True),
    (r"^disbursement\s*date$", 0.85, True),
    (r"^clearing\s*date$", 0.80, True),
    (r"^date$", 0.60, True),
    (r"payment.?date", 0.70, False),
    (r"pay.?date", 0.65, False),
]

AP_VENDOR_NAME_PATTERNS = [
    (r"^vendor\s*name$", 1.0, True),
    (r"^vendor$", 0.95, True),
    (r"^supplier\s*name$", 0.95, True),
    (r"^supplier$", 0.90, True),
    (r"^payee\s*name$", 0.90, True),
    (r"^payee$", 0.85, True),
    (r"^beneficiary$", 0.80, True),
    (r"vendor", 0.60, False),
    (r"supplier", 0.55, False),
]

AP_VENDOR_ID_PATTERNS = [
    (r"^vendor\s*id$", 1.0, True),
    (r"^vendor\s*code$", 0.95, True),
    (r"^vendor\s*number$", 0.95, True),
    (r"^vendor\s*no$", 0.90, True),
    (r"^supplier\s*id$", 0.90, True),
    (r"^supplier\s*code$", 0.90, True),
    (r"^payee\s*id$", 0.85, True),
    (r"vendor.?id", 0.70, False),
    (r"vendor.?code", 0.65, False),
]

AP_AMOUNT_PATTERNS = [
    (r"^amount$", 0.95, True),
    (r"^payment\s*amount$", 1.0, True),
    (r"^pay\s*amount$", 0.95, True),
    (r"^invoice\s*amount$", 0.90, True),
    (r"^total\s*amount$", 0.90, True),
    (r"^gross\s*amount$", 0.85, True),
    (r"^net\s*amount$", 0.85, True),
    (r"^disbursement\s*amount$", 0.85, True),
    (r"amount", 0.60, False),
]

AP_CHECK_NUMBER_PATTERNS = [
    (r"^check\s*number$", 1.0, True),
    (r"^check\s*no$", 0.98, True),
    (r"^check\s*#$", 0.95, True),
    (r"^cheque\s*number$", 0.95, True),
    (r"^cheque\s*no$", 0.95, True),
    (r"^chk\s*no$", 0.90, True),
    (r"^chk\s*number$", 0.90, True),
    (r"^payment\s*number$", 0.80, True),
    (r"^payment\s*no$", 0.80, True),
    (r"check.?n", 0.65, False),
    (r"cheque.?n", 0.60, False),
]

AP_DESCRIPTION_PATTERNS = [
    (r"^description$", 1.0, True),
    (r"^memo$", 0.95, True),
    (r"^payment\s*description$", 0.95, True),
    (r"^narration$", 0.90, True),
    (r"^narrative$", 0.90, True),
    (r"^comment$", 0.80, True),
    (r"^remarks$", 0.80, True),
    (r"^line\s*description$", 0.85, True),
    (r"description", 0.65, False),
    (r"memo", 0.60, False),
]

AP_GL_ACCOUNT_PATTERNS = [
    (r"^gl\s*account$", 1.0, True),
    (r"^account\s*code$", 0.95, True),
    (r"^account\s*number$", 0.95, True),
    (r"^account$", 0.85, True),
    (r"^expense\s*account$", 0.90, True),
    (r"^cost\s*center$", 0.80, True),
    (r"^gl\s*code$", 0.90, True),
    (r"gl.?account", 0.70, False),
    (r"account.?code", 0.60, False),
]

AP_PAYMENT_METHOD_PATTERNS = [
    (r"^payment\s*method$", 1.0, True),
    (r"^pay\s*method$", 0.95, True),
    (r"^payment\s*type$", 0.95, True),
    (r"^pay\s*type$", 0.90, True),
    (r"^disbursement\s*type$", 0.85, True),
    (r"^payment\s*mode$", 0.85, True),
    (r"payment.?method", 0.70, False),
    (r"pay.?type", 0.60, False),
]


# =============================================================================
# AP COLUMN DETECTION RESULT
# =============================================================================


@dataclass
class APColumnDetectionResult:
    """Result of AP column detection."""

    # Required columns
    vendor_name_column: Optional[str] = None
    amount_column: Optional[str] = None
    payment_date_column: Optional[str] = None

    # Optional columns
    invoice_number_column: Optional[str] = None
    invoice_date_column: Optional[str] = None
    vendor_id_column: Optional[str] = None
    check_number_column: Optional[str] = None
    description_column: Optional[str] = None
    gl_account_column: Optional[str] = None
    payment_method_column: Optional[str] = None
    po_number_column: Optional[str] = None  # Sprint 682: AP-T14

    # Metadata
    has_dual_dates: bool = False
    has_check_numbers: bool = False
    overall_confidence: float = 0.0
    all_columns: list[str] = field(default_factory=list)
    detection_notes: list[str] = field(default_factory=list)

    @property
    def requires_mapping(self) -> bool:
        return self.overall_confidence < 0.70

    def to_dict(self) -> dict:
        return {
            "vendor_name_column": self.vendor_name_column,
            "amount_column": self.amount_column,
            "payment_date_column": self.payment_date_column,
            "invoice_number_column": self.invoice_number_column,
            "invoice_date_column": self.invoice_date_column,
            "vendor_id_column": self.vendor_id_column,
            "check_number_column": self.check_number_column,
            "description_column": self.description_column,
            "gl_account_column": self.gl_account_column,
            "payment_method_column": self.payment_method_column,
            "po_number_column": self.po_number_column,
            "has_dual_dates": self.has_dual_dates,
            "has_check_numbers": self.has_check_numbers,
            "overall_confidence": round(self.overall_confidence, 2),
            "requires_mapping": self.requires_mapping,
            "all_columns": self.all_columns,
            "detection_notes": self.detection_notes,
        }


# =============================================================================
# AP COLUMN CONFIGS (shared column detector — Sprint 151)
# =============================================================================

AP_COLUMN_CONFIGS = [
    ColumnFieldConfig(field_name="invoice_number_column", patterns=AP_INVOICE_NUMBER_PATTERNS, priority=10),
    ColumnFieldConfig(field_name="invoice_date_column", patterns=AP_INVOICE_DATE_PATTERNS, priority=15),
    ColumnFieldConfig(
        field_name="payment_date_column",
        patterns=AP_PAYMENT_DATE_PATTERNS,
        required=True,
        missing_note="Could not identify a Payment Date column",
        priority=20,
    ),
    ColumnFieldConfig(
        field_name="vendor_name_column",
        patterns=AP_VENDOR_NAME_PATTERNS,
        required=True,
        missing_note="Could not identify a Vendor Name column",
        priority=30,
    ),
    ColumnFieldConfig(field_name="vendor_id_column", patterns=AP_VENDOR_ID_PATTERNS, priority=35),
    ColumnFieldConfig(
        field_name="amount_column",
        patterns=AP_AMOUNT_PATTERNS,
        required=True,
        missing_note="Could not identify an Amount column",
        priority=40,
    ),
    ColumnFieldConfig(field_name="check_number_column", patterns=AP_CHECK_NUMBER_PATTERNS, priority=45),
    ColumnFieldConfig(field_name="description_column", patterns=AP_DESCRIPTION_PATTERNS, priority=50),
    ColumnFieldConfig(field_name="gl_account_column", patterns=AP_GL_ACCOUNT_PATTERNS, priority=55),
    ColumnFieldConfig(field_name="payment_method_column", patterns=AP_PAYMENT_METHOD_PATTERNS, priority=60),
    # Sprint 682: AP-T14 — optional PO column; required to activate the
    # "Invoice Without PO" test. When absent, the test emits a skipped
    # result (column-not-detected) rather than firing false positives.
    ColumnFieldConfig(field_name="po_number_column", patterns=AP_PO_NUMBER_PATTERNS, priority=65),
]


def detect_ap_columns(column_names: list[str]) -> APColumnDetectionResult:
    """Detect AP columns using shared column detector with weighted pattern matching.

    Supports:
    - Dual date columns (invoice_date + payment_date) or single payment_date
    - Optional check number, vendor ID, GL account, payment method
    - Greedy assignment prevents double-mapping (via shared detector priority ordering)
    """
    detection = detect_columns(column_names, AP_COLUMN_CONFIGS)
    result = APColumnDetectionResult(all_columns=detection.all_columns)

    # Map shared detection results to AP-specific result fields
    result.invoice_number_column = detection.get_column("invoice_number_column")
    result.invoice_date_column = detection.get_column("invoice_date_column")
    result.payment_date_column = detection.get_column("payment_date_column")
    result.vendor_name_column = detection.get_column("vendor_name_column")
    result.vendor_id_column = detection.get_column("vendor_id_column")
    result.amount_column = detection.get_column("amount_column")
    result.check_number_column = detection.get_column("check_number_column")
    result.description_column = detection.get_column("description_column")
    result.gl_account_column = detection.get_column("gl_account_column")
    result.payment_method_column = detection.get_column("payment_method_column")
    # Sprint 829: detected by AP_COLUMN_CONFIGS since Sprint 682 but never copied
    # onto the result, so AP-T14 (Invoice Without PO) always reported "skipped".
    result.po_number_column = detection.get_column("po_number_column")

    # Dual-date flag
    if result.invoice_date_column and result.payment_date_column:
        result.has_dual_dates = True
        detection.detection_notes.append("Dual-date detected: invoice_date + payment_date")

    # Check number flag
    if result.check_number_column:
        result.has_check_numbers = True

    # Confidence: min of required columns
    required_confidences = [
        detection.get_confidence("vendor_name_column") if result.vendor_name_column else 0.0,
        detection.get_confidence("amount_column") if result.amount_column else 0.0,
        detection.get_confidence("payment_date_column") if result.payment_date_column else 0.0,
    ]
    result.overall_confidence = min(required_confidences) if required_confidences else 0.0
    result.detection_notes = detection.detection_notes
    return result


# =============================================================================
# DATA MODELS
# =============================================================================


@dataclass
class APPayment:
    """A single payment line from the AP file."""

    invoice_number: Optional[str] = None
    invoice_date: Optional[str] = None
    payment_date: Optional[str] = None
    vendor_name: str = ""
    vendor_id: Optional[str] = None
    amount: Decimal = Decimal("0")  # Single amount (not debit/credit)
    check_number: Optional[str] = None
    description: Optional[str] = None
    gl_account: Optional[str] = None
    payment_method: Optional[str] = None
    po_number: Optional[str] = None  # Sprint 682: AP-T14
    row_number: int = 0

    def __post_init__(self) -> None:
        if isinstance(self.amount, (int, float)):
            self.amount = Decimal(str(self.amount))

    def to_dict(self) -> dict:
        return {
            "invoice_number": self.invoice_number,
            "invoice_date": self.invoice_date,
            "payment_date": self.payment_date,
            "vendor_name": self.vendor_name,
            "vendor_id": self.vendor_id,
            "amount": self.amount,
            "check_number": self.check_number,
            "description": self.description,
            "gl_account": self.gl_account,
            "payment_method": self.payment_method,
            "row_number": self.row_number,
        }


@dataclass
class FlaggedPayment:
    """A payment flagged by one or more tests."""

    entry: APPayment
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
class APTestResult:
    """Result of a single AP test."""

    test_name: str
    test_key: str
    test_tier: TestTier
    entries_flagged: int
    total_entries: int
    flag_rate: float
    severity: Severity
    description: str
    flagged_entries: list[FlaggedPayment] = field(default_factory=list)

    # Sprint 998: a test that did not run (disabled, a column it needs is
    # absent, or the population is below its minimum) says so, so no count
    # reports it as run and clear. ``skip_reason`` defaults to the description.
    skipped: bool = False
    skip_reason: Optional[str] = None
    # Sprint 1015 (10A/10B): a round-amount list cut at its cap says so, and keeps
    # one record per flag for the composite counts. ``uncapped_flags`` is never
    # serialized: the cap bounds the response.
    listing: Optional[dict[str, Any]] = None
    uncapped_flags: Optional[list[FlagRecord]] = field(default=None, repr=False, compare=False)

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
            **({"listing": self.listing} if self.listing is not None else {}),
        }


@dataclass
class APDataQuality:
    """Quality assessment of the AP data."""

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
class APCompositeScore:
    """Overall AP testing composite score."""

    score: float  # 0-100
    risk_tier: RiskTier
    tests_run: int
    total_entries: int
    total_flagged: int
    flag_rate: float
    flags_by_severity: dict[str, int] = field(default_factory=dict)
    top_findings: list[str] = field(default_factory=list)
    # Sprint 887 (OUT-17): each flag with its tool and test identifiers.
    top_flags: list[dict] = field(default_factory=list)
    score_basis: list[str] = field(default_factory=list)  # Sprint 831: floors applied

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


@dataclass
class APTestingResult:
    """Complete result of AP payment testing."""

    composite_score: APCompositeScore
    test_results: list[APTestResult] = field(default_factory=list)
    data_quality: Optional[APDataQuality] = None
    column_detection: Optional[APColumnDetectionResult] = None
    duplicate_payment_summary: Optional[dict] = None  # Sprint 643 — recovery-value aggregate
    methodology: Optional[MethodologyRecord] = None  # Sprint 1091: what this run applied

    def to_dict(self) -> dict:
        return {
            "composite_score": self.composite_score.to_dict(),
            "test_results": [t.to_dict() for t in self.test_results],
            "data_quality": self.data_quality.to_dict() if self.data_quality else None,
            "column_detection": self.column_detection.to_dict() if self.column_detection else None,
            "duplicate_payment_summary": self.duplicate_payment_summary,
            **({"methodology": self.methodology.to_dict()} if self.methodology is not None else {}),
        }


# =============================================================================
# AP PARSER
# =============================================================================


def parse_ap_payments(
    rows: list[dict],
    detection: APColumnDetectionResult,
) -> list[APPayment]:
    """Parse raw AP rows into APPayment objects using detected columns.

    Args:
        rows: List of dicts (each row from CSV/Excel)
        detection: Column detection result mapping column names

    Returns:
        List of APPayment objects
    """
    payments: list[APPayment] = []

    for idx, row in enumerate(rows):
        payment = APPayment(row_number=idx + 1)

        # Required fields
        if detection.vendor_name_column:
            payment.vendor_name = safe_str(row.get(detection.vendor_name_column)) or ""
        if detection.amount_column:
            payment.amount = safe_decimal(row.get(detection.amount_column))
        if detection.payment_date_column:
            payment.payment_date = safe_str(row.get(detection.payment_date_column))

        # Optional fields
        if detection.invoice_number_column:
            payment.invoice_number = safe_str(row.get(detection.invoice_number_column))
        if detection.invoice_date_column:
            payment.invoice_date = safe_str(row.get(detection.invoice_date_column))
        if detection.vendor_id_column:
            payment.vendor_id = safe_str(row.get(detection.vendor_id_column))
        if detection.check_number_column:
            payment.check_number = safe_str(row.get(detection.check_number_column))
        if detection.description_column:
            payment.description = safe_str(row.get(detection.description_column))
        if detection.gl_account_column:
            payment.gl_account = safe_str(row.get(detection.gl_account_column))
        if detection.payment_method_column:
            payment.payment_method = safe_str(row.get(detection.payment_method_column))
        if detection.po_number_column:
            payment.po_number = safe_str(row.get(detection.po_number_column))

        payments.append(payment)

    return payments


# =============================================================================
# DATA QUALITY SCORING
# =============================================================================


def assess_ap_data_quality(
    payments: list[APPayment],
    detection: APColumnDetectionResult,
) -> APDataQuality:
    """Assess the quality and completeness of AP data.

    Delegates to shared data quality engine (Sprint 152).
    """
    configs: list[FieldQualityConfig] = [
        FieldQualityConfig(
            "vendor_name",
            lambda p: p.vendor_name,
            weight=0.30,
            issue_threshold=0.95,
            issue_template="Missing vendor name on {unfilled} payments",
        ),
        FieldQualityConfig(
            "amount",
            lambda p: p.amount != 0,
            weight=0.30,
            issue_threshold=0.90,
            issue_template="{unfilled} payments have zero amount",
        ),
        FieldQualityConfig(
            "payment_date",
            lambda p: p.payment_date,
            weight=0.25,
            issue_threshold=0.95,
            issue_template="Missing payment date on {unfilled} payments",
        ),
    ]

    if detection.invoice_number_column:
        configs.append(
            FieldQualityConfig(
                "invoice_number",
                lambda p: p.invoice_number,
                issue_threshold=0.80,
                issue_template="Low invoice number fill rate: {fill_pct} ({unfilled} blank)",
            )
        )
    if detection.invoice_date_column:
        configs.append(FieldQualityConfig("invoice_date", lambda p: p.invoice_date))
    if detection.vendor_id_column:
        configs.append(FieldQualityConfig("vendor_id", lambda p: p.vendor_id))
    if detection.check_number_column:
        configs.append(FieldQualityConfig("check_number", lambda p: p.check_number))
    if detection.description_column:
        configs.append(
            FieldQualityConfig(
                "description",
                lambda p: p.description,
                issue_threshold=0.80,
                issue_template="Low description fill rate: {fill_pct} ({unfilled} blank)",
            )
        )
    if detection.gl_account_column:
        configs.append(FieldQualityConfig("gl_account", lambda p: p.gl_account))
    if detection.payment_method_column:
        configs.append(FieldQualityConfig("payment_method", lambda p: p.payment_method))

    result = _shared_assess_dq(payments, configs, optional_weight_pool=0.15, domain="ap_testing")

    return APDataQuality(
        completeness_score=result.completeness_score,
        field_fill_rates=result.field_fill_rates,
        detected_issues=result.detected_issues,
        total_rows=result.total_rows,
    )


# score_to_risk_tier is imported from shared.testing_enums (Sprint 152)


# =============================================================================
# AP ROUND AMOUNT PATTERNS — imported from shared (Sprint 90)
# =============================================================================

from shared.round_amounts import ROUND_AMOUNT_PATTERNS_4TIER as AP_ROUND_AMOUNT_PATTERNS  # noqa: E402
from shared.round_amounts import keep_most_severe, match_round_amount  # noqa: E402

# =============================================================================
# TIER 1 TESTS
# =============================================================================


def test_exact_duplicate_payments(
    payments: list[APPayment],
    config: APTestingConfig,
) -> APTestResult:
    """AP-T1: Exact Duplicate Payment Detection.

    Key: (vendor_name.lower(), invoice_number.lower(), round(amount,2), payment_date)
    Flags all entries in groups with count > 1.

    Exact duplicates are serious — always HIGH severity.
    """
    # Build duplicate groups
    groups: dict[tuple, list[APPayment]] = {}
    for p in payments:
        inv = (p.invoice_number or "").lower().strip()
        vendor = p.vendor_name.lower().strip()
        amt = round(p.amount, 2)
        pay_date = (p.payment_date or "").strip()
        key = (vendor, inv, amt, pay_date)
        groups.setdefault(key, []).append(p)

    flagged: list[FlaggedPayment] = []
    for key, group in groups.items():
        if len(group) > 1:
            vendor, inv, amt, pay_date = key
            for p in group:
                flagged.append(
                    FlaggedPayment(
                        entry=p,
                        test_name="Exact Duplicate Payments",
                        test_key="exact_duplicate_payments",
                        test_tier=TestTier.STRUCTURAL,
                        severity=Severity.HIGH,
                        issue=f"Exact duplicate: vendor={p.vendor_name}, invoice={p.invoice_number}, amount=${amt:,.2f}",
                        confidence=0.95,
                        details={
                            "duplicate_count": len(group),
                            "vendor": vendor,
                            "invoice_number": inv,
                            "amount": amt,
                            "payment_date": pay_date,
                        },
                    )
                )

    flag_rate = len(flagged) / max(len(payments), 1)
    return APTestResult(
        test_name="Exact Duplicate Payments",
        test_key="exact_duplicate_payments",
        test_tier=TestTier.STRUCTURAL,
        entries_flagged=len(flagged),
        total_entries=len(payments),
        flag_rate=flag_rate,
        severity=Severity.HIGH,
        description="Flags payments with identical vendor, invoice number, amount, and payment date.",
        flagged_entries=flagged,
    )


def test_missing_critical_fields(
    payments: list[APPayment],
    config: APTestingConfig,
) -> APTestResult:
    """AP-T2: Missing Critical Fields.

    Checks: vendor_name blank → HIGH, amount == 0 → HIGH, payment_date blank → MEDIUM.
    """
    flagged: list[FlaggedPayment] = []

    for p in payments:
        missing_fields: list[str] = []
        severity = Severity.LOW

        if not p.vendor_name.strip():
            missing_fields.append("vendor_name")
            severity = Severity.HIGH
        if p.amount == 0:
            missing_fields.append("amount")
            severity = Severity.HIGH
        if not p.payment_date:
            missing_fields.append("payment_date")
            if severity != Severity.HIGH:
                severity = Severity.MEDIUM

        if missing_fields:
            flagged.append(
                FlaggedPayment(
                    entry=p,
                    test_name="Missing Critical Fields",
                    test_key="missing_critical_fields",
                    test_tier=TestTier.STRUCTURAL,
                    severity=severity,
                    issue=f"Missing: {', '.join(missing_fields)}",
                    confidence=0.90,
                    details={"missing_fields": missing_fields},
                )
            )

    flag_rate = len(flagged) / max(len(payments), 1)
    return APTestResult(
        test_name="Missing Critical Fields",
        test_key="missing_critical_fields",
        test_tier=TestTier.STRUCTURAL,
        entries_flagged=len(flagged),
        total_entries=len(payments),
        flag_rate=flag_rate,
        severity=Severity.MEDIUM,
        description="Flags payments missing vendor name, amount, or payment date.",
        flagged_entries=flagged,
    )


def _extract_check_number(check_str: Optional[str]) -> Optional[int]:
    """Extract the numeric portion from a check number string."""
    if not check_str:
        return None
    # Strip common prefixes like CHK-, CK-, #
    cleaned = re.sub(r"^[A-Za-z#\-]+", "", check_str.strip())
    # Extract leading digits
    match = re.match(r"(\d+)", cleaned)
    if match:
        return int(match.group(1))
    return None


def test_check_number_gaps(
    payments: list[APPayment],
    config: APTestingConfig,
) -> APTestResult:
    """AP-T3: Check Number Gaps.

    Opt-in: skip if disabled or no check numbers in data.
    Sort by numeric check number, flag gaps >= config threshold.
    """
    if not config.check_number_gap_enabled:
        return APTestResult(
            test_name="Check Number Gaps",
            test_key="check_number_gaps",
            test_tier=TestTier.STRUCTURAL,
            entries_flagged=0,
            total_entries=len(payments),
            flag_rate=0.0,
            severity=Severity.LOW,
            skipped=True,
            description="Test disabled.",
            flagged_entries=[],
        )

    numbered: list[tuple[int, APPayment]] = []
    for p in payments:
        num = _extract_check_number(p.check_number)
        if num is not None:
            numbered.append((num, p))

    if len(numbered) < 2:
        return APTestResult(
            test_name="Check Number Gaps",
            test_key="check_number_gaps",
            test_tier=TestTier.STRUCTURAL,
            entries_flagged=0,
            total_entries=len(payments),
            flag_rate=0.0,
            severity=Severity.LOW,
            skipped=True,
            description="Requires check number column with numeric sequence (not available or insufficient data).",
            flagged_entries=[],
        )

    numbered.sort(key=lambda x: x[0])
    flagged: list[FlaggedPayment] = []

    for i in range(1, len(numbered)):
        prev_num, _ = numbered[i - 1]
        curr_num, curr_payment = numbered[i]
        gap = curr_num - prev_num

        if gap >= config.check_number_gap_min_size:
            if gap > CHECK_GAP_HIGH:
                severity = Severity.HIGH
            elif gap > CHECK_GAP_MEDIUM:
                severity = Severity.MEDIUM
            else:
                severity = Severity.LOW

            flagged.append(
                FlaggedPayment(
                    entry=curr_payment,
                    test_name="Check Number Gaps",
                    test_key="check_number_gaps",
                    test_tier=TestTier.STRUCTURAL,
                    severity=severity,
                    issue=f"Gap of {gap - 1} missing checks before #{curr_num} (previous: #{prev_num})",
                    confidence=0.70,
                    details={"gap_size": gap - 1, "prev_number": prev_num, "curr_number": curr_num},
                )
            )

    flag_rate = len(flagged) / max(len(payments), 1)
    return APTestResult(
        test_name="Check Number Gaps",
        test_key="check_number_gaps",
        test_tier=TestTier.STRUCTURAL,
        entries_flagged=len(flagged),
        total_entries=len(payments),
        flag_rate=flag_rate,
        severity=Severity.MEDIUM,
        description="Flags gaps in sequential check numbering that may indicate voided or missing payments.",
        flagged_entries=flagged,
    )


def test_round_dollar_amounts(
    payments: list[APPayment],
    config: APTestingConfig,
) -> APTestResult:
    """AP-T4: Round Dollar Amounts.

    AP-specific tiers: $100K (HIGH), $50K (HIGH), $25K (MEDIUM), $10K (LOW).
    The $25K tier is new — common AP approval threshold.
    """
    flagged: list[FlaggedPayment] = []

    for p in payments:
        amt = abs(p.amount)
        if amt < config.round_amount_threshold:
            continue

        match = match_round_amount(amt, AP_ROUND_AMOUNT_PATTERNS)  # largest pattern only
        if match is None:
            continue
        divisor, name, severity = match
        flagged.append(
            FlaggedPayment(
                entry=p,
                test_name="Round Dollar Amounts",
                test_key="round_dollar_amounts",
                test_tier=TestTier.STRUCTURAL,
                severity=severity,
                issue=f"Round amount: ${amt:,.0f} (divisible by ${divisor:,.0f})",
                confidence=0.70,
                details={"amount": amt, "pattern": name, "divisor": divisor},
            )
        )

    # Sprint 829/831: count every round amount, keep the most severe then the
    # largest (shared helper since Sprint 819 item 3).
    all_flags = flagged
    flagged, total_flagged = keep_most_severe(
        all_flags,
        severity_of=lambda f: f.severity,
        amount_of=lambda f: abs(f.entry.amount),
        cap=config.round_amount_max_flags,
    )
    # Sprint 1015 (10A/10B): a cut list says how many it shows of how many, and
    # keeps a record of every flag for the composite counts.
    uncapped = (
        flag_records(
            all_flags,
            row_of=lambda f: f.entry.row_number,
            severity_of=lambda f: f.severity.value,
            amount_of=lambda f: abs(f.entry.amount),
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

    flag_rate = total_flagged / max(len(payments), 1)
    return APTestResult(
        test_name="Round Dollar Amounts",
        test_key="round_dollar_amounts",
        test_tier=TestTier.STRUCTURAL,
        entries_flagged=total_flagged,
        total_entries=len(payments),
        flag_rate=flag_rate,
        severity=Severity.LOW,
        description="Flags payments at round dollar amounts that may indicate estimates or manipulation.",
        flagged_entries=flagged,
        listing=listing,
        uncapped_flags=uncapped,
    )


def test_payment_before_invoice(
    payments: list[APPayment],
    config: APTestingConfig,
) -> APTestResult:
    """AP-T5: Payment Before Invoice Date.

    Opt-in: skip if disabled or no dual dates in data.
    Flags if payment_date < invoice_date.
    Severity: HIGH (>30 days early), MEDIUM (>7 days), LOW (<=7 days).
    """
    if not config.payment_before_invoice_enabled:
        return APTestResult(
            test_name="Payment Before Invoice",
            test_key="payment_before_invoice",
            test_tier=TestTier.STRUCTURAL,
            entries_flagged=0,
            total_entries=len(payments),
            flag_rate=0.0,
            severity=Severity.LOW,
            skipped=True,
            description="Test disabled.",
            flagged_entries=[],
        )

    flagged: list[FlaggedPayment] = []
    compared = 0

    for p in payments:
        pay_date = parse_date(p.payment_date)
        inv_date = parse_date(p.invoice_date)

        if not pay_date or not inv_date:
            continue
        compared += 1

        if pay_date < inv_date:
            days_early = (inv_date - pay_date).days

            if days_early > EARLY_PAYMENT_HIGH_DAYS:
                severity = Severity.HIGH
                confidence = 0.95
            elif days_early > EARLY_PAYMENT_MEDIUM_DAYS:
                severity = Severity.MEDIUM
                confidence = 0.85
            else:
                severity = Severity.LOW
                confidence = 0.70

            flagged.append(
                FlaggedPayment(
                    entry=p,
                    test_name="Payment Before Invoice",
                    test_key="payment_before_invoice",
                    test_tier=TestTier.STRUCTURAL,
                    severity=severity,
                    issue=f"Payment {days_early} days before invoice date ({p.payment_date} < {p.invoice_date})",
                    confidence=confidence,
                    details={
                        "days_early": days_early,
                        "payment_date": p.payment_date,
                        "invoice_date": p.invoice_date,
                    },
                )
            )

    flag_rate = len(flagged) / max(len(payments), 1)
    return APTestResult(
        test_name="Payment Before Invoice",
        test_key="payment_before_invoice",
        test_tier=TestTier.STRUCTURAL,
        entries_flagged=len(flagged),
        total_entries=len(payments),
        flag_rate=flag_rate,
        severity=Severity.MEDIUM,
        description="Flags payments made before the invoice date, which may indicate prepayment errors or fraud.",
        flagged_entries=flagged,
        # Sprint 998: with no payment carrying both dates nothing was compared.
        skipped=compared == 0,
        skip_reason="No payment has both a payment date and an invoice date to compare." if compared == 0 else None,
    )


# =============================================================================
# TIER 2 TESTS — Statistical
# =============================================================================


_RECURRING_MIN_PAYMENTS = 3
_RECURRING_MIN_SPACING_DAYS = 25  # roughly monthly or longer


def _amount_bucket(amount: Decimal, tolerance: Decimal) -> Optional[Decimal]:
    """Index key for amounts: two amounts within ``tolerance`` of each other
    have equal or adjacent keys (``key ± 1``). Only narrows the search — the
    exact Decimal tolerance check still decides every match.

    ``//`` truncates toward zero; every key covers an interval at least one
    tolerance wide, so amounts one tolerance apart never skip a key. With a
    zero or negative tolerance the amount itself is the key (only equal
    amounts can match). ``None`` means the quotient is too large to compute
    exactly — the caller then puts every amount under one key.
    """
    if tolerance <= 0:
        return amount
    try:
        return amount // tolerance
    except InvalidOperation:
        return None


def _bucket_keys(amounts: list[Decimal], tolerance: Decimal) -> tuple[list[Decimal], tuple[int, ...]]:
    """Bucket key per amount, and the key offsets to probe for a match."""
    keys: list[Decimal] = []
    for a in amounts:
        key = _amount_bucket(a, tolerance)
        if key is None:
            return [Decimal(0)] * len(amounts), (0,)
        keys.append(key)
    return keys, ((-1, 0, 1) if tolerance > 0 else (0,))


def _recurring_rows(group: list[APPayment], tolerance: Decimal) -> set[int]:
    """Row numbers of payments that belong to a fixed-amount recurring series.

    A series is 3+ payments of the same amount (within tolerance) whose
    consecutive dates are all at least ~a month apart. Each payment joins the
    first series (in order of creation) whose anchor amount is within
    tolerance; the anchors are indexed by amount bucket instead of scanned
    (Sprint 996).
    """
    by_amount: dict[Decimal, list[APPayment]] = {}
    anchor_order: dict[Decimal, int] = {}
    anchors_by_bucket: dict[Decimal, list[Decimal]] = {}
    keys, offsets = _bucket_keys([p.amount for p in group], tolerance)
    for p, key in zip(group, keys):
        anchor: Optional[Decimal] = None
        for off in offsets:
            for k in anchors_by_bucket.get(key + off, ()):
                if abs(k - p.amount) <= tolerance:
                    if anchor is None or anchor_order[k] < anchor_order[anchor]:
                        anchor = k
                    break  # a bucket's anchors are in creation order
        if anchor is None:
            anchor = p.amount
            if anchor not in by_amount:
                anchor_order[anchor] = len(anchor_order)
                anchors_by_bucket.setdefault(key, []).append(anchor)
        by_amount.setdefault(anchor, []).append(p)
    rows: set[int] = set()
    for series in by_amount.values():
        dated = sorted(((d, p) for p in series if (d := parse_date(p.payment_date)) is not None), key=lambda dp: dp[0])
        if len(dated) < _RECURRING_MIN_PAYMENTS:
            continue
        gaps = [(dated[k][0] - dated[k - 1][0]).days for k in range(1, len(dated))]
        if all(g >= _RECURRING_MIN_SPACING_DAYS for g in gaps):
            rows.update(p.row_number for _, p in dated)
    return rows


def _first_fuzzy_partners(
    group: list[APPayment],
    tolerance: Decimal,
    days_window: int,
    recurring: set[int],
) -> list[tuple[int, int, int]]:
    """For each payment with a fuzzy-duplicate partner: ``(index, partner, days_apart)``,
    in the order the all-pairs loop would first flag it.

    The all-pairs loop flags a payment at the first qualifying pair ``(i, j)``
    (``i < j``) that contains it, so its partner is its lowest-index qualifying
    partner, and flags are ordered by ``(i, j)`` then ``i`` before ``j``.
    Payments are indexed by amount bucket and payment date, so only payments
    within the tolerance range and the date window are compared (Sprint 996).
    """
    ordinals: list[Optional[int]] = []
    for p in group:
        d = parse_date(p.payment_date)
        ordinals.append(d.toordinal() if d is not None else None)
    keys, offsets = _bucket_keys([p.amount for p in group], tolerance)

    # bucket -> date ordinal -> indices (ascending); bucket -> sorted ordinals
    cells: dict[Decimal, dict[int, list[int]]] = {}
    for idx, (key, o) in enumerate(zip(keys, ordinals)):
        if o is not None:
            cells.setdefault(key, {}).setdefault(o, []).append(idx)
    days_by_bucket = {key: sorted(by_day) for key, by_day in cells.items()}

    picks: list[tuple[tuple[int, int, int], int, int, int]] = []
    for k, p in enumerate(group):
        o = ordinals[k]
        if o is None:
            continue
        k_recurring = p.row_number in recurring
        best: Optional[int] = None
        best_day = o
        for off in offsets:
            bucket = keys[k] + off
            days = days_by_bucket.get(bucket)
            if not days:
                continue
            by_day = cells[bucket]
            for pos in range(bisect_left(days, o - days_window), bisect_right(days, o + days_window)):
                day = days[pos]
                if day == o:
                    continue  # same date: exact duplicates are T1's
                for j in by_day[day]:
                    if best is not None and j >= best:
                        break
                    q = group[j]
                    if abs(p.amount - q.amount) > tolerance:
                        continue
                    # Sprint 829: a fixed amount paid on a schedule is not a duplicate.
                    if k_recurring and q.row_number in recurring:
                        continue
                    best, best_day = j, day
                    break
        if best is not None:
            order = (min(k, best), max(k, best), 0 if k < best else 1)
            picks.append((order, k, best, abs(o - best_day)))
    picks.sort()
    return [(k, j, days_apart) for _, k, j, days_apart in picks]


def test_fuzzy_duplicate_payments(
    payments: list[APPayment],
    config: APTestingConfig,
) -> APTestResult:
    """AP-T6: Fuzzy Duplicate Payment Detection.

    Same vendor + same amount (±tolerance) + different dates within window.
    Unlike T1, this catches near-duplicates across different payment dates.
    Each payment is flagged once, against its first qualifying partner.
    """
    # Group by vendor (lowercase)
    vendor_groups: dict[str, list[APPayment]] = {}
    for p in payments:
        key = p.vendor_name.lower().strip()
        if key:
            vendor_groups.setdefault(key, []).append(p)

    tolerance = Decimal(str(config.duplicate_tolerance))  # Sprint 815: once, not per pair

    # Sprint 996: one flag per payment, built only for its first qualifying pair,
    # instead of two flags for every qualifying pair deduplicated afterwards
    # (1,500 equal payments built ~1.1 million flags to keep 1,500).
    seen: set[int] = set()
    unique_flagged: list[FlaggedPayment] = []
    for vendor, group in vendor_groups.items():
        if len(group) < 2:
            continue
        recurring = _recurring_rows(group, tolerance)

        for k, j, days_apart in _first_fuzzy_partners(group, tolerance, config.duplicate_days_window, recurring):
            p = group[k]
            if p.row_number in seen:
                continue
            seen.add(p.row_number)
            a = group[min(k, j)]  # severity follows the pair's first payment, as before
            severity = Severity.HIGH if abs(a.amount) > FUZZY_HIGH_AMOUNT else Severity.MEDIUM
            unique_flagged.append(
                FlaggedPayment(
                    entry=p,
                    test_name="Fuzzy Duplicate Payments",
                    test_key="fuzzy_duplicate_payments",
                    test_tier=TestTier.STATISTICAL,
                    severity=severity,
                    issue=(
                        f"Near-duplicate: vendor={p.vendor_name}, "
                        f"amount=${quantize_monetary(abs(p.amount)):,.2f}, {days_apart} days apart"
                    ),
                    confidence=0.85,
                    details={
                        "vendor": vendor,
                        # Sprint 995: half-up to the cent, not round()'s half-to-even.
                        "amount": quantize_monetary(p.amount),
                        "days_apart": days_apart,
                        "matched_row": group[j].row_number,
                    },
                )
            )

    flag_rate = len(unique_flagged) / max(len(payments), 1)
    return APTestResult(
        test_name="Fuzzy Duplicate Payments",
        test_key="fuzzy_duplicate_payments",
        test_tier=TestTier.STATISTICAL,
        entries_flagged=len(unique_flagged),
        total_entries=len(payments),
        flag_rate=flag_rate,
        severity=Severity.HIGH,
        description="Flags payments to the same vendor with matching amounts on different dates within a configurable window.",
        flagged_entries=unique_flagged,
    )


def test_invoice_number_reuse(
    payments: list[APPayment],
    config: APTestingConfig,
) -> APTestResult:
    """AP-T7: Invoice Number Reuse.

    Same invoice number appearing across 2+ different vendors.
    Always HIGH severity — strong indicator of fraud or data entry error.
    """
    if not config.invoice_reuse_check:
        return APTestResult(
            test_name="Invoice Number Reuse",
            test_key="invoice_number_reuse",
            test_tier=TestTier.STATISTICAL,
            entries_flagged=0,
            total_entries=len(payments),
            flag_rate=0.0,
            severity=Severity.LOW,
            skipped=True,
            description="Test disabled.",
            flagged_entries=[],
        )

    # Group by invoice number (lowercase, stripped)
    inv_groups: dict[str, list[APPayment]] = {}
    for p in payments:
        inv = (p.invoice_number or "").lower().strip()
        if inv:
            inv_groups.setdefault(inv, []).append(p)

    flagged: list[FlaggedPayment] = []
    for inv_num, group in inv_groups.items():
        vendors = {p.vendor_name.lower().strip() for p in group}
        if len(vendors) < 2:
            continue
        for p in group:
            flagged.append(
                FlaggedPayment(
                    entry=p,
                    test_name="Invoice Number Reuse",
                    test_key="invoice_number_reuse",
                    test_tier=TestTier.STATISTICAL,
                    severity=Severity.HIGH,
                    issue=f"Invoice #{p.invoice_number} used by {len(vendors)} different vendors",
                    confidence=0.90,
                    details={
                        "invoice_number": inv_num,
                        "vendor_count": len(vendors),
                        "vendors": sorted(vendors),
                    },
                )
            )

    flag_rate = len(flagged) / max(len(payments), 1)
    return APTestResult(
        test_name="Invoice Number Reuse",
        test_key="invoice_number_reuse",
        test_tier=TestTier.STATISTICAL,
        entries_flagged=len(flagged),
        total_entries=len(payments),
        flag_rate=flag_rate,
        severity=Severity.HIGH,
        description="Flags invoice numbers that appear across multiple vendors, indicating possible fraud or data entry errors.",
        flagged_entries=flagged,
    )


def test_unusual_payment_amounts(
    payments: list[APPayment],
    config: APTestingConfig,
) -> APTestResult:
    """AP-T8: Unusual Payment Amounts.

    Per-vendor z-score analysis — flags outlier amounts.
    Requires minimum payments per vendor for statistical validity.
    """
    flagged: list[FlaggedPayment] = []

    # Group by vendor
    vendor_amounts: dict[str, list[APPayment]] = {}
    for p in payments:
        key = p.vendor_name.lower().strip()
        if key:
            vendor_amounts.setdefault(key, []).append(p)

    for vendor, group in vendor_amounts.items():
        if len(group) < config.unusual_amount_min_payments:
            continue

        amounts = [abs(p.amount) for p in group]
        if len(set(amounts)) < 2:
            continue  # All same amount — no variance

        if statistics.stdev(amounts) == 0:
            continue

        # Sprint 829: each payment is measured against the vendor's other payments.
        for p, (z_signed, mean_f, stdev_f) in zip(group, leave_one_out_zscores(amounts)):
            z = Decimal(str(round(abs(z_signed), 6)))
            mean, stdev = Decimal(str(round(mean_f, 2))), Decimal(str(round(stdev_f, 2)))
            if z < config.unusual_amount_stddev:
                continue

            severity = zscore_to_severity(float(z))

            flagged.append(
                FlaggedPayment(
                    entry=p,
                    test_name="Unusual Payment Amounts",
                    test_key="unusual_payment_amounts",
                    test_tier=TestTier.STATISTICAL,
                    severity=severity,
                    issue=f"Unusual amount ${abs(p.amount):,.2f} for {p.vendor_name} (z-score: {z:.1f}, mean: ${mean:,.2f})",
                    confidence=float(min(Decimal("0.60") + z * Decimal("0.05"), Decimal("0.95"))),
                    details={
                        "z_score": round(z, 2),
                        "vendor_mean": round(mean, 2),
                        "vendor_stdev": round(stdev, 2),
                        "vendor_payment_count": len(group),
                    },
                )
            )

    flag_rate = len(flagged) / max(len(payments), 1)
    return APTestResult(
        test_name="Unusual Payment Amounts",
        test_key="unusual_payment_amounts",
        test_tier=TestTier.STATISTICAL,
        entries_flagged=len(flagged),
        total_entries=len(payments),
        flag_rate=flag_rate,
        severity=Severity.MEDIUM,
        description="Flags payments that are statistical outliers relative to a vendor's typical payment amounts.",
        flagged_entries=flagged,
    )


def test_weekend_payments(
    payments: list[APPayment],
    config: APTestingConfig,
) -> APTestResult:
    """AP-T9: Weekend Payments.

    Flags payments made on Saturday (5) or Sunday (6).
    Severity weighted by amount: large amounts on weekends are higher risk.
    """
    if not config.weekend_payment_enabled:
        return APTestResult(
            test_name="Weekend Payments",
            test_key="weekend_payments",
            test_tier=TestTier.STATISTICAL,
            entries_flagged=0,
            total_entries=len(payments),
            flag_rate=0.0,
            severity=Severity.LOW,
            skipped=True,
            description="Test disabled.",
            flagged_entries=[],
        )

    flagged: list[FlaggedPayment] = []

    for p in payments:
        pay_date = parse_date(p.payment_date)
        if not pay_date:
            continue
        if pay_date.weekday() < 5:
            continue  # Monday-Friday

        day_name = "Saturday" if pay_date.weekday() == 5 else "Sunday"
        severity = Severity.HIGH if abs(p.amount) >= config.weekend_large_amount_threshold else Severity.MEDIUM

        flagged.append(
            FlaggedPayment(
                entry=p,
                test_name="Weekend Payments",
                test_key="weekend_payments",
                test_tier=TestTier.STATISTICAL,
                severity=severity,
                issue=f"Payment on {day_name} ({p.payment_date}): ${abs(p.amount):,.2f} to {p.vendor_name}",
                confidence=0.75,
                details={
                    "day_of_week": day_name,
                    "payment_date": p.payment_date,
                    "amount": round(p.amount, 2),
                },
            )
        )

    flag_rate = len(flagged) / max(len(payments), 1)
    return APTestResult(
        test_name="Weekend Payments",
        test_key="weekend_payments",
        test_tier=TestTier.STATISTICAL,
        entries_flagged=len(flagged),
        total_entries=len(payments),
        flag_rate=flag_rate,
        severity=Severity.MEDIUM,
        description="Flags payments processed on weekends, which may indicate unauthorized or unusual activity.",
        flagged_entries=flagged,
    )


def test_high_frequency_vendors(
    payments: list[APPayment],
    config: APTestingConfig,
) -> APTestResult:
    """AP-T10: High-Frequency Vendor Payments.

    Flags vendors receiving 5+ payments in a single day.
    """
    if not config.high_frequency_vendor_enabled:
        return APTestResult(
            test_name="High-Frequency Vendors",
            test_key="high_frequency_vendors",
            test_tier=TestTier.STATISTICAL,
            entries_flagged=0,
            total_entries=len(payments),
            flag_rate=0.0,
            severity=Severity.LOW,
            skipped=True,
            description="Test disabled.",
            flagged_entries=[],
        )

    flagged: list[FlaggedPayment] = []

    # Group by (vendor, date)
    vendor_date_groups: dict[tuple[str, str], list[APPayment]] = {}
    for p in payments:
        vendor = p.vendor_name.lower().strip()
        pay_date = (p.payment_date or "").strip()
        if vendor and pay_date:
            vendor_date_groups.setdefault((vendor, pay_date), []).append(p)

    for (vendor, pay_date), group in vendor_date_groups.items():
        count = len(group)
        if count < config.high_frequency_vendor_daily_threshold:
            continue

        severity = Severity.HIGH if count >= HIGH_FREQUENCY_HIGH_COUNT else Severity.MEDIUM

        for p in group:
            flagged.append(
                FlaggedPayment(
                    entry=p,
                    test_name="High-Frequency Vendors",
                    test_key="high_frequency_vendors",
                    test_tier=TestTier.STATISTICAL,
                    severity=severity,
                    issue=f"{p.vendor_name}: {count} payments on {pay_date}",
                    confidence=0.80,
                    details={
                        "vendor": vendor,
                        "date": pay_date,
                        "daily_count": count,
                    },
                )
            )

    flag_rate = len(flagged) / max(len(payments), 1)
    return APTestResult(
        test_name="High-Frequency Vendors",
        test_key="high_frequency_vendors",
        test_tier=TestTier.STATISTICAL,
        entries_flagged=len(flagged),
        total_entries=len(payments),
        flag_rate=flag_rate,
        severity=Severity.MEDIUM,
        description="Flags vendors receiving an unusually high number of payments in a single day.",
        flagged_entries=flagged,
    )


# =============================================================================
# TIER 3 TESTS — Fraud Indicators
# =============================================================================

AP_SUSPICIOUS_KEYWORDS: list[tuple[str, float, bool]] = [
    ("reimbursement", 0.75, False),
    ("miscellaneous", 0.70, False),
    ("petty cash", 0.85, True),
    ("adjustment", 0.70, False),
    ("rush", 0.80, False),
    ("urgent", 0.75, False),
    ("personal", 0.80, False),
    ("cash advance", 0.85, True),
    ("manual check", 0.85, True),
    ("void reissue", 0.90, True),
    ("duplicate", 0.70, False),
    ("correction", 0.75, False),
    ("override", 0.85, False),
    ("one-time vendor", 0.80, True),
    ("wire transfer", 0.60, False),
    ("expedite", 0.75, False),
]


def test_vendor_name_variations(
    payments: list[APPayment],
    config: APTestingConfig,
) -> APTestResult:
    """AP-T11: Vendor Name Variations.

    Uses SequenceMatcher to find vendor names that are similar but not identical.
    This catches deliberate misspellings used to create ghost vendors.
    """
    if not config.vendor_variation_enabled:
        return APTestResult(
            test_name="Vendor Name Variations",
            test_key="vendor_name_variations",
            test_tier=TestTier.ADVANCED,
            entries_flagged=0,
            total_entries=len(payments),
            flag_rate=0.0,
            severity=Severity.LOW,
            skipped=True,
            description="Test disabled.",
            flagged_entries=[],
        )

    # Collect unique vendor names and their total amounts
    vendor_totals: dict[str, Decimal] = {}
    vendor_payments: dict[str, list[APPayment]] = {}
    for p in payments:
        name = p.vendor_name.strip()
        if name:
            lower = name.lower()
            vendor_totals[lower] = vendor_totals.get(lower, Decimal("0")) + abs(p.amount)
            vendor_payments.setdefault(lower, []).append(p)

    unique_vendors = sorted(vendor_totals.keys())
    if len(unique_vendors) < 2:
        return APTestResult(
            test_name="Vendor Name Variations",
            test_key="vendor_name_variations",
            test_tier=TestTier.ADVANCED,
            entries_flagged=0,
            total_entries=len(payments),
            flag_rate=0.0,
            severity=Severity.LOW,
            skipped=True,
            description="Not enough unique vendors for variation analysis.",
            flagged_entries=[],
        )

    flagged_rows: set[int] = set()
    flagged: list[FlaggedPayment] = []

    # Pairs (i, j) of distinct names in sorted order whose similarity
    # (directional: name i against name j) clears the threshold, in (i, j)
    # order. Pre-launch order 15: ``pairs_that_flag`` leaves out only pairs
    # that cannot flag a payment (no hit, or both names already flagged by an
    # earlier hit), so the flags, their issue text and their order are those
    # of the all-pairs walk.
    for i, j, ratio in pairs_that_flag(unique_vendors, config.vendor_variation_threshold):
        name_a = unique_vendors[i]
        name_b = unique_vendors[j]

        combined_amount = vendor_totals[name_a] + vendor_totals[name_b]
        severity = Severity.HIGH if combined_amount > VENDOR_VARIATION_HIGH_AMOUNT else Severity.MEDIUM

        for p in vendor_payments[name_a] + vendor_payments[name_b]:
            if p.row_number not in flagged_rows:
                flagged_rows.add(p.row_number)
                flagged.append(
                    FlaggedPayment(
                        entry=p,
                        test_name="Vendor Name Variations",
                        test_key="vendor_name_variations",
                        test_tier=TestTier.ADVANCED,
                        severity=severity,
                        issue=f"Similar vendor names: '{name_a}' vs '{name_b}' (similarity: {ratio:.0%})",
                        confidence=round(ratio, 2),
                        details={
                            "name_a": name_a,
                            "name_b": name_b,
                            "similarity": round(ratio, 2),
                            "combined_amount": round(combined_amount, 2),
                            "total_paid_a": round(vendor_totals[name_a], 2),
                            "total_paid_b": round(vendor_totals[name_b], 2),
                        },
                    )
                )

    flag_rate = len(flagged) / max(len(payments), 1)
    return APTestResult(
        test_name="Vendor Name Variations",
        test_key="vendor_name_variations",
        test_tier=TestTier.ADVANCED,
        entries_flagged=len(flagged),
        total_entries=len(payments),
        flag_rate=flag_rate,
        severity=Severity.MEDIUM,
        description="Flags similar vendor names that may indicate ghost vendors or deliberate misspellings.",
        flagged_entries=flagged,
    )


def test_just_below_threshold(
    payments: list[APPayment],
    config: APTestingConfig,
) -> APTestResult:
    """AP-T12: Just-Below-Threshold Payments.

    Flags payments within 5% below common approval thresholds.
    Also detects same-vendor same-day splits that aggregate above a threshold.
    """
    if not config.threshold_proximity_enabled:
        return APTestResult(
            test_name="Just-Below-Threshold",
            test_key="just_below_threshold",
            test_tier=TestTier.ADVANCED,
            entries_flagged=0,
            total_entries=len(payments),
            flag_rate=0.0,
            severity=Severity.LOW,
            skipped=True,
            description="Test disabled.",
            flagged_entries=[],
        )

    flagged_rows: set[int] = set()
    flagged: list[FlaggedPayment] = []

    # Check proximity to thresholds
    for p in payments:
        amt = abs(p.amount)
        for threshold in config.approval_thresholds:
            t = Decimal(str(threshold))
            lower_bound = t * (1 - Decimal(str(config.threshold_proximity_pct)))
            if lower_bound <= amt < t:
                severity = Severity.MEDIUM if threshold < THRESHOLD_HIGH_LIMIT else Severity.HIGH
                if p.row_number not in flagged_rows:
                    flagged_rows.add(p.row_number)
                    flagged.append(
                        FlaggedPayment(
                            entry=p,
                            test_name="Just-Below-Threshold",
                            test_key="just_below_threshold",
                            test_tier=TestTier.ADVANCED,
                            severity=severity,
                            issue=f"${amt:,.2f} is {((t - amt) / t):.1%} below ${t:,.0f} threshold",
                            confidence=0.75,
                            details={
                                "amount": round(amt, 2),
                                "threshold": t,
                                "pct_below": round((t - amt) / t, 4),
                            },
                        )
                    )
                break  # Only flag the closest threshold

    # Detect same-vendor same-day splits that aggregate above a threshold
    vendor_date_groups: dict[tuple[str, str], list[APPayment]] = {}
    for p in payments:
        vendor = p.vendor_name.lower().strip()
        pay_date = (p.payment_date or "").strip()
        if vendor and pay_date:
            vendor_date_groups.setdefault((vendor, pay_date), []).append(p)

    for (vendor, pay_date), group in vendor_date_groups.items():
        if len(group) < 2:
            continue
        total = sum((abs(p.amount) for p in group), Decimal("0"))
        for threshold in config.approval_thresholds:
            if total > threshold and all(abs(p.amount) < threshold for p in group):
                for p in group:
                    if p.row_number not in flagged_rows:
                        flagged_rows.add(p.row_number)
                        flagged.append(
                            FlaggedPayment(
                                entry=p,
                                test_name="Just-Below-Threshold",
                                test_key="just_below_threshold",
                                test_tier=TestTier.ADVANCED,
                                severity=Severity.HIGH,
                                issue=f"Split payment: {len(group)} payments to {p.vendor_name} on {pay_date} totaling ${total:,.2f} (above ${threshold:,.0f})",
                                confidence=0.85,
                                details={
                                    "split_count": len(group),
                                    "split_total": round(total, 2),
                                    "threshold": threshold,
                                    "vendor": vendor,
                                    "date": pay_date,
                                },
                            )
                        )
                break  # Only flag the first threshold exceeded

    flag_rate = len(flagged) / max(len(payments), 1)
    return APTestResult(
        test_name="Just-Below-Threshold",
        test_key="just_below_threshold",
        test_tier=TestTier.ADVANCED,
        entries_flagged=len(flagged),
        total_entries=len(payments),
        flag_rate=flag_rate,
        severity=Severity.MEDIUM,
        description="Flags payments just below approval thresholds and same-vendor same-day splits exceeding thresholds.",
        flagged_entries=flagged,
    )


def test_suspicious_descriptions(
    payments: list[APPayment],
    config: APTestingConfig,
) -> APTestResult:
    """AP-T13: Suspicious Payment Descriptions.

    Scans payment descriptions for AP-specific fraud indicator keywords.
    Uses weighted keyword matching with phrase support.
    """
    if not config.suspicious_keyword_enabled:
        return APTestResult(
            test_name="Suspicious Descriptions",
            test_key="suspicious_descriptions",
            test_tier=TestTier.ADVANCED,
            entries_flagged=0,
            total_entries=len(payments),
            flag_rate=0.0,
            severity=Severity.LOW,
            skipped=True,
            description="Test disabled.",
            flagged_entries=[],
        )

    flagged: list[FlaggedPayment] = []

    for p in payments:
        desc = (p.description or "").lower().strip()
        if not desc:
            continue

        best_weight = 0.0
        matched_keywords: list[str] = []

        for keyword, weight, is_phrase in AP_SUSPICIOUS_KEYWORDS:
            if is_phrase:
                if keyword in desc:
                    if weight > best_weight:
                        best_weight = weight
                    matched_keywords.append(keyword)
            else:
                if re.search(r"\b" + re.escape(keyword) + r"\b", desc):
                    if weight > best_weight:
                        best_weight = weight
                    matched_keywords.append(keyword)

        if best_weight < config.suspicious_keyword_threshold:
            continue

        if best_weight >= KEYWORD_HIGH_WEIGHT and abs(p.amount) > KEYWORD_HIGH_AMOUNT:
            severity = Severity.HIGH
        elif best_weight >= KEYWORD_MEDIUM_WEIGHT:
            severity = Severity.MEDIUM
        else:
            severity = Severity.LOW

        flagged.append(
            FlaggedPayment(
                entry=p,
                test_name="Suspicious Descriptions",
                test_key="suspicious_descriptions",
                test_tier=TestTier.ADVANCED,
                severity=severity,
                issue=f"Suspicious keywords: {', '.join(matched_keywords)} (confidence: {best_weight:.0%})",
                confidence=round(best_weight, 2),
                details={
                    "matched_keywords": matched_keywords,
                    "max_weight": round(best_weight, 2),
                    "description": p.description,
                },
            )
        )

    flag_rate = len(flagged) / max(len(payments), 1)
    return APTestResult(
        test_name="Suspicious Descriptions",
        test_key="suspicious_descriptions",
        test_tier=TestTier.ADVANCED,
        entries_flagged=len(flagged),
        total_entries=len(payments),
        flag_rate=flag_rate,
        severity=Severity.MEDIUM,
        description="Flags payments with descriptions containing fraud indicator keywords.",
        flagged_entries=flagged,
    )


def test_invoice_without_po(
    payments: list[APPayment],
    config: APTestingConfig,
    has_po_column: bool,
) -> APTestResult:
    """AP-T14: Invoice Without PO.

    Sprint 682 — flags payments above the materiality threshold with a
    blank ``po_number`` field. The ACFE Report to the Nations discusses
    billing schemes (fictitious-invoice fraud) as a common occupational
    fraud scheme; missing PO linkage is a useful first-line screen because
    legitimate vendor payments in a PO-required environment should trace
    to an approved PO. (Sprint 837: an unverified percentage was removed.)

    Only runs when a PO column was detected; without it the assertion
    is meaningless (every payment would flag) and the test emits a
    skipped result so the sub-ledger tier count stays stable.
    """
    if not has_po_column:
        return APTestResult(
            test_name="Invoice Without PO",
            test_key="invoice_without_po",
            test_tier=TestTier.STRUCTURAL,
            entries_flagged=0,
            total_entries=len(payments),
            flag_rate=0.0,
            severity=Severity.LOW,
            skipped=True,
            description=(
                "Test skipped — no PO Number column detected in the AP file. "
                "AP-T14 requires a ``PO Number`` (or equivalent) column to "
                "evaluate PO compliance."
            ),
            flagged_entries=[],
        )

    # Use AP-T04's round-amount threshold (already configurable) as the
    # materiality proxy — payments above this floor warrant PO review;
    # smaller transactions don't justify the false-positive noise.
    threshold = Decimal(str(config.round_amount_threshold))

    flagged: list[FlaggedPayment] = []
    for p in payments:
        # PO field is considered "present" when non-empty after stripping.
        po = (p.po_number or "").strip()
        if po:
            continue
        # Threshold gate — low-value payments often bypass PO in practice.
        if abs(p.amount) < threshold:
            continue
        severity = Severity.HIGH if abs(p.amount) > threshold * NO_PO_HIGH_MULTIPLE else Severity.MEDIUM
        flagged.append(
            FlaggedPayment(
                entry=p,
                test_name="Invoice Without PO",
                test_key="invoice_without_po",
                test_tier=TestTier.STRUCTURAL,
                severity=severity,
                issue=(
                    f"Payment ${abs(p.amount):,.2f} to {p.vendor_name or '(no vendor)'} "
                    "has no PO Number. Payments without PO linkage may warrant review "
                    f"for billing-scheme risk (ACFE, {standards_registry.get('ACFE 2026').title})."
                ),
                confidence=0.85,
                details={
                    "amount": float(p.amount),
                    "vendor_name": p.vendor_name,
                    "invoice_number": p.invoice_number,
                    "threshold": float(threshold),
                },
            )
        )

    flag_rate = len(flagged) / max(len(payments), 1)
    return APTestResult(
        test_name="Invoice Without PO",
        test_key="invoice_without_po",
        test_tier=TestTier.STRUCTURAL,
        entries_flagged=len(flagged),
        total_entries=len(payments),
        flag_rate=flag_rate,
        severity=Severity.HIGH,
        description=(
            f"Flags payments ≥ ${threshold:,.0f} with no PO Number. "
            f"A billing-scheme screen; the fraud pattern is described in ACFE, {standards_registry.get('ACFE 2026').title}."
        ),
        flagged_entries=flagged,
    )


# =============================================================================
# TEST BATTERY + SCORING
# =============================================================================


@with_parse_memo
def run_ap_test_battery(
    payments: list[APPayment],
    config: Optional[APTestingConfig] = None,
    has_po_column: bool = False,
) -> list[APTestResult]:
    """Run the AP test battery on the payments.

    AP-T14 (Invoice Without PO) is conditional on ``has_po_column`` — when no PO
    column was detected, the test emits a skipped result rather than flag every payment.

    Returns list of APTestResult.
    """
    if config is None:
        config = APTestingConfig()

    return [
        # Tier 1 — Structural
        test_exact_duplicate_payments(payments, config),
        test_missing_critical_fields(payments, config),
        test_check_number_gaps(payments, config),
        test_round_dollar_amounts(payments, config),
        test_payment_before_invoice(payments, config),
        test_invoice_without_po(payments, config, has_po_column),  # Sprint 682: AP-T14
        # Tier 2 — Statistical
        test_fuzzy_duplicate_payments(payments, config),
        test_invoice_number_reuse(payments, config),
        test_unusual_payment_amounts(payments, config),
        test_weekend_payments(payments, config),
        test_high_frequency_vendors(payments, config),
        # Tier 3 — Fraud Indicators
        test_vendor_name_variations(payments, config),
        test_just_below_threshold(payments, config),
        test_suspicious_descriptions(payments, config),
    ]


def calculate_ap_composite_score(
    test_results: list[APTestResult],
    total_entries: int,
) -> APCompositeScore:
    """Calculate the composite diagnostic score from AP test results.

    Delegates to shared test aggregator (Sprint 152).
    """
    result = _shared_calc_cs(test_results, total_entries, entity_label="payments")

    return APCompositeScore(
        score=result.score,
        risk_tier=result.risk_tier,
        tests_run=result.tests_run,
        total_entries=result.total_entries,
        total_flagged=result.total_flagged,
        flag_rate=result.flag_rate,
        flags_by_severity=result.flags_by_severity,
        top_findings=result.top_findings,
        top_flags=[{**f, "tool": "ap_testing"} for f in result.top_flags],
        score_basis=result.score_basis,
    )


def compute_duplicate_payment_summary(
    test_results: list[APTestResult],
    payments: list[APPayment],
    *,
    top_vendors: int = 5,
) -> dict:
    """Sprint 643 — aggregate recovery value, vendor-level duplicate rate,
    and time-trend for AP duplicate-payment detection.

    Recovery value: each duplicate group contributes (count - 1) copies of
    the average amount — the conservative estimate of the excess paid.
    Deduplicates payments that appear in both the exact and fuzzy tests.
    """
    exact = next((t for t in test_results if t.test_key == "exact_duplicate_payments"), None)
    fuzzy = next((t for t in test_results if t.test_key == "fuzzy_duplicate_payments"), None)

    summary: dict[str, Any] = {
        "exact_duplicate_count": exact.entries_flagged if exact else 0,
        "fuzzy_duplicate_count": fuzzy.entries_flagged if fuzzy else 0,
        "recovery_value_total": 0.0,
        "vendor_rates": [],
        "monthly_trend": [],
    }

    seen_rows: set[int] = set()
    dup_rows: set[int] = set()
    dup_vendor_counts: Counter = Counter()
    dup_monthly_counts: Counter = Counter()
    recovery = Decimal("0")

    # Exact duplicates — group by (vendor, invoice, amount, date).
    if exact and exact.flagged_entries:
        exact_groups: dict[tuple, list[FlaggedPayment]] = {}
        for fe in exact.flagged_entries:
            details = fe.details or {}
            key = (
                details.get("vendor", ""),
                details.get("invoice_number", ""),
                details.get("amount", 0),
                details.get("payment_date", ""),
            )
            exact_groups.setdefault(key, []).append(fe)

        for group in exact_groups.values():
            if len(group) < 2:
                continue
            avg_amount = sum(abs(f.entry.amount) for f in group) / len(group)
            recovery += Decimal(str(avg_amount)) * (len(group) - 1)
            for f in group:
                if f.entry.row_number in seen_rows:
                    continue
                seen_rows.add(f.entry.row_number)
                dup_rows.add(f.entry.row_number)
                vendor = f.entry.vendor_name.strip() or "(blank)"
                dup_vendor_counts[vendor] += 1
                parsed = parse_date(f.entry.payment_date)
                if parsed:
                    dup_monthly_counts[f"{parsed.year:04d}-{parsed.month:02d}"] += 1

    # Fuzzy duplicates — pairs emit two flagged rows that already cross-reference
    # each other via `matched_row`. Build pair keys to avoid double-counting.
    if fuzzy and fuzzy.flagged_entries:
        fuzzy_pairs: set[tuple[int, int]] = set()
        row_to_fe: dict[int, FlaggedPayment] = {fe.entry.row_number: fe for fe in fuzzy.flagged_entries}
        for fe in fuzzy.flagged_entries:
            details = fe.details or {}
            matched = details.get("matched_row")
            if matched is None:
                continue
            pair_key = tuple(sorted((fe.entry.row_number, matched)))  # type: ignore[arg-type]
            if pair_key in fuzzy_pairs:
                continue
            fuzzy_pairs.add(pair_key)
            a_row, b_row = pair_key
            a_fe = row_to_fe.get(a_row)
            b_fe = row_to_fe.get(b_row)
            # Use the available side's amount; average when both sides present.
            if a_fe and b_fe:
                avg_amount = (abs(a_fe.entry.amount) + abs(b_fe.entry.amount)) / 2
            elif a_fe:
                avg_amount = abs(a_fe.entry.amount)
            elif b_fe:
                avg_amount = abs(b_fe.entry.amount)
            else:
                continue
            recovery += Decimal(str(avg_amount))
            for row in (a_row, b_row):
                if row in seen_rows:
                    continue
                seen_rows.add(row)
                dup_rows.add(row)
                src_fe = row_to_fe.get(row)
                if src_fe is None:
                    continue
                vendor = src_fe.entry.vendor_name.strip() or "(blank)"
                dup_vendor_counts[vendor] += 1
                parsed = parse_date(src_fe.entry.payment_date)
                if parsed:
                    dup_monthly_counts[f"{parsed.year:04d}-{parsed.month:02d}"] += 1

    # Vendor-level duplicate rate: flagged / total payments per vendor.
    vendor_totals: Counter = Counter()
    for p in payments:
        vendor_totals[p.vendor_name.strip() or "(blank)"] += 1

    vendor_rates: list[dict[str, Any]] = []
    for vendor, dup_count in dup_vendor_counts.most_common(top_vendors):
        total = vendor_totals.get(vendor, 0)
        rate = (dup_count / total) if total > 0 else 0.0
        vendor_rates.append(
            {
                "vendor": vendor,
                "duplicate_payments": dup_count,
                "total_payments": total,
                "duplicate_rate": round(rate, 4),
            }
        )

    monthly_trend = [
        {"month": month, "duplicate_payments": count} for month, count in sorted(dup_monthly_counts.items())
    ]

    summary["recovery_value_total"] = float(recovery.quantize(Decimal("0.01")))
    summary["vendor_rates"] = vendor_rates
    summary["monthly_trend"] = monthly_trend
    summary["distinct_flagged_payments"] = len(dup_rows)
    return summary


# =============================================================================
# ENGINE CLASS (Sprint 519 Phase 3)
# =============================================================================


class APTestingEngine(AuditEngineBase):
    """AP testing engine — extends AuditEngineBase."""

    methodology_tool = "ap_testing"

    def __init__(self, config: Optional[APTestingConfig] = None):
        super().__init__(config or APTestingConfig())

    def detect_columns(self, column_names: list[str]) -> Any:
        return detect_ap_columns(column_names)

    OVERRIDABLE_COLUMNS = (
        "vendor_name_column",
        "amount_column",
        "payment_date_column",
        "invoice_number_column",
        "invoice_date_column",
        "vendor_id_column",
        "check_number_column",
        "description_column",
        "gl_account_column",
        "payment_method_column",
        "po_number_column",
    )

    def after_column_overrides(self, detection: Any, column_mapping: dict) -> None:
        if "invoice_date_column" in column_mapping and detection.payment_date_column:
            detection.has_dual_dates = True
        if "check_number_column" in column_mapping:
            detection.has_check_numbers = True

    def parse_data(self, rows: list[dict], detection: Any) -> list:
        return parse_ap_payments(rows, detection)

    def run_quality_checks(self, entries: list, detection: Any) -> Any:
        return assess_ap_data_quality(entries, detection)

    def run_tests(self, entries: list) -> Any:
        # Sprint 682: pass PO-column presence so AP-T14 knows whether to
        # fire or emit a skipped result. Detection is set by the base
        # pipeline before run_tests is invoked.
        has_po_column = bool(self.detection and getattr(self.detection, "po_number_column", None))
        return run_ap_test_battery(entries, self.config, has_po_column=has_po_column)

    def compute_score(self, test_results: list, entry_count: int) -> Any:
        return calculate_ap_composite_score(test_results, entry_count)

    def build_result(
        self,
        composite: Any,
        test_output: Any,
        data_quality: Any,
        detection: Any,
        entries: list,
        enrichment: Any,
    ) -> Any:
        return APTestingResult(
            composite_score=composite,
            test_results=test_output,
            data_quality=data_quality,
            column_detection=detection,
            duplicate_payment_summary=compute_duplicate_payment_summary(test_output, entries),
        )


# =============================================================================
# MAIN ENTRY POINT
# =============================================================================


@with_parse_memo
def run_ap_testing(
    rows: list[dict],
    column_names: list[str],
    config: Optional[APTestingConfig] = None,
    column_mapping: Optional[dict] = None,
) -> APTestingResult:
    """Run the complete AP testing pipeline.

    Args:
        rows: List of dicts (raw AP data rows)
        column_names: List of column header names
        config: Optional testing configuration
        column_mapping: Optional manual column mapping override

    Returns:
        APTestingResult with composite score, test results, data quality, etc.
    """
    engine = APTestingEngine(config)
    result: APTestingResult = engine.run_pipeline(rows, column_names, column_mapping)
    return result
