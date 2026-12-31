"""
Three-Way Match Validator Engine

Matches purchase orders, invoices, and receipts/goods received notes
to validate AP completeness, detect variances, and identify procurement
anomalies.

Data models, column detection, parsing, data quality, config, matching algorithm (exact PO# + fuzzy
fallback), variance analysis, result aggregation

ZERO-STORAGE COMPLIANCE:
- All files processed in-memory only
- Match results are ephemeral (computed on demand)
- No raw procurement data is stored

Audit Standards References:
- ISA 500: Audit Evidence (matching the client's own POs, receipts and invoices;
  this is not external confirmation, so ISA 505 is not cited)
- PCAOB AS 1105: Audit Evidence
"""

import bisect
import math
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from enum import Enum
from typing import Any, Optional, TypeVar

from shared.column_detector import ColumnFieldConfig, detect_columns
from shared.fuzzy_match import SimilarityCandidateIndex, similarity_at_least
from shared.methodology_record import MethodologyRecord, build_methodology_record
from shared.monetary import MONETARY_NEAR_ZERO, quantize_monetary
from shared.parsing_helpers import parse_date, safe_decimal, safe_float, safe_str, with_parse_memo

# The monetary epsilon is ``shared.monetary.MONETARY_NEAR_ZERO`` (Decimal("0.005")). ``MONETARY_EPSILON`` is
# an alias for call sites within this engine and downstream importers.
#
# IMPORTANT: this is separate from ``price_variance_threshold`` (which is a
# *decision* threshold — "what variance % is material?").  Conflating the two
# produced RPT-11: a 5% decision threshold being used as a "$0.05 is close
# enough to zero" denominator guard, which mis-classified any unit_price
# below $0.05 as a 100% variance.
MONETARY_EPSILON: Decimal = MONETARY_NEAR_ZERO

# =============================================================================
# ENUMS
# =============================================================================


class MatchDocumentType(str, Enum):
    """Type of procurement document."""

    PURCHASE_ORDER = "purchase_order"
    INVOICE = "invoice"
    RECEIPT = "receipt"


class MatchType(str, Enum):
    """How documents were matched."""

    EXACT_PO = "exact_po"  # Matched via PO number linkage
    FUZZY = "fuzzy"  # Matched via vendor+amount+date similarity
    PARTIAL = "partial"  # Only 2 of 3 documents matched


class MatchRiskLevel(str, Enum):
    """Overall risk assessment based on match rates and variances."""

    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


# =============================================================================
# PO COLUMN DETECTION
# =============================================================================

PO_NUMBER_PATTERNS = [
    (r"^po\s*#?$", 1.0, True),
    (r"^po\s*number$", 0.98, True),
    (r"^purchase\s*order\s*#?$", 0.98, True),
    (r"^purchase\s*order\s*number$", 0.95, True),
    (r"^po\s*no\.?$", 0.95, True),
    (r"^order\s*#?$", 0.85, True),
    (r"^order\s*number$", 0.85, True),
    (r"^po\s*id$", 0.90, True),
    (r"po.*num", 0.60, False),
    (r"purchase.*order", 0.55, False),
]

PO_VENDOR_PATTERNS = [
    (r"^vendor$", 0.95, True),
    (r"^vendor\s*name$", 0.98, True),
    (r"^supplier$", 0.95, True),
    (r"^supplier\s*name$", 0.98, True),
    (r"^company$", 0.70, True),
    (r"vendor", 0.55, False),
    (r"supplier", 0.55, False),
]

PO_DESCRIPTION_PATTERNS = [
    (r"^description$", 0.90, True),
    (r"^item\s*description$", 0.95, True),
    (r"^line\s*description$", 0.90, True),
    (r"^item$", 0.75, True),
    (r"^product$", 0.70, True),
    (r"^goods$", 0.70, True),
    (r"description", 0.55, False),
]

PO_QUANTITY_PATTERNS = [
    (r"^quantity$", 0.95, True),
    (r"^qty$", 0.95, True),
    (r"^qty\s*ordered$", 0.98, True),
    (r"^quantity\s*ordered$", 0.98, True),
    (r"^units$", 0.75, True),
    (r"^ordered$", 0.70, True),
    (r"quantity", 0.55, False),
    (r"qty", 0.55, False),
]

PO_UNIT_PRICE_PATTERNS = [
    (r"^unit\s*price$", 0.98, True),
    (r"^price$", 0.85, True),
    (r"^unit\s*cost$", 0.95, True),
    (r"^rate$", 0.70, True),
    (r"unit.*price", 0.60, False),
    (r"price", 0.50, False),
]

PO_TOTAL_AMOUNT_PATTERNS = [
    (r"^total$", 0.85, True),
    (r"^total\s*amount$", 0.98, True),
    (r"^amount$", 0.85, True),
    (r"^line\s*total$", 0.95, True),
    (r"^extended\s*amount$", 0.90, True),
    (r"^po\s*amount$", 0.95, True),
    (r"^order\s*amount$", 0.90, True),
    (r"total", 0.55, False),
    (r"amount", 0.50, False),
]

PO_ORDER_DATE_PATTERNS = [
    (r"^order\s*date$", 0.98, True),
    (r"^po\s*date$", 0.95, True),
    (r"^date\s*ordered$", 0.95, True),
    (r"^date$", 0.75, True),
    (r"^create\s*date$", 0.80, True),
    (r"order.*date", 0.60, False),
    (r"date", 0.40, False),
]

PO_EXPECTED_DELIVERY_PATTERNS = [
    (r"^expected\s*delivery$", 0.98, True),
    (r"^delivery\s*date$", 0.95, True),
    (r"^due\s*date$", 0.85, True),
    (r"^required\s*date$", 0.90, True),
    (r"^need\s*by$", 0.85, True),
    (r"delivery", 0.55, False),
]

PO_APPROVER_PATTERNS = [
    (r"^approver$", 0.95, True),
    (r"^approved\s*by$", 0.98, True),
    (r"^authorized\s*by$", 0.90, True),
    (r"^requestor$", 0.70, True),
    (r"approv", 0.55, False),
]

PO_DEPARTMENT_PATTERNS = [
    (r"^department$", 0.95, True),
    (r"^dept\.?$", 0.90, True),
    (r"^cost\s*center$", 0.85, True),
    (r"^division$", 0.80, True),
    (r"department", 0.55, False),
    (r"dept", 0.50, False),
]


# =============================================================================
# INVOICE COLUMN DETECTION
# =============================================================================

INV_NUMBER_PATTERNS = [
    (r"^invoice\s*#?$", 0.95, True),
    (r"^invoice\s*number$", 0.98, True),
    (r"^invoice\s*no\.?$", 0.95, True),
    (r"^inv\s*#?$", 0.90, True),
    (r"^inv\s*number$", 0.90, True),
    (r"^bill\s*number$", 0.85, True),
    (r"^bill\s*#?$", 0.85, True),
    (r"invoice.*num", 0.60, False),
    (r"inv.*num", 0.55, False),
]

INV_PO_REFERENCE_PATTERNS = [
    (r"^po\s*#?$", 0.90, True),
    (r"^po\s*number$", 0.95, True),
    (r"^po\s*reference$", 0.98, True),
    (r"^po\s*ref\.?$", 0.95, True),
    (r"^purchase\s*order$", 0.90, True),
    (r"^purchase\s*order\s*#?$", 0.90, True),
    (r"^order\s*ref\.?$", 0.85, True),
    (r"po.*ref", 0.60, False),
    (r"purchase.*order", 0.55, False),
]

INV_VENDOR_PATTERNS = PO_VENDOR_PATTERNS  # Reuse
INV_DESCRIPTION_PATTERNS = PO_DESCRIPTION_PATTERNS
INV_QUANTITY_PATTERNS = PO_QUANTITY_PATTERNS
INV_UNIT_PRICE_PATTERNS = PO_UNIT_PRICE_PATTERNS

INV_TOTAL_AMOUNT_PATTERNS = [
    (r"^total$", 0.85, True),
    (r"^total\s*amount$", 0.98, True),
    (r"^amount$", 0.85, True),
    (r"^invoice\s*amount$", 0.95, True),
    (r"^invoice\s*total$", 0.95, True),
    (r"^net\s*amount$", 0.85, True),
    (r"total", 0.55, False),
    (r"amount", 0.50, False),
]

INV_DATE_PATTERNS = [
    (r"^invoice\s*date$", 0.98, True),
    (r"^inv\s*date$", 0.95, True),
    (r"^bill\s*date$", 0.90, True),
    (r"^date$", 0.75, True),
    (r"invoice.*date", 0.60, False),
    (r"date", 0.40, False),
]

INV_DUE_DATE_PATTERNS = [
    (r"^due\s*date$", 0.98, True),
    (r"^payment\s*due$", 0.90, True),
    (r"^pay\s*by$", 0.85, True),
    (r"^due$", 0.80, True),
    (r"due.*date", 0.60, False),
]


# =============================================================================
# RECEIPT COLUMN DETECTION
# =============================================================================

REC_NUMBER_PATTERNS = [
    (r"^receipt\s*#?$", 0.95, True),
    (r"^receipt\s*number$", 0.98, True),
    (r"^grn\s*#?$", 0.90, True),
    (r"^grn\s*number$", 0.95, True),
    (r"^goods\s*received\s*#?$", 0.95, True),
    (r"^receiving\s*#?$", 0.85, True),
    (r"receipt.*num", 0.60, False),
    (r"grn", 0.55, False),
]

REC_PO_REFERENCE_PATTERNS = INV_PO_REFERENCE_PATTERNS  # Reuse

REC_INVOICE_REFERENCE_PATTERNS = [
    (r"^invoice\s*#?$", 0.85, True),
    (r"^invoice\s*number$", 0.90, True),
    (r"^invoice\s*ref\.?$", 0.95, True),
    (r"^inv\s*#?$", 0.85, True),
    (r"^inv\s*ref\.?$", 0.90, True),
    (r"invoice.*ref", 0.60, False),
]

REC_VENDOR_PATTERNS = PO_VENDOR_PATTERNS  # Reuse
REC_DESCRIPTION_PATTERNS = PO_DESCRIPTION_PATTERNS

