"""
Revenue Testing Engine — Sprint 104

Automated revenue recognition testing addressing ISA 240 presumed fraud risk.
Parses revenue GL extracts (CSV/Excel), detects columns, runs structural,
statistical, advanced and contract-aware tests (the list and count are declared
in tools_registry.py).

ZERO-STORAGE COMPLIANCE:
- All files processed in-memory only
- Test results are ephemeral (computed on demand)
- No raw revenue data is stored

Audit Standards References:
- ISA 240: The Auditor's Responsibilities Relating to Fraud
  (presumed fraud risk in revenue recognition)
- ISA 500: Audit Evidence
- PCAOB AS 2401: Consideration of Fraud
"""

import statistics
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from typing import Any, Optional

from engine_framework import AuditEngineBase
from shared.column_detector import ColumnFieldConfig, detect_columns
from shared.data_quality import FieldQualityConfig
from shared.data_quality import assess_data_quality as _shared_assess_dq
from shared.flag_listing import ROUND_AMOUNT_SELECTION, FlagRecord, build_listing, flag_records, severity_counts
from shared.keyword_match import contains_keyword
from shared.methodology_record import MethodologyRecord
from shared.monetary import decimals_to_floats
from shared.parsing_helpers import parse_date, safe_decimal, safe_str, with_parse_memo
from shared.round_amounts import ROUND_AMOUNT_PATTERNS_4TIER, keep_most_severe, match_round_amount
from shared.test_aggregator import calculate_composite_score as _shared_calc_cs
from shared.testing_enums import (
    RiskTier,
    Severity,
    TestTier,
    score_to_risk_tier,  # noqa: F401 — re-export for backward compat
    zscore_to_severity,
)

# =============================================================================
# CONFIGURATION
# =============================================================================


@dataclass
class RevenueTestingConfig:
    """Configurable thresholds for all revenue tests."""

    # RT-01: Large manual entries
    large_entry_threshold: float = 50000.0

    # RT-02: Year-end concentration
    year_end_days: int = 7
    year_end_concentration_pct: float = 0.20

    # RT-03: Round amounts
    round_amount_threshold: float = 10000.0
    round_amount_max_flags: int = 50

    # RT-04: Sign anomalies (debit balances in revenue)
    sign_anomaly_enabled: bool = True

    # RT-05: Unclassified entries
    unclassified_enabled: bool = True

    # RT-06: Z-score outliers
    zscore_threshold: float = 2.5
    zscore_min_entries: int = 10

    # RT-07: Revenue trend variance (requires prior_period_total)
    trend_variance_pct: float = 0.30
    prior_period_total: Optional[float] = None

    # RT-08: Concentration risk
    concentration_threshold_pct: float = 0.50

    # RT-09: Cut-off risk (entries near period boundaries)
    cutoff_days: int = 3
    period_start: Optional[str] = None
    period_end: Optional[str] = None

    # RT-10: Benford's Law (Sprint 641 — shared module parity with JE/payroll)
    benford_min_entries: int = 50
    benford_min_magnitude_range: float = 2.0  # orders of magnitude
    benford_min_amount: float = 1.0  # exclude sub-dollar amounts
    benford_chi_sq_threshold: float = 15.507  # df=8, alpha=0.05 (legacy fallback; conformity now drives severity)

    # RT-11: Duplicate entries
    duplicate_enabled: bool = True

    # RT-12: Contra-revenue anomalies
    contra_threshold_pct: float = 0.15
    contra_keywords: list[str] = field(
        default_factory=lambda: [
            "return",
            "refund",
            "allowance",
            "discount",
            "rebate",
            "credit memo",
            "credit note",
            "reversal",
            "write-off",
            "write off",
            "contra",
            "adjustment",
        ]
    )

    # RT-13: Recognition before satisfaction (ASC 606 — Sprint 350)
    recognition_lead_days_high: int = 7


# Sprint 1093 (pre-launch order 22): cut-offs no setting changes, named so the tests and the
# methodology record read the same value. All are Paciolus conventions. Changing one changes the
# methodology version.
LARGE_ENTRY_HIGH_MULTIPLE = 2
YEAR_END_HIGH_SHARE = 0.40
ENTRY_HIGH_AMOUNT = 50000  # sign anomalies, cut-off and prior-period timing: HIGH above
ENTRY_MEDIUM_AMOUNT = 10000  # the same three tests: MEDIUM above
TREND_HIGH_CHANGE = 0.50
CONCENTRATION_HIGH_SHARE = 0.70
DUPLICATE_HIGH_AMOUNT = 10000
CONTRA_HIGH_SHARE = 0.25
CONTRACT_FIELDS_HIGH_COUNT = 2
MANUAL_ENTRY_TYPES = ("manual", "man", "m", "manual entry", "manual je", "user")
OVER_TIME_METHODS = (
    "over-time",
    "over time",
    "overtime",
    "percentage of completion",
    "input method",
    "output method",
)


# =============================================================================
# REVENUE COLUMN DETECTION
# =============================================================================

REVENUE_DATE_PATTERNS = [
    (r"^date$", 0.90, True),
    (r"^entry\s*date$", 1.0, True),
    (r"^posting\s*date$", 0.98, True),
    (r"^transaction\s*date$", 0.95, True),
    (r"^effective\s*date$", 0.90, True),
    (r"^gl\s*date$", 0.90, True),
    (r"^journal\s*date$", 0.85, True),
    (r"^period\s*date$", 0.80, True),
    (r"date", 0.55, False),
]

REVENUE_AMOUNT_PATTERNS = [
    (r"^amount$", 0.95, True),
    (r"^credit$", 0.90, True),
    (r"^revenue\s*amount$", 1.0, True),
    (r"^net\s*amount$", 0.90, True),
    (r"^gross\s*amount$", 0.85, True),
    (r"^total\s*amount$", 0.85, True),
    (r"^debit$", 0.70, True),
    (r"^balance$", 0.65, True),
    (r"amount", 0.55, False),
]

REVENUE_ACCOUNT_NAME_PATTERNS = [
    (r"^account\s*name$", 1.0, True),
    (r"^account\s*description$", 0.95, True),
    (r"^gl\s*account\s*name$", 0.95, True),
    (r"^account$", 0.80, True),
    (r"^revenue\s*account$", 0.90, True),
    (r"^revenue\s*category$", 0.85, True),
    (r"^revenue\s*type$", 0.80, True),
    (r"account.?name", 0.70, False),
    (r"account.?desc", 0.65, False),
]

REVENUE_ACCOUNT_NUMBER_PATTERNS = [
    (r"^account\s*number$", 1.0, True),
    (r"^account\s*no$", 0.98, True),
    (r"^account\s*#$", 0.95, True),
    (r"^account\s*code$", 0.95, True),
    (r"^gl\s*account$", 0.90, True),
    (r"^gl\s*code$", 0.90, True),
    (r"^gl\s*account\s*number$", 0.95, True),
    (r"account.?num", 0.65, False),
    (r"account.?code", 0.60, False),
]

REVENUE_DESCRIPTION_PATTERNS = [
    (r"^description$", 1.0, True),
    (r"^memo$", 0.90, True),
    (r"^narration$", 0.90, True),
    (r"^narrative$", 0.85, True),
    (r"^line\s*description$", 0.90, True),
    (r"^journal\s*description$", 0.90, True),
    (r"^comment$", 0.75, True),
    (r"^remarks$", 0.75, True),
    (r"description", 0.60, False),
    (r"memo", 0.55, False),
]

REVENUE_ENTRY_TYPE_PATTERNS = [
    (r"^entry\s*type$", 1.0, True),
    (r"^source$", 0.85, True),
    (r"^source\s*type$", 0.90, True),
    (r"^journal\s*type$", 0.90, True),
    (r"^type$", 0.70, True),
    (r"^manual\s*auto$", 0.85, True),
    (r"^origin$", 0.75, True),
    (r"entry.?type", 0.65, False),
    (r"source", 0.50, False),
]

REVENUE_REFERENCE_PATTERNS = [
    (r"^reference$", 0.95, True),
    (r"^reference\s*number$", 1.0, True),
    (r"^ref\s*no$", 0.95, True),
    (r"^journal\s*number$", 0.90, True),
    (r"^journal\s*no$", 0.90, True),
    (r"^document\s*number$", 0.85, True),
    (r"^doc\s*no$", 0.80, True),
    (r"^invoice\s*number$", 0.75, True),
    (r"reference", 0.55, False),
]

REVENUE_POSTED_BY_PATTERNS = [
    (r"^posted\s*by$", 1.0, True),
    (r"^entered\s*by$", 0.98, True),
    (r"^created\s*by$", 0.95, True),
    (r"^user$", 0.75, True),
    (r"^user\s*id$", 0.80, True),
    (r"^preparer$", 0.85, True),
    (r"posted.?by", 0.70, False),
    (r"entered.?by", 0.65, False),
]

# Contract-aware column patterns (ASC 606 / IFRS 15 — Sprint 350)
REVENUE_CONTRACT_ID_PATTERNS = [
    (r"^contract\s*id$", 1.0, True),
    (r"^contract\s*number$", 0.98, True),
    (r"^contract\s*no$", 0.95, True),
    (r"^contract\s*#$", 0.95, True),
    (r"^contract\s*code$", 0.90, True),
    (r"^contract\s*ref$", 0.85, True),
    (r"contract.?id", 0.70, False),
    (r"contract.?num", 0.65, False),
    (r"contract.?no", 0.60, False),
]

REVENUE_PO_ID_PATTERNS = [
    (r"^performance\s*obligation\s*id$", 1.0, True),
    (r"^performance\s*obligation$", 0.95, True),
    (r"^po\s*id$", 0.85, True),
    (r"^obligation\s*id$", 0.90, True),
    (r"^obligation$", 0.80, True),
    (r"^deliverable\s*id$", 0.85, True),
    (r"^deliverable$", 0.75, True),
    (r"performance.?obligation", 0.70, False),
    (r"obligation.?id", 0.60, False),
]

REVENUE_RECOGNITION_METHOD_PATTERNS = [
    (r"^recognition\s*method$", 1.0, True),
    (r"^rev\s*rec\s*method$", 0.95, True),
    (r"^recognition\s*type$", 0.90, True),
    (r"^timing\s*of\s*recognition$", 0.90, True),
    (r"^satisfaction\s*method$", 0.85, True),
    (r"^over\s*time\s*point$", 0.80, True),
    (r"recognition.?method", 0.70, False),
    (r"rev.?rec", 0.55, False),
]

REVENUE_CONTRACT_MODIFICATION_PATTERNS = [
    (r"^contract\s*modification$", 1.0, True),
    (r"^modification\s*type$", 0.95, True),
    (r"^mod\s*type$", 0.85, True),
    (r"^modification\s*treatment$", 0.95, True),
    (r"^modification\s*indicator$", 0.90, True),
    (r"^amendment\s*type$", 0.80, True),
    (r"modification", 0.55, False),
]

REVENUE_ALLOCATION_BASIS_PATTERNS = [
    (r"^allocation\s*basis$", 1.0, True),
    (r"^ssp\s*basis$", 0.95, True),
    (r"^standalone\s*selling\s*price$", 0.95, True),
    (r"^allocation\s*method$", 0.90, True),
    (r"^ssp\s*method$", 0.90, True),
    (r"^price\s*allocation$", 0.85, True),
    (r"allocation.?basis", 0.70, False),
    (r"ssp", 0.55, False),
]

REVENUE_OBLIGATION_SATISFACTION_PATTERNS = [
    (r"^obligation\s*satisfaction\s*date$", 1.0, True),
    (r"^satisfaction\s*date$", 0.95, True),
    (r"^performance\s*date$", 0.90, True),
    (r"^completion\s*date$", 0.85, True),
    (r"^delivery\s*date$", 0.80, True),
    (r"^fulfillment\s*date$", 0.80, True),
    (r"^service\s*completion$", 0.75, True),
    (r"satisfaction.?date", 0.65, False),
    (r"completion.?date", 0.55, False),
]

