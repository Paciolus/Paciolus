"""
Payroll & Employee Testing Engine - Sprint 85-86

Provides automated payroll register testing for employee payment data.
Parses payroll files (CSV/Excel), detects columns, runs structural tests,
statistical analysis, and fraud indicator detection (ghost employees).

Sprint 85: Payroll column detection, data model, data quality,
  Tier 1 structural tests (PR-T1 to PR-T5)
Sprint 86: Tier 2 statistical tests (PR-T6 to PR-T8),
  Tier 3 fraud indicators (PR-T9 to PR-T11), API endpoint

ZERO-STORAGE COMPLIANCE:
- All payroll files processed in-memory only
- Test results are ephemeral (computed on demand)
- No raw payroll data is stored

Audit Standards References:
- ISA 240: The Auditor's Responsibilities Relating to Fraud
- ISA 500: Audit Evidence
- PCAOB AS 2401: Consideration of Fraud (fraud-risk framing only; the
  ghost-employee indicators tested here are Paciolus conventions, not a
  list set out in AS 2401)
"""

import re
import statistics
from collections import Counter
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from typing import Any, Optional

import standards_registry
from engine_framework import AuditEngineBase
from shared.benford import BENFORD_EXPECTED, analyze_benford, get_first_digit  # noqa: E402
from shared.column_detector import ColumnFieldConfig, detect_columns
from shared.data_quality import FieldQualityConfig
from shared.data_quality import assess_data_quality as _shared_assess_dq
from shared.flag_listing import ROUND_AMOUNT_SELECTION, FlagRecord, build_listing, flag_records, severity_counts
from shared.fuzzy_match import pairs_that_flag
from shared.keyword_match import any_word_in
from shared.methodology_record import MethodologyRecord
from shared.monetary import decimals_to_floats, quantize_monetary
from shared.parsing_helpers import parse_date, safe_decimal, safe_float, safe_str, with_parse_memo
from shared.plurals import counted
from shared.round_amounts import ROUND_AMOUNT_PATTERNS_4TIER, keep_most_severe, match_round_amount
from shared.test_aggregator import calculate_composite_score as _shared_calc_cs

# =============================================================================
# ENUMS (imported from shared — Sprint 90)
# =============================================================================
from shared.testing_enums import (  # noqa: E402
    SEVERITY_WEIGHTS,
    RiskTier,
    Severity,
    TestTier,
    zscore_to_severity,  # noqa: E402
)

# =============================================================================
# CONFIGURATION
# =============================================================================


@dataclass
class PayrollTestingConfig:
    """Configurable thresholds for all payroll tests."""

    # PR-T1: Duplicate Employee IDs
    duplicate_name_similarity: float = 0.85

    # PR-T3: Round Salary Amounts
    round_amount_threshold: float = 10000.0
    round_amount_max_flags: int = 50

    # PR-T4: Pay After Termination
    pay_after_term_enabled: bool = True

    # PR-T5: Check Number Gaps
    check_number_gap_enabled: bool = True
    check_number_gap_min_size: int = 2

    # PR-T6: Unusual Pay Amounts
    unusual_pay_stddev: float = 3.0
    unusual_pay_min_entries: int = 5

    # PR-T7: Pay Frequency Anomalies
    frequency_enabled: bool = True
    frequency_deviation_threshold: float = 0.5  # fraction of expected cadence

    # PR-T8: Benford's Law on Gross Pay
    enable_benford: bool = True
    benford_min_entries: int = 500
    benford_min_magnitude_range: float = 2.0  # orders of magnitude

    # PR-T9: Ghost Employee Indicators
    enable_ghost: bool = True
    ghost_min_indicators: int = 1

    # PR-T10: Duplicate Bank Accounts / Addresses
    enable_duplicates: bool = True
    address_similarity_threshold: float = 0.90

    # PR-T11: Duplicate Tax IDs
    enable_tax_id_duplicates: bool = True


# Sprint 1092 (pre-launch order 22): cut-offs no setting changes, named so the tests and the
# methodology record read the same value. All are Paciolus conventions. Changing one changes the
# methodology version.
GROSS_TO_NET_TOLERANCE = Decimal("0.01")
GROSS_TO_NET_HIGH_DIFFERENCE = Decimal("100")
PAY_AFTER_TERM_HIGH_DAYS = 30
PAY_AFTER_TERM_MEDIUM_DAYS = 7
CHECK_GAP_HIGH = 10
CHECK_GAP_MEDIUM = 5
CADENCE_MAX_INTERVAL_DAYS = 60
FREQUENCY_MIN_PAY_DATES = 3
OWN_CADENCE_REGULAR_SHARE = (2, 3)  # numerator, denominator: compared in whole numbers
FREQUENCY_MEDIUM_SHARE = 0.3
BENFORD_MIN_AMOUNT = 1.0
SINGLE_ENTRY_UNUSUAL_SHARE = 0.5
GHOST_HIGH_INDICATORS = 2
ADDRESS_MIN_LENGTH = 5


# =============================================================================
# PAYROLL COLUMN DETECTION
# =============================================================================

# Weighted regex patterns for payroll column detection
PAYROLL_EMPLOYEE_ID_PATTERNS = [
    (r"^employee\s*id$", 1.0, True),
    (r"^emp\s*id$", 0.95, True),
    (r"^employee\s*number$", 0.95, True),
    (r"^emp\s*no$", 0.90, True),
    (r"^emp\s*number$", 0.90, True),
    (r"^employee\s*#$", 0.90, True),
    (r"^emp\s*code$", 0.85, True),
    (r"^staff\s*id$", 0.85, True),
    (r"^personnel\s*number$", 0.80, True),
    (r"employee.?id", 0.65, False),
    (r"emp.?id", 0.60, False),
]

PAYROLL_EMPLOYEE_NAME_PATTERNS = [
    (r"^employee\s*name$", 1.0, True),
    (r"^emp\s*name$", 0.95, True),
    (r"^name$", 0.85, True),
    (r"^employee$", 0.80, True),
    (r"^full\s*name$", 0.90, True),
    (r"^payee\s*name$", 0.85, True),
    (r"^payee$", 0.80, True),
    (r"^worker\s*name$", 0.85, True),
    (r"employee.?name", 0.65, False),
]

PAYROLL_DEPARTMENT_PATTERNS = [
    (r"^department$", 1.0, True),
    (r"^dept$", 0.95, True),
    (r"^department\s*name$", 0.95, True),
    (r"^dept\s*name$", 0.90, True),
    (r"^division$", 0.80, True),
    (r"^cost\s*center$", 0.75, True),
    (r"^business\s*unit$", 0.75, True),
    (r"department", 0.60, False),
]

PAYROLL_PAY_DATE_PATTERNS = [
    (r"^pay\s*date$", 1.0, True),
    (r"^payment\s*date$", 0.95, True),
    (r"^check\s*date$", 0.90, True),
    (r"^payroll\s*date$", 0.90, True),
    (r"^period\s*end\s*date$", 0.85, True),
    (r"^pay\s*period\s*end$", 0.85, True),
    (r"^date$", 0.55, True),
    (r"pay.?date", 0.70, False),
]

PAYROLL_GROSS_PAY_PATTERNS = [
    (r"^gross\s*pay$", 1.0, True),
    (r"^gross\s*amount$", 0.95, True),
    (r"^gross\s*earnings$", 0.95, True),
    (r"^gross$", 0.85, True),
    (r"^total\s*earnings$", 0.90, True),
    (r"^total\s*pay$", 0.85, True),
    (r"^salary$", 0.80, True),
    (r"^amount$", 0.55, True),
    (r"gross.?pay", 0.70, False),
    (r"gross.?earn", 0.65, False),
]

PAYROLL_NET_PAY_PATTERNS = [
    (r"^net\s*pay$", 1.0, True),
    (r"^net\s*amount$", 0.95, True),
    (r"^net\s*earnings$", 0.95, True),
    (r"^net$", 0.80, True),
    (r"^take\s*home$", 0.85, True),
    (r"net.?pay", 0.70, False),
]

PAYROLL_DEDUCTIONS_PATTERNS = [
    (r"^deductions$", 1.0, True),
    (r"^total\s*deductions$", 0.95, True),
    (r"^withholding$", 0.80, True),
    (r"^deduction\s*amount$", 0.90, True),
    (r"deduction", 0.60, False),
]

PAYROLL_CHECK_NUMBER_PATTERNS = [
    (r"^check\s*number$", 1.0, True),
    (r"^check\s*no$", 0.98, True),
    (r"^check\s*#$", 0.95, True),
    (r"^cheque\s*number$", 0.95, True),
    (r"^chk\s*no$", 0.90, True),
    (r"^payment\s*number$", 0.80, True),
    (r"check.?n", 0.65, False),
]

PAYROLL_PAY_TYPE_PATTERNS = [
    (r"^pay\s*type$", 1.0, True),
    (r"^earnings\s*type$", 0.95, True),
    (r"^pay\s*code$", 0.90, True),
    (r"^earning\s*code$", 0.90, True),
    (r"^type$", 0.55, True),
    (r"pay.?type", 0.65, False),
]

PAYROLL_HOURS_PATTERNS = [
    (r"^hours$", 1.0, True),
    (r"^hours\s*worked$", 0.95, True),
    (r"^total\s*hours$", 0.90, True),
    (r"^regular\s*hours$", 0.85, True),
    (r"hours", 0.60, False),
]

PAYROLL_RATE_PATTERNS = [
    (r"^rate$", 0.90, True),
    (r"^pay\s*rate$", 1.0, True),
    (r"^hourly\s*rate$", 0.95, True),
    (r"^salary\s*rate$", 0.90, True),
    (r"rate", 0.55, False),
]

PAYROLL_TERM_DATE_PATTERNS = [
    (r"^termination\s*date$", 1.0, True),
    (r"^term\s*date$", 0.95, True),
    (r"^separation\s*date$", 0.90, True),
    (r"^end\s*date$", 0.80, True),
    (r"^last\s*day$", 0.80, True),
    (r"termination", 0.65, False),
    (r"term.?date", 0.60, False),
]

PAYROLL_HIRE_DATE_PATTERNS = [
    (r"^hire\s*date$", 1.0, True),
    (r"^date\s*hired$", 0.95, True),
    (r"^start\s*date$", 0.90, True),
    (r"^employment\s*date$", 0.90, True),
    (r"^date\s*of\s*hire$", 0.95, True),
    (r"^original\s*hire\s*date$", 0.90, True),
    (r"hire.?date", 0.65, False),
]

PAYROLL_BANK_ACCOUNT_PATTERNS = [
    (r"^bank\s*account$", 1.0, True),
    (r"^account\s*number$", 0.85, True),
    (r"^bank\s*acct$", 0.95, True),
    (r"^direct\s*deposit\s*account$", 0.90, True),
    (r"^routing.?account$", 0.80, True),
    (r"bank.?account", 0.70, False),
]

PAYROLL_ADDRESS_PATTERNS = [
    (r"^address$", 1.0, True),
    (r"^mailing\s*address$", 0.95, True),
    (r"^home\s*address$", 0.95, True),
    (r"^street\s*address$", 0.90, True),
    (r"^employee\s*address$", 0.90, True),
    (r"address", 0.60, False),
]