REC_QUANTITY_RECEIVED_PATTERNS = [
    (r"^quantity\s*received$", 0.98, True),
    (r"^qty\s*received$", 0.98, True),
    (r"^received\s*qty$", 0.95, True),
    (r"^quantity$", 0.80, True),
    (r"^qty$", 0.80, True),
    (r"^received$", 0.70, True),
    (r"quantity.*rec", 0.60, False),
    (r"qty.*rec", 0.55, False),
]

REC_DATE_PATTERNS = [
    (r"^receipt\s*date$", 0.98, True),
    (r"^received\s*date$", 0.95, True),
    (r"^date\s*received$", 0.95, True),
    (r"^grn\s*date$", 0.90, True),
    (r"^date$", 0.75, True),
    (r"receipt.*date", 0.60, False),
    (r"receiv.*date", 0.55, False),
    (r"date", 0.40, False),
]

REC_RECEIVED_BY_PATTERNS = [
    (r"^received\s*by$", 0.98, True),
    (r"^receiver$", 0.90, True),
    (r"^inspector$", 0.85, True),
    (r"^checked\s*by$", 0.85, True),
    (r"received.*by", 0.60, False),
]

REC_CONDITION_PATTERNS = [
    (r"^condition$", 0.95, True),
    (r"^status$", 0.75, True),
    (r"^quality$", 0.80, True),
    (r"^inspection\s*result$", 0.90, True),
    (r"condition", 0.55, False),
]


# =============================================================================
# SHARED COLUMN DETECTOR CONFIGS
# =============================================================================

PO_COLUMN_CONFIGS: list[ColumnFieldConfig] = [
    ColumnFieldConfig(
        "po_number_column",
        PO_NUMBER_PATTERNS,
        required=True,
        missing_note="Required column not detected: po_number",
        priority=10,
    ),
    ColumnFieldConfig(
        "vendor_column",
        PO_VENDOR_PATTERNS,
        required=True,
        missing_note="Required column not detected: vendor",
        priority=15,
    ),
    ColumnFieldConfig(
        "total_amount_column",
        PO_TOTAL_AMOUNT_PATTERNS,
        required=True,
        missing_note="Required column not detected: total_amount",
        priority=20,
    ),
    ColumnFieldConfig("quantity_column", PO_QUANTITY_PATTERNS, priority=25),
    ColumnFieldConfig("unit_price_column", PO_UNIT_PRICE_PATTERNS, priority=30),
    ColumnFieldConfig("order_date_column", PO_ORDER_DATE_PATTERNS, priority=35),
    ColumnFieldConfig("expected_delivery_column", PO_EXPECTED_DELIVERY_PATTERNS, priority=40),
    ColumnFieldConfig("approver_column", PO_APPROVER_PATTERNS, priority=45),
    ColumnFieldConfig("department_column", PO_DEPARTMENT_PATTERNS, priority=50),
    ColumnFieldConfig("description_column", PO_DESCRIPTION_PATTERNS, priority=55),
]

INV_COLUMN_CONFIGS: list[ColumnFieldConfig] = [
    ColumnFieldConfig(
        "invoice_number_column",
        INV_NUMBER_PATTERNS,
        required=True,
        missing_note="Required column not detected: invoice_number",
        priority=10,
    ),
    ColumnFieldConfig("po_reference_column", INV_PO_REFERENCE_PATTERNS, priority=15),
    ColumnFieldConfig(
        "vendor_column",
        INV_VENDOR_PATTERNS,
        required=True,
        missing_note="Required column not detected: vendor",
        priority=20,
    ),
    ColumnFieldConfig(
        "total_amount_column",
        INV_TOTAL_AMOUNT_PATTERNS,
        required=True,
        missing_note="Required column not detected: total_amount",
        priority=25,
    ),
    ColumnFieldConfig("quantity_column", INV_QUANTITY_PATTERNS, priority=30),
    ColumnFieldConfig("unit_price_column", INV_UNIT_PRICE_PATTERNS, priority=35),
    ColumnFieldConfig("invoice_date_column", INV_DATE_PATTERNS, priority=40),
    ColumnFieldConfig("due_date_column", INV_DUE_DATE_PATTERNS, priority=45),
    ColumnFieldConfig("description_column", INV_DESCRIPTION_PATTERNS, priority=50),
]

REC_COLUMN_CONFIGS: list[ColumnFieldConfig] = [
    ColumnFieldConfig("receipt_number_column", REC_NUMBER_PATTERNS, priority=10),
    ColumnFieldConfig("po_reference_column", REC_PO_REFERENCE_PATTERNS, priority=15),
    ColumnFieldConfig("invoice_reference_column", REC_INVOICE_REFERENCE_PATTERNS, priority=20),
    ColumnFieldConfig(
        "vendor_column",
        REC_VENDOR_PATTERNS,
        required=True,
        missing_note="Required column not detected: vendor",
        priority=25,
    ),
    ColumnFieldConfig(
        "quantity_received_column",
        REC_QUANTITY_RECEIVED_PATTERNS,
        required=True,
        missing_note="Required column not detected: quantity_received",
        priority=30,
    ),
    ColumnFieldConfig("receipt_date_column", REC_DATE_PATTERNS, priority=35),
    ColumnFieldConfig("received_by_column", REC_RECEIVED_BY_PATTERNS, priority=40),
    ColumnFieldConfig("condition_column", REC_CONDITION_PATTERNS, priority=45),
    ColumnFieldConfig("description_column", REC_DESCRIPTION_PATTERNS, priority=50),
]


# =============================================================================
# CONFIGURATION
# =============================================================================


# Rules no setting changes, named so the matching and the
# methodology record read the same value. All are Paciolus conventions. Changing one changes the
# methodology version.
VARIANCE_HIGH_SHARE = 0.10  # amount, quantity and price differences: HIGH above
VARIANCE_MEDIUM_SHARE = 0.05  # and MEDIUM above
OVERBILLED_HIGH_SHARE = 0.05  # billed above received: HIGH above, else MEDIUM
UNDERBILLED_MEDIUM_SHARE = 0.10  # billed below received: MEDIUM above, else LOW
DATE_HIGH_DAYS = 60
DATE_MEDIUM_DAYS = 30
INVOICE_VENDOR_WEIGHT = 0.40
INVOICE_AMOUNT_WEIGHT = 0.30
INVOICE_DATE_WEIGHT = 0.30
RECEIPT_VENDOR_WEIGHT = 0.50
RECEIPT_QUANTITY_WEIGHT = 0.50
NO_DATE_SCORE = 0.5
PARTIAL_MATCH_WEIGHT = 0.5
LOW_RISK_MATCH_RATE = 0.90
MEDIUM_RISK_MATCH_RATE = 0.70
MEDIUM_RISK_MAX_VARIANCES = 5


@dataclass
class ThreeWayMatchConfig:
    """Configurable thresholds for three-way matching."""

    amount_tolerance: float = 0.01  # Dollar tolerance for amount matching
    quantity_tolerance: float = 0.0  # Quantity tolerance (0 = exact match)
    date_window_days: int = 30  # Receipt within N days of PO delivery date
    fuzzy_vendor_threshold: float = 0.85  # SequenceMatcher ratio for vendor names
    enable_fuzzy_matching: bool = True  # Enable vendor+amount+date fallback
    price_variance_threshold: float = 0.05  # 5% price variance tolerance
    fuzzy_composite_threshold: float = 0.70  # Min composite score for fuzzy match

    def to_dict(self) -> dict:
        return {
            "amount_tolerance": self.amount_tolerance,
            "quantity_tolerance": self.quantity_tolerance,
            "date_window_days": self.date_window_days,
            "fuzzy_vendor_threshold": self.fuzzy_vendor_threshold,
            "enable_fuzzy_matching": self.enable_fuzzy_matching,
            "price_variance_threshold": self.price_variance_threshold,
            "fuzzy_composite_threshold": self.fuzzy_composite_threshold,
        }


# =============================================================================
# DATA MODELS
# =============================================================================


@dataclass
class PurchaseOrder:
    """A single purchase order line."""

    po_number: Optional[str] = None
    vendor: str = ""
    description: str = ""
    quantity: float = 0.0
    unit_price: Decimal = Decimal("0")
    total_amount: Decimal = Decimal("0")
    order_date: Optional[str] = None
    expected_delivery: Optional[str] = None
    approver: Optional[str] = None
    department: Optional[str] = None
    row_number: int = 0

    def __post_init__(self) -> None:
        if isinstance(self.unit_price, (int, float)):
            self.unit_price = Decimal(str(self.unit_price))
        if isinstance(self.total_amount, (int, float)):
            self.total_amount = Decimal(str(self.total_amount))

    def to_dict(self) -> dict:
        return {
            "po_number": self.po_number,
            "vendor": self.vendor,
            "description": self.description,
            "quantity": self.quantity,
            # Decimals, not float(); the API sends them as exact numbers.
            "unit_price": self.unit_price,  # a unit price is not rounded to cents
            "total_amount": quantize_monetary(self.total_amount),
            "order_date": self.order_date,
            "expected_delivery": self.expected_delivery,
            "approver": self.approver,
            "department": self.department,
            "row_number": self.row_number,
        }


@dataclass
class Invoice:
    """A single invoice line."""

    invoice_number: Optional[str] = None
    po_reference: Optional[str] = None
    vendor: str = ""
    description: str = ""
    quantity: float = 0.0
    unit_price: Decimal = Decimal("0")
    total_amount: Decimal = Decimal("0")
    invoice_date: Optional[str] = None
    due_date: Optional[str] = None
    row_number: int = 0

    def __post_init__(self) -> None:
        if isinstance(self.unit_price, (int, float)):
            self.unit_price = Decimal(str(self.unit_price))
        if isinstance(self.total_amount, (int, float)):
            self.total_amount = Decimal(str(self.total_amount))

    def to_dict(self) -> dict:
        return {
            "invoice_number": self.invoice_number,
            "po_reference": self.po_reference,
            "vendor": self.vendor,
            "description": self.description,
            "quantity": self.quantity,
            # Decimals, not float(); the API sends them as exact numbers.
            "unit_price": self.unit_price,
            "total_amount": quantize_monetary(self.total_amount),
            "invoice_date": self.invoice_date,
            "due_date": self.due_date,
            "row_number": self.row_number,
        }