# Shared column detector configs (replaces RevenueColumnType + _COLUMN_PATTERNS)
REVENUE_COLUMN_CONFIGS: list[ColumnFieldConfig] = [
    ColumnFieldConfig("account_number_column", REVENUE_ACCOUNT_NUMBER_PATTERNS, priority=10),
    ColumnFieldConfig("account_name_column", REVENUE_ACCOUNT_NAME_PATTERNS, priority=15),
    ColumnFieldConfig(
        "date_column",
        REVENUE_DATE_PATTERNS,
        required=True,
        missing_note="Could not identify a Date column",
        priority=20,
    ),
    ColumnFieldConfig(
        "amount_column",
        REVENUE_AMOUNT_PATTERNS,
        required=True,
        missing_note="Could not identify an Amount column",
        priority=30,
    ),
    ColumnFieldConfig("description_column", REVENUE_DESCRIPTION_PATTERNS, priority=40),
    ColumnFieldConfig("entry_type_column", REVENUE_ENTRY_TYPE_PATTERNS, priority=50),
    ColumnFieldConfig("reference_column", REVENUE_REFERENCE_PATTERNS, priority=55),
    ColumnFieldConfig("posted_by_column", REVENUE_POSTED_BY_PATTERNS, priority=60),
    # Contract-aware columns (ASC 606 / IFRS 15 — all optional)
    ColumnFieldConfig("contract_id_column", REVENUE_CONTRACT_ID_PATTERNS, priority=65),
    ColumnFieldConfig("performance_obligation_id_column", REVENUE_PO_ID_PATTERNS, priority=70),
    ColumnFieldConfig("recognition_method_column", REVENUE_RECOGNITION_METHOD_PATTERNS, priority=75),
    ColumnFieldConfig("contract_modification_column", REVENUE_CONTRACT_MODIFICATION_PATTERNS, priority=80),
    ColumnFieldConfig("allocation_basis_column", REVENUE_ALLOCATION_BASIS_PATTERNS, priority=85),
    ColumnFieldConfig("obligation_satisfaction_date_column", REVENUE_OBLIGATION_SATISFACTION_PATTERNS, priority=90),
]


@dataclass
class RevenueColumnDetection:
    """Result of revenue column detection."""

    date_column: Optional[str] = None
    amount_column: Optional[str] = None
    account_name_column: Optional[str] = None
    account_number_column: Optional[str] = None
    description_column: Optional[str] = None
    entry_type_column: Optional[str] = None
    reference_column: Optional[str] = None
    posted_by_column: Optional[str] = None
    # Contract-aware columns (ASC 606 / IFRS 15 — Sprint 350)
    contract_id_column: Optional[str] = None
    performance_obligation_id_column: Optional[str] = None
    recognition_method_column: Optional[str] = None
    contract_modification_column: Optional[str] = None
    allocation_basis_column: Optional[str] = None
    obligation_satisfaction_date_column: Optional[str] = None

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
            "account_name_column": self.account_name_column,
            "account_number_column": self.account_number_column,
            "description_column": self.description_column,
            "entry_type_column": self.entry_type_column,
            "reference_column": self.reference_column,
            "posted_by_column": self.posted_by_column,
            "contract_id_column": self.contract_id_column,
            "performance_obligation_id_column": self.performance_obligation_id_column,
            "recognition_method_column": self.recognition_method_column,
            "contract_modification_column": self.contract_modification_column,
            "allocation_basis_column": self.allocation_basis_column,
            "obligation_satisfaction_date_column": self.obligation_satisfaction_date_column,
            "overall_confidence": round(self.overall_confidence, 2),
            "requires_mapping": self.requires_mapping,
            "all_columns": self.all_columns,
            "detection_notes": self.detection_notes,
        }


def detect_revenue_columns(column_names: list[str]) -> RevenueColumnDetection:
    """Detect revenue GL columns using shared column detector."""
    detection = detect_columns(column_names, REVENUE_COLUMN_CONFIGS)
    result = RevenueColumnDetection(all_columns=detection.all_columns)

    # Map shared detection results to revenue-specific fields
    result.account_number_column = detection.get_column("account_number_column")
    result.account_name_column = detection.get_column("account_name_column")
    result.date_column = detection.get_column("date_column")
    result.amount_column = detection.get_column("amount_column")
    result.description_column = detection.get_column("description_column")
    result.entry_type_column = detection.get_column("entry_type_column")
    result.reference_column = detection.get_column("reference_column")
    result.posted_by_column = detection.get_column("posted_by_column")
    # Contract-aware columns
    result.contract_id_column = detection.get_column("contract_id_column")
    result.performance_obligation_id_column = detection.get_column("performance_obligation_id_column")
    result.recognition_method_column = detection.get_column("recognition_method_column")
    result.contract_modification_column = detection.get_column("contract_modification_column")
    result.allocation_basis_column = detection.get_column("allocation_basis_column")
    result.obligation_satisfaction_date_column = detection.get_column("obligation_satisfaction_date_column")

    notes = list(detection.detection_notes)

    # Confidence: min of required columns (date, amount, account identifier)
    required_confs = [
        detection.get_confidence("date_column") if result.date_column else 0.0,
        detection.get_confidence("amount_column") if result.amount_column else 0.0,
    ]
    acct_conf = max(
        detection.get_confidence("account_number_column") if result.account_number_column else 0.0,
        detection.get_confidence("account_name_column") if result.account_name_column else 0.0,
    )
    if acct_conf == 0.0:
        notes.append("Could not identify an Account column")
    required_confs.append(acct_conf)

    result.overall_confidence = min(required_confs) if required_confs else 0.0
    result.detection_notes = notes
    return result


# =============================================================================
# DATA MODELS
# =============================================================================


@dataclass
class RevenueEntry:
    """A single line from the revenue GL extract."""

    date: Optional[str] = None
    amount: Decimal = Decimal("0")
    account_name: Optional[str] = None
    account_number: Optional[str] = None
    description: Optional[str] = None
    entry_type: Optional[str] = None
    reference: Optional[str] = None
    posted_by: Optional[str] = None
    row_number: int = 0
    # Contract-aware fields (ASC 606 / IFRS 15 — Sprint 350)
    contract_id: Optional[str] = None
    performance_obligation_id: Optional[str] = None
    recognition_method: Optional[str] = None
    contract_modification: Optional[str] = None
    allocation_basis: Optional[str] = None
    obligation_satisfaction_date: Optional[str] = None

    def __post_init__(self) -> None:
        if isinstance(self.amount, (int, float)):
            self.amount = Decimal(str(self.amount))

    def to_dict(self) -> dict:
        return {
            "date": self.date,
            "amount": self.amount,
            "account_name": self.account_name,
            "account_number": self.account_number,
            "description": self.description,
            "entry_type": self.entry_type,
            "reference": self.reference,
            "posted_by": self.posted_by,
            "row_number": self.row_number,
            "contract_id": self.contract_id,
            "performance_obligation_id": self.performance_obligation_id,
            "recognition_method": self.recognition_method,
            "contract_modification": self.contract_modification,
            "allocation_basis": self.allocation_basis,
            "obligation_satisfaction_date": self.obligation_satisfaction_date,
        }


@dataclass
class FlaggedRevenue:
    """A revenue entry flagged by a test."""

    entry: RevenueEntry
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
class RevenueTestResult:
    """Result of a single revenue test."""

    test_name: str
    test_key: str
    test_tier: TestTier
    entries_flagged: int
    total_entries: int
    flag_rate: float
    severity: Severity
    description: str
    flagged_entries: list[FlaggedRevenue] = field(default_factory=list)
    skipped: bool = False
    skip_reason: Optional[str] = None
    # Sprint 998: what the analysis actually used, so the memo and the screen
    # describe it (RT-02: applied period end and window; RT-08: the grouping).
    analysis_basis: Optional[dict[str, Any]] = None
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
            **({"analysis_basis": self.analysis_basis} if self.analysis_basis is not None else {}),
            **({"listing": self.listing} if self.listing is not None else {}),
        }


@dataclass
class RevenueDataQuality:
    """Quality assessment of the revenue data."""

    completeness_score: float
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
class RevenueCompositeScore:
    """Overall revenue testing composite score."""

    score: float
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
class ContractEvidenceLevel:
    """Assessment of contract data availability (ASC 606 / IFRS 15 — Sprint 350).

    Determines which contract-aware tests can run and confidence modifiers.
    """

    level: str  # "full", "partial", "minimal", "none"
    confidence_modifier: float
    detected_fields: list[str] = field(default_factory=list)
    total_contract_fields: int = 6

    def to_dict(self) -> dict:
        return {
            "level": self.level,
            "confidence_modifier": round(self.confidence_modifier, 2),
            "detected_fields": self.detected_fields,
            "total_contract_fields": self.total_contract_fields,
            "detected_count": len(self.detected_fields),
        }


def assess_contract_evidence(detection: RevenueColumnDetection) -> ContractEvidenceLevel:
    """Assess the level of contract data available for ASC 606 / IFRS 15 testing.

    Returns a ContractEvidenceLevel with level and confidence modifier based on
    which of the 6 optional contract columns were detected.
    """
    contract_fields = []
    if detection.contract_id_column:
        contract_fields.append("contract_id")
    if detection.performance_obligation_id_column:
        contract_fields.append("performance_obligation_id")
    if detection.recognition_method_column:
        contract_fields.append("recognition_method")
    if detection.contract_modification_column:
        contract_fields.append("contract_modification")
    if detection.allocation_basis_column:
        contract_fields.append("allocation_basis")
    if detection.obligation_satisfaction_date_column:
        contract_fields.append("obligation_satisfaction_date")

    count = len(contract_fields)

    if count == 6:
        return ContractEvidenceLevel(
            level="full",
            confidence_modifier=1.0,
            detected_fields=contract_fields,
        )
    elif count >= 2 and "contract_id" in contract_fields:
        return ContractEvidenceLevel(
            level="partial",
            confidence_modifier=0.70,
            detected_fields=contract_fields,
        )
    elif count >= 1:
        return ContractEvidenceLevel(
            level="minimal",
            confidence_modifier=0.50,
            detected_fields=contract_fields,
        )
    else:
        return ContractEvidenceLevel(
            level="none",
            confidence_modifier=0.0,
            detected_fields=contract_fields,
        )


@dataclass
class RevenueTestingResult:
    """Complete result of revenue testing."""

    composite_score: RevenueCompositeScore
    test_results: list[RevenueTestResult] = field(default_factory=list)
    data_quality: Optional[RevenueDataQuality] = None
    column_detection: Optional[RevenueColumnDetection] = None
    contract_evidence: Optional[ContractEvidenceLevel] = None
    # Sprint 884 (CEO 2026-11-30): the memo's revenue figures come from the engine.
    # ``total_revenue`` is gross revenue on the file's normal side (the Sprint 829
    # base RT-08 uses); ``amount_tested`` is the absolute amount of every entry.
    # Flagged amounts are absolute, so their share is stated against
    # ``amount_tested`` and cannot exceed 100%.
    total_revenue: Optional[Decimal] = None
    amount_tested: Optional[Decimal] = None
    # Sprint 1017 (decision 6): the absolute amount of every entry whose own
    # severity is HIGH, across every test, each source row once; aggregate
    # findings left out; HIGH round amounts beyond the list cap included.
    high_severity_amount: Optional[Decimal] = None
    methodology: Optional[MethodologyRecord] = None  # Sprint 1093: what this run applied

    def to_dict(self) -> dict:
        return {
            "composite_score": self.composite_score.to_dict(),
            "test_results": [t.to_dict() for t in self.test_results],
            "data_quality": self.data_quality.to_dict() if self.data_quality else None,
            "column_detection": self.column_detection.to_dict() if self.column_detection else None,
            "contract_evidence": self.contract_evidence.to_dict() if self.contract_evidence else None,
            "total_revenue": round(self.total_revenue, 2) if self.total_revenue is not None else None,
            "amount_tested": round(self.amount_tested, 2) if self.amount_tested is not None else None,
            "high_severity_amount": (
                round(self.high_severity_amount, 2) if self.high_severity_amount is not None else None
            ),
            **({"methodology": self.methodology.to_dict()} if self.methodology is not None else {}),
        }