PAYROLL_TAX_ID_PATTERNS = [
    (r"^ssn$", 1.0, True),
    (r"^tax\s*id$", 1.0, True),
    (r"^social\s*security$", 0.95, True),
    (r"^tin$", 0.90, True),
    (r"^tax\s*identification$", 0.90, True),
    (r"^employee\s*ssn$", 0.95, True),
    (r"ssn", 0.70, False),
    (r"tax.?id", 0.65, False),
]

# Shared column detector configs (replaces PayrollColumnType enum + PAYROLL_COLUMN_PATTERNS)
PAYROLL_COLUMN_CONFIGS: list[ColumnFieldConfig] = [
    ColumnFieldConfig("employee_id_column", PAYROLL_EMPLOYEE_ID_PATTERNS, priority=10),
    ColumnFieldConfig("employee_name_column", PAYROLL_EMPLOYEE_NAME_PATTERNS, required=True, priority=15),
    ColumnFieldConfig("department_column", PAYROLL_DEPARTMENT_PATTERNS, priority=20),
    ColumnFieldConfig(
        "pay_date_column",
        PAYROLL_PAY_DATE_PATTERNS,
        required=True,
        missing_note="No pay date column detected",
        priority=25,
    ),
    ColumnFieldConfig(
        "gross_pay_column",
        PAYROLL_GROSS_PAY_PATTERNS,
        required=True,
        missing_note="No gross pay / amount column detected",
        priority=30,
    ),
    ColumnFieldConfig("net_pay_column", PAYROLL_NET_PAY_PATTERNS, priority=35),
    ColumnFieldConfig("deductions_column", PAYROLL_DEDUCTIONS_PATTERNS, priority=40),
    ColumnFieldConfig("check_number_column", PAYROLL_CHECK_NUMBER_PATTERNS, priority=45),
    ColumnFieldConfig("pay_type_column", PAYROLL_PAY_TYPE_PATTERNS, priority=50),
    ColumnFieldConfig("hours_column", PAYROLL_HOURS_PATTERNS, priority=55),
    ColumnFieldConfig("rate_column", PAYROLL_RATE_PATTERNS, priority=60),
    ColumnFieldConfig("hire_date_column", PAYROLL_HIRE_DATE_PATTERNS, priority=63),
    ColumnFieldConfig("term_date_column", PAYROLL_TERM_DATE_PATTERNS, priority=65),
    ColumnFieldConfig("bank_account_column", PAYROLL_BANK_ACCOUNT_PATTERNS, priority=70),
    ColumnFieldConfig("address_column", PAYROLL_ADDRESS_PATTERNS, priority=75),
    ColumnFieldConfig("tax_id_column", PAYROLL_TAX_ID_PATTERNS, priority=80),
]

# =============================================================================
# PAYROLL COLUMN DETECTION RESULT
# =============================================================================


@dataclass
class PayrollColumnDetectionResult:
    """Result of payroll column detection."""

    # Required columns
    employee_name_column: Optional[str] = None
    gross_pay_column: Optional[str] = None
    pay_date_column: Optional[str] = None

    # Optional columns
    employee_id_column: Optional[str] = None
    department_column: Optional[str] = None
    net_pay_column: Optional[str] = None
    deductions_column: Optional[str] = None
    check_number_column: Optional[str] = None
    pay_type_column: Optional[str] = None
    hours_column: Optional[str] = None
    rate_column: Optional[str] = None
    hire_date_column: Optional[str] = None
    term_date_column: Optional[str] = None
    bank_account_column: Optional[str] = None
    address_column: Optional[str] = None
    tax_id_column: Optional[str] = None

    # Metadata
    has_check_numbers: bool = False
    has_hire_dates: bool = False
    has_term_dates: bool = False
    has_bank_accounts: bool = False
    has_addresses: bool = False
    has_tax_ids: bool = False
    overall_confidence: float = 0.0
    all_columns: list[str] = field(default_factory=list)
    detection_notes: list[str] = field(default_factory=list)

    @property
    def requires_mapping(self) -> bool:
        return self.overall_confidence < 0.70

    def to_dict(self) -> dict:
        return {
            "employee_name_column": self.employee_name_column,
            "gross_pay_column": self.gross_pay_column,
            "pay_date_column": self.pay_date_column,
            "employee_id_column": self.employee_id_column,
            "department_column": self.department_column,
            "net_pay_column": self.net_pay_column,
            "deductions_column": self.deductions_column,
            "check_number_column": self.check_number_column,
            "pay_type_column": self.pay_type_column,
            "hours_column": self.hours_column,
            "rate_column": self.rate_column,
            "hire_date_column": self.hire_date_column,
            "term_date_column": self.term_date_column,
            "bank_account_column": self.bank_account_column,
            "address_column": self.address_column,
            "tax_id_column": self.tax_id_column,
            "has_check_numbers": self.has_check_numbers,
            "has_hire_dates": self.has_hire_dates,
            "has_term_dates": self.has_term_dates,
            "has_bank_accounts": self.has_bank_accounts,
            "has_addresses": self.has_addresses,
            "has_tax_ids": self.has_tax_ids,
            "overall_confidence": round(self.overall_confidence, 2),
            "requires_mapping": self.requires_mapping,
            "all_columns": self.all_columns,
            "detection_notes": self.detection_notes,
        }


def detect_payroll_columns(column_names: list[str]) -> PayrollColumnDetectionResult:
    """Detect payroll columns using shared column detector with priority ordering."""
    detection = detect_columns(column_names, PAYROLL_COLUMN_CONFIGS)
    notes: list[str] = list(detection.detection_notes)

    result = PayrollColumnDetectionResult(all_columns=detection.all_columns)

    # Map all fields from detection result
    field_names = [
        "employee_id_column",
        "employee_name_column",
        "department_column",
        "pay_date_column",
        "gross_pay_column",
        "net_pay_column",
        "deductions_column",
        "check_number_column",
        "pay_type_column",
        "hours_column",
        "rate_column",
        "hire_date_column",
        "term_date_column",
        "bank_account_column",
        "address_column",
        "tax_id_column",
    ]
    for field_name in field_names:
        col = detection.get_column(field_name)
        if col:
            setattr(result, field_name, col)

    # Set boolean flags
    result.has_check_numbers = result.check_number_column is not None
    result.has_hire_dates = result.hire_date_column is not None
    result.has_term_dates = result.term_date_column is not None
    result.has_bank_accounts = result.bank_account_column is not None
    result.has_addresses = result.address_column is not None
    result.has_tax_ids = result.tax_id_column is not None

    # Calculate confidence: count of required found / 3.0
    required_found = sum(
        1
        for c in [
            result.employee_name_column,
            result.gross_pay_column,
            result.pay_date_column,
        ]
        if c is not None
    )
    result.overall_confidence = required_found / 3.0

    # Supplement notes: if no employee name AND no employee id, add specific note
    if not result.employee_name_column and not result.employee_id_column:
        if "No employee identifier column detected" not in notes:
            notes.append("No employee identifier column detected")

    result.detection_notes = notes
    return result


# =============================================================================
# DATA MODELS
# =============================================================================


@dataclass
class PayrollEntry:
    """A single payroll entry."""

    employee_id: str = ""
    employee_name: str = ""
    department: str = ""
    pay_date: Optional[date] = None
    gross_pay: Decimal = Decimal("0")
    net_pay: Decimal = Decimal("0")
    deductions: Decimal = Decimal("0")
    check_number: str = ""
    pay_type: str = ""
    hours: float = 0.0  # Non-monetary: hours worked
    rate: Decimal = Decimal("0")
    hire_date: Optional[date] = None
    term_date: Optional[date] = None
    bank_account: str = ""
    address: str = ""
    tax_id: str = ""
    _row_index: int = 0

    def __post_init__(self) -> None:
        for attr in ("gross_pay", "net_pay", "deductions", "rate"):
            val = getattr(self, attr)
            if isinstance(val, (int, float)):
                setattr(self, attr, Decimal(str(val)))

    def to_dict(self) -> dict:
        return {
            "employee_id": self.employee_id,
            "employee_name": self.employee_name,
            "department": self.department,
            "pay_date": self.pay_date.isoformat() if self.pay_date else None,
            # Sprint 884 (TQ-12, OUT-19): Decimals, not float(); the API sends them as exact numbers.
            "gross_pay": quantize_monetary(self.gross_pay),
            "net_pay": quantize_monetary(self.net_pay),
            "deductions": quantize_monetary(self.deductions),
            "check_number": self.check_number,
            "pay_type": self.pay_type,
            "hours": self.hours,
            "rate": self.rate,  # a pay rate is not rounded to cents
            "hire_date": self.hire_date.isoformat() if self.hire_date else None,
            "term_date": self.term_date.isoformat() if self.term_date else None,
            "bank_account": self.bank_account,
            "address": self.address,
            "tax_id": self.tax_id,
            "row_index": self._row_index,
        }


@dataclass
class HRMasterRecord:
    """Single HR-master record — Sprint 642.

    Parsed from an optional second file/sheet uploaded alongside the payroll
    register. Keyed by `employee_id` (preferred) or `employee_name` fallback.
    """

    employee_id: str = ""
    employee_name: str = ""
    status: str = ""  # 'active', 'terminated', 'inactive', 'on leave', ...
    termination_date: Optional[date] = None
    address: str = ""
    is_executive: bool = False

    @property
    def is_active(self) -> bool:
        status = self.status.strip().lower()
        if status in {"terminated", "inactive", "separated"}:
            return False
        if self.termination_date is not None:
            return False
        return True


# HR master column patterns — same detection style as payroll columns.
HR_MASTER_ID_PATTERNS = [
    (r"^employee\s*id$", 1.0, True),
    (r"^emp\s*id$", 0.95, True),
    (r"^emp\s*no$", 0.90, True),
    (r"^employee\s*number$", 0.90, True),
    (r"^personnel\s*id$", 0.90, True),
    (r"employee.*id", 0.70, False),
    (r"emp.*id", 0.60, False),
    (r"\bid\b", 0.40, False),
]

HR_MASTER_NAME_PATTERNS = [
    (r"^employee\s*name$", 1.0, True),
    (r"^full\s*name$", 0.90, True),
    (r"^name$", 0.80, True),
    (r"employee.*name", 0.70, False),
    (r"\bname\b", 0.50, False),
]

HR_MASTER_STATUS_PATTERNS = [
    (r"^employment\s*status$", 1.0, True),
    (r"^status$", 0.85, True),
    (r"^active$", 0.80, True),
    (r"status", 0.60, False),
]

HR_MASTER_TERM_PATTERNS = [
    (r"^termination\s*date$", 1.0, True),
    (r"^term\s*date$", 0.95, True),
    (r"^separation\s*date$", 0.90, True),
    (r"^end\s*date$", 0.80, True),
    (r"term.*date", 0.70, False),
]

HR_MASTER_ADDRESS_PATTERNS = [
    (r"^address$", 1.0, True),
    (r"^home\s*address$", 0.95, True),
    (r"address", 0.60, False),
]