@dataclass
class Receipt:
    """A single receipt/goods received note line."""

    receipt_number: Optional[str] = None
    po_reference: Optional[str] = None
    invoice_reference: Optional[str] = None
    vendor: str = ""
    description: str = ""
    quantity_received: float = 0.0
    receipt_date: Optional[str] = None
    received_by: Optional[str] = None
    condition: Optional[str] = None
    row_number: int = 0

    def to_dict(self) -> dict:
        return {
            "receipt_number": self.receipt_number,
            "po_reference": self.po_reference,
            "invoice_reference": self.invoice_reference,
            "vendor": self.vendor,
            "description": self.description,
            "quantity_received": self.quantity_received,
            "receipt_date": self.receipt_date,
            "received_by": self.received_by,
            "condition": self.condition,
            "row_number": self.row_number,
        }


# =============================================================================
# COLUMN DETECTION RESULTS
# =============================================================================


@dataclass
class POColumnDetectionResult:
    """Column detection result for purchase order files."""

    po_number_column: Optional[str] = None
    vendor_column: Optional[str] = None
    description_column: Optional[str] = None
    quantity_column: Optional[str] = None
    unit_price_column: Optional[str] = None
    total_amount_column: Optional[str] = None
    order_date_column: Optional[str] = None
    expected_delivery_column: Optional[str] = None
    approver_column: Optional[str] = None
    department_column: Optional[str] = None
    overall_confidence: float = 0.0
    all_columns: list[str] = field(default_factory=list)
    detection_notes: list[str] = field(default_factory=list)

    @property
    def requires_mapping(self) -> bool:
        return self.overall_confidence < 0.70

    def to_dict(self) -> dict:
        return {
            "po_number_column": self.po_number_column,
            "vendor_column": self.vendor_column,
            "description_column": self.description_column,
            "quantity_column": self.quantity_column,
            "unit_price_column": self.unit_price_column,
            "total_amount_column": self.total_amount_column,
            "order_date_column": self.order_date_column,
            "expected_delivery_column": self.expected_delivery_column,
            "approver_column": self.approver_column,
            "department_column": self.department_column,
            "overall_confidence": round(self.overall_confidence, 4),
            "all_columns": self.all_columns,
            "detection_notes": self.detection_notes,
            "requires_mapping": self.requires_mapping,
        }


@dataclass
class InvoiceColumnDetectionResult:
    """Column detection result for invoice files."""

    invoice_number_column: Optional[str] = None
    po_reference_column: Optional[str] = None
    vendor_column: Optional[str] = None
    description_column: Optional[str] = None
    quantity_column: Optional[str] = None
    unit_price_column: Optional[str] = None
    total_amount_column: Optional[str] = None
    invoice_date_column: Optional[str] = None
    due_date_column: Optional[str] = None
    overall_confidence: float = 0.0
    all_columns: list[str] = field(default_factory=list)
    detection_notes: list[str] = field(default_factory=list)

    @property
    def requires_mapping(self) -> bool:
        return self.overall_confidence < 0.70

    def to_dict(self) -> dict:
        return {
            "invoice_number_column": self.invoice_number_column,
            "po_reference_column": self.po_reference_column,
            "vendor_column": self.vendor_column,
            "description_column": self.description_column,
            "quantity_column": self.quantity_column,
            "unit_price_column": self.unit_price_column,
            "total_amount_column": self.total_amount_column,
            "invoice_date_column": self.invoice_date_column,
            "due_date_column": self.due_date_column,
            "overall_confidence": round(self.overall_confidence, 4),
            "all_columns": self.all_columns,
            "detection_notes": self.detection_notes,
            "requires_mapping": self.requires_mapping,
        }


@dataclass
class ReceiptColumnDetectionResult:
    """Column detection result for receipt/GRN files."""

    receipt_number_column: Optional[str] = None
    po_reference_column: Optional[str] = None
    invoice_reference_column: Optional[str] = None
    vendor_column: Optional[str] = None
    description_column: Optional[str] = None
    quantity_received_column: Optional[str] = None
    receipt_date_column: Optional[str] = None
    received_by_column: Optional[str] = None
    condition_column: Optional[str] = None
    overall_confidence: float = 0.0
    all_columns: list[str] = field(default_factory=list)
    detection_notes: list[str] = field(default_factory=list)

    @property
    def requires_mapping(self) -> bool:
        return self.overall_confidence < 0.70

    def to_dict(self) -> dict:
        return {
            "receipt_number_column": self.receipt_number_column,
            "po_reference_column": self.po_reference_column,
            "invoice_reference_column": self.invoice_reference_column,
            "vendor_column": self.vendor_column,
            "description_column": self.description_column,
            "quantity_received_column": self.quantity_received_column,
            "receipt_date_column": self.receipt_date_column,
            "received_by_column": self.received_by_column,
            "condition_column": self.condition_column,
            "overall_confidence": round(self.overall_confidence, 4),
            "all_columns": self.all_columns,
            "detection_notes": self.detection_notes,
            "requires_mapping": self.requires_mapping,
        }


# =============================================================================
# COLUMN DETECTION FUNCTIONS
# =============================================================================


def detect_po_columns(column_names: list[str]) -> POColumnDetectionResult:
    """Detect PO column types using shared column detector."""
    result = POColumnDetectionResult(all_columns=list(column_names))
    if not column_names:
        return result

    det = detect_columns(column_names, PO_COLUMN_CONFIGS)
    result.all_columns = det.all_columns

    for cfg in PO_COLUMN_CONFIGS:
        col = det.get_column(cfg.field_name)
        if col:
            setattr(result, cfg.field_name, col)

    # Confidence: min of required columns (po_number, vendor, total_amount)
    required_fields = ["po_number_column", "vendor_column", "total_amount_column"]
    confidences = [det.get_confidence(f) if det.get_column(f) else 0.0 for f in required_fields]
    result.overall_confidence = min(confidences) if confidences else 0.0
    result.detection_notes = list(det.detection_notes)
    return result


def detect_invoice_columns(column_names: list[str]) -> InvoiceColumnDetectionResult:
    """Detect invoice column types using shared column detector."""
    result = InvoiceColumnDetectionResult(all_columns=list(column_names))
    if not column_names:
        return result

    det = detect_columns(column_names, INV_COLUMN_CONFIGS)
    result.all_columns = det.all_columns

    for cfg in INV_COLUMN_CONFIGS:
        col = det.get_column(cfg.field_name)
        if col:
            setattr(result, cfg.field_name, col)

    # Confidence: min of required columns (invoice_number, vendor, total_amount)
    required_fields = ["invoice_number_column", "vendor_column", "total_amount_column"]
    confidences = [det.get_confidence(f) if det.get_column(f) else 0.0 for f in required_fields]
    result.overall_confidence = min(confidences) if confidences else 0.0
    result.detection_notes = list(det.detection_notes)
    return result


def detect_receipt_columns(column_names: list[str]) -> ReceiptColumnDetectionResult:
    """Detect receipt/GRN column types using shared column detector."""
    result = ReceiptColumnDetectionResult(all_columns=list(column_names))
    if not column_names:
        return result

    det = detect_columns(column_names, REC_COLUMN_CONFIGS)
    result.all_columns = det.all_columns

    for cfg in REC_COLUMN_CONFIGS:
        col = det.get_column(cfg.field_name)
        if col:
            setattr(result, cfg.field_name, col)

    # Confidence: min of required columns (vendor, quantity_received)
    required_fields = ["vendor_column", "quantity_received_column"]
    confidences = [det.get_confidence(f) if det.get_column(f) else 0.0 for f in required_fields]
    result.overall_confidence = min(confidences) if confidences else 0.0
    result.detection_notes = list(det.detection_notes)
    return result


# =============================================================================
# MANUAL COLUMN MAPPING
# =============================================================================

# Fields whose absence leaves the detection below the confidence floor; used
# to decide whether a manual mapping fully replaces auto-detection.
_REQUIRED_COLUMN_FIELDS: dict[type, tuple[str, ...]] = {
    POColumnDetectionResult: ("po_number_column", "vendor_column", "total_amount_column"),
    InvoiceColumnDetectionResult: ("invoice_number_column", "vendor_column", "total_amount_column"),
    ReceiptColumnDetectionResult: ("vendor_column", "quantity_received_column"),
}

ColumnDetectionT = TypeVar(
    "ColumnDetectionT", POColumnDetectionResult, InvoiceColumnDetectionResult, ReceiptColumnDetectionResult
)


class ColumnMappingError(ValueError):
    """A manual column mapping names an unknown field or a column not in the file."""


def mappable_column_fields(detection_cls: type) -> tuple[str, ...]:
    """The ``*_column`` fields a manual mapping may set for one document type."""
    from dataclasses import fields as dc_fields

    return tuple(f.name for f in dc_fields(detection_cls) if f.name.endswith("_column"))


def validate_column_mapping_keys(mapping: dict[str, Any], detection_cls: type, label: str) -> None:
    """Reject keys that are not column fields of ``detection_cls`` (no file needed)."""
    allowed = mappable_column_fields(detection_cls)
    unknown = sorted(k for k in mapping if k not in allowed)
    if unknown:
        raise ColumnMappingError(
            f"{label} column mapping has unknown field(s): {', '.join(unknown)}. Allowed fields: {', '.join(allowed)}."
        )
    not_text = sorted(k for k, v in mapping.items() if not isinstance(v, str) or not v.strip())
    if not_text:
        raise ColumnMappingError(f"{label} column mapping must name a column for: {', '.join(not_text)}.")


def apply_column_mapping(
    detection: ColumnDetectionT, mapping: Optional[dict[str, Any]], label: str
) -> ColumnDetectionT:
    """Apply a manual column mapping on top of auto-detection.

    Every mapped column must exist in the uploaded file (otherwise the mapping
    is refused rather than silently producing empty fields). Confidence is set
    to 1.0 only when every required field was mapped by hand; otherwise the
    auto-detection confidence stands. A note records the mapping.
    """
    if not mapping:
        return detection
    validate_column_mapping_keys(mapping, type(detection), label)
    missing = sorted({v for v in mapping.values() if v not in detection.all_columns})
    if missing:
        raise ColumnMappingError(
            f"{label} column mapping names column(s) not in the file: {', '.join(repr(m) for m in missing)}."
        )
    for key, column in mapping.items():
        setattr(detection, key, column)
    required = _REQUIRED_COLUMN_FIELDS.get(type(detection), ())
    if required and all(f in mapping for f in required):
        detection.overall_confidence = 1.0
    described = ", ".join(f"{k} = '{v}'" for k, v in sorted(mapping.items()))
    detection.detection_notes.append(f"Manual column mapping applied: {described}.")
    return detection