def _is_manual_entry(entry_type: Optional[str]) -> bool:
    """Check if an entry type string indicates a manual entry."""
    if not entry_type:
        return False
    lower = entry_type.lower().strip()
    return lower in MANUAL_ENTRY_TYPES


def _is_contra_revenue(desc: Optional[str], account_name: Optional[str], keywords: list[str]) -> bool:
    """Check if an entry represents contra-revenue (returns, allowances, etc.)."""
    return contains_keyword(f"{desc or ''} {account_name or ''}", keywords)


# =============================================================================
# PARSER
# =============================================================================


def parse_revenue_entries(
    rows: list[dict],
    detection: RevenueColumnDetection,
) -> list[RevenueEntry]:
    """Parse raw rows into RevenueEntry objects using detected columns."""
    entries: list[RevenueEntry] = []
    for idx, row in enumerate(rows):
        entry = RevenueEntry(row_number=idx + 1)
        if detection.date_column:
            entry.date = safe_str(row.get(detection.date_column))
        if detection.amount_column:
            entry.amount = safe_decimal(row.get(detection.amount_column))
        if detection.account_name_column:
            entry.account_name = safe_str(row.get(detection.account_name_column))
        if detection.account_number_column:
            entry.account_number = safe_str(row.get(detection.account_number_column))
        if detection.description_column:
            entry.description = safe_str(row.get(detection.description_column))
        if detection.entry_type_column:
            entry.entry_type = safe_str(row.get(detection.entry_type_column))
        if detection.reference_column:
            entry.reference = safe_str(row.get(detection.reference_column))
        if detection.posted_by_column:
            entry.posted_by = safe_str(row.get(detection.posted_by_column))
        # Contract-aware fields
        if detection.contract_id_column:
            entry.contract_id = safe_str(row.get(detection.contract_id_column))
        if detection.performance_obligation_id_column:
            entry.performance_obligation_id = safe_str(row.get(detection.performance_obligation_id_column))
        if detection.recognition_method_column:
            entry.recognition_method = safe_str(row.get(detection.recognition_method_column))
        if detection.contract_modification_column:
            entry.contract_modification = safe_str(row.get(detection.contract_modification_column))
        if detection.allocation_basis_column:
            entry.allocation_basis = safe_str(row.get(detection.allocation_basis_column))
        if detection.obligation_satisfaction_date_column:
            entry.obligation_satisfaction_date = safe_str(row.get(detection.obligation_satisfaction_date_column))
        entries.append(entry)
    return entries


# =============================================================================
# DATA QUALITY
# =============================================================================


def assess_revenue_data_quality(
    entries: list[RevenueEntry],
    detection: RevenueColumnDetection,
) -> RevenueDataQuality:
    """Assess quality and completeness of revenue data.

    Delegates to shared data quality engine (Sprint 152).
    """
    configs: list[FieldQualityConfig] = [
        FieldQualityConfig(
            "date",
            lambda e: e.date,
            weight=0.30,
            issue_threshold=0.95,
            issue_template="Missing date on {unfilled} entries",
        ),
        FieldQualityConfig(
            "amount",
            lambda e: e.amount != 0,
            weight=0.35,
            issue_threshold=0.90,
            issue_template="{unfilled} entries have zero amount",
        ),
        FieldQualityConfig(
            "account",
            lambda e: e.account_name or e.account_number,
            weight=0.25,
            issue_threshold=0.90,
            issue_template="Missing account on {unfilled} entries",
        ),
    ]

    if detection.description_column:
        configs.append(
            FieldQualityConfig(
                "description",
                lambda e: e.description,
                issue_threshold=0.80,
                issue_template="Low description fill rate: {fill_pct}",
            )
        )
    if detection.entry_type_column:
        configs.append(FieldQualityConfig("entry_type", lambda e: e.entry_type))
    if detection.contract_id_column:
        configs.append(FieldQualityConfig("contract_id", lambda e: e.contract_id))
    if detection.obligation_satisfaction_date_column:
        configs.append(FieldQualityConfig("obligation_satisfaction_date", lambda e: e.obligation_satisfaction_date))

    result = _shared_assess_dq(entries, configs, optional_weight_pool=0.10, domain="revenue_testing")

    return RevenueDataQuality(
        completeness_score=result.completeness_score,
        field_fill_rates=result.field_fill_rates,
        detected_issues=result.detected_issues,
        total_rows=result.total_rows,
    )


# score_to_risk_tier is imported from shared.testing_enums (Sprint 152)


# =============================================================================
# TIER 1 — STRUCTURAL TESTS
# =============================================================================


def test_large_manual_entries(
    entries: list[RevenueEntry],
    config: RevenueTestingConfig,
) -> RevenueTestResult:
    """RT-01: Large Manual Revenue Entries.

    Flags manual entries at or above config.large_entry_threshold — a fixed
    $50,000 Paciolus default, not performance materiality (Sprint 837).
    If no entry_type column, all entries above threshold are flagged as LOW.
    """
    flagged: list[FlaggedRevenue] = []

    for e in entries:
        amt = abs(e.amount)
        if amt < config.large_entry_threshold:
            continue

        is_manual = _is_manual_entry(e.entry_type)
        if is_manual:
            severity = (
                Severity.HIGH if amt > config.large_entry_threshold * LARGE_ENTRY_HIGH_MULTIPLE else Severity.MEDIUM
            )
            confidence = 0.90
        elif e.entry_type is None:
            severity = Severity.LOW
            confidence = 0.60
        else:
            continue

        flagged.append(
            FlaggedRevenue(
                entry=e,
                test_name="Large Manual Revenue Entries",
                test_key="large_manual_entries",
                test_tier=TestTier.STRUCTURAL,
                severity=severity,
                issue=f"{'Manual' if is_manual else 'Unknown source'} revenue entry: ${amt:,.2f}"
                + (f" by {e.posted_by}" if e.posted_by else ""),
                confidence=confidence,
                details={"amount": amt, "is_manual": is_manual, "entry_type": e.entry_type},
            )
        )

    flag_rate = len(flagged) / max(len(entries), 1)
    return RevenueTestResult(
        test_name="Large Manual Revenue Entries",
        test_key="large_manual_entries",
        test_tier=TestTier.STRUCTURAL,
        entries_flagged=len(flagged),
        total_entries=len(entries),
        flag_rate=flag_rate,
        severity=Severity.HIGH,
        description=(
            f"Flags manual revenue entries of ${config.large_entry_threshold:,.0f} or more "
            "(a fixed Paciolus default, not performance materiality). Revenue is a presumed "
            "fraud risk under ISA 240."
        ),
        flagged_entries=flagged,
    )


def test_year_end_concentration(
    entries: list[RevenueEntry],
    config: RevenueTestingConfig,
) -> RevenueTestResult:
    """RT-02: Year-End Revenue Concentration.

    Flags if >20% of period revenue is recorded in the last 7 days.
    """
    dates = [(e, parse_date(e.date)) for e in entries]
    dated = [(e, d) for e, d in dates if d is not None]

    if len(dated) < 2:
        return RevenueTestResult(
            test_name="Year-End Revenue Concentration",
            test_key="year_end_concentration",
            test_tier=TestTier.STRUCTURAL,
            entries_flagged=0,
            total_entries=len(entries),
            flag_rate=0.0,
            severity=Severity.LOW,
            skipped=True,
            description="Insufficient dated entries for year-end concentration analysis.",
            flagged_entries=[],
        )

    # Sprint 829: the configured period end, as RT-09 uses — the last date in
    # the data put January entries in "year-end" revenue and dropped the real
    # last week of December. Without one, the month-end of the last entry.
    from datetime import timedelta

    configured_end = parse_date(config.period_end) if config.period_end else None
    cutoff_date = configured_end or _month_end(max(d for _, d in dated))
    period_start = parse_date(config.period_start) if config.period_start else None
    dated = [(e, d) for e, d in dated if d <= cutoff_date and (period_start is None or d >= period_start)]

    boundary = cutoff_date - timedelta(days=config.year_end_days)

    total_revenue = sum((abs(e.amount) for e, d in dated), Decimal("0"))
    if total_revenue == 0:
        return RevenueTestResult(
            test_name="Year-End Revenue Concentration",
            test_key="year_end_concentration",
            test_tier=TestTier.STRUCTURAL,
            entries_flagged=0,
            total_entries=len(entries),
            flag_rate=0.0,
            severity=Severity.LOW,
            skipped=True,
            description="Zero total revenue — concentration analysis not applicable.",
            flagged_entries=[],
        )

    last_week_entries = [(e, d) for e, d in dated if d > boundary]
    last_week_revenue = sum((abs(e.amount) for e, d in last_week_entries), Decimal("0"))
    concentration_pct = last_week_revenue / total_revenue

    flagged: list[FlaggedRevenue] = []
    if concentration_pct > config.year_end_concentration_pct:
        severity = Severity.HIGH if concentration_pct > YEAR_END_HIGH_SHARE else Severity.MEDIUM
        for e, d in last_week_entries:
            flagged.append(
                FlaggedRevenue(
                    entry=e,
                    test_name="Year-End Revenue Concentration",
                    test_key="year_end_concentration",
                    test_tier=TestTier.STRUCTURAL,
                    severity=severity,
                    issue=f"Revenue entry in last {config.year_end_days} days: ${abs(e.amount):,.2f} on {e.date}"
                    f" ({concentration_pct:.1%} of period total in last week)",
                    confidence=0.80,
                    details={
                        "concentration_pct": round(concentration_pct, 4),
                        "last_week_revenue": round(last_week_revenue, 2),
                        "total_revenue": round(total_revenue, 2),
                        "boundary_date": str(boundary),
                    },
                )
            )

    flag_rate = len(flagged) / max(len(entries), 1)
    return RevenueTestResult(
        test_name="Year-End Revenue Concentration",
        test_key="year_end_concentration",
        test_tier=TestTier.STRUCTURAL,
        entries_flagged=len(flagged),
        total_entries=len(entries),
        flag_rate=flag_rate,
        severity=Severity.MEDIUM,
        description=f"Flags revenue concentrated in the last {config.year_end_days} days (>{config.year_end_concentration_pct:.0%} threshold).",
        flagged_entries=flagged,
        analysis_basis={
            "period_end": cutoff_date.isoformat(),
            "period_end_source": "configured" if configured_end else "month_end_of_last_entry",
            "window_days": config.year_end_days,
            "window_start": (boundary + timedelta(days=1)).isoformat(),
        },
    )