HR_MASTER_ROLE_PATTERNS = [
    (r"^role$", 0.90, True),
    (r"^title$", 0.90, True),
    (r"^job\s*title$", 0.95, True),
    (r"^position$", 0.80, True),
    (r"\bofficer\b", 0.60, False),
]


# Executive-like titles, matched as words: "cto" is not in "contractor", nor "coo" in "coordinator".
HR_EXECUTIVE_MARKERS = (
    "ceo",
    "cfo",
    "coo",
    "cto",
    "cio",
    "chief ",
    "president",
    "vice president",
    " vp ",
    "executive",
    "director",
    "partner",
    "owner",
    "officer",
)


def _parse_hr_status(value: str) -> str:
    v = (value or "").strip().lower()
    if v in {"a", "active", "y", "yes", "true"}:
        return "active"
    if v in {"t", "terminated", "term", "inactive", "separated", "ex-employee"}:
        return "terminated"
    return v


def parse_hr_master_rows(rows: list[dict]) -> dict[str, HRMasterRecord]:
    """Build a lookup of HR-master records keyed by normalised employee id
    (or name fallback). Sprint 642.

    Column detection uses the same patterns as the payroll columns — callers
    may pass a CSV/Excel export in any common layout.
    """
    if not rows:
        return {}

    headers = list(rows[0].keys()) if rows else []
    if not headers:
        return {}

    fields = [
        ColumnFieldConfig("id", HR_MASTER_ID_PATTERNS, priority=100),
        ColumnFieldConfig("name", HR_MASTER_NAME_PATTERNS, priority=90),
        ColumnFieldConfig("status", HR_MASTER_STATUS_PATTERNS, priority=80),
        ColumnFieldConfig("term_date", HR_MASTER_TERM_PATTERNS, priority=70),
        ColumnFieldConfig("address", HR_MASTER_ADDRESS_PATTERNS, priority=60),
        ColumnFieldConfig("role", HR_MASTER_ROLE_PATTERNS, priority=50),
    ]
    detected = detect_columns(headers, fields)

    def _col(field_key: str) -> Optional[str]:
        assignment = detected.assignments.get(field_key)
        return assignment[0] if assignment else None

    id_col = _col("id")
    name_col = _col("name")
    status_col = _col("status")
    term_col = _col("term_date")
    addr_col = _col("address")
    role_col = _col("role")

    lookup: dict[str, HRMasterRecord] = {}
    for row in rows:
        emp_id = safe_str(row.get(id_col, "")) if id_col else ""
        emp_name = safe_str(row.get(name_col, "")) if name_col else ""
        key = (emp_id or emp_name).strip().lower()
        if not key:
            continue

        status_val = _parse_hr_status(safe_str(row.get(status_col, ""))) if status_col else ""
        term_date = parse_date(safe_str(row.get(term_col, ""))) if term_col else None
        address = safe_str(row.get(addr_col, "")) if addr_col else ""
        role = safe_str(row.get(role_col, "")) if role_col else ""
        is_exec = any_word_in(role, HR_EXECUTIVE_MARKERS)

        lookup[key] = HRMasterRecord(
            employee_id=emp_id,
            employee_name=emp_name,
            status=status_val,
            termination_date=term_date,
            address=address,
            is_executive=is_exec,
        )

    return lookup


@dataclass
class FlaggedEmployee:
    """A payroll entry flagged by a test."""

    entry: PayrollEntry
    test_name: str = ""
    test_key: str = ""
    test_tier: str = ""
    severity: str = "medium"
    issue: str = ""
    confidence: float = 0.0
    details: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "entry": self.entry.to_dict(),
            "test_name": self.test_name,
            "test_key": self.test_key,
            "test_tier": self.test_tier,
            "severity": self.severity,
            "issue": self.issue,
            "confidence": round(self.confidence, 2),
            "details": decimals_to_floats(self.details),
        }


@dataclass
class PayrollTestResult:
    """Result of a single payroll test."""

    test_name: str
    test_key: str
    test_tier: str
    entries_flagged: int = 0
    total_entries: int = 0
    flag_rate: float = 0.0
    severity: str = "medium"
    description: str = ""
    flagged_entries: list[FlaggedEmployee] = field(default_factory=list)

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
    # Sprint 1037 (pre-launch order 35, 35B): PR-T10 lists each shared bank account once
    # (``SHARED_ACCOUNT_RULE``); each bank-account flag names its group in
    # ``details.account_group``. Present only when PR-T10 found a shared account.
    shared_account_groups: Optional[list[dict[str, Any]]] = None

    def __post_init__(self) -> None:
        if self.skipped and not self.skip_reason:
            self.skip_reason = self.description
        if not self.skipped:
            self.skip_reason = None

    def to_dict(self) -> dict:
        return {
            "test_name": self.test_name,
            "test_key": self.test_key,
            "test_tier": self.test_tier,
            "entries_flagged": self.entries_flagged,
            "total_entries": self.total_entries,
            "flag_rate": round(self.flag_rate, 4),
            "severity": self.severity,
            "description": self.description,
            "flagged_entries": [f.to_dict() for f in self.flagged_entries],
            "skipped": self.skipped,
            "skip_reason": self.skip_reason,
            **({"listing": self.listing} if self.listing is not None else {}),
            **({"shared_account_groups": self.shared_account_groups} if self.shared_account_groups is not None else {}),
        }


@dataclass
class PayrollDataQuality:
    """Data quality assessment for payroll data."""

    completeness_score: float = 0.0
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
class PayrollCompositeScore:
    """Composite diagnostic score for payroll testing."""

    score: float = 0.0
    risk_tier: str = "low"
    tests_run: int = 0
    total_entries: int = 0
    total_flagged: int = 0
    flag_rate: float = 0.0
    flags_by_severity: dict[str, int] = field(default_factory=dict)
    top_findings: list[dict] = field(default_factory=list)
    score_basis: list[str] = field(default_factory=list)  # Sprint 831: floors applied

    def to_dict(self) -> dict:
        return {
            "score": round(self.score, 1),
            "risk_tier": self.risk_tier,
            "tests_run": self.tests_run,
            "total_entries": self.total_entries,
            "total_flagged": self.total_flagged,
            "flag_rate": round(self.flag_rate, 4),
            "flags_by_severity": self.flags_by_severity,
            "top_findings": self.top_findings,
            "score_basis": self.score_basis,
        }


@dataclass
class PayrollTestingResult:
    """Complete payroll testing result."""

    composite_score: PayrollCompositeScore
    test_results: list[PayrollTestResult]
    data_quality: PayrollDataQuality
    column_detection: PayrollColumnDetectionResult
    filename: str = ""
    payroll_register_total: float = 0.0
    department_summary: list[dict] = field(default_factory=list)
    headcount_rollforward: Optional[dict] = None
    methodology: Optional[MethodologyRecord] = None  # Sprint 1092: what this run applied

    def to_dict(self) -> dict:
        result = {
            "composite_score": self.composite_score.to_dict(),
            "test_results": [r.to_dict() for r in self.test_results],
            "data_quality": self.data_quality.to_dict(),
            "column_detection": self.column_detection.to_dict(),
            "filename": self.filename,
            "payroll_register_total": round(self.payroll_register_total, 2),
        }
        if self.department_summary:
            result["department_summary"] = self.department_summary
        if self.headcount_rollforward:
            result["headcount_rollforward"] = self.headcount_rollforward
        if self.methodology is not None:
            result["methodology"] = self.methodology.to_dict()
        return result


# =============================================================================
# PAYROLL FILE PARSER
# =============================================================================


def parse_payroll_entries(
    rows: list[dict],
    detection: PayrollColumnDetectionResult,
) -> list[PayrollEntry]:
    """Parse raw rows into PayrollEntry objects using detected column mapping."""
    entries: list[PayrollEntry] = []

    for idx, row in enumerate(rows):
        entry = PayrollEntry(_row_index=idx + 1)

        if detection.employee_id_column:
            entry.employee_id = safe_str(row.get(detection.employee_id_column, "")) or ""
        if detection.employee_name_column:
            entry.employee_name = safe_str(row.get(detection.employee_name_column, "")) or ""
        if detection.department_column:
            entry.department = safe_str(row.get(detection.department_column, "")) or ""
        if detection.pay_date_column:
            entry.pay_date = parse_date(row.get(detection.pay_date_column))
        if detection.gross_pay_column:
            entry.gross_pay = safe_decimal(row.get(detection.gross_pay_column))
        if detection.net_pay_column:
            entry.net_pay = safe_decimal(row.get(detection.net_pay_column))
        if detection.deductions_column:
            entry.deductions = safe_decimal(row.get(detection.deductions_column))
        if detection.check_number_column:
            entry.check_number = safe_str(row.get(detection.check_number_column, "")) or ""
        if detection.pay_type_column:
            entry.pay_type = safe_str(row.get(detection.pay_type_column, "")) or ""
        if detection.hours_column:
            entry.hours = safe_float(row.get(detection.hours_column))
        if detection.rate_column:
            entry.rate = safe_decimal(row.get(detection.rate_column))
        if detection.hire_date_column:
            entry.hire_date = parse_date(row.get(detection.hire_date_column))
        if detection.term_date_column:
            entry.term_date = parse_date(row.get(detection.term_date_column))
        if detection.bank_account_column:
            entry.bank_account = safe_str(row.get(detection.bank_account_column, "")) or ""
        if detection.address_column:
            entry.address = safe_str(row.get(detection.address_column, "")) or ""
        if detection.tax_id_column:
            entry.tax_id = safe_str(row.get(detection.tax_id_column, "")) or ""

        entries.append(entry)

    return entries


# =============================================================================
# DATA QUALITY ASSESSMENT
# =============================================================================


def assess_payroll_data_quality(
    entries: list[PayrollEntry],
    detection: PayrollColumnDetectionResult,
) -> PayrollDataQuality:
    """Assess data quality of parsed payroll entries.

    Delegates to shared data quality engine (Sprint 152).
    Payroll uses 0-1 scale (shared returns 0-100, we divide by 100).
    """
    if not entries:
        return PayrollDataQuality(total_rows=0, completeness_score=0.0)

    configs: list[FieldQualityConfig] = [
        FieldQualityConfig(
            "employee_name",
            lambda e: e.employee_name,
            weight=0.30,
            issue_threshold=0.90,
            issue_template="Employee name fill rate low: {fill_pct}",
        ),
        FieldQualityConfig(
            "gross_pay",
            lambda e: e.gross_pay != 0,
            weight=0.30,
            issue_threshold=0.90,
            issue_template="Gross pay fill rate low: {fill_pct}",
        ),
        FieldQualityConfig(
            "pay_date",
            lambda e: e.pay_date is not None,
            weight=0.25,
            issue_threshold=0.90,
            issue_template="Pay date fill rate low: {fill_pct}",
        ),
    ]

    if detection.employee_id_column:
        configs.append(FieldQualityConfig("employee_id", lambda e: e.employee_id))
    if detection.department_column:
        configs.append(FieldQualityConfig("department", lambda e: e.department))
    if detection.check_number_column:
        configs.append(FieldQualityConfig("check_number", lambda e: e.check_number))

    result = _shared_assess_dq(entries, configs, optional_weight_pool=0.15, domain="payroll_testing")

    # Payroll-specific: zero-pay issue (not covered by threshold check since
    # the issue_template above triggers at <90%, but we always report zero-pay count)
    issues = list(result.detected_issues)
    zero_pay = sum(1 for e in entries if e.gross_pay == 0)
    if zero_pay > 0:
        # Only add if not already reported (threshold check may have added a different message)
        if not any("zero gross pay" in i for i in issues):
            issues.append(f"{counted(zero_pay, 'entry')} with zero gross pay")

    return PayrollDataQuality(
        # Sprint 886 (OUT-14): 0–100 like every other tool (was / 100, so complete data showed as 1%).
        completeness_score=result.completeness_score,
        field_fill_rates=result.field_fill_rates,
        detected_issues=issues,
        total_rows=result.total_rows,
    )