# =============================================================================
# PARSING
# =============================================================================


def parse_purchase_orders(
    rows: list[dict],
    detection: POColumnDetectionResult,
) -> list[PurchaseOrder]:
    """Parse raw rows into PurchaseOrder objects."""
    orders: list[PurchaseOrder] = []
    for idx, row in enumerate(rows):
        po = PurchaseOrder(row_number=idx + 1)
        if detection.po_number_column:
            po.po_number = safe_str(row.get(detection.po_number_column))
        if detection.vendor_column:
            po.vendor = safe_str(row.get(detection.vendor_column)) or ""
        if detection.description_column:
            po.description = safe_str(row.get(detection.description_column)) or ""
        if detection.quantity_column:
            po.quantity = safe_float(row.get(detection.quantity_column))
        if detection.unit_price_column:
            po.unit_price = safe_decimal(row.get(detection.unit_price_column))
        if detection.total_amount_column:
            po.total_amount = safe_decimal(row.get(detection.total_amount_column))
        if detection.order_date_column:
            po.order_date = safe_str(row.get(detection.order_date_column))
        if detection.expected_delivery_column:
            po.expected_delivery = safe_str(row.get(detection.expected_delivery_column))
        if detection.approver_column:
            po.approver = safe_str(row.get(detection.approver_column))
        if detection.department_column:
            po.department = safe_str(row.get(detection.department_column))
        orders.append(po)
    return orders


def parse_invoices(
    rows: list[dict],
    detection: InvoiceColumnDetectionResult,
) -> list[Invoice]:
    """Parse raw rows into Invoice objects."""
    invoices: list[Invoice] = []
    for idx, row in enumerate(rows):
        inv = Invoice(row_number=idx + 1)
        if detection.invoice_number_column:
            inv.invoice_number = safe_str(row.get(detection.invoice_number_column))
        if detection.po_reference_column:
            inv.po_reference = safe_str(row.get(detection.po_reference_column))
        if detection.vendor_column:
            inv.vendor = safe_str(row.get(detection.vendor_column)) or ""
        if detection.description_column:
            inv.description = safe_str(row.get(detection.description_column)) or ""
        if detection.quantity_column:
            inv.quantity = safe_float(row.get(detection.quantity_column))
        if detection.unit_price_column:
            inv.unit_price = safe_decimal(row.get(detection.unit_price_column))
        if detection.total_amount_column:
            inv.total_amount = safe_decimal(row.get(detection.total_amount_column))
        if detection.invoice_date_column:
            inv.invoice_date = safe_str(row.get(detection.invoice_date_column))
        if detection.due_date_column:
            inv.due_date = safe_str(row.get(detection.due_date_column))
        invoices.append(inv)
    return invoices


def parse_receipts(
    rows: list[dict],
    detection: ReceiptColumnDetectionResult,
) -> list[Receipt]:
    """Parse raw rows into Receipt objects."""
    receipts: list[Receipt] = []
    for idx, row in enumerate(rows):
        rec = Receipt(row_number=idx + 1)
        if detection.receipt_number_column:
            rec.receipt_number = safe_str(row.get(detection.receipt_number_column))
        if detection.po_reference_column:
            rec.po_reference = safe_str(row.get(detection.po_reference_column))
        if detection.invoice_reference_column:
            rec.invoice_reference = safe_str(row.get(detection.invoice_reference_column))
        if detection.vendor_column:
            rec.vendor = safe_str(row.get(detection.vendor_column)) or ""
        if detection.description_column:
            rec.description = safe_str(row.get(detection.description_column)) or ""
        if detection.quantity_received_column:
            rec.quantity_received = safe_float(row.get(detection.quantity_received_column))
        if detection.receipt_date_column:
            rec.receipt_date = safe_str(row.get(detection.receipt_date_column))
        if detection.received_by_column:
            rec.received_by = safe_str(row.get(detection.received_by_column))
        if detection.condition_column:
            rec.condition = safe_str(row.get(detection.condition_column))
        receipts.append(rec)
    return receipts


# =============================================================================
# DATA QUALITY
# =============================================================================


@dataclass
class ThreeWayMatchDataQuality:
    """Per-file and aggregate data quality assessment."""

    po_count: int = 0
    invoice_count: int = 0
    receipt_count: int = 0
    po_vendor_fill_rate: float = 0.0
    po_amount_fill_rate: float = 0.0
    po_number_fill_rate: float = 0.0
    invoice_vendor_fill_rate: float = 0.0
    invoice_amount_fill_rate: float = 0.0
    invoice_number_fill_rate: float = 0.0
    invoice_po_ref_fill_rate: float = 0.0
    receipt_vendor_fill_rate: float = 0.0
    receipt_qty_fill_rate: float = 0.0
    receipt_po_ref_fill_rate: float = 0.0
    overall_quality_score: float = 0.0
    detected_issues: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "po_count": self.po_count,
            "invoice_count": self.invoice_count,
            "receipt_count": self.receipt_count,
            "po_vendor_fill_rate": round(self.po_vendor_fill_rate, 4),
            "po_amount_fill_rate": round(self.po_amount_fill_rate, 4),
            "po_number_fill_rate": round(self.po_number_fill_rate, 4),
            "invoice_vendor_fill_rate": round(self.invoice_vendor_fill_rate, 4),
            "invoice_amount_fill_rate": round(self.invoice_amount_fill_rate, 4),
            "invoice_number_fill_rate": round(self.invoice_number_fill_rate, 4),
            "invoice_po_ref_fill_rate": round(self.invoice_po_ref_fill_rate, 4),
            "receipt_vendor_fill_rate": round(self.receipt_vendor_fill_rate, 4),
            "receipt_qty_fill_rate": round(self.receipt_qty_fill_rate, 4),
            "receipt_po_ref_fill_rate": round(self.receipt_po_ref_fill_rate, 4),
            "overall_quality_score": round(self.overall_quality_score, 4),
            "detected_issues": self.detected_issues,
        }


def _fill_rate(items: list, accessor: Any) -> float:
    """Calculate fill rate for a field across items."""
    if not items:
        return 0.0
    filled = sum(1 for item in items if accessor(item))
    return filled / len(items)


def assess_three_way_data_quality(
    pos: list[PurchaseOrder],
    invoices: list[Invoice],
    receipts: list[Receipt],
) -> ThreeWayMatchDataQuality:
    """Assess data quality across all three document sets."""
    dq = ThreeWayMatchDataQuality(
        po_count=len(pos),
        invoice_count=len(invoices),
        receipt_count=len(receipts),
    )

    # PO fill rates
    dq.po_vendor_fill_rate = _fill_rate(pos, lambda p: p.vendor)
    dq.po_amount_fill_rate = _fill_rate(pos, lambda p: p.total_amount != 0)
    dq.po_number_fill_rate = _fill_rate(pos, lambda p: p.po_number)

    # Invoice fill rates
    dq.invoice_vendor_fill_rate = _fill_rate(invoices, lambda i: i.vendor)
    dq.invoice_amount_fill_rate = _fill_rate(invoices, lambda i: i.total_amount != 0)
    dq.invoice_number_fill_rate = _fill_rate(invoices, lambda i: i.invoice_number)
    dq.invoice_po_ref_fill_rate = _fill_rate(invoices, lambda i: i.po_reference)

    # Receipt fill rates
    dq.receipt_vendor_fill_rate = _fill_rate(receipts, lambda r: r.vendor)
    dq.receipt_qty_fill_rate = _fill_rate(receipts, lambda r: r.quantity_received != 0)
    dq.receipt_po_ref_fill_rate = _fill_rate(receipts, lambda r: r.po_reference)

    # Quality issues
    if dq.po_number_fill_rate < 0.80:
        dq.detected_issues.append("Low PO number fill rate — matching will rely on fuzzy methods")
    if dq.invoice_po_ref_fill_rate < 0.50:
        dq.detected_issues.append("Low PO reference on invoices — linking to POs may be incomplete")
    if dq.receipt_po_ref_fill_rate < 0.50:
        dq.detected_issues.append("Low PO reference on receipts — linking to POs may be incomplete")

    # Overall score: weighted average of key fill rates
    weights = [
        (dq.po_number_fill_rate, 0.20),
        (dq.po_vendor_fill_rate, 0.10),
        (dq.po_amount_fill_rate, 0.10),
        (dq.invoice_number_fill_rate, 0.15),
        (dq.invoice_vendor_fill_rate, 0.10),
        (dq.invoice_amount_fill_rate, 0.10),
        (dq.invoice_po_ref_fill_rate, 0.10),
        (dq.receipt_vendor_fill_rate, 0.05),
        (dq.receipt_qty_fill_rate, 0.05),
        (dq.receipt_po_ref_fill_rate, 0.05),
    ]
    dq.overall_quality_score = sum(rate * w for rate, w in weights)

    return dq


# =============================================================================
# MATCHING ALGORITHM
# =============================================================================


@dataclass
class MatchVariance:
    """A variance detected between matched documents."""

    field: str  # quantity, billed_quantity, amount, price, date
    po_value: Optional[float] = None
    invoice_value: Optional[float] = None
    receipt_value: Optional[float] = None
    variance_amount: float = 0.0
    variance_pct: float = 0.0
    severity: str = "low"  # high, medium, low
    # The matched documents the variance is between.
    vendor: Optional[str] = None
    po_number: Optional[str] = None
    invoice_number: Optional[str] = None

    def to_dict(self) -> dict:
        return {
            "field": self.field,
            "vendor": self.vendor,
            "po_number": self.po_number,
            "invoice_number": self.invoice_number,
            "po_value": self.po_value,
            "invoice_value": self.invoice_value,
            "receipt_value": self.receipt_value,
            "variance_amount": round(self.variance_amount, 2),
            "variance_pct": round(self.variance_pct, 4),
            "severity": self.severity,
        }