def test_round_revenue_amounts(
    entries: list[RevenueEntry],
    config: RevenueTestingConfig,
) -> RevenueTestResult:
    """RT-03: Round Amount Revenue Entries."""
    flagged: list[FlaggedRevenue] = []

    for e in entries:
        amt = abs(e.amount)
        if amt < config.round_amount_threshold:
            continue

        match = match_round_amount(amt, ROUND_AMOUNT_PATTERNS_4TIER)  # largest pattern only
        if match is None:
            continue
        divisor, name, severity = match
        flagged.append(
            FlaggedRevenue(
                entry=e,
                test_name="Round Revenue Amounts",
                test_key="round_revenue_amounts",
                test_tier=TestTier.STRUCTURAL,
                severity=severity,
                issue=f"Round amount: ${amt:,.0f} (divisible by ${divisor:,.0f})",
                confidence=0.70,
                details={"amount": amt, "pattern": name, "divisor": divisor},
            )
        )

    # Sprint 831: count every round amount, keep the most severe then the
    # largest, the same order as JE, AP and Payroll (shared helper since
    # Sprint 819 item 3).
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

    flag_rate = total_flagged / max(len(entries), 1)
    return RevenueTestResult(
        test_name="Round Revenue Amounts",
        test_key="round_revenue_amounts",
        test_tier=TestTier.STRUCTURAL,
        entries_flagged=total_flagged,
        total_entries=len(entries),
        flag_rate=flag_rate,
        severity=Severity.LOW,
        description="Flags revenue entries at round dollar amounts that may indicate estimates.",
        flagged_entries=flagged,
        listing=listing,
        uncapped_flags=uncapped,
    )


def _revenue_sign(entries: list[RevenueEntry]) -> int:
    """+1 when the file records revenue as positive numbers, −1 when as credits.

    Sprint 829: a revenue register has one amount column and the exporter
    picks the sign. The file's dominant sign is its normal side; amounts on the
    other side are returns, reversals and other contra activity.
    """
    nonzero = [e.amount for e in entries if e.amount != 0]
    return 1 if nonzero and sum(1 for a in nonzero if a > 0) > len(nonzero) / 2 else -1


def _revenue_totals(entries: list[RevenueEntry]) -> dict[str, Decimal]:
    """Gross revenue on the normal side, and the absolute amount of every entry."""
    sign = _revenue_sign(entries)
    return {
        "total_revenue": sum((abs(e.amount) for e in entries if e.amount * sign > 0), Decimal("0")),
        "amount_tested": sum((abs(e.amount) for e in entries), Decimal("0")),
    }


def high_severity_amount(test_results: list[RevenueTestResult]) -> Decimal:
    """Sum the entries whose own severity is HIGH, across every test, each source row once.

    Sprint 1017 (pre-launch order 21, item 10C, decision 6). The memo's
    "High-Risk Entries (HIGH severity)" summed every entry of the tests whose
    *test* severity was HIGH, MEDIUM and LOW entries included, and never the
    HIGH entries of MEDIUM or LOW tests. Now each entry's own severity decides.

    - Each source row counts once (the Sprint 884 rule); an entry without a row
      number counts as its own item.
    - Aggregate findings are left out: RT-07's "[Aggregate Revenue]" entry
      (``details.is_aggregate``) carries the period's total revenue and is not
      an entry.
    - A round-amount list cut at its cap is summed from its records of every
      flag, so the figure does not depend on the cap.
    """
    total = Decimal("0")
    seen: set[int] = set()

    def add(row: Any, amount: Decimal) -> None:
        nonlocal total
        if isinstance(row, int) and row > 0:
            if row in seen:
                return
            seen.add(row)
        total += abs(amount)

    for tr in test_results:
        if tr.uncapped_flags is not None:
            for record in tr.uncapped_flags:
                if record.severity == Severity.HIGH.value:
                    add(record.row, record.amount)
            continue
        for fe in tr.flagged_entries:
            if fe.severity != Severity.HIGH or (fe.details or {}).get("is_aggregate"):
                continue
            add(fe.entry.row_number, fe.entry.amount)
    return total


def test_sign_anomalies(
    entries: list[RevenueEntry],
    config: RevenueTestingConfig,
) -> RevenueTestResult:
    """RT-04: Revenue Account Sign Anomalies.

    Revenue accounts normally have credit (negative) balances.
    Debit (positive) entries in revenue accounts are anomalous
    (unless clearly identified as contra-revenue).
    """
    if not config.sign_anomaly_enabled:
        return RevenueTestResult(
            test_name="Revenue Sign Anomalies",
            test_key="sign_anomalies",
            test_tier=TestTier.STRUCTURAL,
            entries_flagged=0,
            total_entries=len(entries),
            flag_rate=0.0,
            severity=Severity.LOW,
            skipped=True,
            description="Test disabled.",
            flagged_entries=[],
        )

    # Sprint 829: a revenue register has one amount column, and its sign
    # convention is the exporter's choice. A sales register that lists sales as
    # positive numbers had 100% of its rows flagged as "debit balances". The
    # file's own dominant sign is the normal side; the anomalies are the
    # opposite sign. Ledger convention (credits negative) is unchanged.
    positive_is_normal = _revenue_sign(entries) > 0

    flagged: list[FlaggedRevenue] = []
    for e in entries:
        if e.amount == 0 or (e.amount > 0) == positive_is_normal:
            continue  # Normal side for this file

        # Check if it's clearly a contra-revenue entry
        if _is_contra_revenue(e.description, e.account_name, config.contra_keywords):
            continue

        amt = abs(e.amount)
        severity = (
            Severity.HIGH if amt > ENTRY_HIGH_AMOUNT else Severity.MEDIUM if amt > ENTRY_MEDIUM_AMOUNT else Severity.LOW
        )

        flagged.append(
            FlaggedRevenue(
                entry=e,
                test_name="Revenue Sign Anomalies",
                test_key="sign_anomalies",
                test_tier=TestTier.STRUCTURAL,
                severity=severity,
                issue=(
                    f"{'Negative' if positive_is_normal else 'Debit'} amount in revenue: ${amt:,.2f} — "
                    f"{e.account_name or e.account_number or 'unknown account'}"
                ),
                confidence=0.85,
                details={
                    "amount": e.amount,
                    "account": e.account_name or e.account_number,
                    "sign_convention": "sales_positive" if positive_is_normal else "credit_negative",
                },
            )
        )

    flag_rate = len(flagged) / max(len(entries), 1)
    return RevenueTestResult(
        test_name="Revenue Sign Anomalies",
        test_key="sign_anomalies",
        test_tier=TestTier.STRUCTURAL,
        entries_flagged=len(flagged),
        total_entries=len(entries),
        flag_rate=flag_rate,
        severity=Severity.MEDIUM,
        description=(
            "Flags revenue entries on the opposite side to the file's normal sign "
            f"({'sales recorded as positive' if positive_is_normal else 'credits recorded as negative'})."
        ),
        flagged_entries=flagged,
    )


def test_unclassified_entries(
    entries: list[RevenueEntry],
    config: RevenueTestingConfig,
) -> RevenueTestResult:
    """RT-05: Unclassified Revenue Entries.

    Flags entries missing both account name and account number.
    """
    if not config.unclassified_enabled:
        return RevenueTestResult(
            test_name="Unclassified Revenue Entries",
            test_key="unclassified_entries",
            test_tier=TestTier.STRUCTURAL,
            entries_flagged=0,
            total_entries=len(entries),
            flag_rate=0.0,
            severity=Severity.LOW,
            skipped=True,
            description="Test disabled.",
            flagged_entries=[],
        )

    flagged: list[FlaggedRevenue] = []
    for e in entries:
        if e.account_name or e.account_number:
            continue
        flagged.append(
            FlaggedRevenue(
                entry=e,
                test_name="Unclassified Revenue Entries",
                test_key="unclassified_entries",
                test_tier=TestTier.STRUCTURAL,
                severity=Severity.MEDIUM,
                issue=f"Revenue entry ${abs(e.amount):,.2f} has no account classification",
                confidence=0.90,
                details={"amount": e.amount},
            )
        )

    flag_rate = len(flagged) / max(len(entries), 1)
    return RevenueTestResult(
        test_name="Unclassified Revenue Entries",
        test_key="unclassified_entries",
        test_tier=TestTier.STRUCTURAL,
        entries_flagged=len(flagged),
        total_entries=len(entries),
        flag_rate=flag_rate,
        severity=Severity.MEDIUM,
        description="Flags revenue entries with no account classification (unmapped to lead sheet).",
        flagged_entries=flagged,
    )


# =============================================================================
# TIER 2 — STATISTICAL TESTS
# =============================================================================


def test_zscore_outliers(
    entries: list[RevenueEntry],
    config: RevenueTestingConfig,
) -> RevenueTestResult:
    """RT-06: Revenue Account Z-Score Outliers.

    Flags entries with amounts >2.5 standard deviations from the mean.
    """
    amounts = [abs(e.amount) for e in entries if e.amount != 0]

    if len(amounts) < config.zscore_min_entries:
        return RevenueTestResult(
            test_name="Z-Score Outliers",
            test_key="zscore_outliers",
            test_tier=TestTier.STATISTICAL,
            entries_flagged=0,
            total_entries=len(entries),
            flag_rate=0.0,
            severity=Severity.LOW,
            skipped=True,
            description=f"Requires at least {config.zscore_min_entries} entries for statistical analysis.",
            flagged_entries=[],
        )

    mean = statistics.mean(amounts)
    stdev = statistics.stdev(amounts)
    if stdev == 0:
        return RevenueTestResult(
            test_name="Z-Score Outliers",
            test_key="zscore_outliers",
            test_tier=TestTier.STATISTICAL,
            entries_flagged=0,
            total_entries=len(entries),
            flag_rate=0.0,
            severity=Severity.LOW,
            skipped=True,
            description="All amounts identical — no variance to analyze.",
            flagged_entries=[],
        )

    flagged: list[FlaggedRevenue] = []
    for e in entries:
        if e.amount == 0:
            continue
        z = abs(abs(e.amount) - mean) / stdev
        if z < config.zscore_threshold:
            continue

        severity = zscore_to_severity(float(z))

        flagged.append(
            FlaggedRevenue(
                entry=e,
                test_name="Z-Score Outliers",
                test_key="zscore_outliers",
                test_tier=TestTier.STATISTICAL,
                severity=severity,
                issue=f"Outlier: ${abs(e.amount):,.2f} (z-score: {z:.1f}, mean: ${mean:,.2f})",
                confidence=min(0.60 + float(z) * 0.05, 0.95),
                details={"z_score": round(z, 2), "mean": round(mean, 2), "stdev": round(stdev, 2)},
            )
        )

    flag_rate = len(flagged) / max(len(entries), 1)
    return RevenueTestResult(
        test_name="Z-Score Outliers",
        test_key="zscore_outliers",
        test_tier=TestTier.STATISTICAL,
        entries_flagged=len(flagged),
        total_entries=len(entries),
        flag_rate=flag_rate,
        severity=Severity.MEDIUM,
        description=f"Flags revenue entries with amounts >{config.zscore_threshold} standard deviations from mean.",
        flagged_entries=flagged,
    )