# =============================================================================
# TIER 1 TESTS — STRUCTURAL
# =============================================================================


def _test_duplicate_employee_ids(
    entries: list[PayrollEntry],
    config: PayrollTestingConfig,
) -> PayrollTestResult:
    """PR-T1: Duplicate Employee IDs — flag exact ID duplicates with different names."""
    flagged: list[FlaggedEmployee] = []

    # Group by employee_id
    id_groups: dict[str, list[PayrollEntry]] = {}
    for entry in entries:
        eid = entry.employee_id.strip().lower()
        if eid:
            id_groups.setdefault(eid, []).append(entry)

    for eid, group in id_groups.items():
        # Get unique names for this ID
        names = set()
        for e in group:
            name = e.employee_name.strip().lower()
            if name:
                names.add(name)

        if len(names) > 1:
            # Multiple different names for same ID — flag all entries
            for entry in group:
                flagged.append(
                    FlaggedEmployee(
                        entry=entry,
                        test_name="Duplicate Employee IDs",
                        test_key="PR-T1",
                        test_tier=TestTier.STRUCTURAL.value,
                        severity=Severity.HIGH.value,
                        issue=f"Employee ID '{entry.employee_id}' has {len(names)} different names",
                        confidence=0.95,
                        details={"names": sorted(names), "entry_count": len(group)},
                    )
                )

    total = len(entries)
    return PayrollTestResult(
        test_name="Duplicate Employee IDs",
        test_key="PR-T1",
        test_tier=TestTier.STRUCTURAL.value,
        entries_flagged=len(flagged),
        total_entries=total,
        flag_rate=len(flagged) / total if total > 0 else 0.0,
        severity=Severity.HIGH.value,
        description="Flag employee IDs associated with multiple different names",
        flagged_entries=flagged,
    )


def _test_duplicate_employee_names(
    entries: list[PayrollEntry],
    config: PayrollTestingConfig,
) -> PayrollTestResult:
    """PR-T12: Duplicate Employee Names (ghost-employee scheme indicator).

    Sprint 701: flags distinct ``employee_id`` records that share the same
    employee name (exact match after case/whitespace normalisation). The
    fuzzy-match sibling test is PR-T12b (reserved; not yet implemented —
    exact-match is the higher-confidence signal and the canonical ACFE
    ghost-employee indicator).

    Why this matters: paired with PR-T1 (one ID, multiple names) this
    completes the four-quadrant employee-identity check:
      * PR-T1: same ID, different names → ID reuse / name change pending
      * PR-T12: same name, different IDs → classic ghost employee scheme
      * PR-T10: same bank account / address across IDs → payment-rail reuse
      * PR-T11: same tax_id across IDs → identity reuse / duplicate SSN

    The test is tight — only the first three identified above are
    traditional "duplicate employee" fraud indicators; without PR-T12
    the payroll engine had a gap an auditor would have spotted. The ACFE
    Report to the Nations discusses ghost-employee schemes as a recurring
    payroll-fraud pattern; detecting shared names across IDs is a common
    first screen. (Sprint 837: an unverified percentage was removed.)
    """
    flagged: list[FlaggedEmployee] = []

    # Group by normalised employee_name
    name_groups: dict[str, list[PayrollEntry]] = {}
    for entry in entries:
        name_key = entry.employee_name.strip().lower()
        if name_key:
            name_groups.setdefault(name_key, []).append(entry)

    for name_key, group in name_groups.items():
        # Collect the distinct IDs associated with this name.
        ids = set()
        for e in group:
            eid = e.employee_id.strip().lower()
            if eid:
                ids.add(eid)

        if len(ids) > 1:
            # Same name, multiple distinct IDs — ghost-employee candidate.
            display_name = group[0].employee_name.strip()
            for entry in group:
                flagged.append(
                    FlaggedEmployee(
                        entry=entry,
                        test_name="Duplicate Employee Names",
                        test_key="PR-T12",
                        test_tier=TestTier.ADVANCED.value,
                        severity=Severity.HIGH.value,
                        issue=(
                            f"Employee name '{display_name}' appears under "
                            f"{len(ids)} distinct employee IDs — potential "
                            f"ghost-employee scheme (ACFE, {standards_registry.get('ACFE 2026').title})."
                        ),
                        confidence=0.90,
                        details={
                            "employee_name": display_name,
                            "distinct_ids": sorted(ids),
                            "entry_count": len(group),
                        },
                    )
                )

    total = len(entries)
    return PayrollTestResult(
        test_name="Duplicate Employee Names",
        test_key="PR-T12",
        test_tier=TestTier.ADVANCED.value,
        entries_flagged=len(flagged),
        total_entries=total,
        flag_rate=len(flagged) / total if total > 0 else 0.0,
        severity=Severity.HIGH.value,
        description=(
            "Flag distinct employee IDs that share the same employee name "
            f"(ghost-employee schemes: ACFE, {standards_registry.get('ACFE 2026').title})."
        ),
        flagged_entries=flagged,
    )


def _test_gross_to_net_reconciliation(
    entries: list[PayrollEntry],
    config: PayrollTestingConfig,
) -> PayrollTestResult:
    """PR-T13: Gross-to-Net Reconciliation.

    Sprint 682: flags payroll rows where gross_pay − deductions ≠ net_pay.
    An arithmetic integrity check (Paciolus convention) — if the three
    columns don't reconcile, at least one is wrong (data-entry error,
    misallocated withholding, or fabricated net pay). Sprint 837 removed a
    citation to the AICPA Employee Benefit Plan guide, which addresses
    benefit-plan audits, not an employer's payroll register.

    Skips rows where any of the three values is zero (can't reconcile
    what isn't reported) and uses a $0.01 tolerance for float rounding.
    """
    flagged: list[FlaggedEmployee] = []
    reconcilable = 0

    for entry in entries:
        if entry.gross_pay == 0 or entry.net_pay == 0 or entry.deductions == 0:
            # Incomplete data — not a reconciliation failure per se;
            # PR-T2 (Missing Critical Fields) catches these separately.
            continue
        reconcilable += 1
        expected_net = entry.gross_pay - entry.deductions
        diff = abs(expected_net - entry.net_pay)
        if diff > GROSS_TO_NET_TOLERANCE:
            # Magnitude-based severity: >$100 discrepancy is high, else medium.
            severity = Severity.HIGH if diff > GROSS_TO_NET_HIGH_DIFFERENCE else Severity.MEDIUM
            flagged.append(
                FlaggedEmployee(
                    entry=entry,
                    test_name="Gross-to-Net Reconciliation",
                    test_key="PR-T13",
                    test_tier=TestTier.STRUCTURAL.value,
                    severity=severity.value,
                    issue=(
                        f"Gross-to-net mismatch: gross ${entry.gross_pay:,.2f} − "
                        f"deductions ${entry.deductions:,.2f} = ${expected_net:,.2f}, "
                        f"but net pay is ${entry.net_pay:,.2f} (Δ ${diff:,.2f})."
                    ),
                    confidence=0.95,
                    details={
                        "gross_pay": float(entry.gross_pay),
                        "deductions": float(entry.deductions),
                        "net_pay": float(entry.net_pay),
                        "expected_net": float(expected_net),
                        "variance": float(diff),
                    },
                )
            )

    total = len(entries)
    return PayrollTestResult(
        test_name="Gross-to-Net Reconciliation",
        test_key="PR-T13",
        test_tier=TestTier.STRUCTURAL.value,
        entries_flagged=len(flagged),
        total_entries=total,
        flag_rate=len(flagged) / total if total > 0 else 0.0,
        severity=Severity.HIGH.value,
        description=(
            "Flag rows where gross_pay − deductions ≠ net_pay (±$0.01). "
            "An arithmetic integrity check (Paciolus convention)."
        ),
        flagged_entries=flagged,
        # Sprint 998: with no row carrying all three amounts nothing was reconciled.
        skipped=reconcilable == 0,
        skip_reason=(
            "No row has gross pay, deductions and net pay all reported, so nothing could be reconciled."
            if reconcilable == 0
            else None
        ),
    )


def _test_missing_critical_fields(
    entries: list[PayrollEntry],
    config: PayrollTestingConfig,
) -> PayrollTestResult:
    """PR-T2: Missing Critical Fields — flag blank name, zero pay, blank date."""
    flagged: list[FlaggedEmployee] = []

    for entry in entries:
        issues: list[str] = []
        severity = Severity.MEDIUM

        if not entry.employee_name.strip():
            issues.append("Employee name is blank")
            severity = Severity.HIGH

        if entry.gross_pay == 0:
            issues.append("Gross pay is zero")
            severity = Severity.HIGH

        if entry.pay_date is None:
            issues.append("Pay date is blank")

        if issues:
            flagged.append(
                FlaggedEmployee(
                    entry=entry,
                    test_name="Missing Critical Fields",
                    test_key="PR-T2",
                    test_tier=TestTier.STRUCTURAL.value,
                    severity=severity.value,
                    issue="; ".join(issues),
                    confidence=0.90,
                    details={"missing_fields": issues},
                )
            )

    total = len(entries)
    return PayrollTestResult(
        test_name="Missing Critical Fields",
        test_key="PR-T2",
        test_tier=TestTier.STRUCTURAL.value,
        entries_flagged=len(flagged),
        total_entries=total,
        flag_rate=len(flagged) / total if total > 0 else 0.0,
        severity=Severity.HIGH.value,
        description="Flag entries with blank name, zero gross pay, or missing pay date",
        flagged_entries=flagged,
    )