@dataclass
class ThreeWayMatch:
    """A matched set of documents (any can be None for partial matches)."""

    po: Optional[PurchaseOrder] = None
    invoice: Optional[Invoice] = None
    receipt: Optional[Receipt] = None
    match_type: str = "exact_po"  # exact_po, fuzzy, partial
    match_confidence: float = 0.0
    variances: list[MatchVariance] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "po": self.po.to_dict() if self.po else None,
            "invoice": self.invoice.to_dict() if self.invoice else None,
            "receipt": self.receipt.to_dict() if self.receipt else None,
            "match_type": self.match_type,
            "match_confidence": round(self.match_confidence, 4),
            "variances": [v.to_dict() for v in self.variances],
        }


@dataclass
class UnmatchedDocument:
    """A document that could not be matched."""

    document: dict = field(default_factory=dict)
    document_type: str = ""  # purchase_order, invoice, receipt
    reason: str = ""

    def to_dict(self) -> dict:
        return {
            "document": self.document,
            "document_type": self.document_type,
            "reason": self.reason,
        }


@dataclass
class ThreeWayMatchSummary:
    """Summary statistics for the matching results.

    Match-rate denominator policy:
        ``full_match_rate`` and ``partial_match_rate`` divide by the largest
        of the PO / Invoice / Receipt populations, counting invoices or
        receipts combined against one PO line as one.  This is emitted as
        ``match_rate_denominator_basis`` so downstream consumers (memos,
        PDFs, dashboard) can disclose the basis to the practitioner.
    """

    total_pos: int = 0
    total_invoices: int = 0
    total_receipts: int = 0
    full_match_count: int = 0
    partial_match_count: int = 0
    full_match_rate: float = 0.0
    partial_match_rate: float = 0.0
    total_po_amount: Decimal = Decimal("0")
    total_invoice_amount: Decimal = Decimal("0")
    total_receipt_amount: Optional[Decimal] = None  # None: a receipt file carries quantities, not amounts
    net_variance: Decimal = Decimal("0")
    material_variances_count: int = 0
    risk_assessment: str = "low"  # low, medium, high
    # Documented denominator basis — declared explicitly so consumers do not
    # have to infer it from the raw counts.  Value is the integer denominator
    # that was actually used, and ``match_rate_denominator_source`` names the
    # population it was drawn from.
    match_rate_denominator: int = 1
    match_rate_denominator_source: str = "max(pos, invoices, receipts)"

    def to_dict(self) -> dict:
        return {
            "total_pos": self.total_pos,
            "total_invoices": self.total_invoices,
            "total_receipts": self.total_receipts,
            "full_match_count": self.full_match_count,
            "partial_match_count": self.partial_match_count,
            "full_match_rate": round(self.full_match_rate, 4),
            "partial_match_rate": round(self.partial_match_rate, 4),
            # Half-up cents (round() on a Decimal is half-even).
            "total_po_amount": quantize_monetary(self.total_po_amount),
            "total_invoice_amount": quantize_monetary(self.total_invoice_amount),
            "total_receipt_amount": (
                None if self.total_receipt_amount is None else quantize_monetary(self.total_receipt_amount)
            ),
            "net_variance": quantize_monetary(self.net_variance),
            "material_variances_count": self.material_variances_count,
            "risk_assessment": self.risk_assessment,
            "match_rate_denominator": self.match_rate_denominator,
            "match_rate_denominator_source": self.match_rate_denominator_source,
        }


@dataclass
class ThreeWayMatchResult:
    """Complete three-way match results."""

    full_matches: list[ThreeWayMatch] = field(default_factory=list)
    partial_matches: list[ThreeWayMatch] = field(default_factory=list)
    unmatched_pos: list[UnmatchedDocument] = field(default_factory=list)
    unmatched_invoices: list[UnmatchedDocument] = field(default_factory=list)
    unmatched_receipts: list[UnmatchedDocument] = field(default_factory=list)
    summary: ThreeWayMatchSummary = field(default_factory=ThreeWayMatchSummary)
    variances: list[MatchVariance] = field(default_factory=list)
    data_quality: ThreeWayMatchDataQuality = field(default_factory=ThreeWayMatchDataQuality)
    column_detection: dict = field(default_factory=dict)
    config: ThreeWayMatchConfig = field(default_factory=ThreeWayMatchConfig)
    methodology: Optional[MethodologyRecord] = None  # What this run applied

    def to_dict(self) -> dict:
        return {
            "full_matches": [m.to_dict() for m in self.full_matches],
            "partial_matches": [m.to_dict() for m in self.partial_matches],
            "unmatched_pos": [u.to_dict() for u in self.unmatched_pos],
            "unmatched_invoices": [u.to_dict() for u in self.unmatched_invoices],
            "unmatched_receipts": [u.to_dict() for u in self.unmatched_receipts],
            "summary": self.summary.to_dict(),
            "variances": [v.to_dict() for v in self.variances],
            "data_quality": self.data_quality.to_dict(),
            "column_detection": self.column_detection,
            "config": self.config.to_dict(),
            **({"methodology": self.methodology.to_dict()} if self.methodology is not None else {}),
        }


# =============================================================================
# VARIANCE ANALYSIS
# =============================================================================


def _compute_variances(
    po: Optional[PurchaseOrder],
    invoice: Optional[Invoice],
    receipt: Optional[Receipt],
    config: ThreeWayMatchConfig,
) -> list[MatchVariance]:
    """Compute variances between matched documents."""
    variances: list[MatchVariance] = []

    # Amount variance: PO total vs Invoice total
    # Decimal-first arithmetic throughout; float conversion happens only at
    # MatchVariance boundaries.  Denominator guard uses MONETARY_EPSILON
    # (0.005 = half a cent) — a monetary floor, not the amount_tolerance
    # decision threshold.
    if po and invoice:
        po_amt = po.total_amount
        inv_amt = invoice.total_amount
        if po_amt != 0 or inv_amt != 0:
            diff = abs(po_amt - inv_amt)
            if abs(po_amt) > MONETARY_EPSILON:
                pct = float(diff / abs(po_amt))
            else:
                pct = 1.0  # near-zero base, cap variance percentage
            if float(diff) > config.amount_tolerance:
                sev = "high" if pct > VARIANCE_HIGH_SHARE else ("medium" if pct > VARIANCE_MEDIUM_SHARE else "low")
                variances.append(
                    MatchVariance(
                        field="amount",
                        po_value=float(po_amt),
                        invoice_value=float(inv_amt),
                        variance_amount=float(diff),
                        variance_pct=pct,
                        severity=sev,
                    )
                )

    # Quantity variance: PO qty vs Receipt qty
    # Quantities are floats (counts, not currency).  Use a small count-space
    # epsilon to avoid divide-by-zero while keeping quantity_tolerance as the
    # decision threshold only.
    _QUANTITY_EPSILON = 1e-6
    if po and receipt:
        po_qty = po.quantity
        rec_qty = receipt.quantity_received
        if po_qty != 0 or rec_qty != 0:
            diff_qty = abs(po_qty - rec_qty)
            if abs(po_qty) > _QUANTITY_EPSILON:
                pct = diff_qty / abs(po_qty)
            else:
                pct = 1.0  # near-zero base, cap variance percentage
            if diff_qty > config.quantity_tolerance:
                sev = "high" if pct > VARIANCE_HIGH_SHARE else ("medium" if pct > VARIANCE_MEDIUM_SHARE else "low")
                variances.append(
                    MatchVariance(
                        field="quantity",
                        po_value=po_qty,
                        receipt_value=rec_qty,
                        variance_amount=diff_qty,
                        variance_pct=pct,
                        severity=sev,
                    )
                )

    # Billed quantity — invoice qty vs received qty. This is the control a three-way match exists for (do
    # not pay for goods not received). Without it an invoice billing 100 units against a receipt of 60 would
    # match cleanly whenever the PO also said 100.
    if invoice and receipt and invoice.quantity != 0:
        inv_qty = invoice.quantity
        rec_qty = receipt.quantity_received
        diff_qty = abs(inv_qty - rec_qty)
        if diff_qty > config.quantity_tolerance:
            pct = diff_qty / abs(inv_qty)
            # Billing more than was received is the payment risk; billing less
            # (a partial invoice) is still a difference but a lower one.
            if inv_qty > rec_qty:
                sev = "high" if pct > OVERBILLED_HIGH_SHARE else "medium"
            else:
                sev = "medium" if pct > UNDERBILLED_MEDIUM_SHARE else "low"
            variances.append(
                MatchVariance(
                    field="billed_quantity",
                    invoice_value=inv_qty,
                    receipt_value=rec_qty,
                    variance_amount=diff_qty,
                    variance_pct=pct,
                    severity=sev,
                )
            )

    # Price variance: PO unit_price vs Invoice unit_price
    # The denominator guard is MONETARY_EPSILON (half a cent).  The decision
    # threshold remains ``price_variance_threshold`` (default 5%).
    # Using it as the guard too would treat any unit_price < 5¢ as zero and
    # produce a spurious 100% variance flag.
    if po and invoice and po.unit_price > 0 and invoice.unit_price > 0:
        price_diff = abs(po.unit_price - invoice.unit_price)
        if abs(po.unit_price) > MONETARY_EPSILON:
            pct = float(price_diff / abs(po.unit_price))
        else:
            pct = 1.0  # near-zero base, cap variance percentage
        if pct > config.price_variance_threshold:
            sev = "high" if pct > VARIANCE_HIGH_SHARE else ("medium" if pct > VARIANCE_MEDIUM_SHARE else "low")
            variances.append(
                MatchVariance(
                    field="price",
                    po_value=float(po.unit_price),
                    invoice_value=float(invoice.unit_price),
                    variance_amount=float(price_diff),
                    variance_pct=pct,
                    severity=sev,
                )
            )

    # Date variance: receipt_date vs PO expected_delivery
    if po and receipt and po.expected_delivery and receipt.receipt_date:
        po_date = parse_date(po.expected_delivery)
        rec_date = parse_date(receipt.receipt_date)
        if po_date and rec_date:
            days_diff = abs((rec_date - po_date).days)
            if days_diff > config.date_window_days:
                sev = "high" if days_diff > DATE_HIGH_DAYS else ("medium" if days_diff > DATE_MEDIUM_DAYS else "low")
                variances.append(
                    MatchVariance(
                        field="date",
                        po_value=float(days_diff),
                        variance_amount=float(days_diff),
                        variance_pct=0.0,
                        severity=sev,
                    )
                )

    for v in variances:
        v.vendor = next((d.vendor for d in (po, invoice, receipt) if d and d.vendor), None)
        v.po_number = (
            (po.po_number if po else None)
            or (invoice.po_reference if invoice else None)
            or (receipt.po_reference if receipt else None)
        )
        v.invoice_number = invoice.invoice_number if invoice else None
    return variances