def test_revenue_trend_variance(
    entries: list[RevenueEntry],
    config: RevenueTestingConfig,
) -> RevenueTestResult:
    """RT-07: Revenue Trend Variance.

    Flags >30% YoY change if prior_period_total is provided.
    """
    if config.prior_period_total is None or config.prior_period_total == 0:
        return RevenueTestResult(
            test_name="Revenue Trend Variance",
            test_key="trend_variance",
            test_tier=TestTier.STATISTICAL,
            entries_flagged=0,
            total_entries=len(entries),
            flag_rate=0.0,
            severity=Severity.LOW,
            skipped=True,
            description="Prior period total not provided — trend analysis skipped.",
            flagged_entries=[],
        )

    # Sprint 829: net revenue. Summing |amount| added returns to revenue — $1.2M
    # of sales less $150K of returns read as $1.35M, a 35% "increase".
    current_total = sum((e.amount for e in entries), Decimal("0")) * _revenue_sign(entries)
    variance_pct = float(current_total - Decimal(str(config.prior_period_total))) / abs(config.prior_period_total)

    flagged: list[FlaggedRevenue] = []
    if abs(variance_pct) > config.trend_variance_pct:
        severity = Severity.HIGH if abs(variance_pct) > TREND_HIGH_CHANGE else Severity.MEDIUM
        direction = "increase" if variance_pct > 0 else "decrease"

        # Sprint 683: mark aggregate findings explicitly so downstream
        # consumers (PDF memo, CSV export) can render them in a separate
        # section rather than in the GL-line detail tables. The
        # row_number=0 + account_name="[Aggregate Revenue]" sentinel
        # pattern is preserved for backward compat, but the
        # ``is_aggregate`` details flag is the preferred signal.
        flagged.append(
            FlaggedRevenue(
                entry=RevenueEntry(
                    amount=current_total,
                    account_name="[Aggregate Revenue]",
                    row_number=0,
                ),
                test_name="Revenue Trend Variance",
                test_key="trend_variance",
                test_tier=TestTier.STATISTICAL,
                severity=severity,
                issue=f"Revenue {direction} of {abs(variance_pct):.1%}: "
                f"${current_total:,.2f} vs prior ${config.prior_period_total:,.2f}",
                confidence=0.85,
                details={
                    "current_total": round(current_total, 2),
                    "prior_total": round(config.prior_period_total, 2),
                    "variance_pct": round(variance_pct, 4),
                    "direction": direction,
                    "is_aggregate": True,  # Sprint 683: aggregate-finding marker
                },
            )
        )

    flag_rate = len(flagged) / max(len(entries), 1)
    return RevenueTestResult(
        test_name="Revenue Trend Variance",
        test_key="trend_variance",
        test_tier=TestTier.STATISTICAL,
        entries_flagged=len(flagged),
        total_entries=len(entries),
        flag_rate=flag_rate,
        severity=Severity.MEDIUM,
        description=f"Flags >{config.trend_variance_pct:.0%} period-over-period revenue change.",
        flagged_entries=flagged,
    )


def test_concentration_risk(
    entries: list[RevenueEntry],
    config: RevenueTestingConfig,
) -> RevenueTestResult:
    """RT-08: Revenue Concentration Risk.

    Flags if a single account represents >50% of total revenue.
    """
    # Sprint 829: gross revenue on the file's normal side. The |amount| base
    # counted returns and contra accounts as revenue, diluting every share.
    sign = _revenue_sign(entries)
    normal_side = [e for e in entries if e.amount * sign > 0]
    total_revenue = sum((abs(e.amount) for e in normal_side), Decimal("0"))
    if total_revenue == 0:
        return RevenueTestResult(
            test_name="Revenue Concentration Risk",
            test_key="concentration_risk",
            test_tier=TestTier.STATISTICAL,
            entries_flagged=0,
            total_entries=len(entries),
            flag_rate=0.0,
            severity=Severity.LOW,
            skipped=True,
            description="Zero total revenue — concentration analysis not applicable.",
            flagged_entries=[],
        )

    # Group by account
    account_totals: dict[str, Decimal] = {}
    account_entries: dict[str, list[RevenueEntry]] = {}
    for e in normal_side:
        key = (e.account_name or e.account_number or "unknown").lower().strip()
        account_totals[key] = account_totals.get(key, Decimal("0")) + abs(e.amount)
        account_entries.setdefault(key, []).append(e)

    flagged: list[FlaggedRevenue] = []
    for acct, acct_total in account_totals.items():
        pct = acct_total / total_revenue
        if pct <= config.concentration_threshold_pct:
            continue

        severity = Severity.HIGH if pct > CONCENTRATION_HIGH_SHARE else Severity.MEDIUM
        for e in account_entries[acct]:
            flagged.append(
                FlaggedRevenue(
                    entry=e,
                    test_name="Revenue Concentration Risk",
                    test_key="concentration_risk",
                    test_tier=TestTier.STATISTICAL,
                    severity=severity,
                    issue=f"Account '{acct}' represents {pct:.1%} of total revenue (${acct_total:,.2f}/${total_revenue:,.2f})",
                    confidence=0.80,
                    details={
                        "account": acct,
                        "account_total": round(acct_total, 2),
                        "total_revenue": round(total_revenue, 2),
                        "concentration_pct": round(pct, 4),
                    },
                )
            )

    flag_rate = len(flagged) / max(len(entries), 1)
    return RevenueTestResult(
        test_name="Revenue Concentration Risk",
        test_key="concentration_risk",
        test_tier=TestTier.STATISTICAL,
        entries_flagged=len(flagged),
        total_entries=len(entries),
        flag_rate=flag_rate,
        severity=Severity.MEDIUM,
        description=f"Flags accounts representing >{config.concentration_threshold_pct:.0%} of total revenue.",
        flagged_entries=flagged,
        # Sprint 998: the grouping is the ledger account, not the customer.
        analysis_basis={"grouping": "account"},
    )


def _month_end(d: date) -> date:
    import calendar

    return date(d.year, d.month, calendar.monthrange(d.year, d.month)[1])


def _resolve_period_boundaries(dated: list, config: RevenueTestingConfig) -> tuple:
    """Sprint 683: shared period-boundary resolution for RT-09 / RT-09b.

    Returns (p_start, p_end, error_desc). If boundaries can't be
    determined, both dates are None and ``error_desc`` holds the
    skip reason.
    """
    if len(dated) < 2:
        return None, None, "Insufficient dated entries for cut-off analysis."

    # Sprint 829: without configured dates, round the inferred period out to
    # whole months. Taking the first and last entry dates as the boundaries
    # meant those entries were always "near the boundary" — a Q2 file flagged
    # 06-24 as within 3 days of period end when the quarter ends 06-30.
    if config.period_start:
        p_start = parse_date(config.period_start)
    else:
        first = min(d for _, d in dated)
        p_start = date(first.year, first.month, 1)

    if config.period_end:
        p_end = parse_date(config.period_end)
    else:
        p_end = _month_end(max(d for _, d in dated))

    if not p_start or not p_end:
        return None, None, "Could not determine period boundaries."

    return p_start, p_end, ""


def test_cutoff_risk(
    entries: list[RevenueEntry],
    config: RevenueTestingConfig,
) -> RevenueTestResult:
    """RT-09: Cut-Off Risk Indicators — period-end only.

    Sprint 683: split from the previous combined period-start/period-end
    test. Near-period-end entries are the classic early-recognition
    fraud pattern (booking revenue before performance obligations are
    satisfied). Prior-period timing (near period start) is a distinct
    assertion covered by RT-09b (``test_prior_period_timing``) —
    muddling them in one test muddied the auditor's follow-up.

    Flags entries within ``config.cutoff_days`` of the period end.
    Uses explicit period_end if configured, else infers from data.
    """
    dates = [(e, parse_date(e.date)) for e in entries]
    dated = [(e, d) for e, d in dates if d is not None]

    p_start, p_end, skip_reason = _resolve_period_boundaries(dated, config)
    if skip_reason:
        return RevenueTestResult(
            test_name="Cut-Off Risk",
            test_key="cutoff_risk",
            test_tier=TestTier.STATISTICAL,
            entries_flagged=0,
            total_entries=len(entries),
            flag_rate=0.0,
            severity=Severity.LOW,
            skipped=True,
            description=skip_reason,
            flagged_entries=[],
        )

    from datetime import timedelta

    end_boundary = p_end - timedelta(days=config.cutoff_days)

    flagged: list[FlaggedRevenue] = []
    for e, d in dated:
        if d < end_boundary:
            continue

        amt = abs(e.amount)
        severity = (
            Severity.HIGH if amt > ENTRY_HIGH_AMOUNT else Severity.MEDIUM if amt > ENTRY_MEDIUM_AMOUNT else Severity.LOW
        )

        flagged.append(
            FlaggedRevenue(
                entry=e,
                test_name="Cut-Off Risk",
                test_key="cutoff_risk",
                test_tier=TestTier.STATISTICAL,
                severity=severity,
                issue=f"Revenue ${amt:,.2f} near period end ({e.date})",
                confidence=0.70,
                details={
                    "boundary_type": "period end",
                    "entry_date": str(d),
                    "period_start": str(p_start),
                    "period_end": str(p_end),
                },
            )
        )

    flag_rate = len(flagged) / max(len(entries), 1)
    return RevenueTestResult(
        test_name="Cut-Off Risk",
        test_key="cutoff_risk",
        test_tier=TestTier.STATISTICAL,
        entries_flagged=len(flagged),
        total_entries=len(entries),
        flag_rate=flag_rate,
        severity=Severity.MEDIUM,
        description=(
            f"Flags revenue entries within {config.cutoff_days} days of the period "
            "end (early-recognition risk). Prior-period timing is covered by RT-09b."
        ),
        flagged_entries=flagged,
    )


def test_prior_period_timing(
    entries: list[RevenueEntry],
    config: RevenueTestingConfig,
) -> RevenueTestResult:
    """RT-09b: Prior-Period Timing — near period start only.

    Sprint 683: split from the previous combined RT-09 cut-off test.
    Entries dated near the period start represent a different assertion
    than period-end cut-off risk:

      * Period-end (RT-09): revenue recognised RIGHT BEFORE cut-off,
        suggesting early recognition or performance-obligation shortfall.
      * Period-start (RT-09b): revenue recognised RIGHT AFTER cut-off,
        suggesting prior-period entries that were booked late (possibly
        to artificially inflate the current period).

    An auditor's follow-up for each is different, and the memo should
    separate the findings so the engagement file reads cleanly.
    """
    dates = [(e, parse_date(e.date)) for e in entries]
    dated = [(e, d) for e, d in dates if d is not None]

    p_start, p_end, skip_reason = _resolve_period_boundaries(dated, config)
    if skip_reason:
        return RevenueTestResult(
            test_name="Prior-Period Timing",
            test_key="prior_period_timing",
            test_tier=TestTier.STATISTICAL,
            entries_flagged=0,
            total_entries=len(entries),
            flag_rate=0.0,
            severity=Severity.LOW,
            skipped=True,
            description=skip_reason,
            flagged_entries=[],
        )

    from datetime import timedelta

    start_boundary = p_start + timedelta(days=config.cutoff_days)

    flagged: list[FlaggedRevenue] = []
    for e, d in dated:
        if d > start_boundary:
            continue

        amt = abs(e.amount)
        severity = (
            Severity.HIGH if amt > ENTRY_HIGH_AMOUNT else Severity.MEDIUM if amt > ENTRY_MEDIUM_AMOUNT else Severity.LOW
        )

        flagged.append(
            FlaggedRevenue(
                entry=e,
                test_name="Prior-Period Timing",
                test_key="prior_period_timing",
                test_tier=TestTier.STATISTICAL,
                severity=severity,
                issue=f"Revenue ${amt:,.2f} near period start ({e.date}) — prior-period timing risk",
                confidence=0.70,
                details={
                    "boundary_type": "period start",
                    "entry_date": str(d),
                    "period_start": str(p_start),
                    "period_end": str(p_end),
                },
            )
        )

    flag_rate = len(flagged) / max(len(entries), 1)
    return RevenueTestResult(
        test_name="Prior-Period Timing",
        test_key="prior_period_timing",
        test_tier=TestTier.STATISTICAL,
        entries_flagged=len(flagged),
        total_entries=len(entries),
        flag_rate=flag_rate,
        severity=Severity.MEDIUM,
        description=(
            f"Flags revenue entries within {config.cutoff_days} days of the period "
            "start — prior-period timing risk distinct from period-end cut-off."
        ),
        flagged_entries=flagged,
    )


# =============================================================================
# TIER 3 — ADVANCED TESTS
# =============================================================================

# BENFORD_EXPECTED is re-exported from shared.benford (Sprint 641) so
# existing test files (tests/test_revenue_testing.py) can still import it
# from this module. The `noqa: F401` is load-bearing — do not let a
# formatter strip the unused-looking import.
from shared.benford import BENFORD_EXPECTED, analyze_benford, get_first_digit  # noqa: E402, F401