def _test_round_salary_amounts(
    entries: list[PayrollEntry],
    config: PayrollTestingConfig,
) -> PayrollTestResult:
    """PR-T3: Round Salary Amounts — $100K/$50K/$25K/$10K patterns."""
    flagged: list[FlaggedEmployee] = []

    # Same $100K/$50K (HIGH), $25K (MEDIUM), $10K (LOW) tiers as AP and Revenue.
    # Payroll keeps its own issue wording and string severity (API contract).
    for entry in entries:
        amount = abs(entry.gross_pay)
        if amount < config.round_amount_threshold:
            continue
        match = match_round_amount(amount, ROUND_AMOUNT_PATTERNS_4TIER)
        if match is None:
            continue
        divisor, _name, severity = match
        flagged.append(
            FlaggedEmployee(
                entry=entry,
                test_name="Round Salary Amounts",
                test_key="PR-T3",
                test_tier=TestTier.STRUCTURAL.value,
                severity=severity.value,
                issue=f"Round amount: ${amount:,.0f} (multiple of ${int(divisor) // 1000}K)",
                confidence=0.70,
                details={"amount": float(amount)},
            )
        )

    # Sprint 831: count every round amount, keep the most severe then the
    # largest (shared helper since Sprint 819 item 3). The sort is stable, so
    # equal flags stay in file order, which is what the old pre-sort by
    # amount also produced.
    all_flags = flagged
    flagged, total_flagged = keep_most_severe(
        all_flags,
        severity_of=lambda f: Severity(f.severity),
        amount_of=lambda f: abs(f.entry.gross_pay),
        cap=config.round_amount_max_flags,
    )
    # Sprint 1015 (10A/10B): a cut list says how many it shows of how many, and
    # keeps a record of every flag for the composite counts.
    uncapped = (
        flag_records(
            all_flags,
            row_of=lambda f: f.entry._row_index,
            severity_of=lambda f: f.severity,
            amount_of=lambda f: abs(f.entry.gross_pay),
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

    total = len(entries)
    return PayrollTestResult(
        test_name="Round Salary Amounts",
        test_key="PR-T3",
        test_tier=TestTier.STRUCTURAL.value,
        entries_flagged=total_flagged,
        total_entries=total,
        flag_rate=total_flagged / total if total > 0 else 0.0,
        severity=Severity.MEDIUM.value,
        description="Flag round-dollar pay amounts ($100K, $50K, $25K, $10K multiples)",
        flagged_entries=flagged,
        listing=listing,
        uncapped_flags=uncapped,
    )


def _test_pay_after_termination(
    entries: list[PayrollEntry],
    config: PayrollTestingConfig,
) -> PayrollTestResult:
    """PR-T4: Pay After Termination Date — payments after term_date."""
    flagged: list[FlaggedEmployee] = []

    if not config.pay_after_term_enabled:
        return PayrollTestResult(
            test_name="Pay After Termination",
            test_key="PR-T4",
            test_tier=TestTier.STRUCTURAL.value,
            total_entries=len(entries),
            skipped=True,
            description="Disabled by configuration",
        )

    for entry in entries:
        if entry.term_date is None or entry.pay_date is None:
            continue

        if entry.pay_date > entry.term_date:
            days_after = (entry.pay_date - entry.term_date).days

            if days_after > PAY_AFTER_TERM_HIGH_DAYS:
                severity = Severity.HIGH
            elif days_after > PAY_AFTER_TERM_MEDIUM_DAYS:
                severity = Severity.MEDIUM
            else:
                severity = Severity.LOW

            flagged.append(
                FlaggedEmployee(
                    entry=entry,
                    test_name="Pay After Termination",
                    test_key="PR-T4",
                    test_tier=TestTier.STRUCTURAL.value,
                    severity=severity.value,
                    issue=f"Payment {days_after} days after termination ({entry.term_date.isoformat()})",
                    confidence=0.90,
                    details={"days_after": days_after, "term_date": entry.term_date.isoformat()},
                )
            )

    total = len(entries)
    return PayrollTestResult(
        test_name="Pay After Termination",
        test_key="PR-T4",
        test_tier=TestTier.STRUCTURAL.value,
        entries_flagged=len(flagged),
        total_entries=total,
        flag_rate=len(flagged) / total if total > 0 else 0.0,
        severity=Severity.HIGH.value,
        description="Flag payments made after the employee's termination date",
        flagged_entries=flagged,
    )


def _test_check_number_gaps(
    entries: list[PayrollEntry],
    config: PayrollTestingConfig,
) -> PayrollTestResult:
    """PR-T5: Check Number Gaps — sequential gaps in payroll check numbers."""
    flagged: list[FlaggedEmployee] = []

    if not config.check_number_gap_enabled:
        return PayrollTestResult(
            test_name="Check Number Gaps",
            test_key="PR-T5",
            test_tier=TestTier.STRUCTURAL.value,
            total_entries=len(entries),
            skipped=True,
            description="Disabled by configuration",
        )

    # Extract numeric check numbers
    check_entries: list[tuple[int, PayrollEntry]] = []
    for entry in entries:
        s = entry.check_number.strip()
        if s:
            try:
                num = int(re.sub(r"[^0-9]", "", s))
                check_entries.append((num, entry))
            except ValueError:
                continue

    if len(check_entries) < 2:
        return PayrollTestResult(
            test_name="Check Number Gaps",
            test_key="PR-T5",
            test_tier=TestTier.STRUCTURAL.value,
            total_entries=len(entries),
            skipped=True,
            description="Insufficient check numbers for gap analysis",
        )

    check_entries.sort(key=lambda x: x[0])

    for i in range(1, len(check_entries)):
        prev_num, prev_entry = check_entries[i - 1]
        curr_num, curr_entry = check_entries[i]
        gap = curr_num - prev_num

        if gap >= config.check_number_gap_min_size:
            if gap > CHECK_GAP_HIGH:
                severity = Severity.HIGH
            elif gap > CHECK_GAP_MEDIUM:
                severity = Severity.MEDIUM
            else:
                severity = Severity.LOW

            flagged.append(
                FlaggedEmployee(
                    entry=curr_entry,
                    test_name="Check Number Gaps",
                    test_key="PR-T5",
                    test_tier=TestTier.STRUCTURAL.value,
                    severity=severity.value,
                    issue=f"Gap of {gap} in check sequence ({prev_num} → {curr_num})",
                    confidence=0.75,
                    details={"gap_size": gap, "previous_check": prev_num, "current_check": curr_num},
                )
            )

    total = len(entries)
    return PayrollTestResult(
        test_name="Check Number Gaps",
        test_key="PR-T5",
        test_tier=TestTier.STRUCTURAL.value,
        entries_flagged=len(flagged),
        total_entries=total,
        flag_rate=len(flagged) / total if total > 0 else 0.0,
        severity=Severity.MEDIUM.value,
        description="Detect gaps in sequential payroll check numbers",
        flagged_entries=flagged,
    )


# =============================================================================
# TIER 2 TESTS — STATISTICAL
# =============================================================================


def _test_unusual_pay_amounts(
    entries: list[PayrollEntry],
    config: PayrollTestingConfig,
) -> PayrollTestResult:
    """PR-T6: Unusual Pay Amounts — per-department z-score outliers."""
    flagged: list[FlaggedEmployee] = []

    # Group by department (or "Unknown" if no department)
    dept_groups: dict[str, list[PayrollEntry]] = {}
    for entry in entries:
        dept = entry.department.strip() if entry.department.strip() else "Unknown"
        dept_groups.setdefault(dept, []).append(entry)

    for dept, group in dept_groups.items():
        amounts = [e.gross_pay for e in group if e.gross_pay > 0]
        if len(amounts) < config.unusual_pay_min_entries:
            continue

        mean_amt = statistics.mean(amounts)
        stdev_amt = statistics.stdev(amounts) if len(amounts) > 1 else 0.0
        if stdev_amt == 0:
            continue

        for entry in group:
            if entry.gross_pay <= 0:
                continue
            z_score = float(entry.gross_pay - mean_amt) / float(stdev_amt)

            if abs(z_score) < config.unusual_pay_stddev:
                continue

            severity = zscore_to_severity(abs(z_score))

            flagged.append(
                FlaggedEmployee(
                    entry=entry,
                    test_name="Unusual Pay Amounts",
                    test_key="PR-T6",
                    test_tier=TestTier.STATISTICAL.value,
                    severity=severity.value,
                    issue=f"Pay ${entry.gross_pay:,.2f} is {abs(z_score):.1f}σ from dept '{dept}' mean (${mean_amt:,.2f})",
                    confidence=min(abs(z_score) / 6.0, 1.0),
                    details={
                        "z_score": round(z_score, 2),
                        "department": dept,
                        "dept_mean": round(float(mean_amt), 2),
                        "dept_stdev": round(float(stdev_amt), 2),
                    },
                )
            )

    total = len(entries)
    return PayrollTestResult(
        test_name="Unusual Pay Amounts",
        test_key="PR-T6",
        test_tier=TestTier.STATISTICAL.value,
        entries_flagged=len(flagged),
        total_entries=total,
        flag_rate=len(flagged) / total if total > 0 else 0.0,
        severity=Severity.MEDIUM.value,
        description="Flag pay amounts that are statistical outliers within their department",
        flagged_entries=flagged,
    )


def _test_pay_frequency_anomalies(
    entries: list[PayrollEntry],
    config: PayrollTestingConfig,
) -> PayrollTestResult:
    """PR-T7: Pay Frequency Anomalies — flag employees with irregular pay spacing."""
    flagged: list[FlaggedEmployee] = []

    if not config.frequency_enabled:
        return PayrollTestResult(
            test_name="Pay Frequency Anomalies",
            test_key="PR-T7",
            test_tier=TestTier.STATISTICAL.value,
            total_entries=len(entries),
            skipped=True,
            description="Disabled by configuration",
        )

    # Group by employee identifier (prefer ID, fallback to name)
    emp_groups: dict[str, list[PayrollEntry]] = {}
    for entry in entries:
        key = entry.employee_id.strip().lower() if entry.employee_id.strip() else entry.employee_name.strip().lower()
        if key:
            emp_groups.setdefault(key, []).append(entry)

    # Detect population cadence: find most common pay interval
    all_intervals: list[int] = []
    for key, group in emp_groups.items():
        dated = sorted([e for e in group if e.pay_date], key=lambda e: e.pay_date or date.min)
        for i in range(1, len(dated)):
            d_cur = dated[i].pay_date
            d_prev = dated[i - 1].pay_date
            if d_cur and d_prev:
                delta = (d_cur - d_prev).days
                if 1 <= delta <= CADENCE_MAX_INTERVAL_DAYS:
                    all_intervals.append(delta)

    if not all_intervals:
        return PayrollTestResult(
            test_name="Pay Frequency Anomalies",
            test_key="PR-T7",
            test_tier=TestTier.STATISTICAL.value,
            total_entries=len(entries),
            skipped=True,
            description="Insufficient date data for frequency analysis",
        )

    # Most common interval = expected cadence
    interval_counts = Counter(all_intervals)
    expected_cadence = interval_counts.most_common(1)[0][0]

    population_cadence = expected_cadence
    dev = config.frequency_deviation_threshold
    flagged_rows: set[int] = set()

    for key, group in emp_groups.items():
        dated = sorted([e for e in group if e.pay_date], key=lambda e: e.pay_date or date.min)
        if len(dated) < FREQUENCY_MIN_PAY_DATES:
            continue

        # Sprint 829: an employee with a regular cadence of their own (monthly
        # staff in a biweekly population) is measured against it — every one
        # of their intervals was flagged against the population's 14 days.
        own = [
            (dated[k].pay_date - dated[k - 1].pay_date).days  # type: ignore[operator]
            for k in range(1, len(dated))
        ]
        own_median = statistics.median(own)
        regular = sum(1 for d in own if own_median * (1 - dev) <= d <= own_median * (1 + dev))
        # Only a *longer* own cadence: being paid more often than everyone else,
        # however regularly, is the extra-pay-run pattern this test exists for.
        share_of, share_in = OWN_CADENCE_REGULAR_SHARE
        own_is_regular = regular * share_in >= len(own) * share_of
        expected_cadence = (
            round(own_median) if own_is_regular and own_median > population_cadence * (1 + dev) else population_cadence
        )
        min_interval = expected_cadence * (1 - dev)
        max_interval = expected_cadence * (1 + dev)

        for i in range(1, len(dated)):
            d_cur = dated[i].pay_date
            d_prev = dated[i - 1].pay_date
            if not d_cur or not d_prev:
                continue
            delta = (d_cur - d_prev).days
            if delta < min_interval or delta > max_interval:
                entry = dated[i]
                if entry._row_index in flagged_rows:
                    continue
                flagged_rows.add(entry._row_index)

                if delta < min_interval:
                    severity = Severity.MEDIUM if delta < expected_cadence * FREQUENCY_MEDIUM_SHARE else Severity.LOW
                    issue = f"Pay interval {delta}d is shorter than expected {expected_cadence}d cadence"
                else:
                    severity = Severity.LOW
                    issue = f"Pay interval {delta}d is longer than expected {expected_cadence}d cadence"

                flagged.append(
                    FlaggedEmployee(
                        entry=entry,
                        test_name="Pay Frequency Anomalies",
                        test_key="PR-T7",
                        test_tier=TestTier.STATISTICAL.value,
                        severity=severity.value,
                        issue=issue,
                        confidence=0.65,
                        details={
                            "interval_days": delta,
                            "expected_cadence": expected_cadence,
                            "employee_key": key,
                        },
                    )
                )

    total = len(entries)
    return PayrollTestResult(
        test_name="Pay Frequency Anomalies",
        test_key="PR-T7",
        test_tier=TestTier.STATISTICAL.value,
        entries_flagged=len(flagged),
        total_entries=total,
        flag_rate=len(flagged) / total if total > 0 else 0.0,
        severity=Severity.LOW.value,
        description=f"Flag irregular pay intervals (expected cadence: {expected_cadence}d)",
        flagged_entries=flagged,
    )


# Re-export for backward compatibility with test files (Sprint 153)
_get_first_digit = get_first_digit


def _test_benford_gross_pay(
    entries: list[PayrollEntry],
    config: PayrollTestingConfig,
) -> PayrollTestResult:
    """PR-T8: Benford's Law on Gross Pay — first-digit distribution analysis.

    Delegates statistical analysis to shared.benford.analyze_benford().
    """
    if not config.enable_benford:
        return PayrollTestResult(
            test_name="Benford's Law — Gross Pay",
            test_key="PR-T8",
            test_tier=TestTier.STATISTICAL.value,
            total_entries=len(entries),
            skipped=True,
            description="Disabled by configuration",
        )

    # Extract eligible amounts (>= $1, non-zero) + parallel entry list
    amounts: list[float] = []
    amount_entries: list[PayrollEntry] = []
    for e in entries:
        amt = float(abs(e.gross_pay))
        if amt >= BENFORD_MIN_AMOUNT:
            amounts.append(amt)
            amount_entries.append(e)

    total = len(entries)

    # Run shared Benford analysis
    benford = analyze_benford(
        amounts,
        total_count=total,
        min_entries=config.benford_min_entries,
        min_amount=BENFORD_MIN_AMOUNT,
        min_magnitude_range=config.benford_min_magnitude_range,
    )

    if not benford.passed_prechecks:
        return PayrollTestResult(
            test_name="Benford's Law — Gross Pay",
            test_key="PR-T8",
            test_tier=TestTier.STATISTICAL.value,
            total_entries=total,
            skipped=True,
            description=benford.precheck_message or "Benford prechecks failed",
        )

    # Build entry-to-digit map for flagging
    entry_by_digit: dict[int, list[PayrollEntry]] = {d: [] for d in range(1, 10)}
    for amt, entry in zip(amounts, amount_entries):
        digit = get_first_digit(amt)
        if digit and 1 <= digit <= 9:
            entry_by_digit[digit].append(entry)

    # Flag entries from most-deviated digit buckets (only if nonconforming/marginal)
    conformity = benford.conformity_level
    flagged: list[FlaggedEmployee] = []
    if conformity in ("marginally_acceptable", "nonconforming"):
        for digit in benford.most_deviated_digits:
            dev_pct = benford.deviation_by_digit[digit]
            if dev_pct > 0:
                for entry in entry_by_digit[digit]:
                    flagged.append(
                        FlaggedEmployee(
                            entry=entry,
                            test_name="Benford's Law — Gross Pay",
                            test_key="PR-T8",
                            test_tier=TestTier.STATISTICAL.value,
                            severity=Severity.MEDIUM.value if conformity == "nonconforming" else Severity.LOW.value,
                            issue=f"First digit {digit} overrepresented ({benford.actual_distribution[digit]:.1%} vs expected {BENFORD_EXPECTED[digit]:.1%})",
                            confidence=min(abs(dev_pct) / 0.05, 1.0),
                            details={
                                "first_digit": digit,
                                "actual_pct": round(benford.actual_distribution[digit], 4),
                                "expected_pct": round(benford.expected_distribution[digit], 4),
                                "deviation": round(dev_pct, 4),
                            },
                        )
                    )

    # Overall severity
    if conformity == "nonconforming":
        overall_severity = Severity.HIGH.value
    elif conformity == "marginally_acceptable":
        overall_severity = Severity.MEDIUM.value
    else:
        overall_severity = Severity.LOW.value

    return PayrollTestResult(
        test_name="Benford's Law — Gross Pay",
        test_key="PR-T8",
        test_tier=TestTier.STATISTICAL.value,
        entries_flagged=len(flagged),
        total_entries=total,
        flag_rate=len(flagged) / total if total > 0 else 0.0,
        severity=overall_severity,
        description=f"First-digit distribution analysis (MAD={benford.mad:.4f}, {conformity}, χ²={benford.chi_squared:.2f})",
        flagged_entries=flagged,
    )


# =============================================================================
# TIER 3 TESTS — FRAUD INDICATORS
# =============================================================================

# Keywords for ghost employee pattern detection
PAYROLL_SUSPICIOUS_KEYWORDS = [
    ("terminated", 0.80, False),
    ("inactive", 0.80, False),
    ("no department", 0.75, True),
    ("temp", 0.60, False),
    ("temporary", 0.65, False),
    ("contractor", 0.50, False),
    ("unknown", 0.70, False),
    ("unassigned", 0.75, False),
    ("n/a", 0.60, True),
]


def _group_by_employee_key(entries: list[PayrollEntry]) -> dict[str, list[PayrollEntry]]:
    """Group entries by employee id, falling back to name (lower-cased, stripped)."""
    emp_groups: dict[str, list[PayrollEntry]] = {}
    for entry in entries:
        key = entry.employee_id.strip().lower() if entry.employee_id.strip() else entry.employee_name.strip().lower()
        if key:
            emp_groups.setdefault(key, []).append(entry)
    return emp_groups


def _in_file_ghost_indicators(
    group: list[PayrollEntry],
    *,
    has_dept: bool,
    single_entry_is_unusual: bool,
    first_month: tuple[int, int],
    last_month: tuple[int, int],
) -> list[str]:
    """PR-T9 indicators 1-3, from the register alone."""
    indicators: list[str] = []

    # Indicator 1: No department (if column exists)
    if has_dept and all(not e.department.strip() for e in group):
        indicators.append("No department assignment")

    # Indicator 2: Single pay entry
    if len(group) == 1 and single_entry_is_unusual:
        indicators.append("Single pay entry in period")

    # Indicator 3: Payments only in first/last month
    dated_entries = [e for e in group if e.pay_date]
    if dated_entries and len(dated_entries) > 1 and first_month != last_month:
        entry_months = set((e.pay_date.year, e.pay_date.month) for e in dated_entries if e.pay_date)
        if entry_months <= {first_month, last_month}:
            indicators.append("Pay entries only in first/last month of period")
    return indicators


def _hr_master_ghost_indicators(
    hr_rec: Optional[HRMasterRecord],
    group: list[PayrollEntry],
    *,
    has_address: bool,
    executive_addresses: set[str],
) -> list[str]:
    """PR-T9 indicators 4-6, against the HR master (Sprint 642)."""
    if hr_rec is None:
        return ["Absent from HR master (no matching employee record)"]
    indicators: list[str] = []
    if hr_rec.termination_date is not None:
        post_term = [e for e in group if e.pay_date and e.pay_date > hr_rec.termination_date]
        if post_term:
            indicators.append(f"Pay entries after HR termination date ({hr_rec.termination_date.isoformat()})")
    if has_address and executive_addresses:
        emp_addrs = {e.address.strip().lower() for e in group if e.address.strip()}
        if emp_addrs & executive_addresses and not hr_rec.is_executive:
            indicators.append("Address matches an executive in HR master")
    return indicators


def _test_ghost_employee_indicators(
    entries: list[PayrollEntry],
    config: PayrollTestingConfig,
    detection: PayrollColumnDetectionResult,
    hr_master: Optional[dict[str, HRMasterRecord]] = None,
) -> PayrollTestResult:
    """PR-T9: Ghost Employee Indicators — flag employees with multiple fraud indicators.

    Indicators (in-file):
    1. No department assignment (if department column exists)
    2. Pay entries only in first/last month of period (boundary-only employees)
    3. Single pay entry (one-time payroll fraud pattern)

    Indicators (cross-file against HR master, Sprint 642 — only when
    ``hr_master`` lookup is supplied):
    4. Payroll employee absent from HR master (ghost)
    5. Pay entries after termination date recorded in HR master
    6. Employee address matches an executive in HR master
    """
    flagged: list[FlaggedEmployee] = []

    if not config.enable_ghost:
        return PayrollTestResult(
            test_name="Ghost Employee Indicators",
            test_key="PR-T9",
            test_tier=TestTier.ADVANCED.value,
            total_entries=len(entries),
            skipped=True,
            description="Disabled by configuration",
        )

    has_dept = detection.department_column is not None
    has_address = detection.address_column is not None

    executive_addresses: set[str] = set()
    if hr_master is not None:  # explicit empty dict still enables the cross-file check
        for rec in hr_master.values():
            if rec.is_executive and rec.address.strip():
                executive_addresses.add(rec.address.strip().lower())

    emp_groups = _group_by_employee_key(entries)

    # Determine period boundaries from all entries
    all_dates = [e.pay_date for e in entries if e.pay_date]
    if not all_dates:
        return PayrollTestResult(
            test_name="Ghost Employee Indicators",
            test_key="PR-T9",
            test_tier=TestTier.ADVANCED.value,
            total_entries=len(entries),
            skipped=True,
            description="No date data for ghost employee analysis",
        )

    min_date = min(all_dates)
    max_date = max(all_dates)
    first_month = (min_date.year, min_date.month)
    last_month = (max_date.year, max_date.month)

    flagged_rows: set[int] = set()

    # Sprint 829: in a single-period register every employee has exactly one
    # entry, so "single pay entry" flagged the whole payroll. It is an outlier
    # signal only when the register spans several pay dates and most employees
    # were paid more than once.
    single_entry_share = sum(1 for g in emp_groups.values() if len(g) == 1) / max(len(emp_groups), 1)
    single_entry_is_unusual = len(set(all_dates)) > 1 and single_entry_share < SINGLE_ENTRY_UNUSUAL_SHARE

    for emp_key, group in emp_groups.items():
        indicators = _in_file_ghost_indicators(
            group,
            has_dept=has_dept,
            single_entry_is_unusual=single_entry_is_unusual,
            first_month=first_month,
            last_month=last_month,
        )
        if hr_master is not None:
            indicators += _hr_master_ghost_indicators(
                hr_master.get(emp_key), group, has_address=has_address, executive_addresses=executive_addresses
            )

        if len(indicators) < config.ghost_min_indicators:
            continue

        # Severity: multiple indicators → HIGH, single → MEDIUM
        if len(indicators) >= GHOST_HIGH_INDICATORS:
            severity = Severity.HIGH
        else:
            severity = Severity.MEDIUM

        for entry in group:
            if entry._row_index in flagged_rows:
                continue
            flagged_rows.add(entry._row_index)
            flagged.append(
                FlaggedEmployee(
                    entry=entry,
                    test_name="Ghost Employee Indicators",
                    test_key="PR-T9",
                    test_tier=TestTier.ADVANCED.value,
                    severity=severity.value,
                    issue=f"Ghost indicators: {'; '.join(indicators)}",
                    confidence=min(0.50 + len(indicators) * 0.15, 1.0),
                    details={
                        "indicators": indicators,
                        "indicator_count": len(indicators),
                        "employee_key": emp_key,
                        "entry_count": len(group),
                    },
                )
            )

    total = len(entries)
    return PayrollTestResult(
        test_name="Ghost Employee Indicators",
        test_key="PR-T9",
        test_tier=TestTier.ADVANCED.value,
        entries_flagged=len(flagged),
        total_entries=total,
        flag_rate=len(flagged) / total if total > 0 else 0.0,
        severity=Severity.MEDIUM.value,
        description="Flag employees with ghost employee fraud indicators",
        flagged_entries=flagged,
    )


# Sprint 1037 (pre-launch order 35, 35B): how PR-T10 forms a shared-account group.
SHARED_ACCOUNT_RULE = (
    "Rows whose bank account matches exactly, after trimming and lower-casing, "
    "where more than one employee name uses the account."
)


def _test_duplicate_bank_accounts(
    entries: list[PayrollEntry],
    config: PayrollTestingConfig,
    detection: PayrollColumnDetectionResult,
) -> PayrollTestResult:
    """PR-T10: Duplicate Bank Accounts / Addresses — flag employees sharing bank/address."""
    flagged: list[FlaggedEmployee] = []

    if not config.enable_duplicates:
        return PayrollTestResult(
            test_name="Duplicate Bank Accounts / Addresses",
            test_key="PR-T10",
            test_tier=TestTier.ADVANCED.value,
            total_entries=len(entries),
            skipped=True,
            description="Disabled by configuration",
        )

    flagged_rows: set[int] = set()
    account_groups: list[dict[str, Any]] = []

    # Part A: Duplicate bank accounts (exact match)
    if detection.has_bank_accounts:
        bank_groups: dict[str, list[PayrollEntry]] = {}
        for entry in entries:
            acct = entry.bank_account.strip().lower()
            if acct:
                bank_groups.setdefault(acct, []).append(entry)

        for acct, group in bank_groups.items():
            # Get unique employee names for this account
            emp_names = set()
            for e in group:
                name = e.employee_name.strip().lower()
                if name:
                    emp_names.add(name)

            if len(emp_names) > 1:
                # Sprint 1037: the account and its names are listed once, in the
                # group; each flag points at it (the names used to ride on every flag).
                group_id = f"B{len(account_groups) + 1}"
                # The last four, as a bank account is usually shown; a shorter number stays hidden.
                masked = "****" + (acct[-4:] if len(acct) > 4 else "")
                group_flags = 0
                for entry in group:
                    if entry._row_index not in flagged_rows:
                        flagged_rows.add(entry._row_index)
                        group_flags += 1
                        flagged.append(
                            FlaggedEmployee(
                                entry=entry,
                                test_name="Duplicate Bank Accounts / Addresses",
                                test_key="PR-T10",
                                test_tier=TestTier.ADVANCED.value,
                                severity=Severity.HIGH.value,
                                issue=f"Bank account shared by {len(emp_names)} employees",
                                confidence=0.90,
                                details={
                                    "match_type": "bank_account",
                                    "account_masked": masked,
                                    "account_group": group_id,
                                    "employee_count": len(emp_names),
                                },
                            )
                        )
                # A group whose rows were all flagged already (repeated row numbers,
                # which parsed uploads never have) has no flag to point at it.
                if group_flags:
                    account_groups.append(
                        {
                            "group_id": group_id,
                            "match_type": "bank_account",
                            "account_masked": masked,
                            "employees": sorted(emp_names),
                            "employee_count": len(emp_names),
                            "flagged_rows": group_flags,
                            "rule": SHARED_ACCOUNT_RULE,
                        }
                    )

    # Part B: Duplicate addresses (fuzzy match)
    if detection.has_addresses:
        # Get unique employee-address pairs
        emp_addresses: dict[str, str] = {}
        emp_entries: dict[str, list[PayrollEntry]] = {}
        for entry in entries:
            name = entry.employee_name.strip().lower()
            addr = entry.address.strip().lower()
            if name and addr and len(addr) > ADDRESS_MIN_LENGTH:
                # Use first occurrence
                if name not in emp_addresses:
                    emp_addresses[name] = addr
                emp_entries.setdefault(name, []).append(entry)

        unique_emps = sorted(emp_addresses.keys())
        # Pairs (i, j) of employees in sorted name order whose addresses
        # (directional: employee i's against employee j's) clear the
        # threshold, in (i, j) order. Pre-launch order 15: ``pairs_that_flag``
        # leaves out only pairs that cannot flag an entry (no hit, or both
        # employees already flagged by an earlier hit), and compares each
        # distinct address pair once, so the flags, their issue text and their
        # order are those of the all-pairs walk.
        addresses = [emp_addresses[name] for name in unique_emps]
        for i, j, ratio in pairs_that_flag(addresses, config.address_similarity_threshold):
            name_a = unique_emps[i]
            name_b = unique_emps[j]
            for entry in emp_entries[name_a] + emp_entries[name_b]:
                if entry._row_index not in flagged_rows:
                    flagged_rows.add(entry._row_index)
                    flagged.append(
                        FlaggedEmployee(
                            entry=entry,
                            test_name="Duplicate Bank Accounts / Addresses",
                            test_key="PR-T10",
                            test_tier=TestTier.ADVANCED.value,
                            severity=Severity.MEDIUM.value,
                            issue=f"Address similarity {ratio:.0%} between '{name_a}' and '{name_b}'",
                            confidence=round(ratio, 2),
                            details={
                                "match_type": "address",
                                "name_a": name_a,
                                "name_b": name_b,
                                "similarity": round(ratio, 2),
                            },
                        )
                    )

    total = len(entries)
    return PayrollTestResult(
        test_name="Duplicate Bank Accounts / Addresses",
        test_key="PR-T10",
        test_tier=TestTier.ADVANCED.value,
        entries_flagged=len(flagged),
        total_entries=total,
        flag_rate=len(flagged) / total if total > 0 else 0.0,
        severity=Severity.HIGH.value,
        description="Flag employees sharing bank accounts or addresses",
        flagged_entries=flagged,
        shared_account_groups=account_groups or None,
    )


def _test_duplicate_tax_ids(
    entries: list[PayrollEntry],
    config: PayrollTestingConfig,
    detection: PayrollColumnDetectionResult,
) -> PayrollTestResult:
    """PR-T11: Duplicate Tax IDs — flag employees sharing same tax_id."""
    flagged: list[FlaggedEmployee] = []

    if not config.enable_tax_id_duplicates:
        return PayrollTestResult(
            test_name="Duplicate Tax IDs",
            test_key="PR-T11",
            test_tier=TestTier.ADVANCED.value,
            total_entries=len(entries),
            skipped=True,
            description="Disabled by configuration",
        )

    if not detection.has_tax_ids:
        return PayrollTestResult(
            test_name="Duplicate Tax IDs",
            test_key="PR-T11",
            test_tier=TestTier.ADVANCED.value,
            total_entries=len(entries),
            skipped=True,
            description="No tax ID column detected",
        )

    # Group by tax ID
    tax_groups: dict[str, list[PayrollEntry]] = {}
    for entry in entries:
        tid = entry.tax_id.strip().lower()
        if tid:
            tax_groups.setdefault(tid, []).append(entry)

    flagged_rows: set[int] = set()

    for tid, group in tax_groups.items():
        emp_names = set()
        for e in group:
            name = e.employee_name.strip().lower()
            if name:
                emp_names.add(name)

        if len(emp_names) > 1:
            for entry in group:
                if entry._row_index not in flagged_rows:
                    flagged_rows.add(entry._row_index)
                    flagged.append(
                        FlaggedEmployee(
                            entry=entry,
                            test_name="Duplicate Tax IDs",
                            test_key="PR-T11",
                            test_tier=TestTier.ADVANCED.value,
                            severity=Severity.HIGH.value,
                            issue=f"Tax ID shared by {len(emp_names)} employees: {', '.join(sorted(emp_names))}",
                            confidence=0.95,
                            details={
                                "shared_employees": sorted(emp_names),
                                "tax_id_masked": tid[:3] + "****",
                                "entry_count": len(group),
                            },
                        )
                    )

    total = len(entries)
    return PayrollTestResult(
        test_name="Duplicate Tax IDs",
        test_key="PR-T11",
        test_tier=TestTier.ADVANCED.value,
        entries_flagged=len(flagged),
        total_entries=total,
        flag_rate=len(flagged) / total if total > 0 else 0.0,
        severity=Severity.HIGH.value,
        description="Flag employees sharing the same tax identification number",
        flagged_entries=flagged,
    )


# =============================================================================
# TEST BATTERY & SCORING
# =============================================================================


@with_parse_memo
def run_payroll_test_battery(
    entries: list[PayrollEntry],
    config: PayrollTestingConfig,
    detection: PayrollColumnDetectionResult,
    hr_master: Optional[dict[str, HRMasterRecord]] = None,
) -> list[PayrollTestResult]:
    """Run all payroll tests in sequence.

    ``hr_master``: optional HR-master lookup (Sprint 642) — enables
    cross-file ghost indicators in PR-T9 when supplied.
    """
    results: list[PayrollTestResult] = []

    # Tier 1 — Structural
    results.append(_test_duplicate_employee_ids(entries, config))
    results.append(_test_duplicate_employee_names(entries, config))  # Sprint 701: PR-T12
    results.append(_test_gross_to_net_reconciliation(entries, config))  # Sprint 682: PR-T13
    results.append(_test_missing_critical_fields(entries, config))
    results.append(_test_round_salary_amounts(entries, config))

    # PR-T4: only if term_date column exists
    if detection.has_term_dates:
        results.append(_test_pay_after_termination(entries, config))

    # PR-T5: only if check_number column exists
    if detection.has_check_numbers:
        results.append(_test_check_number_gaps(entries, config))

    # Tier 2 — Statistical
    results.append(_test_unusual_pay_amounts(entries, config))
    results.append(_test_pay_frequency_anomalies(entries, config))
    results.append(_test_benford_gross_pay(entries, config))

    # Tier 3 — Fraud Indicators
    results.append(_test_ghost_employee_indicators(entries, config, detection, hr_master))

    # PR-T10: only if bank_account or address column exists
    if detection.has_bank_accounts or detection.has_addresses:
        results.append(_test_duplicate_bank_accounts(entries, config, detection))

    # PR-T11: only if tax_id column exists
    if detection.has_tax_ids:
        results.append(_test_duplicate_tax_ids(entries, config, detection))

    return results


def calculate_payroll_composite_score(
    test_results: list[PayrollTestResult],
    total_entries: int,
) -> PayrollCompositeScore:
    """Calculate composite diagnostic score from test results.

    Delegates core scoring to shared test aggregator (Sprint 152).
    Payroll-specific: total_entries normalization, _row_index accessor,
    string severities, and dict-based top_findings.
    """
    if total_entries == 0:
        return PayrollCompositeScore(score=0.0, risk_tier=RiskTier.LOW.value)

    result = _shared_calc_cs(
        test_results,
        total_entries,
        normalization="total_entries",
        row_accessor=lambda fe: fe.entry._row_index,
        severity_accessor=lambda fe: fe.severity,
        test_severity_accessor=lambda tr: tr.severity,
    )

    # Payroll uses dict top_findings (not shared string format)
    all_flagged: list[FlaggedEmployee] = []
    for tr in test_results:
        all_flagged.extend(tr.flagged_entries)

    all_flagged.sort(key=lambda f: SEVERITY_WEIGHTS.get(Severity(f.severity), 0), reverse=True)
    top_findings = [
        {
            # Sprint 887 (OUT-17): explicit identifiers — the memo never guesses the test from text.
            "tool": "payroll_testing",
            "test_key": f.test_key,
            "employee_id": f.entry.employee_id,
            "employee": f.entry.employee_name,
            "test": f.test_name,
            "issue": f.issue,
            "severity": f.severity,
            "amount": float(f.entry.gross_pay),
        }
        for f in all_flagged[:10]
    ]

    return PayrollCompositeScore(
        score=result.score,
        risk_tier=result.risk_tier.value,
        tests_run=result.tests_run,
        total_entries=result.total_entries,
        total_flagged=result.total_flagged,
        flag_rate=result.flag_rate,
        flags_by_severity=result.flags_by_severity,
        top_findings=top_findings,
        score_basis=result.score_basis,
    )


# =============================================================================
# ENGINE CLASS (Sprint 519 Phase 3)
# =============================================================================


class PayrollTestingEngine(AuditEngineBase):
    """Payroll testing engine — extends AuditEngineBase."""

    methodology_tool = "payroll_testing"

    def __init__(
        self,
        config: Optional[PayrollTestingConfig] = None,
        filename: str = "",
        hr_master: Optional[dict[str, HRMasterRecord]] = None,
    ):
        super().__init__(config or PayrollTestingConfig())
        self.filename = filename
        self.hr_master = hr_master

    def detect_columns(self, column_names: list[str]) -> Any:
        return detect_payroll_columns(column_names)

    def apply_column_overrides(self, detection: Any, column_mapping: dict) -> Any:
        # Payroll creates a fresh detection when manual mapping is provided
        new_detection = PayrollColumnDetectionResult(all_columns=detection.all_columns)
        mapping_fields = {
            "employee_id": "employee_id_column",
            "employee_name": "employee_name_column",
            "department": "department_column",
            "pay_date": "pay_date_column",
            "gross_pay": "gross_pay_column",
            "net_pay": "net_pay_column",
            "deductions": "deductions_column",
            "check_number": "check_number_column",
            "pay_type": "pay_type_column",
            "hours": "hours_column",
            "rate": "rate_column",
            "hire_date": "hire_date_column",
            "term_date": "term_date_column",
            "bank_account": "bank_account_column",
            "address": "address_column",
            "tax_id": "tax_id_column",
        }
        for key, attr in mapping_fields.items():
            if key in column_mapping:
                setattr(new_detection, attr, column_mapping[key])
        new_detection.has_check_numbers = new_detection.check_number_column is not None
        new_detection.has_hire_dates = new_detection.hire_date_column is not None
        new_detection.has_term_dates = new_detection.term_date_column is not None
        new_detection.has_bank_accounts = new_detection.bank_account_column is not None
        new_detection.has_addresses = new_detection.address_column is not None
        new_detection.has_tax_ids = new_detection.tax_id_column is not None
        new_detection.overall_confidence = 1.0
        return new_detection

    def parse_data(self, rows: list[dict], detection: Any) -> list:
        return parse_payroll_entries(rows, detection)

    def run_quality_checks(self, entries: list, detection: Any) -> Any:
        return assess_payroll_data_quality(entries, detection)

    def enrich(self, entries: list) -> Any:
        detection = self.detection
        register_total = sum(e.gross_pay for e in entries)

        # Department summary (if department column detected with >60% fill)
        dept_summary: list[dict] = []
        if detection.department_column:
            dept_fill = sum(1 for e in entries if e.department.strip()) / max(len(entries), 1)
            if dept_fill > 0.60:
                dept_groups: dict[str, list[PayrollEntry]] = {}
                for e in entries:
                    dept = e.department.strip() or "No Department / Unassigned"
                    dept_groups.setdefault(dept, []).append(e)
                for dept, group in sorted(
                    dept_groups.items(), key=lambda x: sum(e.gross_pay for e in x[1]), reverse=True
                ):
                    emp_ids: set[str] = set()
                    total_pay = Decimal("0")
                    for e in group:
                        key = e.employee_id.strip().lower() or e.employee_name.strip().lower()
                        emp_ids.add(key)
                        total_pay += e.gross_pay
                    dept_summary.append(
                        {
                            "department": dept,
                            "employee_count": len(emp_ids),
                            "total_gross_pay": round(total_pay, 2),
                            "pct_of_total": round(total_pay / register_total * 100, 1) if register_total else 0,
                        }
                    )

        # Headcount roll-forward (if hire_date and term_date available)
        headcount_rf: Optional[dict] = None
        if detection.has_hire_dates and detection.has_term_dates and entries:
            all_dates = [e.pay_date for e in entries if e.pay_date]
            if all_dates:
                period_start = date(min(all_dates).year, 1, 1)
                period_end = date(max(all_dates).year, 12, 31)
                emp_map: dict[str, PayrollEntry] = {}
                for e in entries:
                    key = e.employee_id.strip().lower() or e.employee_name.strip().lower()
                    if key and key not in emp_map:
                        emp_map[key] = e
                beginning = sum(
                    1
                    for e in emp_map.values()
                    if (e.hire_date is None or e.hire_date < period_start)
                    and (e.term_date is None or e.term_date >= period_start)
                )
                new_hires = sum(
                    1 for e in emp_map.values() if e.hire_date and period_start <= e.hire_date <= period_end
                )
                terminations = sum(
                    1 for e in emp_map.values() if e.term_date and period_start <= e.term_date <= period_end
                )
                computed_ending = beginning + new_hires - terminations
                max_date = max(all_dates)
                final_month = (max_date.year, max_date.month)
                final_emps: set[str] = set()
                for e in entries:
                    if e.pay_date and (e.pay_date.year, e.pay_date.month) == final_month:
                        key = e.employee_id.strip().lower() or e.employee_name.strip().lower()
                        if key:
                            final_emps.add(key)
                headcount_rf = {
                    "period_start": period_start.isoformat(),
                    "period_end": period_end.isoformat(),
                    "beginning_headcount": beginning,
                    "new_hires": new_hires,
                    "terminations": terminations,
                    "computed_ending": computed_ending,
                    "final_period_headcount": len(final_emps),
                    "variance": computed_ending - len(final_emps),
                }

        return {
            "register_total": register_total,
            "dept_summary": dept_summary,
            "headcount_rf": headcount_rf,
        }

    def run_tests(self, entries: list) -> Any:
        return run_payroll_test_battery(entries, self.config, self.detection, self.hr_master)

    def compute_score(self, test_results: list, entry_count: int) -> Any:
        return calculate_payroll_composite_score(test_results, entry_count)

    def build_result(
        self,
        composite: Any,
        test_output: Any,
        data_quality: Any,
        detection: Any,
        entries: list,
        enrichment: Any,
    ) -> Any:
        return PayrollTestingResult(
            composite_score=composite,
            test_results=test_output,
            data_quality=data_quality,
            column_detection=detection,
            filename=self.filename,
            payroll_register_total=enrichment["register_total"],
            department_summary=enrichment["dept_summary"],
            headcount_rollforward=enrichment["headcount_rf"],
        )

    def cleanup(self, rows: list[dict]) -> None:
        rows.clear()


# =============================================================================
# MAIN ENTRY POINT
# =============================================================================


@with_parse_memo
def run_payroll_testing(
    headers: list[str],
    rows: list[dict],
    config: Optional[PayrollTestingConfig] = None,
    column_mapping: Optional[dict[str, str]] = None,
    filename: str = "",
    hr_master_rows: Optional[list[dict]] = None,
) -> PayrollTestingResult:
    """Run complete payroll testing pipeline.

    Args:
        headers: Column header names
        rows: List of row dicts (key=column name)
        config: Optional custom configuration
        column_mapping: Optional manual column mapping override
        filename: Source filename for reporting
        hr_master_rows: Optional list of dicts from an HR-master extract.
            When supplied, PR-T9 runs additional cross-file ghost-employee
            indicators (absent from HR, post-termination pay,
            executive-address match). Sprint 642.

    Returns:
        PayrollTestingResult with composite score, test results, data quality
    """
    hr_master = parse_hr_master_rows(hr_master_rows) if hr_master_rows else None
    engine = PayrollTestingEngine(config, filename, hr_master=hr_master)
    result: PayrollTestingResult = engine.run_pipeline(rows, headers, column_mapping)
    return result


# =============================================================================
# Sprint 700/703: Anomaly-framework contract registration
# =============================================================================
from shared.engine_contract import DetectionPreconditions, EngineInputContract

ENGINE_CONTRACT = EngineInputContract(
    tool="payroll",
    required_columns=frozenset({"Employee ID", "Employee Name", "Gross Pay"}),
    optional_columns=frozenset(
        {"Department", "Pay Date", "Net Pay", "Tax ID", "Address", "Bank Account", "Check Number"}
    ),
    entry_point="payroll_testing_engine.run_payroll_testing",
    detection_targets={
        "PR-T12": DetectionPreconditions(
            requires_columns=frozenset({"Employee ID", "Employee Name"}),
            scope="standalone",
            description=(
                "Sprint 701: PR-T12 Duplicate Employee Names — distinct "
                "employee_ids sharing the same employee_name indicate a "
                "possible ghost-employee scheme."
            ),
            emits_fields=frozenset({"entries_flagged", "flagged_entries"}),
        ),
    },
)