# =============================================================================
# MATCHING CORE
# =============================================================================


def _vendor_similarity_at_least(a: str, b: str, threshold: float) -> Optional[float]:
    """SequenceMatcher ratio of two vendor names when it clears ``threshold``, else None."""
    if not a or not b:
        return 0.0 if threshold <= 0 else None
    return similarity_at_least(a.lower().strip(), b.lower().strip(), threshold)


def _norm_desc(text: str) -> str:
    return " ".join(text.lower().split())


def _line_distance(po: PurchaseOrder, doc: Invoice | Receipt) -> tuple[int, float, float]:
    """Sort key: how unlike ``po`` the invoice/receipt line is (lower = closer).

    Description agreement dominates, then quantity, then unit price; the
    first available line wins ties, which keeps single-line POs unchanged.
    """
    po_desc, doc_desc = _norm_desc(po.description), _norm_desc(doc.description)
    desc_rank = 0 if po_desc and po_desc == doc_desc else (1 if not po_desc or not doc_desc else 2)
    doc_qty = doc.quantity if isinstance(doc, Invoice) else doc.quantity_received
    qty_gap = abs(po.quantity - doc_qty)
    price_gap = float(abs(po.unit_price - doc.unit_price)) if isinstance(doc, Invoice) else 0.0
    return desc_rank, qty_gap, price_gap


def _same_line_documents(po: PurchaseOrder, po_lines: list[PurchaseOrder], open_docs: list[Any]) -> list[Any]:
    """Receipts or invoices that are deliveries or billings against this PO line.

    Every one on a single-line PO; on a multi-line PO, those whose
    description is this line's. When the lines have no description, or two
    lines share one, they cannot be told apart, so nothing is combined.
    """
    if len(po_lines) == 1:
        return list(open_docs)
    desc = _norm_desc(po.description)
    if not desc or sum(_norm_desc(line.description) == desc for line in po_lines) > 1:
        return []
    return [doc for doc in open_docs if _norm_desc(doc.description) == desc]


def _billings_of_item(invoices: list[Invoice], closest: Optional[Invoice]) -> list[Invoice]:
    """The invoices for the item ``closest`` bills: a freight or tax line is not a part billing of it."""
    desc = _norm_desc(closest.description) if closest is not None else ""
    return [inv for inv in invoices if not desc or _norm_desc(inv.description) in ("", desc)]


def _combine_receipts(receipts: list[Receipt]) -> Receipt:
    """One receipt carrying the total delivered quantity and the last delivery date."""
    dates = [r.receipt_date for r in receipts if r.receipt_date]
    first = receipts[0]
    return Receipt(
        receipt_number=", ".join(r.receipt_number for r in receipts if r.receipt_number) or None,
        po_reference=first.po_reference,
        invoice_reference=first.invoice_reference,
        vendor=first.vendor,
        description=first.description,
        quantity_received=sum(r.quantity_received for r in receipts),
        receipt_date=max(dates, key=lambda d: parse_date(d) or date.min) if dates else None,
        received_by=first.received_by,
        condition=first.condition,
        row_number=first.row_number,
    )


def _without_repeats(invoices: list[Invoice]) -> list[Invoice]:
    """The invoices less any that repeats an earlier number, quantity and total.

    A repeat may be a second billing of the same delivery, so it is left out of the combination and
    reported as unmatched.
    """
    seen: set[tuple[str, float, Decimal]] = set()
    kept = []
    for inv in invoices:
        key = ((inv.invoice_number or "").strip().upper(), inv.quantity, inv.total_amount)
        if key[0] and key in seen:
            continue
        seen.add(key)
        kept.append(inv)
    return kept


def _combine_invoices(po: PurchaseOrder, invoices: list[Invoice]) -> Invoice:
    """One invoice carrying the total billed quantity and amount and the last invoice date.

    The unit price is the one furthest from the PO's, so a price difference on one invoice is not averaged
    away. The quantity is 0 (not stated) when any of the invoices does not state one.
    """
    dates = [inv.invoice_date for inv in invoices if inv.invoice_date]
    prices = [inv.unit_price for inv in invoices if inv.unit_price > 0]
    first = invoices[0]
    return Invoice(
        invoice_number=", ".join(dict.fromkeys(inv.invoice_number for inv in invoices if inv.invoice_number)) or None,
        po_reference=first.po_reference,
        vendor=first.vendor,
        description=first.description,
        quantity=sum(inv.quantity for inv in invoices) if all(inv.quantity for inv in invoices) else 0.0,
        unit_price=max(prices, key=lambda price: abs(price - po.unit_price)) if prices else Decimal("0"),
        total_amount=sum((inv.total_amount for inv in invoices), Decimal("0")),
        invoice_date=max(dates, key=lambda d: parse_date(d) or date.min) if dates else None,
        due_date=first.due_date,
        row_number=first.row_number,
    )


def _closest_line(po: PurchaseOrder, candidates: list[Any]) -> Any:
    if not candidates:
        return None
    if len(candidates) == 1:
        return candidates[0]
    return min(candidates, key=lambda doc: _line_distance(po, doc))


def _index_by_reference(docs: list[Any], attr: str) -> dict[str, list[Any]]:
    """Group documents by a normalised (stripped, upper-cased) reference field."""
    index: dict[str, list[Any]] = {}
    for doc in docs:
        ref = getattr(doc, attr)
        if ref:
            index.setdefault(ref.strip().upper(), []).append(doc)
    return index


@dataclass
class _MatchState:
    """Which documents (by row_number) a match has already consumed, plus the result."""

    result: ThreeWayMatchResult
    po_ids: set[int] = field(default_factory=set)
    inv_ids: set[int] = field(default_factory=set)
    rec_ids: set[int] = field(default_factory=set)
    # Documents beyond the first in a combined match: 60 + 40 against one PO line is one.
    extra_invoices: int = 0
    extra_receipts: int = 0

    def record(self, match: ThreeWayMatch, is_full: bool, variances: list[MatchVariance]) -> None:
        if is_full:
            self.result.full_matches.append(match)
        else:
            self.result.partial_matches.append(match)
        self.result.variances.extend(variances)


def _match_exact_po(
    pos: list[PurchaseOrder],
    invoices: list[Invoice],
    receipts: list[Receipt],
    config: ThreeWayMatchConfig,
    state: _MatchState,
) -> None:
    """Phase 1: link documents that carry the PO's number."""
    po_by_number: dict[str, list[PurchaseOrder]] = _index_by_reference(pos, "po_number")
    inv_by_po_ref: dict[str, list[Invoice]] = _index_by_reference(invoices, "po_reference")
    rec_by_po_ref: dict[str, list[Receipt]] = _index_by_reference(receipts, "po_reference")
    rec_by_inv_ref: dict[str, list[Receipt]] = _index_by_reference(receipts, "invoice_reference")
    inv_by_number: dict[str, list[Invoice]] = _index_by_reference(invoices, "invoice_number")

    for po_num, po_list in po_by_number.items():
        for po in po_list:
            if po.row_number in state.po_ids:
                continue

            # Find invoice(s) with this PO reference. A multi-line PO shares one number across its lines,
            # and pairing in file order would produce price and quantity "variances" on a correctly billed
            # PO whose invoice lists the lines in a different order. Each PO line takes its closest line.
            open_invoices = [inv for inv in inv_by_po_ref.get(po_num, []) if inv.row_number not in state.inv_ids]
            linked_invoice = _closest_line(po, open_invoices)
            consumed_invoices = [linked_invoice] if linked_invoice is not None else []
            # A PO billed in instalments has several invoices for one line, as it has several receipts.
            same_line = _same_line_documents(po, po_list, open_invoices)
            billings = _without_repeats(_billings_of_item(same_line, linked_invoice))
            if len(billings) > 1:
                consumed_invoices = billings
                linked_invoice = _combine_invoices(po, billings)

            # Find receipt(s) with this PO reference, or else with the reference of an invoice linked above
            open_receipts = [rec for rec in rec_by_po_ref.get(po_num, []) if rec.row_number not in state.rec_ids]
            if not open_receipts:
                numbers = dict.fromkeys(
                    inv.invoice_number.strip().upper() for inv in consumed_invoices if inv.invoice_number
                )
                for number in numbers:
                    billed = [rec for rec in rec_by_inv_ref.get(number, []) if rec.row_number not in state.rec_ids]
                    # An invoice that bills several POs does not say which of its receipts belong to this one.
                    refs = {(inv.po_reference or "").strip().upper() for inv in inv_by_number.get(number, [])}
                    open_receipts.extend(billed if refs == {po_num} else billed[:1])
            linked_receipt = _closest_line(po, open_receipts)
            consumed_receipts = [linked_receipt] if linked_receipt is not None else []
            # A PO delivered in instalments has several receipts for
            # one line. Matching only the first reported a quantity variance of
            # the undelivered remainder plus an "unmatched" receipt — a PO for
            # 100 received as 60 + 40 scored high risk.
            deliveries = _same_line_documents(po, po_list, open_receipts)
            if len(deliveries) > 1:
                consumed_receipts = deliveries
                linked_receipt = _combine_receipts(deliveries)

            if not (linked_invoice or linked_receipt):
                continue

            variances = _compute_variances(po, linked_invoice, linked_receipt, config)
            match = ThreeWayMatch(
                po=po,
                invoice=linked_invoice,
                receipt=linked_receipt,
                match_type=MatchType.EXACT_PO.value,
                match_confidence=0.95,
                variances=variances,
            )

            state.po_ids.add(po.row_number)
            state.inv_ids.update(inv.row_number for inv in consumed_invoices)
            state.rec_ids.update(rec.row_number for rec in consumed_receipts)
            state.extra_invoices += max(len(consumed_invoices) - 1, 0)
            state.extra_receipts += max(len(consumed_receipts) - 1, 0)

            state.record(match, linked_invoice is not None and linked_receipt is not None, variances)