def test_benford_law(
    entries: list[RevenueEntry],
    config: RevenueTestingConfig,
) -> RevenueTestResult:
    """RT-10: Benford's Law on Revenue Transaction Leading Digits.

    Delegates statistical analysis to shared.benford.analyze_benford() so
    revenue gets the same MAD + conformity tiers (Nigrini 2012) as JE and
    payroll. Chi-squared threshold is retained as a legacy fallback for the
    precheck-failure path.
    """
    amounts: list[float] = []
    amount_entries: list[RevenueEntry] = []
    for e in entries:
        amt = float(abs(e.amount))
        if amt >= config.benford_min_amount:
            amounts.append(amt)
            amount_entries.append(e)

    benford = analyze_benford(
        amounts,
        total_count=len(entries),
        min_entries=config.benford_min_entries,
        min_amount=config.benford_min_amount,
        min_magnitude_range=config.benford_min_magnitude_range,
    )

    if not benford.passed_prechecks:
        return RevenueTestResult(
            test_name="Benford's Law Analysis",
            test_key="benford_law",
            test_tier=TestTier.ADVANCED,
            entries_flagged=0,
            total_entries=len(entries),
            flag_rate=0.0,
            severity=Severity.LOW,
            skipped=True,
            description=benford.precheck_message or "Benford prechecks failed.",
            flagged_entries=[],
        )

    # Build entry-to-digit map for flagging
    entry_by_digit: dict[int, list[RevenueEntry]] = {d: [] for d in range(1, 10)}
    for amt, entry in zip(amounts, amount_entries):
        digit = get_first_digit(amt)
        if digit and 1 <= digit <= 9:
            entry_by_digit[digit].append(entry)

    conformity = benford.conformity_level
    digit_details: dict[str, dict] = {
        str(d): {
            "observed": benford.actual_counts.get(d, 0),
            "expected": round(benford.expected_distribution[d] * max(sum(benford.actual_counts.values()), 1), 1),
            "observed_pct": round(benford.actual_distribution.get(d, 0.0), 4),
            "expected_pct": round(benford.expected_distribution[d], 4),
        }
        for d in range(1, 10)
    }

    flagged: list[FlaggedRevenue] = []
    if conformity in ("marginally_acceptable", "nonconforming"):
        for digit in benford.most_deviated_digits:
            dev_pct = benford.deviation_by_digit[digit]
            if dev_pct <= 0:
                continue
            for e in entry_by_digit[digit]:
                flagged.append(
                    FlaggedRevenue(
                        entry=e,
                        test_name="Benford's Law Analysis",
                        test_key="benford_law",
                        test_tier=TestTier.ADVANCED,
                        severity=Severity.MEDIUM if conformity == "nonconforming" else Severity.LOW,
                        issue=(
                            f"First digit {digit} overrepresented "
                            f"({benford.actual_distribution[digit]:.1%} vs expected "
                            f"{benford.expected_distribution[digit]:.1%})"
                        ),
                        confidence=min(abs(dev_pct) / 0.05, 1.0),
                        details={
                            "first_digit": digit,
                            "actual_pct": round(benford.actual_distribution[digit], 4),
                            "expected_pct": round(benford.expected_distribution[digit], 4),
                            "deviation": round(dev_pct, 4),
                            "chi_squared": round(benford.chi_squared, 2),
                            "sample_size": sum(benford.actual_counts.values()),
                            "digit_analysis": digit_details,
                        },
                    )
                )

    if conformity == "nonconforming":
        overall_severity = Severity.HIGH
    elif conformity == "marginally_acceptable":
        overall_severity = Severity.MEDIUM
    else:
        overall_severity = Severity.LOW

    flag_rate = len(flagged) / max(len(entries), 1)
    return RevenueTestResult(
        test_name="Benford's Law Analysis",
        test_key="benford_law",
        test_tier=TestTier.ADVANCED,
        entries_flagged=len(flagged),
        total_entries=len(entries),
        flag_rate=flag_rate,
        severity=overall_severity,
        description=(
            f"First-digit distribution analysis (MAD={benford.mad:.4f}, {conformity}, χ²={benford.chi_squared:.2f})."
        ),
        flagged_entries=flagged,
    )


def test_duplicate_entries(
    entries: list[RevenueEntry],
    config: RevenueTestingConfig,
) -> RevenueTestResult:
    """RT-11: Duplicate Revenue Entry Detection.

    Flags entries with same amount + date + account.
    """
    if not config.duplicate_enabled:
        return RevenueTestResult(
            test_name="Duplicate Revenue Entries",
            test_key="duplicate_entries",
            test_tier=TestTier.ADVANCED,
            entries_flagged=0,
            total_entries=len(entries),
            flag_rate=0.0,
            severity=Severity.LOW,
            skipped=True,
            description="Test disabled.",
            flagged_entries=[],
        )

    groups: dict[tuple, list[RevenueEntry]] = {}
    for e in entries:
        acct = (e.account_name or e.account_number or "").lower().strip()
        key = (round(e.amount, 2), (e.date or "").strip(), acct)
        groups.setdefault(key, []).append(e)

    flagged: list[FlaggedRevenue] = []
    for key, group in groups.items():
        if len(group) < 2:
            continue
        amt, entry_date, acct = key
        severity = Severity.HIGH if abs(amt) > DUPLICATE_HIGH_AMOUNT else Severity.MEDIUM

        for e in group:
            flagged.append(
                FlaggedRevenue(
                    entry=e,
                    test_name="Duplicate Revenue Entries",
                    test_key="duplicate_entries",
                    test_tier=TestTier.ADVANCED,
                    severity=severity,
                    issue=f"Duplicate: ${abs(amt):,.2f} on {entry_date} in {acct or 'unknown account'} ({len(group)} occurrences)",
                    confidence=0.90,
                    details={
                        "duplicate_count": len(group),
                        "amount": amt,
                        "date": entry_date,
                        "account": acct,
                    },
                )
            )

    flag_rate = len(flagged) / max(len(entries), 1)
    return RevenueTestResult(
        test_name="Duplicate Revenue Entries",
        test_key="duplicate_entries",
        test_tier=TestTier.ADVANCED,
        entries_flagged=len(flagged),
        total_entries=len(entries),
        flag_rate=flag_rate,
        severity=Severity.HIGH,
        description="Flags revenue entries with identical amount, date, and account.",
        flagged_entries=flagged,
    )


def test_contra_revenue_anomalies(
    entries: list[RevenueEntry],
    config: RevenueTestingConfig,
) -> RevenueTestResult:
    """RT-12: Contra-Revenue Anomalies.

    Flags if returns/allowances exceed 15% of gross revenue.
    """
    gross_revenue = Decimal("0")
    contra_revenue = Decimal("0")
    contra_entries: list[RevenueEntry] = []

    for e in entries:
        amt = abs(e.amount)
        if _is_contra_revenue(e.description, e.account_name, config.contra_keywords):
            contra_revenue += amt
            contra_entries.append(e)
        else:
            gross_revenue += amt

    if gross_revenue == 0:
        return RevenueTestResult(
            test_name="Contra-Revenue Anomalies",
            test_key="contra_revenue_anomalies",
            test_tier=TestTier.ADVANCED,
            entries_flagged=0,
            total_entries=len(entries),
            flag_rate=0.0,
            severity=Severity.LOW,
            skipped=True,
            description="Zero gross revenue — contra analysis not applicable.",
            flagged_entries=[],
        )

    contra_pct = contra_revenue / gross_revenue

    flagged: list[FlaggedRevenue] = []
    if contra_pct > config.contra_threshold_pct:
        severity = Severity.HIGH if contra_pct > CONTRA_HIGH_SHARE else Severity.MEDIUM

        for e in contra_entries:
            flagged.append(
                FlaggedRevenue(
                    entry=e,
                    test_name="Contra-Revenue Anomalies",
                    test_key="contra_revenue_anomalies",
                    test_tier=TestTier.ADVANCED,
                    severity=severity,
                    issue=f"Contra-revenue: ${abs(e.amount):,.2f} — total contra is {contra_pct:.1%} of gross revenue",
                    confidence=0.80,
                    details={
                        "contra_pct": round(contra_pct, 4),
                        "contra_total": round(contra_revenue, 2),
                        "gross_revenue": round(gross_revenue, 2),
                    },
                )
            )

    flag_rate = len(flagged) / max(len(entries), 1)
    return RevenueTestResult(
        test_name="Contra-Revenue Anomalies",
        test_key="contra_revenue_anomalies",
        test_tier=TestTier.ADVANCED,
        entries_flagged=len(flagged),
        total_entries=len(entries),
        flag_rate=flag_rate,
        severity=Severity.MEDIUM,
        description=f"Flags if returns/allowances exceed {config.contra_threshold_pct:.0%} of gross revenue.",
        flagged_entries=flagged,
    )


def test_contract_validity(
    entries: list[RevenueEntry],
    config: RevenueTestingConfig,
) -> RevenueTestResult:
    """RT-17: Contract data completeness, informed by ASC 606 Step 1.

    Sprint 683 — ASC 606 Step 1 requires a contract before revenue can be
    recognised. This test cannot evaluate whether a contract is valid; it
    checks only that the contract-related fields an entry carries are
    complete (Sprint 837 relabel). An entry is flagged when:

      * ``contract_id`` is present but ``performance_obligation_id`` is blank.
      * ``recognition_method`` is present but ``contract_id`` is blank.
      * ``recognition_method`` is point-in-time but
        ``obligation_satisfaction_date`` is blank.

    Skipped when contract-aware columns aren't detected. The contract
    detection fields (``contract_id``, ``performance_obligation_id``,
    ``recognition_method``, ``obligation_satisfaction_date``) were
    added in Sprint 350 but never had a Step-1 validity check.

    Note: the customer_id column is inferred from the contract_id —
    currently the model doesn't have a separate customer_id column.
    Future extension can add a dedicated customer_id detection.
    """
    # Activation gate: at least one entry must carry contract data.
    has_contract_data = any(e.contract_id or e.performance_obligation_id or e.recognition_method for e in entries)
    if not has_contract_data:
        return RevenueTestResult(
            test_name="Contract Data Completeness (ASC 606 Step 1)",
            test_key="contract_validity",
            test_tier=TestTier.ADVANCED,
            entries_flagged=0,
            total_entries=len(entries),
            flag_rate=0.0,
            severity=Severity.LOW,
            skipped=True,
            description=(
                "Test skipped — no contract-aware columns detected. "
                "RT-17 requires contract_id, performance_obligation_id, "
                "or recognition_method to evaluate ASC 606 Step 1."
            ),
            flagged_entries=[],
        )

    flagged: list[FlaggedRevenue] = []

    for e in entries:
        validity_issues: list[str] = []

        # Rule 1: contract_id referenced but performance_obligation_id blank.
        # If neither is set, skip (no contract claim to test).
        if e.contract_id and not e.performance_obligation_id:
            validity_issues.append(
                "contract_id referenced without performance_obligation_id — "
                "ASC 606 Step 2 requires identified performance obligations"
            )

        # Rule 2: recognition_method set but no contract_id.
        # Revenue recognised under a specific method must trace to a contract.
        if e.recognition_method and not e.contract_id:
            validity_issues.append(
                f"recognition_method='{e.recognition_method}' without contract_id — "
                "no underlying contract to support recognition"
            )

        # Rule 3: recognition_method='point-in-time' but no obligation satisfaction date.
        # Point-in-time recognition under ASC 606-10-25-30 requires the
        # transfer-of-control moment to be identified.
        if (
            e.recognition_method
            and e.recognition_method.lower().startswith("point")
            and not e.obligation_satisfaction_date
        ):
            validity_issues.append(
                "point-in-time recognition with no obligation_satisfaction_date — ASC 606-10-25-30 lists the indicators of when control transfers"
            )

        if not validity_issues:
            continue

        severity = Severity.HIGH if len(validity_issues) >= CONTRACT_FIELDS_HIGH_COUNT else Severity.MEDIUM
        flagged.append(
            FlaggedRevenue(
                entry=e,
                test_name="Contract Data Completeness (ASC 606 Step 1)",
                test_key="contract_validity",
                test_tier=TestTier.ADVANCED,
                severity=severity,
                issue=" | ".join(validity_issues),
                confidence=0.80,
                details={
                    "contract_id": e.contract_id,
                    "performance_obligation_id": e.performance_obligation_id,
                    "recognition_method": e.recognition_method,
                    "validity_issue_count": len(validity_issues),
                },
            )
        )

    flag_rate = len(flagged) / max(len(entries), 1)
    return RevenueTestResult(
        test_name="Contract Data Completeness (ASC 606 Step 1)",
        test_key="contract_validity",
        test_tier=TestTier.ADVANCED,
        entries_flagged=len(flagged),
        total_entries=len(entries),
        flag_rate=flag_rate,
        severity=Severity.HIGH if flagged else Severity.LOW,
        description=(
            "Contract data completeness check informed by ASC 606 Step 1: flags a "
            "contract without a performance obligation, a recognition method without a "
            "contract, or point-in-time recognition without a satisfaction date. "
            "It checks for missing fields; it does not evaluate contract validity."
        ),
        flagged_entries=flagged,
    )


# =============================================================================
# TIER 4 — CONTRACT-AWARE TESTS (ASC 606 / IFRS 15 — Sprint 350/351)
# =============================================================================


def _skipped_contract_result(
    test_name: str,
    test_key: str,
    description: str,
    reason: str,
) -> RevenueTestResult:
    """Create a skipped contract test result when required columns are absent."""
    return RevenueTestResult(
        test_name=test_name,
        test_key=test_key,
        test_tier=TestTier.CONTRACT,
        entries_flagged=0,
        total_entries=0,
        flag_rate=0.0,
        severity=Severity.LOW,
        description=description,
        skipped=True,
        skip_reason=reason,
    )


def _run_contract_tests(
    entries: list[RevenueEntry],
    config: RevenueTestingConfig,
    evidence: Optional[ContractEvidenceLevel],
) -> list[RevenueTestResult]:
    """Run contract-aware tests (RT-13 to RT-16) based on evidence level.

    When contract_evidence_level == "none", all 4 tests produce skipped results.
    Individual tests also skip when their specific required columns are absent.
    """
    if evidence is None or evidence.level == "none":
        return [
            _skipped_contract_result(
                "Recognition Before Satisfaction",
                "recognition_before_satisfaction",
                "Flags revenue recognized before obligation satisfaction date (ASC 606-10-25-30)",
                "No contract data columns detected",
            ),
            _skipped_contract_result(
                "Missing Obligation Linkage",
                "missing_obligation_linkage",
                "Flags entries missing performance obligation linkage (ASC 606 Step 2)",
                "No contract data columns detected",
            ),
            _skipped_contract_result(
                "Modification Treatment Mismatch",
                "modification_treatment_mismatch",
                "Flags inconsistent contract modification treatment (ASC 606-10-25-12 and 25-13)",
                "No contract data columns detected",
            ),
            _skipped_contract_result(
                "Allocation Inconsistency",
                "allocation_inconsistency",
                "Flags inconsistent SSP allocation bases within a contract (ASC 606-10-32-33)",
                "No contract data columns detected",
            ),
        ]

    return [
        test_recognition_before_satisfaction(entries, config, evidence),
        test_missing_obligation_linkage(entries, config, evidence),
        test_modification_treatment_mismatch(entries, config, evidence),
        test_allocation_inconsistency(entries, config, evidence),
    ]


def test_recognition_before_satisfaction(
    entries: list[RevenueEntry],
    config: RevenueTestingConfig,
    evidence: ContractEvidenceLevel,
) -> RevenueTestResult:
    """RT-13: Recognition Before Obligation Satisfaction.

    Flags revenue recognized before the obligation satisfaction date.
    Auto-exempts over-time recognition (SaaS, construction, etc.).
    Requires: date + obligation_satisfaction_date.
    """
    has_satisfaction_date = "obligation_satisfaction_date" in evidence.detected_fields
    if not has_satisfaction_date:
        return _skipped_contract_result(
            "Recognition Before Satisfaction",
            "recognition_before_satisfaction",
            "Flags revenue recognized before obligation satisfaction date (ASC 606-10-25-30)",
            "Obligation satisfaction date column not detected",
        )

    has_contract_id = "contract_id" in evidence.detected_fields
    flagged: list[FlaggedRevenue] = []

    for e in entries:
        if not e.date or not e.obligation_satisfaction_date:
            continue

        # Auto-exempt over-time recognition
        if e.recognition_method and e.recognition_method.lower().strip() in OVER_TIME_METHODS:
            continue

        entry_date = parse_date(e.date)
        satisfaction_date = parse_date(e.obligation_satisfaction_date)
        if not entry_date or not satisfaction_date:
            continue

        delta_days = (satisfaction_date - entry_date).days
        if delta_days <= 0:
            continue  # Recognized on or after satisfaction — OK

        base_confidence = evidence.confidence_modifier
        if not has_contract_id:
            base_confidence *= 0.8

        if delta_days > config.recognition_lead_days_high:
            severity = Severity.HIGH
            issue = (
                f"Revenue recognized {delta_days} days before obligation satisfaction date "
                f"({e.obligation_satisfaction_date}) — risk indicator for premature recognition "
                f"(ASC 606-10-25-30)"
            )
        else:
            severity = Severity.MEDIUM
            issue = f"Revenue recognized {delta_days} days before obligation satisfaction — potential timing difference"

        flagged.append(
            FlaggedRevenue(
                entry=e,
                test_name="Recognition Before Satisfaction",
                test_key="recognition_before_satisfaction",
                test_tier=TestTier.CONTRACT,
                severity=severity,
                issue=issue,
                confidence=round(min(base_confidence, 1.0), 2),
                details={
                    "delta_days": delta_days,
                    "entry_date": e.date,
                    "satisfaction_date": e.obligation_satisfaction_date,
                    "recognition_method": e.recognition_method,
                },
            )
        )

    flag_rate = len(flagged) / max(len(entries), 1)
    return RevenueTestResult(
        test_name="Recognition Before Satisfaction",
        test_key="recognition_before_satisfaction",
        test_tier=TestTier.CONTRACT,
        entries_flagged=len(flagged),
        total_entries=len(entries),
        flag_rate=flag_rate,
        severity=Severity.HIGH,
        description="Flags revenue recognized before obligation satisfaction date (ASC 606-10-25-30).",
        flagged_entries=flagged,
    )


def test_missing_obligation_linkage(
    entries: list[RevenueEntry],
    config: RevenueTestingConfig,
    evidence: ContractEvidenceLevel,
) -> RevenueTestResult:
    """RT-14: Missing Obligation Linkage.

    Flags entries with contract_id but no performance_obligation_id (or vice versa).
    Requires: contract_id OR performance_obligation_id.
    """
    has_contract = "contract_id" in evidence.detected_fields
    has_po = "performance_obligation_id" in evidence.detected_fields

    if not has_contract and not has_po:
        return _skipped_contract_result(
            "Missing Obligation Linkage",
            "missing_obligation_linkage",
            "Flags entries missing performance obligation linkage (ASC 606 Step 2)",
            "Neither contract_id nor performance_obligation_id column detected",
        )

    flagged: list[FlaggedRevenue] = []
    for e in entries:
        if has_contract and e.contract_id and (not has_po or not e.performance_obligation_id):
            flagged.append(
                FlaggedRevenue(
                    entry=e,
                    test_name="Missing Obligation Linkage",
                    test_key="missing_obligation_linkage",
                    test_tier=TestTier.CONTRACT,
                    severity=Severity.MEDIUM,
                    issue=(
                        f"Contract {e.contract_id} entry missing performance obligation linkage — "
                        f"risk indicator for incomplete ASC 606 Step 2 disaggregation"
                    ),
                    confidence=round(evidence.confidence_modifier, 2),
                    details={"contract_id": e.contract_id, "performance_obligation_id": e.performance_obligation_id},
                )
            )
        elif has_po and e.performance_obligation_id and (not has_contract or not e.contract_id):
            flagged.append(
                FlaggedRevenue(
                    entry=e,
                    test_name="Missing Obligation Linkage",
                    test_key="missing_obligation_linkage",
                    test_tier=TestTier.CONTRACT,
                    severity=Severity.LOW,
                    issue=f"Performance obligation {e.performance_obligation_id} entry without parent contract reference",
                    confidence=round(evidence.confidence_modifier, 2),
                    details={"contract_id": e.contract_id, "performance_obligation_id": e.performance_obligation_id},
                )
            )

    flag_rate = len(flagged) / max(len(entries), 1)
    return RevenueTestResult(
        test_name="Missing Obligation Linkage",
        test_key="missing_obligation_linkage",
        test_tier=TestTier.CONTRACT,
        entries_flagged=len(flagged),
        total_entries=len(entries),
        flag_rate=flag_rate,
        severity=Severity.MEDIUM,
        description="Flags entries missing performance obligation linkage (ASC 606 Step 2).",
        flagged_entries=flagged,
    )


def test_modification_treatment_mismatch(
    entries: list[RevenueEntry],
    config: RevenueTestingConfig,
    evidence: ContractEvidenceLevel,
) -> RevenueTestResult:
    """RT-15: Modification Treatment Mismatch.

    Flags contracts with inconsistent modification treatment types.
    Requires: contract_id + contract_modification.
    """
    has_contract = "contract_id" in evidence.detected_fields
    has_mod = "contract_modification" in evidence.detected_fields

    if not has_contract or not has_mod:
        return _skipped_contract_result(
            "Modification Treatment Mismatch",
            "modification_treatment_mismatch",
            "Flags inconsistent contract modification treatment (ASC 606-10-25-12 and 25-13)",
            "Requires both contract_id and contract_modification columns",
        )

    base_confidence = evidence.confidence_modifier
    if "recognition_method" not in evidence.detected_fields:
        base_confidence *= 0.8

    # Group entries by contract
    contract_entries: dict[str, list[RevenueEntry]] = {}
    for e in entries:
        if e.contract_id:
            contract_entries.setdefault(e.contract_id, []).append(e)

    flagged: list[FlaggedRevenue] = []
    for contract_id, c_entries in contract_entries.items():
        mod_types: set[str] = set()
        unmodified_count = 0
        modified_count = 0

        for e in c_entries:
            if e.contract_modification:
                mod_val = e.contract_modification.lower().strip()
                if mod_val and mod_val not in ("none", "n/a", ""):
                    mod_types.add(mod_val)
                    modified_count += 1
                else:
                    unmodified_count += 1
            else:
                unmodified_count += 1

        if len(mod_types) > 1:
            # Mixed modification treatments — HIGH
            for e in c_entries:
                flagged.append(
                    FlaggedRevenue(
                        entry=e,
                        test_name="Modification Treatment Mismatch",
                        test_key="modification_treatment_mismatch",
                        test_tier=TestTier.CONTRACT,
                        severity=Severity.HIGH,
                        issue=(
                            f"Contract {contract_id} has inconsistent modification treatment: "
                            f"{', '.join(sorted(mod_types))} — may warrant review; ASC 606 can require "
                            "different treatments for different modifications"
                        ),
                        confidence=round(min(base_confidence, 1.0), 2),
                        details={
                            "contract_id": contract_id,
                            "modification_types": sorted(mod_types),
                            "modified_count": modified_count,
                            "unmodified_count": unmodified_count,
                        },
                    )
                )
        elif modified_count > 0 and unmodified_count > 0:
            # Partial modification tracking — MEDIUM
            for e in c_entries:
                flagged.append(
                    FlaggedRevenue(
                        entry=e,
                        test_name="Modification Treatment Mismatch",
                        test_key="modification_treatment_mismatch",
                        test_tier=TestTier.CONTRACT,
                        severity=Severity.MEDIUM,
                        issue=(
                            f"Contract {contract_id} has {modified_count} modified and "
                            f"{unmodified_count} unmodified entries — partial modification tracking"
                        ),
                        confidence=round(min(base_confidence * 0.9, 1.0), 2),
                        details={
                            "contract_id": contract_id,
                            "modification_types": sorted(mod_types),
                            "modified_count": modified_count,
                            "unmodified_count": unmodified_count,
                        },
                    )
                )

    flag_rate = len(flagged) / max(len(entries), 1)
    return RevenueTestResult(
        test_name="Modification Treatment Mismatch",
        test_key="modification_treatment_mismatch",
        test_tier=TestTier.CONTRACT,
        entries_flagged=len(flagged),
        total_entries=len(entries),
        flag_rate=flag_rate,
        severity=Severity.HIGH,
        description=(
            "Flags contracts recording more than one modification treatment; ASC 606 can "
            "require different treatments for different modifications, so a flag may warrant review."
        ),
        flagged_entries=flagged,
    )