def _invoice_amount_score(po: PurchaseOrder, inv: Invoice, config: ThreeWayMatchConfig) -> float:
    """Amount part of the invoice score (unchanged formula). Never rises as |PO - invoice| grows."""
    amt_diff = abs(po.total_amount - inv.total_amount)
    return (
        1.0
        if amt_diff <= Decimal(str(config.amount_tolerance))
        else (float(max(Decimal("0"), Decimal("1") - amt_diff / max(abs(po.total_amount), Decimal("0.01")))))
    )


def _receipt_quantity_score(po: PurchaseOrder, rec: Receipt, config: ThreeWayMatchConfig) -> float:
    """Quantity part of the receipt score (unchanged formula). Never rises as |PO - receipt| grows."""
    return (
        1.0
        if abs(po.quantity - rec.quantity_received) <= config.quantity_tolerance
        else (max(0.0, 1.0 - abs(po.quantity - rec.quantity_received) / max(abs(po.quantity), 0.01)))
    )


def _vendor_key(vendor: Optional[str]) -> Optional[str]:
    """What ``_vendor_similarity_at_least`` compares: None for a blank cell, else lower().strip()."""
    return vendor.lower().strip() if vendor else None


class _Bucket:
    """Open documents of one vendor group that share a value and a tie key, so they all score the same."""

    __slots__ = ("value", "members", "cursor", "open_count")

    def __init__(self, value: Any, members: list[int]) -> None:
        self.value = value
        self.members = members  # input positions, ascending
        self.cursor = 0  # members before the cursor are consumed
        self.open_count = len(members)


class _FuzzyCandidates:
    """Open invoices or receipts for the fuzzy phase, indexed so each PO's best is found without a full scan.

    The fuzzy phase picks, for each open PO, the open document with the highest composite score, the
    earliest in input order on a tie. ``best`` returns exactly the document and score a scan of every open
    document would. Why nothing it skips could have been picked:

    1. Vendor groups. The vendor part depends only on the two vendor strings,
       so documents are grouped by ``_vendor_key`` and the directional
       similarity ``_vendor_similarity_at_least(po.vendor, doc.vendor)`` is
       computed at most once per distinct pair. Groups the similarity index
       leaves out fail difflib's own guards, so ``similarity_at_least`` returns
       None for every document in them, and a full scan would skip those
       documents too (see ``SimilarityCandidateIndex``).
    2. Upper bounds. Groups are visited in falling order of an upper bound on
       their vendor score (the index's guard values, which ``ratio()`` never
       exceeds). The amount, date and quantity parts are at most 1.0 (the date
       part is exactly 0.5 for every candidate when the PO has no usable date),
       and float multiplication and addition never decrease when an operand
       grows, so ``vendor * w1 + 1.0 * w2 + date_cap * w3``, computed the same
       way, is at least every composite in the group. A group or document
       whose bound is below the current best can neither beat nor tie it. One
       whose bound is below the composite threshold cannot be the pick of a PO
       that matches, because that pick scores at least the threshold; and if
       no document reaches the threshold the PO stays unmatched either way.
    3. Ordered search. Within a group, documents are bucketed by value (amount
       or quantity) and tie key (everything else the score reads: the parsed
       invoice date, or nothing for receipts). Documents in one bucket score
       the same, so only the earliest open one can be picked. Buckets are kept
       in value order and visited outward from the PO's value in order of the
       absolute difference. The amount and quantity scores never rise as that
       difference grows (Decimal and float rounding are monotone), so the
       bound at the nearest unvisited bucket covers every unvisited bucket,
       and the search stops once it falls below the best or the threshold.
    4. Consumed documents. ``remove_row`` closes every document with the row
       number, as the old ``taken`` set did; a bucket with none left is
       dropped.

    Documents are visited out of input order, so the best is kept as the pair
    (score, input position): a higher score wins, and an equal score wins only
    from an earlier position. That is the document the old first-maximum scan
    returned. A group holding a value that cannot be ordered (a NaN or infinite
    amount or quantity), or searched from such a PO value, is scanned in full.
    """

    def __init__(self, docs: list[Any], value_of: Any, tie_of: Any, threshold: float) -> None:
        self._docs = docs
        self._threshold = threshold
        self._open_rows: set[int] = {doc.row_number for doc in docs}
        self._buckets_of_row: dict[int, list[tuple[Optional[str], _Bucket]]] = {}
        groups: dict[Optional[str], list[int]] = {}
        for pos, doc in enumerate(docs):
            groups.setdefault(_vendor_key(doc.vendor), []).append(pos)
        # Per vendor group: (bucket values ascending, buckets, True), or
        # (None, input positions, False) when a value cannot be ordered.
        self._groups: dict[Optional[str], tuple[Optional[list[Any]], Any, bool]] = {}
        for key, positions in groups.items():
            values = [value_of(docs[p]) for p in positions]
            if not all(_finite(v) for v in values):
                self._groups[key] = (None, positions, False)
                continue
            by_key: dict[tuple[Any, Any], list[int]] = {}
            for p, v in zip(positions, values):
                by_key.setdefault((v, tie_of(docs[p])), []).append(p)
            buckets = sorted(
                (_Bucket(bucket_key[0], members) for bucket_key, members in by_key.items()),
                key=lambda b: (b.value, b.members[0]),
            )
            for bucket in buckets:
                for p in bucket.members:
                    self._buckets_of_row.setdefault(docs[p].row_number, []).append((key, bucket))
            self._groups[key] = ([b.value for b in buckets], buckets, True)
        self._keys = [key for key in self._groups if key is not None]
        self._index = SimilarityCandidateIndex(self._keys, threshold)
        self._vendor_cache: dict[Optional[str], list[tuple[Optional[str], float]]] = {}
        self._score_cache: dict[tuple[Optional[str], Optional[str]], Optional[float]] = {}

    def remove_row(self, row_number: int) -> None:
        """A match consumed ``row_number``: every document with it is no longer open."""
        if row_number not in self._open_rows:
            return
        self._open_rows.discard(row_number)
        for key, bucket in self._buckets_of_row.get(row_number, ()):
            bucket.open_count -= 1
            if bucket.open_count == 0:
                values, buckets, _ = self._groups[key]
                assert values is not None
                k = bisect.bisect_left(values, bucket.value)
                while buckets[k] is not bucket:
                    k += 1
                del values[k]
                del buckets[k]

    def _vendor_groups(self, po: PurchaseOrder) -> list[tuple[Optional[str], float]]:
        """(group key, upper bound on the vendor score) for every group the PO's vendor could match.

        Highest bound first. The exact score comes from ``_vendor_score``.
        """
        po_key = _vendor_key(po.vendor)
        if po_key not in self._vendor_cache:
            found: list[tuple[Optional[str], float]] = []
            if po_key is not None:
                found = [(self._keys[i], bound) for i, bound in self._index.candidates_with_bounds(po_key)]
            if None in self._groups or po_key is None:
                # A blank vendor on either side scores 0.0, which passes only a threshold <= 0.
                blank = _vendor_similarity_at_least(po.vendor or "", "", self._threshold)
                if blank is not None:
                    if po_key is None:
                        found = [(key, blank) for key in self._groups]
                    else:
                        found.append((None, blank))
            found.sort(key=lambda kb: -kb[1])
            self._vendor_cache[po_key] = found
        return self._vendor_cache[po_key]

    def _vendor_score(self, po: PurchaseOrder, key: Optional[str]) -> Optional[float]:
        """``_vendor_similarity_at_least(po.vendor, doc.vendor)`` for any document in group ``key``."""
        po_key = _vendor_key(po.vendor)
        cache_key = (po_key, key)
        if cache_key not in self._score_cache:
            if po_key is None or key is None:
                score = _vendor_similarity_at_least(po.vendor or "", "", self._threshold)
            else:
                score = similarity_at_least(po_key, key, self._threshold)
            self._score_cache[cache_key] = score
        return self._score_cache[cache_key]

    def best(
        self,
        po: PurchaseOrder,
        po_value: Any,
        score_of: Any,
        bound_of: Any,
        group_cap: Any,
        floor: float,
    ) -> tuple[Optional[Any], float]:
        """The old scan's (document, score). ``score_of(doc, vendor)`` is the exact composite.

        ``bound_of(doc, vendor)`` is at least the composite of every document
        whose value is at least as far from ``po_value`` as ``doc``'s.
        ``group_cap(vendor)`` is at least every composite in a group and rises
        with ``vendor``. ``floor`` is the composite threshold.
        """
        best_doc: Optional[Any] = None
        best_score = 0.0
        best_pos = -1

        def consider(pos: int, vendor: float) -> None:
            nonlocal best_doc, best_score, best_pos
            doc = self._docs[pos]
            score = score_of(doc, vendor)
            if score > best_score or (best_doc is not None and score == best_score and pos < best_pos):
                best_doc, best_score, best_pos = doc, score, pos

        for key, vendor_bound in self._vendor_groups(po):
            cap = group_cap(vendor_bound)
            if cap < best_score or cap < floor:
                break  # groups come in falling bound order: no later group can win
            vendor = self._vendor_score(po, key)
            if vendor is None:
                continue  # below the vendor threshold: never a match
            cap = group_cap(vendor)
            if cap < best_score or cap < floor:
                continue
            values, buckets, orderable = self._groups[key]
            if values is None or not _finite(po_value):
                positions = buckets if values is None else sorted(p for b in buckets for p in b.members)
                for pos in positions:
                    if self._docs[pos].row_number in self._open_rows:
                        consider(pos, vendor)
                continue
            right = bisect.bisect_left(values, po_value)
            left = right - 1
            while left >= 0 or right < len(values):
                if right >= len(values) or (left >= 0 and po_value - values[left] <= values[right] - po_value):
                    bucket = buckets[left]
                    left -= 1
                else:
                    bucket = buckets[right]
                    right += 1
                members = bucket.members
                bound = bound_of(self._docs[members[0]], vendor)
                if bound < best_score or bound < floor:
                    break  # every unvisited bucket is at least this far from the PO's value
                cursor = bucket.cursor
                while self._docs[members[cursor]].row_number not in self._open_rows:
                    cursor += 1  # an open member exists: empty buckets are dropped
                bucket.cursor = cursor
                consider(members[cursor], vendor)
        return best_doc, best_score