def test_allocation_inconsistency(
    entries: list[RevenueEntry],
    config: RevenueTestingConfig,
    evidence: ContractEvidenceLevel,
) -> RevenueTestResult:
    """RT-16: Allocation Inconsistency.

    Flags contracts with inconsistent allocation basis values.
    Requires: contract_id + allocation_basis.
    """
    has_contract = "contract_id" in evidence.detected_fields
    has_allocation = "allocation_basis" in evidence.detected_fields

    if not has_contract or not has_allocation:
        return _skipped_contract_result(
            "Allocation Inconsistency",
            "allocation_inconsistency",
            "Flags inconsistent SSP allocation bases within a contract (ASC 606-10-32-33)",
            "Requires both contract_id and allocation_basis columns",
        )

    # Group entries by contract
    contract_entries: dict[str, list[RevenueEntry]] = {}
    for e in entries:
        if e.contract_id:
            contract_entries.setdefault(e.contract_id, []).append(e)

    flagged: list[FlaggedRevenue] = []
    for contract_id, c_entries in contract_entries.items():
        allocation_bases: set[str] = set()
        filled_count = 0
        total_count = len(c_entries)

        for e in c_entries:
            if e.allocation_basis:
                basis_val = e.allocation_basis.lower().strip()
                if basis_val and basis_val not in ("", "n/a"):
                    allocation_bases.add(basis_val)
                    filled_count += 1

        base_confidence = evidence.confidence_modifier
        # Sparse population reduces confidence
        fill_rate = filled_count / max(total_count, 1)
        if fill_rate < 0.5:
            base_confidence *= 0.7

        if len(allocation_bases) > 1:
            # Multiple allocation bases — HIGH
            for e in c_entries:
                flagged.append(
                    FlaggedRevenue(
                        entry=e,
                        test_name="Allocation Inconsistency",
                        test_key="allocation_inconsistency",
                        test_tier=TestTier.CONTRACT,
                        severity=Severity.HIGH,
                        issue=(
                            f"Contract {contract_id} uses {len(allocation_bases)} allocation bases "
                            f"({', '.join(sorted(allocation_bases))}) — may warrant review; ASC 606 "
                            f"permits different SSP methods for different obligations"
                        ),
                        confidence=round(min(base_confidence, 1.0), 2),
                        details={
                            "contract_id": contract_id,
                            "allocation_bases": sorted(allocation_bases),
                            "filled_count": filled_count,
                            "total_count": total_count,
                        },
                    )
                )
        elif filled_count > 0 and filled_count < total_count:
            # Sparse allocation basis — LOW
            for e in c_entries:
                flagged.append(
                    FlaggedRevenue(
                        entry=e,
                        test_name="Allocation Inconsistency",
                        test_key="allocation_inconsistency",
                        test_tier=TestTier.CONTRACT,
                        severity=Severity.LOW,
                        issue=(
                            f"Contract {contract_id} has {filled_count}/{total_count} entries with "
                            f"allocation basis — incomplete allocation documentation"
                        ),
                        confidence=round(min(base_confidence, 1.0), 2),
                        details={
                            "contract_id": contract_id,
                            "allocation_bases": sorted(allocation_bases),
                            "filled_count": filled_count,
                            "total_count": total_count,
                        },
                    )
                )

    flag_rate = len(flagged) / max(len(entries), 1)
    return RevenueTestResult(
        test_name="Allocation Inconsistency",
        test_key="allocation_inconsistency",
        test_tier=TestTier.CONTRACT,
        entries_flagged=len(flagged),
        total_entries=len(entries),
        flag_rate=flag_rate,
        severity=Severity.HIGH,
        description=(
            "Flags contracts recording more than one allocation basis; ASC 606 permits different "
            "SSP methods for different obligations, so a flag may warrant review."
        ),
        flagged_entries=flagged,
    )


# =============================================================================
# TEST BATTERY + SCORING
# =============================================================================


@with_parse_memo
def run_revenue_test_battery(
    entries: list[RevenueEntry],
    config: Optional[RevenueTestingConfig] = None,
    evidence: Optional[ContractEvidenceLevel] = None,
) -> list[RevenueTestResult]:
    """Run the revenue battery declared in tools_registry.py.

    Contract tests (RT-13 to RT-16) are conditionally run or skipped
    based on the contract evidence level.
    """
    if config is None:
        config = RevenueTestingConfig()

    results = [
        # Tier 1 — Structural
        test_large_manual_entries(entries, config),
        test_year_end_concentration(entries, config),
        test_round_revenue_amounts(entries, config),
        test_sign_anomalies(entries, config),
        test_unclassified_entries(entries, config),
        # Tier 2 — Statistical
        test_zscore_outliers(entries, config),
        test_revenue_trend_variance(entries, config),
        test_concentration_risk(entries, config),
        test_cutoff_risk(entries, config),
        # Sprint 683: RT-09b split from RT-09 — prior-period timing is a
        # distinct assertion from period-end cut-off risk.
        test_prior_period_timing(entries, config),
        # Tier 3 — Advanced
        test_benford_law(entries, config),
        test_duplicate_entries(entries, config),
        test_contra_revenue_anomalies(entries, config),
        # Sprint 683: RT-17 — ASC 606 Step 1 contract validity.
        test_contract_validity(entries, config),
    ]

    # Tier 4 — Contract-Aware (ASC 606 / IFRS 15 — Sprint 351)
    results.extend(_run_contract_tests(entries, config, evidence))

    return results


def calculate_revenue_composite_score(
    test_results: list[RevenueTestResult],
    total_entries: int,
) -> RevenueCompositeScore:
    """Calculate composite diagnostic score from revenue test results.

    Delegates to shared test aggregator (Sprint 152), which leaves every test
    that did not run out of the score (Sprint 1032).
    """
    result = _shared_calc_cs(test_results, total_entries)

    return RevenueCompositeScore(
        score=result.score,
        risk_tier=result.risk_tier,
        tests_run=result.tests_run,
        total_entries=result.total_entries,
        total_flagged=result.total_flagged,
        flag_rate=result.flag_rate,
        flags_by_severity=result.flags_by_severity,
        top_findings=result.top_findings,
        top_flags=[{**f, "tool": "revenue_testing"} for f in result.top_flags],
        score_basis=result.score_basis,
    )


# =============================================================================
# MAIN ENTRY POINT
# =============================================================================


class RevenueTestingEngine(AuditEngineBase):
    """Revenue testing engine on AuditEngineBase (Sprint 819 item 5).

    Same steps, in the same order, as the procedural ``run_revenue_testing``
    it replaced. The contract-evidence level (ASC 606 / IFRS 15) is assessed
    from the column detection just before the battery runs, which needs it;
    it is a pure function of the detection, so its position is immaterial.
    """

    methodology_tool = "revenue_testing"

    OVERRIDABLE_COLUMNS = (
        "date_column",
        "amount_column",
        "account_name_column",
        "account_number_column",
        "description_column",
        "entry_type_column",
        "reference_column",
        "posted_by_column",
        "contract_id_column",
        "performance_obligation_id_column",
        "recognition_method_column",
        "contract_modification_column",
        "allocation_basis_column",
        "obligation_satisfaction_date_column",
    )

    def __init__(self, config: Optional[RevenueTestingConfig] = None):
        super().__init__(config or RevenueTestingConfig())
        self.evidence: Any = None

    def detect_columns(self, column_names: list[str]) -> Any:
        return detect_revenue_columns(column_names)

    def parse_data(self, rows: list[dict], detection: Any) -> list:
        return parse_revenue_entries(rows, detection)

    def run_quality_checks(self, entries: list, detection: Any) -> Any:
        return assess_revenue_data_quality(entries, detection)

    def run_tests(self, entries: list) -> Any:
        # Contract tests run only when the evidence level allows.
        self.evidence = assess_contract_evidence(self.detection)
        return run_revenue_test_battery(entries, self.config, self.evidence)

    def compute_score(self, test_results: list, entry_count: int) -> Any:
        return calculate_revenue_composite_score(test_results, entry_count)

    def build_result(
        self,
        composite: Any,
        test_output: Any,
        data_quality: Any,
        detection: Any,
        entries: list,
        enrichment: Any,
    ) -> Any:
        return RevenueTestingResult(
            composite_score=composite,
            test_results=test_output,
            data_quality=data_quality,
            column_detection=detection,
            contract_evidence=self.evidence,
            **_revenue_totals(entries),
            high_severity_amount=high_severity_amount(test_output),
        )


@with_parse_memo
def run_revenue_testing(
    rows: list[dict],
    column_names: list[str],
    config: Optional[RevenueTestingConfig] = None,
    column_mapping: Optional[dict] = None,
) -> RevenueTestingResult:
    """Run the complete revenue testing pipeline.

    Args:
        rows: List of dicts (raw revenue GL data rows)
        column_names: List of column header names
        config: Optional testing configuration
        column_mapping: Optional manual column mapping override

    Returns:
        RevenueTestingResult with composite score, test results, data quality.
    """
    engine = RevenueTestingEngine(config)
    result: RevenueTestingResult = engine.run_pipeline(rows, column_names, column_mapping)
    return result


# =============================================================================
# Sprint 700/703: Anomaly-framework contract registration
# =============================================================================
# Declares which test_keys the engine emits and what each requires from an
# injected anomaly row. Loaded by the compliance meta-test
# (``tests/anomaly_framework/test_contract_compliance.py``). Only annotates
# test_keys exercised by current generators — extend as new generators are
# added.
from shared.engine_contract import DetectionPreconditions, EngineInputContract

ENGINE_CONTRACT = EngineInputContract(
    tool="revenue",
    required_columns=frozenset({"Date", "Amount", "Account Name"}),
    optional_columns=frozenset({"Account Number", "Description", "Entry Type", "Reference"}),
    entry_point="revenue_testing_engine.run_revenue_testing",
    detection_targets={
        "contra_revenue_anomalies": DetectionPreconditions(
            requires_columns=frozenset({"Account Name", "Amount"}),
            # Engine's _is_contra_revenue checks description OR account
            # name — the contract requires at least one recognisable
            # contra-revenue account-name pattern. "credit memo" is
            # commonly in the Description column, not Account Name, so
            # it's not a required account-name pattern here.
            account_name_patterns=frozenset({"return", "refund", "allowance"}),
            scope="standalone",
            description=(
                "RT-12: contra revenue >15% of gross revenue. Engine "
                "accepts contra keywords in EITHER Account Name OR "
                "Description; the contract requires at least one "
                "account-name match for the standard pattern (Returns / "
                "Refunds / Allowances)."
            ),
            emits_fields=frozenset({"entries_flagged", "flagged_entries"}),
        ),
    },
)