def _finite(value: Any) -> bool:
    if isinstance(value, Decimal):
        return value.is_finite()
    return isinstance(value, (int, float)) and math.isfinite(value)


def _match_fuzzy(
    pos: list[PurchaseOrder],
    invoices: list[Invoice],
    receipts: list[Receipt],
    config: ThreeWayMatchConfig,
    state: _MatchState,
) -> None:
    """Phase 2: pair still-open documents by vendor, amount, date and quantity.

    Each open PO takes the open invoice with the highest composite (vendor 40%
    + amount 30% + date 30%), the earliest in input order on a tie, if that
    composite reaches the threshold; then the open receipt with the highest
    vendor 50% + quantity 50% composite, kept only if it reaches the
    threshold too. The search is indexed (``_FuzzyCandidates``); the picks are the ones a full scan makes.
    """
    unmatched_pos_list = [po for po in pos if po.row_number not in state.po_ids]
    unmatched_inv_list = [inv for inv in invoices if inv.row_number not in state.inv_ids]
    unmatched_rec_list = [rec for rec in receipts if rec.row_number not in state.rec_ids]

    threshold = config.fuzzy_composite_threshold
    # Dates parsed once per document (parse_date is deterministic).
    inv_dates = {id(inv): (parse_date(inv.invoice_date) if inv.invoice_date else None) for inv in unmatched_inv_list}
    inv_pool = _FuzzyCandidates(
        unmatched_inv_list,
        lambda inv: inv.total_amount,
        lambda inv: inv_dates[id(inv)],
        config.fuzzy_vendor_threshold,
    )
    rec_pool = _FuzzyCandidates(
        unmatched_rec_list,
        lambda rec: rec.quantity_received,
        lambda rec: None,
        config.fuzzy_vendor_threshold,
    )
    window = max(config.date_window_days, 1)

    for po in unmatched_pos_list:
        if po.row_number in state.po_ids:
            continue

        po_date = parse_date(po.order_date) if po.order_date else None
        # Every candidate's date part is exactly 0.5 when the PO has no usable date.
        date_cap = 1.0 if po_date else NO_DATE_SCORE

        def inv_score(inv: Invoice, vendor_score: float) -> float:
            amount_score = _invoice_amount_score(po, inv, config)
            date_score = NO_DATE_SCORE  # default if no dates
            inv_date = inv_dates[id(inv)]
            if po_date and inv_date:
                days = abs((inv_date - po_date).days)
                date_score = max(0.0, 1.0 - days / window)
            return (
                vendor_score * INVOICE_VENDOR_WEIGHT
                + amount_score * INVOICE_AMOUNT_WEIGHT
                + date_score * INVOICE_DATE_WEIGHT
            )

        best_inv, best_inv_score = inv_pool.best(
            po,
            po.total_amount,
            inv_score,
            lambda inv, v: (
                v * INVOICE_VENDOR_WEIGHT
                + _invoice_amount_score(po, inv, config) * INVOICE_AMOUNT_WEIGHT
                + date_cap * INVOICE_DATE_WEIGHT
            ),
            lambda v: v * INVOICE_VENDOR_WEIGHT + 1.0 * INVOICE_AMOUNT_WEIGHT + date_cap * INVOICE_DATE_WEIGHT,
            threshold,
        )

        # Apply composite threshold. (The receipt is only used when the
        # invoice passes, so it is searched only then.)
        if not (best_inv and best_inv_score >= threshold):
            continue
        best_rec, best_rec_score = rec_pool.best(
            po,
            po.quantity,
            lambda rec, v: (
                v * RECEIPT_VENDOR_WEIGHT + _receipt_quantity_score(po, rec, config) * RECEIPT_QUANTITY_WEIGHT
            ),
            lambda rec, v: (
                v * RECEIPT_VENDOR_WEIGHT + _receipt_quantity_score(po, rec, config) * RECEIPT_QUANTITY_WEIGHT
            ),
            lambda v: v * RECEIPT_VENDOR_WEIGHT + 1.0 * RECEIPT_QUANTITY_WEIGHT,
            threshold,
        )
        variances = _compute_variances(
            po,
            best_inv,
            best_rec if best_rec and best_rec_score >= threshold else None,
            config,
        )
        is_full = best_inv is not None and best_rec is not None and best_rec_score >= threshold
        match = ThreeWayMatch(
            po=po,
            invoice=best_inv,
            receipt=best_rec if is_full else None,
            match_type=MatchType.FUZZY.value if is_full else MatchType.PARTIAL.value,
            match_confidence=best_inv_score,
            variances=variances,
        )

        state.po_ids.add(po.row_number)
        state.inv_ids.add(best_inv.row_number)
        inv_pool.remove_row(best_inv.row_number)
        if is_full and best_rec:
            state.rec_ids.add(best_rec.row_number)
            rec_pool.remove_row(best_rec.row_number)

        state.record(match, is_full, variances)


def _collect_unmatched(
    pos: list[PurchaseOrder],
    invoices: list[Invoice],
    receipts: list[Receipt],
    state: _MatchState,
) -> None:
    result = state.result
    for po in pos:
        if po.row_number not in state.po_ids:
            result.unmatched_pos.append(
                UnmatchedDocument(
                    document=po.to_dict(),
                    document_type=MatchDocumentType.PURCHASE_ORDER.value,
                    reason="No matching invoice or receipt found",
                )
            )

    for inv in invoices:
        if inv.row_number not in state.inv_ids:
            result.unmatched_invoices.append(
                UnmatchedDocument(
                    document=inv.to_dict(),
                    document_type=MatchDocumentType.INVOICE.value,
                    reason="No matching purchase order found",
                )
            )

    for rec in receipts:
        if rec.row_number not in state.rec_ids:
            result.unmatched_receipts.append(
                UnmatchedDocument(
                    document=rec.to_dict(),
                    document_type=MatchDocumentType.RECEIPT.value,
                    reason="No matching purchase order or invoice found",
                )
            )


def _build_match_summary(
    pos: list[PurchaseOrder],
    invoices: list[Invoice],
    receipts: list[Receipt],
    state: _MatchState,
) -> ThreeWayMatchSummary:
    result = state.result
    # The match-rate denominator is the largest of the three document populations, which bounds the rate at
    # 1.0. Invoices or receipts combined against one PO line count as one document: they are one match, so
    # counting each would rate a clean PO received in two deliveries at 50%.
    #
    # ``total_pos`` / ``total_invoices`` / ``total_receipts`` stay the counts of the files.
    pop_sizes = {
        "pos": len(pos),
        "invoices": len(invoices) - state.extra_invoices,
        "receipts": len(receipts) - state.extra_receipts,
    }
    total_docs = max(*pop_sizes.values(), 1)
    # Track which population drove the denominator for auditability.
    denom_source_label = max(pop_sizes, key=lambda k: pop_sizes[k]) if any(pop_sizes.values()) else "empty"
    summary = ThreeWayMatchSummary(
        total_pos=len(pos),
        total_invoices=len(invoices),
        total_receipts=len(receipts),
        full_match_count=len(result.full_matches),
        partial_match_count=len(result.partial_matches),
        full_match_rate=len(result.full_matches) / total_docs,
        partial_match_rate=len(result.partial_matches) / total_docs,
        # Decimal totals, not float().
        total_po_amount=quantize_monetary(sum((po.total_amount for po in pos), Decimal("0"))),
        total_invoice_amount=quantize_monetary(sum((inv.total_amount for inv in invoices), Decimal("0"))),
        net_variance=quantize_monetary(
            abs(
                sum((po.total_amount for po in pos), Decimal("0"))
                - sum((inv.total_amount for inv in invoices), Decimal("0"))
            )
        ),
        material_variances_count=sum(1 for v in result.variances if v.severity in ("high", "medium")),
        match_rate_denominator=total_docs,
        match_rate_denominator_source=f"max({denom_source_label})",
    )

    # Risk assessment
    match_rate = summary.full_match_rate + summary.partial_match_rate * PARTIAL_MATCH_WEIGHT
    if match_rate >= LOW_RISK_MATCH_RATE and summary.material_variances_count == 0:
        summary.risk_assessment = MatchRiskLevel.LOW.value
    elif match_rate >= MEDIUM_RISK_MATCH_RATE and summary.material_variances_count <= MEDIUM_RISK_MAX_VARIANCES:
        summary.risk_assessment = MatchRiskLevel.MEDIUM.value
    else:
        summary.risk_assessment = MatchRiskLevel.HIGH.value
    return summary


@with_parse_memo
def run_three_way_match(
    pos: list[PurchaseOrder],
    invoices: list[Invoice],
    receipts: list[Receipt],
    config: Optional[ThreeWayMatchConfig] = None,
) -> ThreeWayMatchResult:
    """Run the three-way matching algorithm.

    Phase 1: Exact PO number linkage
    Phase 2: Fuzzy fallback (vendor + amount + date)

    Returns complete match results with variances and summary.

    The phases are separate functions sharing one
    ``_MatchState`` (documents consumed so far + the result being built); the
    order of work, and so every match, is unchanged.
    """
    if config is None:
        config = ThreeWayMatchConfig()

    state = _MatchState(result=ThreeWayMatchResult(config=config))
    _match_exact_po(pos, invoices, receipts, config, state)
    if config.enable_fuzzy_matching:
        _match_fuzzy(pos, invoices, receipts, config, state)
    _collect_unmatched(pos, invoices, receipts, state)
    state.result.summary = _build_match_summary(pos, invoices, receipts, state)

    from shared.methodology_specs import SPECS  # the specs read the engines' constants

    state.result.methodology = build_methodology_record(SPECS["three_way_match"], config, [])
    return state.result
