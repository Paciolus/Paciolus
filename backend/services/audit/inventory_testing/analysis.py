"""
Inventory Testing Engine — Sprint 117

Automated inventory register testing addressing IAS 2/ASC 330 inventory
assertions. Parses inventory registers (CSV/Excel), detects columns,
runs structural, statistical and advanced tests (the list and count are
declared in tools_registry.py).

ZERO-STORAGE COMPLIANCE:
- All files processed in-memory only
- Test results are ephemeral (computed on demand)
- No raw inventory data is stored

Audit Standards References:
- IAS 2: Inventories
- ASC 330: Inventory
- ISA 540: Auditing Accounting Estimates and Related Disclosures
- ISA 500: Audit Evidence

This engine documents automated inventory anomaly indicators — it does NOT
constitute an NRV adequacy opinion or obsolescence determination.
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
from shared.methodology_record import MethodologyRecord
from shared.monetary import decimals_to_floats, quantize_monetary
from shared.parsing_helpers import parse_date, safe_decimal, safe_float, safe_str, with_parse_memo
from shared.reference_date import reference_date_label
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
class InventoryTestingConfig:
    """Configurable thresholds for all inventory tests."""

    # IN-01: Missing required fields
    missing_fields_enabled: bool = True

    # IN-02: Negative quantities or costs
    negative_values_enabled: bool = True

    # IN-03: Extended value mismatch
    value_mismatch_enabled: bool = True
    value_mismatch_tolerance_pct: float = 0.01  # 1% tolerance
    # Sprint 829: a percentage alone hides large lines — $90,000 off on a $10M
    # line is 0.9%. A difference over this amount is flagged regardless.
    value_mismatch_tolerance_abs: float = 1000.0

    # IN-04: Unit cost z-score outliers
    cost_zscore_threshold: float = 2.5
    cost_zscore_min_entries: int = 10

    # IN-05: Quantity z-score outliers
    qty_zscore_threshold: float = 2.5
    qty_zscore_min_entries: int = 10

    # IN-06: Slow-moving inventory
    slow_moving_days: int = 180

    # IN-07: Category concentration
    category_concentration_threshold_pct: float = 0.50

    # IN-08: Duplicate items
    duplicate_enabled: bool = True

    # IN-09: Zero-value items
    zero_value_enabled: bool = True

    # Sprint 816: the as-of date ages are measured to — the period end, not the
    # day the file is processed. Last-movement dates are stated as of period
    # end, so measuring to "today" drifts the result as fieldwork moves past
    # year-end. None = processing date.
    reference_date: Optional[date] = None
    reference_date_source: str = "processing_date"  # "as_of_date" | "engagement_period_end"


# Sprint 1096 (pre-launch order 22): cut-offs no setting changes, named so the tests and the
# methodology record read the same value. All are Paciolus conventions. Changing one changes the
# methodology version.
MISSING_FIELDS_HIGH_COUNT = 2
NEGATIVE_VALUE_HIGH_AMOUNT = 50000
VALUE_MISMATCH_HIGH_AMOUNT = 10000
VALUE_MISMATCH_MEDIUM_AMOUNT = 1000
SLOW_MOVING_HIGH_DAYS = 365
SLOW_MOVING_MEDIUM_DAYS = 270
CATEGORY_HIGH_SHARE = 0.70
DUPLICATE_HIGH_AMOUNT = 50000
ZERO_VALUE_MEDIUM_QUANTITY = 100
NRV_MARGIN_FLOOR = Decimal("0.10")


# =============================================================================
# INVENTORY COLUMN DETECTION
# =============================================================================

INV_ITEM_ID_PATTERNS = [
    (r"^item\s*id$", 1.0, True),
    (r"^item\s*number$", 0.98, True),
    (r"^item\s*no$", 0.95, True),
    (r"^item\s*#$", 0.95, True),
    (r"^item\s*code$", 0.90, True),
    (r"^sku$", 0.95, True),
    (r"^sku\s*number$", 0.95, True),
    (r"^product\s*id$", 0.90, True),
    (r"^product\s*code$", 0.85, True),
    (r"^part\s*number$", 0.85, True),
    (r"^part\s*no$", 0.85, True),
    (r"^stock\s*code$", 0.80, True),
    (r"^material\s*number$", 0.80, True),
    (r"item.?id", 0.70, False),
    (r"item.?num", 0.65, False),
    (r"sku", 0.60, False),
    (r"part.?num", 0.55, False),
]

INV_DESCRIPTION_PATTERNS = [
    (r"^description$", 1.0, True),
    (r"^item\s*description$", 0.98, True),
    (r"^item\s*name$", 0.95, True),
    (r"^product\s*name$", 0.90, True),
    (r"^product\s*description$", 0.95, True),
    (r"^name$", 0.70, True),
    (r"^material\s*description$", 0.85, True),
    (r"description", 0.60, False),
]

INV_QUANTITY_PATTERNS = [
    (r"^quantity$", 1.0, True),
    (r"^qty$", 0.95, True),
    (r"^quantity\s*on\s*hand$", 1.0, True),
    (r"^qty\s*on\s*hand$", 0.95, True),
    (r"^on\s*hand$", 0.80, True),
    (r"^stock\s*qty$", 0.85, True),
    (r"^stock\s*quantity$", 0.90, True),
    (r"^units$", 0.70, True),
    (r"^count$", 0.65, True),
    (r"^balance\s*qty$", 0.80, True),
    (r"quantity", 0.55, False),
    (r"^qty", 0.50, False),
]

INV_UNIT_COST_PATTERNS = [
    (r"^unit\s*cost$", 1.0, True),
    (r"^cost\s*per\s*unit$", 0.98, True),
    (r"^unit\s*price$", 0.90, True),
    (r"^average\s*cost$", 0.90, True),
    (r"^avg\s*cost$", 0.85, True),
    (r"^standard\s*cost$", 0.85, True),
    (r"^cost$", 0.75, True),
    (r"^price$", 0.60, True),
    (r"^weighted\s*average\s*cost$", 0.90, True),
    (r"unit.?cost", 0.70, False),
    (r"cost.?per", 0.65, False),
    (r"avg.?cost", 0.60, False),
]

# Sprint 682: IN-T10 — Selling price / NRV column for LCM test.
INV_SELLING_PRICE_PATTERNS = [
    (r"^selling\s*price$", 1.0, True),
    (r"^sales\s*price$", 0.95, True),
    (r"^list\s*price$", 0.85, True),
    (r"^msrp$", 0.85, True),
    (r"^retail\s*price$", 0.90, True),
    (r"^net\s*realizable\s*value$", 1.0, True),
    (r"^nrv$", 0.95, True),
    (r"^market\s*price$", 0.85, True),
    (r"^market\s*value$", 0.80, True),
    (r"^realizable\s*value$", 0.90, True),
    (r"selling.?price", 0.70, False),
    (r"net.?realizable", 0.75, False),
]

INV_EXTENDED_VALUE_PATTERNS = [
    (r"^extended\s*value$", 1.0, True),
    (r"^extended\s*amount$", 0.98, True),
    (r"^total\s*value$", 0.95, True),
    (r"^total\s*cost$", 0.90, True),
    (r"^inventory\s*value$", 0.95, True),
    (r"^value$", 0.70, True),
    (r"^amount$", 0.65, True),
    (r"^line\s*total$", 0.80, True),
    (r"^extended$", 0.75, True),
    (r"^net\s*value$", 0.80, True),
    (r"^book\s*value$", 0.75, True),
    (r"extended.?val", 0.70, False),
    (r"total.?val", 0.60, False),
    (r"inventory.?val", 0.65, False),
]

INV_LOCATION_PATTERNS = [
    (r"^location$", 1.0, True),
    (r"^warehouse$", 0.95, True),
    (r"^warehouse\s*location$", 0.98, True),
    (r"^site$", 0.80, True),
    (r"^bin$", 0.70, True),
    (r"^bin\s*location$", 0.85, True),
    (r"^storage\s*location$", 0.90, True),
    (r"^store$", 0.70, True),
    (r"^plant$", 0.75, True),
    (r"location", 0.55, False),
    (r"warehouse", 0.50, False),
]

INV_LAST_MOVEMENT_PATTERNS = [
    (r"^last\s*movement\s*date$", 1.0, True),
    (r"^last\s*activity\s*date$", 0.95, True),
    (r"^last\s*transaction\s*date$", 0.95, True),
    (r"^last\s*receipt\s*date$", 0.85, True),
    (r"^last\s*issue\s*date$", 0.85, True),
    (r"^last\s*used\s*date$", 0.80, True),
    (r"^last\s*moved$", 0.85, True),
    (r"^last\s*sold\s*date$", 0.80, True),
    (r"^last\s*shipment\s*date$", 0.80, True),
    (r"last.?movement", 0.70, False),
    (r"last.?activity", 0.65, False),
    (r"last.?transaction", 0.60, False),
]

INV_CATEGORY_PATTERNS = [
    (r"^category$", 0.90, True),
    (r"^item\s*category$", 1.0, True),
    (r"^product\s*category$", 0.95, True),
    (r"^item\s*type$", 0.85, True),
    (r"^product\s*type$", 0.85, True),
    (r"^class$", 0.70, True),
    (r"^group$", 0.60, True),
    (r"^material\s*group$", 0.80, True),
    (r"^inventory\s*type$", 0.85, True),
    (r"category", 0.55, False),
    (r"item.?type", 0.50, False),
]

# Shared column detector configs (replaces InvColumnType + _INV_COLUMN_PATTERNS)
INV_COLUMN_CONFIGS: list[ColumnFieldConfig] = [
    ColumnFieldConfig(
        "quantity_column",
        INV_QUANTITY_PATTERNS,
        required=True,
        missing_note="Could not identify a Quantity column",
        priority=10,
    ),
    ColumnFieldConfig("unit_cost_column", INV_UNIT_COST_PATTERNS, priority=15),
    ColumnFieldConfig("extended_value_column", INV_EXTENDED_VALUE_PATTERNS, priority=20),
    ColumnFieldConfig("item_id_column", INV_ITEM_ID_PATTERNS, priority=25),
    ColumnFieldConfig("description_column", INV_DESCRIPTION_PATTERNS, priority=30),
    ColumnFieldConfig("location_column", INV_LOCATION_PATTERNS, priority=40),
    ColumnFieldConfig("last_movement_date_column", INV_LAST_MOVEMENT_PATTERNS, priority=45),
    ColumnFieldConfig("category_column", INV_CATEGORY_PATTERNS, priority=50),
    # Sprint 682: IN-T10 LCM/NRV — optional. Test emits a skipped result
    # when column not detected.
    ColumnFieldConfig("selling_price_column", INV_SELLING_PRICE_PATTERNS, priority=55),
]


@dataclass
class InvColumnDetection:
    """Result of inventory column detection."""

    item_id_column: Optional[str] = None
    description_column: Optional[str] = None
    quantity_column: Optional[str] = None
    unit_cost_column: Optional[str] = None
    extended_value_column: Optional[str] = None
    location_column: Optional[str] = None
    last_movement_date_column: Optional[str] = None
    category_column: Optional[str] = None
    selling_price_column: Optional[str] = None  # Sprint 682: IN-T10

    overall_confidence: float = 0.0
    all_columns: list[str] = field(default_factory=list)
    detection_notes: list[str] = field(default_factory=list)

    @property
    def requires_mapping(self) -> bool:
        return self.overall_confidence < 0.70

    def to_dict(self) -> dict:
        return {
            "item_id_column": self.item_id_column,
            "description_column": self.description_column,
            "quantity_column": self.quantity_column,
            "unit_cost_column": self.unit_cost_column,
            "extended_value_column": self.extended_value_column,
            "location_column": self.location_column,
            "last_movement_date_column": self.last_movement_date_column,
            "category_column": self.category_column,
            "overall_confidence": round(self.overall_confidence, 2),
            "requires_mapping": self.requires_mapping,
            "all_columns": self.all_columns,
            "detection_notes": self.detection_notes,
        }


def detect_inv_columns(column_names: list[str]) -> InvColumnDetection:
    """Auto-detect inventory register columns using shared column detector."""
    detection = detect_columns(column_names, INV_COLUMN_CONFIGS)
    result = InvColumnDetection(all_columns=detection.all_columns)

    # Map shared detection results to inventory-specific fields
    field_names = [
        "item_id_column",
        "description_column",
        "quantity_column",
        "unit_cost_column",
        "extended_value_column",
        "location_column",
        "last_movement_date_column",
        "category_column",
        # Sprint 829: without this, IN-T10 (LCM/NRV) could never run — a column
        # literally named "Selling Price" was detected and then dropped here.
        "selling_price_column",
    ]
    for field_name in field_names:
        col = detection.get_column(field_name)
        if col:
            setattr(result, field_name, col)

    notes = list(detection.detection_notes)

    # Confidence: quantity + (cost or value) + (item_id or description)
    required_confs: list[float] = [
        detection.get_confidence("quantity_column") if result.quantity_column else 0.0,
    ]

    # Need at least cost or value
    cost_conf = detection.get_confidence("unit_cost_column") if result.unit_cost_column else 0.0
    value_conf = detection.get_confidence("extended_value_column") if result.extended_value_column else 0.0
    if cost_conf > 0.0:
        required_confs.append(cost_conf)
    elif value_conf > 0.0:
        required_confs.append(value_conf)
    else:
        notes.append("Could not identify a Unit Cost or Extended Value column")
        required_confs.append(0.0)

    # Identifier: item_id or description
    id_conf = max(
        detection.get_confidence("item_id_column") if result.item_id_column else 0.0,
        detection.get_confidence("description_column") if result.description_column else 0.0,
    )
    if id_conf == 0.0:
        notes.append("Could not identify an Item ID or Description column")
    required_confs.append(id_conf)

    result.overall_confidence = min(required_confs) if required_confs else 0.0
    result.detection_notes = notes
    return result


# =============================================================================
# DATA MODELS
# =============================================================================


@dataclass
class InventoryEntry:
    """A single line from the inventory register."""

    item_id: Optional[str] = None
    description: Optional[str] = None
    quantity: float = 0.0  # Non-monetary: unit count
    unit_cost: Decimal = Decimal("0")
    extended_value: Decimal = Decimal("0")
    location: Optional[str] = None
    last_movement_date: Optional[str] = None
    category: Optional[str] = None
    selling_price: Optional[Decimal] = None  # Sprint 682: IN-T10
    row_number: int = 0

    def __post_init__(self) -> None:
        if isinstance(self.unit_cost, (int, float)):
            self.unit_cost = Decimal(str(self.unit_cost))
        if isinstance(self.extended_value, (int, float)):
            self.extended_value = Decimal(str(self.extended_value))
        if self.selling_price is not None and isinstance(self.selling_price, (int, float)):
            self.selling_price = Decimal(str(self.selling_price))

    def to_dict(self) -> dict:
        return {
            "item_id": self.item_id,
            "description": self.description,
            "quantity": self.quantity,
            # Sprint 884 (TQ-12, OUT-19): Decimals, not float(); the API sends them as exact numbers.
            "unit_cost": self.unit_cost,  # a unit cost is not rounded to cents
            "extended_value": quantize_monetary(self.extended_value),
            "location": self.location,
            "last_movement_date": self.last_movement_date,
            "category": self.category,
            "selling_price": self.selling_price,
            "row_number": self.row_number,
        }


@dataclass
class FlaggedInventoryItem:
    """An inventory entry flagged by a test."""

    entry: InventoryEntry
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
class InvTestResult:
    """Result of a single inventory test."""

    test_name: str
    test_key: str
    test_tier: TestTier
    entries_flagged: int
    total_entries: int
    flag_rate: float
    severity: Severity
    description: str
    flagged_entries: list[FlaggedInventoryItem] = field(default_factory=list)

    # Sprint 1032: a test that did not run (disabled, a column it needs is
    # absent, or no row it can test) says so, as JE, AP and payroll results do
    # since Sprint 998, so no count reports it as run and clear and the
    # composite score leaves it out. ``skip_reason`` defaults to the description.
    skipped: bool = False
    skip_reason: Optional[str] = None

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
        }


@dataclass
class InvDataQuality:
    """Quality assessment of the inventory data."""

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
class InvCompositeScore:
    """Overall inventory testing composite score."""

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
class InvTestingResult:
    """Complete result of inventory testing."""

    composite_score: InvCompositeScore
    test_results: list[InvTestResult] = field(default_factory=list)
    data_quality: Optional[InvDataQuality] = None
    column_detection: Optional[InvColumnDetection] = None
    methodology: Optional[MethodologyRecord] = None  # Sprint 1096: what this run applied

    def to_dict(self) -> dict:
        return {
            "composite_score": self.composite_score.to_dict(),
            "test_results": [t.to_dict() for t in self.test_results],
            "data_quality": self.data_quality.to_dict() if self.data_quality else None,
            "column_detection": self.column_detection.to_dict() if self.column_detection else None,
            **({"methodology": self.methodology.to_dict()} if self.methodology is not None else {}),
        }


def _days_since(date_str: Optional[str], reference_date: Optional[date] = None) -> Optional[int]:
    """Calculate days since a given date."""
    d = parse_date(date_str)
    if d is None:
        return None
    ref = reference_date or date.today()
    delta = ref - d
    return delta.days


# =============================================================================
# PARSER
# =============================================================================


def parse_inv_entries(
    rows: list[dict],
    detection: InvColumnDetection,
) -> list[InventoryEntry]:
    """Parse raw rows into InventoryEntry objects using detected columns."""
    entries: list[InventoryEntry] = []
    for idx, row in enumerate(rows):
        entry = InventoryEntry(row_number=idx + 1)
        if detection.item_id_column:
            entry.item_id = safe_str(row.get(detection.item_id_column))
        if detection.description_column:
            entry.description = safe_str(row.get(detection.description_column))
        if detection.quantity_column:
            entry.quantity = safe_float(row.get(detection.quantity_column))
        if detection.unit_cost_column:
            entry.unit_cost = safe_decimal(row.get(detection.unit_cost_column))
        if detection.extended_value_column:
            entry.extended_value = safe_decimal(row.get(detection.extended_value_column))
        if detection.location_column:
            entry.location = safe_str(row.get(detection.location_column))
        if detection.last_movement_date_column:
            entry.last_movement_date = safe_str(row.get(detection.last_movement_date_column))
        if detection.category_column:
            entry.category = safe_str(row.get(detection.category_column))
        if detection.selling_price_column:
            sp_raw = row.get(detection.selling_price_column)
            if sp_raw not in (None, ""):
                entry.selling_price = safe_decimal(sp_raw)
        entries.append(entry)
    return entries


# =============================================================================
# DATA QUALITY
# =============================================================================


def assess_inv_data_quality(
    entries: list[InventoryEntry],
    detection: InvColumnDetection,
) -> InvDataQuality:
    """Assess quality and completeness of inventory data.

    Delegates to shared data quality engine (Sprint 152).
    """
    configs: list[FieldQualityConfig] = [
        FieldQualityConfig(
            "identifier",
            lambda e: e.item_id or e.description,
            weight=0.25,
            issue_threshold=0.90,
            issue_template="Missing identifier on {unfilled} entries",
        ),
        FieldQualityConfig(
            "quantity",
            lambda e: e.quantity != 0,
            weight=0.30,
            issue_threshold=0.90,
            issue_template="{unfilled} entries have zero quantity",
        ),
    ]

    if detection.unit_cost_column:
        configs.append(FieldQualityConfig("unit_cost", lambda e: e.unit_cost != 0))
    if detection.extended_value_column:
        configs.append(FieldQualityConfig("extended_value", lambda e: e.extended_value != 0))
    if detection.location_column:
        configs.append(FieldQualityConfig("location", lambda e: e.location))
    if detection.last_movement_date_column:
        configs.append(
            FieldQualityConfig(
                "last_movement_date",
                lambda e: e.last_movement_date,
                issue_threshold=0.80,
                issue_template="Low movement date fill rate: {fill_pct}",
            )
        )
    if detection.category_column:
        configs.append(FieldQualityConfig("category", lambda e: e.category))

    result = _shared_assess_dq(entries, configs, optional_weight_pool=0.45, domain="inventory_testing")

    return InvDataQuality(
        completeness_score=result.completeness_score,
        field_fill_rates=result.field_fill_rates,
        detected_issues=result.detected_issues,
        total_rows=result.total_rows,
    )


# score_to_risk_tier is imported from shared.testing_enums (Sprint 152)


# =============================================================================
# TIER 1 — STRUCTURAL TESTS
# =============================================================================


def test_missing_required_fields(
    entries: list[InventoryEntry],
    config: InventoryTestingConfig,
) -> InvTestResult:
    """IN-01: Missing Required Fields.

    Flags entries missing critical register fields (identifier, quantity, cost/value).
    """
    if not config.missing_fields_enabled:
        return InvTestResult(
            test_name="Missing Required Fields",
            test_key="missing_fields",
            test_tier=TestTier.STRUCTURAL,
            entries_flagged=0,
            total_entries=len(entries),
            flag_rate=0.0,
            severity=Severity.LOW,
            description="Test disabled.",
            flagged_entries=[],
            skipped=True,
        )

    flagged: list[FlaggedInventoryItem] = []
    for e in entries:
        missing: list[str] = []
        if not e.item_id and not e.description:
            missing.append("identifier (item_id or description)")
        if e.quantity == 0 and e.extended_value == 0:
            missing.append("quantity")
        if e.unit_cost == 0 and e.extended_value == 0:
            missing.append("cost or value")

        if not missing:
            continue

        severity = Severity.HIGH if len(missing) >= MISSING_FIELDS_HIGH_COUNT else Severity.MEDIUM

        flagged.append(
            FlaggedInventoryItem(
                entry=e,
                test_name="Missing Required Fields",
                test_key="missing_fields",
                test_tier=TestTier.STRUCTURAL,
                severity=severity,
                issue=f"Missing fields: {', '.join(missing)} — {e.item_id or e.description or f'row {e.row_number}'}",
                confidence=0.90,
                details={"missing_fields": missing, "missing_count": len(missing)},
            )
        )

    flag_rate = len(flagged) / max(len(entries), 1)
    return InvTestResult(
        test_name="Missing Required Fields",
        test_key="missing_fields",
        test_tier=TestTier.STRUCTURAL,
        entries_flagged=len(flagged),
        total_entries=len(entries),
        flag_rate=flag_rate,
        severity=Severity.MEDIUM,
        description="Flags inventory entries missing critical register fields.",
        flagged_entries=flagged,
    )


def test_negative_values(
    entries: list[InventoryEntry],
    config: InventoryTestingConfig,
) -> InvTestResult:
    """IN-02: Negative Quantities or Costs.

    Flags items with negative quantity, unit cost, or extended value
    which may indicate data entry errors, returns, or adjustments.
    """
    if not config.negative_values_enabled:
        return InvTestResult(
            test_name="Negative Values",
            test_key="negative_values",
            test_tier=TestTier.STRUCTURAL,
            entries_flagged=0,
            total_entries=len(entries),
            flag_rate=0.0,
            severity=Severity.LOW,
            description="Test disabled.",
            flagged_entries=[],
            skipped=True,
        )

    flagged: list[FlaggedInventoryItem] = []
    for e in entries:
        issues_found: list[str] = []
        if e.quantity < 0:
            issues_found.append(f"negative quantity={e.quantity:,.2f}")
        if e.unit_cost < 0:
            issues_found.append(f"negative unit cost=${e.unit_cost:,.2f}")
        if e.extended_value < 0:
            issues_found.append(f"negative value=${e.extended_value:,.2f}")

        if not issues_found:
            continue

        amt = max(abs(e.extended_value), abs(e.unit_cost * Decimal(str(e.quantity))))
        severity = Severity.HIGH if amt > NEGATIVE_VALUE_HIGH_AMOUNT else Severity.MEDIUM

        flagged.append(
            FlaggedInventoryItem(
                entry=e,
                test_name="Negative Values",
                test_key="negative_values",
                test_tier=TestTier.STRUCTURAL,
                severity=severity,
                issue=f"Negative values: {'; '.join(issues_found)}"
                f" — {e.item_id or e.description or f'row {e.row_number}'}",
                confidence=0.95,
                details={"quantity": e.quantity, "unit_cost": e.unit_cost, "extended_value": e.extended_value},
            )
        )

    flag_rate = len(flagged) / max(len(entries), 1)
    return InvTestResult(
        test_name="Negative Values",
        test_key="negative_values",
        test_tier=TestTier.STRUCTURAL,
        entries_flagged=len(flagged),
        total_entries=len(entries),
        flag_rate=flag_rate,
        severity=Severity.HIGH,
        description="Flags items with negative quantity, unit cost, or extended value.",
        flagged_entries=flagged,
    )


def test_extended_value_mismatch(
    entries: list[InventoryEntry],
    config: InventoryTestingConfig,
) -> InvTestResult:
    """IN-03: Extended Value Mismatch.

    Flags items where quantity × unit_cost differs from extended_value
    by more than the configured tolerance (default 1%).
    """
    if not config.value_mismatch_enabled:
        return InvTestResult(
            test_name="Extended Value Mismatch",
            test_key="value_mismatch",
            test_tier=TestTier.STRUCTURAL,
            entries_flagged=0,
            total_entries=len(entries),
            flag_rate=0.0,
            severity=Severity.LOW,
            description="Test disabled.",
            flagged_entries=[],
            skipped=True,
        )

    flagged: list[FlaggedInventoryItem] = []
    # Sprint 829: a zero extended value is a mismatch when the register carries
    # extended values at all — qty 100 × $50 recorded at $0 was skipped here and
    # not caught by IN-09 either (that needs a zero unit cost too). When no row
    # has an extended value the column is absent and there is nothing to test.
    has_extended = any(e.extended_value != 0 for e in entries)
    # Sprint 1032: with no row to compare (no extended values, or no row with
    # both a quantity and a unit cost) the test did not run; it used to report
    # itself as run with nothing flagged.
    if not has_extended or not any(e.unit_cost != 0 and e.quantity != 0 for e in entries):
        return InvTestResult(
            test_name="Extended Value Mismatch",
            test_key="value_mismatch",
            test_tier=TestTier.STRUCTURAL,
            entries_flagged=0,
            total_entries=len(entries),
            flag_rate=0.0,
            severity=Severity.LOW,
            description="No item has a quantity, unit cost and extended value to compare.",
            flagged_entries=[],
            skipped=True,
        )

    for e in entries:
        if e.unit_cost == 0 or e.quantity == 0 or (e.extended_value == 0 and not has_extended):
            continue

        expected = Decimal(str(e.quantity)) * e.unit_cost
        if expected == 0:
            continue

        diff = abs(e.extended_value - expected)
        diff_pct = diff / abs(expected)

        if diff_pct <= config.value_mismatch_tolerance_pct and diff <= Decimal(
            str(config.value_mismatch_tolerance_abs)
        ):
            continue

        severity = (
            Severity.HIGH
            if diff > VALUE_MISMATCH_HIGH_AMOUNT
            else Severity.MEDIUM
            if diff > VALUE_MISMATCH_MEDIUM_AMOUNT
            else Severity.LOW
        )

        flagged.append(
            FlaggedInventoryItem(
                entry=e,
                test_name="Extended Value Mismatch",
                test_key="value_mismatch",
                test_tier=TestTier.STRUCTURAL,
                severity=severity,
                issue=f"Value mismatch: qty({e.quantity:,.2f}) × cost(${e.unit_cost:,.2f})"
                f" = ${expected:,.2f}, but extended=${e.extended_value:,.2f}"
                f" (diff ${diff:,.2f}, {diff_pct:.1%})"
                f" — {e.item_id or e.description or f'row {e.row_number}'}",
                confidence=0.90,
                details={
                    "expected_value": round(expected, 2),
                    "actual_value": round(e.extended_value, 2),
                    "difference": round(diff, 2),
                    "difference_pct": round(diff_pct, 4),
                },
            )
        )

    flag_rate = len(flagged) / max(len(entries), 1)
    return InvTestResult(
        test_name="Extended Value Mismatch",
        test_key="value_mismatch",
        test_tier=TestTier.STRUCTURAL,
        entries_flagged=len(flagged),
        total_entries=len(entries),
        flag_rate=flag_rate,
        severity=Severity.MEDIUM,
        description=f"Flags items where qty × unit cost differs from extended value by >{config.value_mismatch_tolerance_pct:.0%}.",
        flagged_entries=flagged,
    )


# =============================================================================
# TIER 2 — STATISTICAL TESTS
# =============================================================================


def test_unit_cost_outliers(
    entries: list[InventoryEntry],
    config: InventoryTestingConfig,
) -> InvTestResult:
    """IN-04: Unit Cost Outliers (Z-Score).

    Flags items with unit cost >2.5 standard deviations from the mean.
    """
    costs = [abs(e.unit_cost) for e in entries if e.unit_cost != 0]

    if len(costs) < config.cost_zscore_min_entries:
        return InvTestResult(
            test_name="Unit Cost Outliers",
            test_key="unit_cost_outliers",
            test_tier=TestTier.STATISTICAL,
            entries_flagged=0,
            total_entries=len(entries),
            flag_rate=0.0,
            severity=Severity.LOW,
            description=f"Requires at least {config.cost_zscore_min_entries} entries for statistical analysis.",
            flagged_entries=[],
            skipped=True,
        )

    mean = statistics.mean(costs)
    stdev = statistics.stdev(costs)
    if stdev == 0:
        return InvTestResult(
            test_name="Unit Cost Outliers",
            test_key="unit_cost_outliers",
            test_tier=TestTier.STATISTICAL,
            entries_flagged=0,
            total_entries=len(entries),
            flag_rate=0.0,
            severity=Severity.LOW,
            description="All unit costs identical — no variance to analyze.",
            flagged_entries=[],
            skipped=True,
        )

    flagged: list[FlaggedInventoryItem] = []
    for e in entries:
        if e.unit_cost == 0:
            continue
        z = abs(abs(e.unit_cost) - mean) / stdev
        if z < config.cost_zscore_threshold:
            continue

        severity = zscore_to_severity(float(z))

        flagged.append(
            FlaggedInventoryItem(
                entry=e,
                test_name="Unit Cost Outliers",
                test_key="unit_cost_outliers",
                test_tier=TestTier.STATISTICAL,
                severity=severity,
                issue=f"Outlier unit cost: ${abs(e.unit_cost):,.2f} (z-score: {z:.1f}, mean: ${mean:,.2f})"
                f" — {e.item_id or e.description or f'row {e.row_number}'}",
                confidence=min(0.60 + float(z) * 0.05, 0.95),
                details={"z_score": round(z, 2), "mean": round(mean, 2), "stdev": round(stdev, 2)},
            )
        )

    flag_rate = len(flagged) / max(len(entries), 1)
    return InvTestResult(
        test_name="Unit Cost Outliers",
        test_key="unit_cost_outliers",
        test_tier=TestTier.STATISTICAL,
        entries_flagged=len(flagged),
        total_entries=len(entries),
        flag_rate=flag_rate,
        severity=Severity.MEDIUM,
        description=f"Flags items with unit cost >{config.cost_zscore_threshold} standard deviations from mean.",
        flagged_entries=flagged,
    )


def test_quantity_outliers(
    entries: list[InventoryEntry],
    config: InventoryTestingConfig,
) -> InvTestResult:
    """IN-05: Quantity Outliers (Z-Score).

    Flags items with quantity >2.5 standard deviations from the mean.
    """
    qtys = [abs(e.quantity) for e in entries if e.quantity != 0]

    if len(qtys) < config.qty_zscore_min_entries:
        return InvTestResult(
            test_name="Quantity Outliers",
            test_key="quantity_outliers",
            test_tier=TestTier.STATISTICAL,
            entries_flagged=0,
            total_entries=len(entries),
            flag_rate=0.0,
            severity=Severity.LOW,
            description=f"Requires at least {config.qty_zscore_min_entries} entries for statistical analysis.",
            flagged_entries=[],
            skipped=True,
        )

    mean = statistics.mean(qtys)
    stdev = statistics.stdev(qtys)
    if stdev == 0:
        return InvTestResult(
            test_name="Quantity Outliers",
            test_key="quantity_outliers",
            test_tier=TestTier.STATISTICAL,
            entries_flagged=0,
            total_entries=len(entries),
            flag_rate=0.0,
            severity=Severity.LOW,
            description="All quantities identical — no variance to analyze.",
            flagged_entries=[],
            skipped=True,
        )

    flagged: list[FlaggedInventoryItem] = []
    for e in entries:
        if e.quantity == 0:
            continue
        z = abs(abs(e.quantity) - mean) / stdev
        if z < config.qty_zscore_threshold:
            continue

        severity = zscore_to_severity(z)

        flagged.append(
            FlaggedInventoryItem(
                entry=e,
                test_name="Quantity Outliers",
                test_key="quantity_outliers",
                test_tier=TestTier.STATISTICAL,
                severity=severity,
                issue=f"Outlier quantity: {abs(e.quantity):,.2f} (z-score: {z:.1f}, mean: {mean:,.2f})"
                f" — {e.item_id or e.description or f'row {e.row_number}'}",
                confidence=min(0.60 + z * 0.05, 0.95),
                details={"z_score": round(z, 2), "mean": round(mean, 2), "stdev": round(stdev, 2)},
            )
        )

    flag_rate = len(flagged) / max(len(entries), 1)
    return InvTestResult(
        test_name="Quantity Outliers",
        test_key="quantity_outliers",
        test_tier=TestTier.STATISTICAL,
        entries_flagged=len(flagged),
        total_entries=len(entries),
        flag_rate=flag_rate,
        severity=Severity.MEDIUM,
        description=f"Flags items with quantity >{config.qty_zscore_threshold} standard deviations from mean.",
        flagged_entries=flagged,
    )


def test_slow_moving_inventory(
    entries: list[InventoryEntry],
    config: InventoryTestingConfig,
) -> InvTestResult:
    """IN-06: Slow-Moving Inventory.

    Flags items where last movement date exceeds the threshold (default 180 days).
    Slow-moving inventory is an anomaly indicator for potential obsolescence risk.
    """
    entries_with_dates = [e for e in entries if e.last_movement_date]

    if not entries_with_dates:
        return InvTestResult(
            test_name="Slow-Moving Inventory",
            test_key="slow_moving",
            test_tier=TestTier.STATISTICAL,
            entries_flagged=0,
            total_entries=len(entries),
            flag_rate=0.0,
            severity=Severity.LOW,
            description="No movement dates available for slow-moving analysis.",
            flagged_entries=[],
            skipped=True,
        )

    # Sprint 1032: when no movement date can be read there is nothing to age.
    if all(_days_since(e.last_movement_date, config.reference_date) is None for e in entries_with_dates):
        return InvTestResult(
            test_name="Slow-Moving Inventory",
            test_key="slow_moving",
            test_tier=TestTier.STATISTICAL,
            entries_flagged=0,
            total_entries=len(entries),
            flag_rate=0.0,
            severity=Severity.LOW,
            description="No movement date could be read for slow-moving analysis.",
            flagged_entries=[],
            skipped=True,
        )

    flagged: list[FlaggedInventoryItem] = []
    for e in entries_with_dates:
        days = _days_since(e.last_movement_date, config.reference_date)
        if days is None or days <= config.slow_moving_days:
            continue

        value = abs(e.extended_value) if e.extended_value != 0 else abs(Decimal(str(e.quantity)) * e.unit_cost)
        if days > SLOW_MOVING_HIGH_DAYS:
            severity = Severity.HIGH
        elif days > SLOW_MOVING_MEDIUM_DAYS:
            severity = Severity.MEDIUM
        else:
            severity = Severity.LOW

        flagged.append(
            FlaggedInventoryItem(
                entry=e,
                test_name="Slow-Moving Inventory",
                test_key="slow_moving",
                test_tier=TestTier.STATISTICAL,
                severity=severity,
                issue=f"No movement for {days} days (threshold: {config.slow_moving_days})"
                f", value=${value:,.2f}"
                f" — {e.item_id or e.description or f'row {e.row_number}'}",
                confidence=0.80,
                details={
                    "days_since_movement": days,
                    "threshold_days": config.slow_moving_days,
                    "value": round(value, 2),
                },
            )
        )

    flag_rate = len(flagged) / max(len(entries), 1)
    return InvTestResult(
        test_name="Slow-Moving Inventory",
        test_key="slow_moving",
        test_tier=TestTier.STATISTICAL,
        entries_flagged=len(flagged),
        total_entries=len(entries),
        flag_rate=flag_rate,
        severity=Severity.MEDIUM,
        description=(
            f"Flags items with no movement for >{config.slow_moving_days} days — an obsolescence anomaly indicator. "
            f"Days measured to {(config.reference_date or date.today()).isoformat()} "
            f"({reference_date_label(config.reference_date_source)})."
        ),
        flagged_entries=flagged,
    )


def test_category_concentration(
    entries: list[InventoryEntry],
    config: InventoryTestingConfig,
) -> InvTestResult:
    """IN-07: Category Concentration.

    Flags if >50% of total inventory value is concentrated in a single category.
    """
    categorized = [(e, e.category) for e in entries if e.category]

    if not categorized:
        return InvTestResult(
            test_name="Category Concentration",
            test_key="category_concentration",
            test_tier=TestTier.STATISTICAL,
            entries_flagged=0,
            total_entries=len(entries),
            flag_rate=0.0,
            severity=Severity.LOW,
            description="No category data available for concentration analysis.",
            flagged_entries=[],
            skipped=True,
        )

    total_value = sum(
        abs(e.extended_value) if e.extended_value != 0 else abs(Decimal(str(e.quantity)) * e.unit_cost)
        for e, _ in categorized
    )
    if total_value == 0:
        return InvTestResult(
            test_name="Category Concentration",
            test_key="category_concentration",
            test_tier=TestTier.STATISTICAL,
            entries_flagged=0,
            total_entries=len(entries),
            flag_rate=0.0,
            severity=Severity.LOW,
            description="Zero total value — category concentration not applicable.",
            flagged_entries=[],
            skipped=True,
        )

    cat_values: dict[str, Decimal] = {}
    cat_entries: dict[str, list[InventoryEntry]] = {}
    for e, cat in categorized:
        val = abs(e.extended_value) if e.extended_value != 0 else abs(Decimal(str(e.quantity)) * e.unit_cost)
        cat_values[cat] = cat_values.get(cat, Decimal("0")) + val
        cat_entries.setdefault(cat, []).append(e)

    flagged: list[FlaggedInventoryItem] = []
    for cat, cat_val in cat_values.items():
        pct = float(cat_val / total_value)
        if pct <= config.category_concentration_threshold_pct:
            continue

        severity = Severity.HIGH if pct > CATEGORY_HIGH_SHARE else Severity.MEDIUM

        for e in cat_entries[cat]:
            flagged.append(
                FlaggedInventoryItem(
                    entry=e,
                    test_name="Category Concentration",
                    test_key="category_concentration",
                    test_tier=TestTier.STATISTICAL,
                    severity=severity,
                    issue=f"Category '{cat}' represents {pct:.1%} of total inventory value"
                    f" (${cat_val:,.2f}/${total_value:,.2f})"
                    f" — {e.item_id or e.description or f'row {e.row_number}'}",
                    confidence=0.75,
                    details={
                        "category": cat,
                        "category_value": round(cat_val, 2),
                        "total_value": round(total_value, 2),
                        "concentration_pct": round(pct, 4),
                    },
                )
            )

    flag_rate = len(flagged) / max(len(entries), 1)
    return InvTestResult(
        test_name="Category Concentration",
        test_key="category_concentration",
        test_tier=TestTier.STATISTICAL,
        entries_flagged=len(flagged),
        total_entries=len(entries),
        flag_rate=flag_rate,
        severity=Severity.MEDIUM,
        description=f"Flags if >{config.category_concentration_threshold_pct:.0%} of value is in a single category.",
        flagged_entries=flagged,
    )


# =============================================================================
# TIER 3 — ADVANCED TESTS
# =============================================================================


def test_duplicate_items(
    entries: list[InventoryEntry],
    config: InventoryTestingConfig,
) -> InvTestResult:
    """IN-08: Duplicate Item Detection.

    Flags (a) items with identical description + unit cost — one item entered
    twice under different IDs — and (b) the same item ID recorded twice at one
    location. Sprint 829: one SKU stocked at two locations is not a duplicate,
    and rows are never grouped on cost alone (with no description column every
    SKU priced $25 was one "duplicate ''").
    """
    if not config.duplicate_enabled:
        return InvTestResult(
            test_name="Duplicate Items",
            test_key="duplicate_items",
            test_tier=TestTier.ADVANCED,
            entries_flagged=0,
            total_entries=len(entries),
            flag_rate=0.0,
            severity=Severity.LOW,
            description="Test disabled.",
            flagged_entries=[],
            skipped=True,
        )

    def _norm(x: Optional[str]) -> str:
        return (x or "").strip().lower()

    groups: dict[tuple, list[InventoryEntry]] = {}
    for e in entries:
        desc = _norm(e.description)
        if desc:
            groups.setdefault(("desc", round(e.unit_cost, 2), desc), []).append(e)
        if _norm(e.item_id):
            groups.setdefault(("id", _norm(e.item_id), _norm(e.location)), []).append(e)

    def _same_sku_across_locations(group: list[InventoryEntry]) -> bool:
        ids = {_norm(e.item_id) for e in group}
        locations = [_norm(e.location) for e in group]
        return len(ids) == 1 and "" not in ids and len(set(locations)) == len(locations)

    seen_rows: set[int] = set()
    flagged: list[FlaggedInventoryItem] = []
    for key, group in groups.items():
        if len(group) < 2 or (key[0] == "desc" and _same_sku_across_locations(group)):
            continue
        group = [e for e in group if e.row_number not in seen_rows]
        if len(group) < 2:
            continue
        seen_rows.update(e.row_number for e in group)
        cost = round(group[0].unit_cost, 2)
        desc = (group[0].description or group[0].item_id or "").lower().strip()
        value = sum(
            (
                abs(e.extended_value) if e.extended_value != 0 else abs(Decimal(str(e.quantity)) * e.unit_cost)
                for e in group
            ),
            Decimal("0"),
        )
        severity = Severity.HIGH if value > DUPLICATE_HIGH_AMOUNT else Severity.MEDIUM

        for e in group:
            flagged.append(
                FlaggedInventoryItem(
                    entry=e,
                    test_name="Duplicate Items",
                    test_key="duplicate_items",
                    test_tier=TestTier.ADVANCED,
                    severity=severity,
                    issue=f"Potential duplicate: '{desc}' @ ${abs(cost):,.2f}"
                    f" ({len(group)} occurrences, total value=${value:,.2f})",
                    confidence=0.85,
                    details={
                        "duplicate_count": len(group),
                        "unit_cost": cost,
                        "description": desc,
                        "group_total_value": round(value, 2),
                    },
                )
            )

    flag_rate = len(flagged) / max(len(entries), 1)
    return InvTestResult(
        test_name="Duplicate Items",
        test_key="duplicate_items",
        test_tier=TestTier.ADVANCED,
        entries_flagged=len(flagged),
        total_entries=len(entries),
        flag_rate=flag_rate,
        severity=Severity.HIGH,
        description="Flags items with identical description and unit cost, and item IDs repeated at one location.",
        flagged_entries=flagged,
    )


def test_zero_value_items(
    entries: list[InventoryEntry],
    config: InventoryTestingConfig,
) -> InvTestResult:
    """IN-09: Zero-Value Items with Quantity.

    Flags items that have quantity on hand but zero extended value,
    which may indicate items written down to zero or pricing data issues.
    This is an anomaly indicator, not an NRV determination.
    """
    if not config.zero_value_enabled:
        return InvTestResult(
            test_name="Zero-Value Items",
            test_key="zero_value_items",
            test_tier=TestTier.ADVANCED,
            entries_flagged=0,
            total_entries=len(entries),
            flag_rate=0.0,
            severity=Severity.LOW,
            description="Test disabled.",
            flagged_entries=[],
            skipped=True,
        )

    flagged: list[FlaggedInventoryItem] = []
    for e in entries:
        if e.quantity == 0:
            continue

        has_value = (e.extended_value != 0) or (e.unit_cost != 0)
        if has_value:
            continue

        severity = Severity.MEDIUM if abs(e.quantity) > ZERO_VALUE_MEDIUM_QUANTITY else Severity.LOW

        flagged.append(
            FlaggedInventoryItem(
                entry=e,
                test_name="Zero-Value Items",
                test_key="zero_value_items",
                test_tier=TestTier.ADVANCED,
                severity=severity,
                issue=f"Quantity={e.quantity:,.2f} but zero value"
                f" — {e.item_id or e.description or f'row {e.row_number}'}",
                confidence=0.80,
                details={"quantity": e.quantity, "unit_cost": e.unit_cost, "extended_value": e.extended_value},
            )
        )

    flag_rate = len(flagged) / max(len(entries), 1)
    return InvTestResult(
        test_name="Zero-Value Items",
        test_key="zero_value_items",
        test_tier=TestTier.ADVANCED,
        entries_flagged=len(flagged),
        total_entries=len(entries),
        flag_rate=flag_rate,
        severity=Severity.MEDIUM,
        description="Flags items with quantity on hand but zero value — a potential pricing anomaly indicator.",
        flagged_entries=flagged,
    )


# =============================================================================
# TEST BATTERY + SCORING
# =============================================================================


def test_lcm_nrv_indicator(
    entries: list[InventoryEntry],
    config: InventoryTestingConfig,
) -> InvTestResult:
    """IN-T10: Lower-of-Cost-or-Market / Net Realizable Value indicator.

    Sprint 682 — IAS 2 ¶9 / ASC 330-10 require inventory carrying
    amounts to be no greater than the lower of cost and net realizable
    value (IAS 2) / market (ASC 330 for LIFO/retail, NRV for
    everything else as of ASU 2015-11). When a selling price or NRV
    column is available in the register, flag items where unit cost
    exceeds the selling price (after an expected margin floor) — the
    item may be impaired or mis-priced.

    Runs only when ``selling_price`` is populated on at least one row.
    Without it, the test emits a skipped result so the result-slot count
    remains stable in consumer dashboards.

    Threshold: unit_cost > selling_price × (1 − margin_floor). Default
    margin_floor = 10% (i.e., items priced within 10% of cost are
    already pressured; items priced BELOW cost are underwater).
    """
    # Consider the test inactive if no entries carry a selling price.
    has_selling_price = any(e.selling_price is not None for e in entries)
    if not has_selling_price:
        return InvTestResult(
            test_name="LCM / NRV Indicator",
            test_key="lcm_nrv_indicator",
            test_tier=TestTier.ADVANCED,
            entries_flagged=0,
            total_entries=len(entries),
            flag_rate=0.0,
            severity=Severity.LOW,
            description=(
                "No Selling Price / NRV column detected. "
                "IN-T10 requires selling_price (or NRV) to evaluate IAS 2.9 / "
                "ASC 330-10 carrying-amount compliance."
            ),
            flagged_entries=[],
            skipped=True,
        )

    # Sprint 1032: a selling-price column with no positive price beside a
    # positive unit cost leaves nothing to compare; the test did not run.
    if not any(e.selling_price is not None and e.selling_price > 0 and e.unit_cost > 0 for e in entries):
        return InvTestResult(
            test_name="LCM / NRV Indicator",
            test_key="lcm_nrv_indicator",
            test_tier=TestTier.ADVANCED,
            entries_flagged=0,
            total_entries=len(entries),
            flag_rate=0.0,
            severity=Severity.LOW,
            description="No item has both a positive selling price and a positive unit cost to compare.",
            flagged_entries=[],
            skipped=True,
        )

    margin_floor = NRV_MARGIN_FLOOR
    flagged: list[FlaggedInventoryItem] = []

    for e in entries:
        if e.selling_price is None or e.selling_price <= 0:
            continue
        if e.unit_cost <= 0:
            continue
        # Threshold: unit_cost exceeds price * (1 - margin_floor).
        # Equivalent to: margin = (price - cost) / price < margin_floor.
        threshold_price = e.selling_price * (Decimal("1") - margin_floor)
        if e.unit_cost <= threshold_price:
            continue

        if e.unit_cost > e.selling_price:
            severity = Severity.HIGH  # Underwater — direct impairment signal
            issue_text = (
                f"Unit cost ${e.unit_cost:,.2f} exceeds selling price "
                f"${e.selling_price:,.2f} — item is underwater and likely "
                "requires write-down per IAS 2.9 / ASC 330-10."
            )
        else:
            severity = Severity.MEDIUM  # Margin < floor
            margin = float((e.selling_price - e.unit_cost) / e.selling_price)
            issue_text = (
                f"Margin {margin:.1%} below {float(margin_floor):.0%} floor "
                f"(cost ${e.unit_cost:,.2f} vs. price ${e.selling_price:,.2f}) "
                "— review for NRV adequacy."
            )

        flagged.append(
            FlaggedInventoryItem(
                entry=e,
                test_name="LCM / NRV Indicator",
                test_key="lcm_nrv_indicator",
                test_tier=TestTier.ADVANCED,
                severity=severity,
                issue=issue_text,
                confidence=0.85,
                details={
                    "unit_cost": float(e.unit_cost),
                    "selling_price": float(e.selling_price),
                    "margin_pct": (
                        float((e.selling_price - e.unit_cost) / e.selling_price) if e.selling_price > 0 else None
                    ),
                    "margin_floor": float(margin_floor),
                },
            )
        )

    flag_rate = len(flagged) / max(len(entries), 1)
    return InvTestResult(
        test_name="LCM / NRV Indicator",
        test_key="lcm_nrv_indicator",
        test_tier=TestTier.ADVANCED,
        entries_flagged=len(flagged),
        total_entries=len(entries),
        flag_rate=flag_rate,
        severity=Severity.HIGH if flagged else Severity.LOW,
        description=(
            "Flags items with unit_cost > selling_price × (1 − 10% margin floor). "
            "IAS 2.9 / ASC 330-10 LCM/NRV carrying-amount check."
        ),
        flagged_entries=flagged,
    )


@with_parse_memo
def run_inv_test_battery(
    entries: list[InventoryEntry],
    config: Optional[InventoryTestingConfig] = None,
) -> list[InvTestResult]:
    """Run the inventory test battery declared in tools_registry.py.

    IN-T10 (LCM/NRV Indicator) is optional on the selling_price column.
    """
    if config is None:
        config = InventoryTestingConfig()

    return [
        # Tier 1 — Structural
        test_missing_required_fields(entries, config),
        test_negative_values(entries, config),
        test_extended_value_mismatch(entries, config),
        # Tier 2 — Statistical
        test_unit_cost_outliers(entries, config),
        test_quantity_outliers(entries, config),
        test_slow_moving_inventory(entries, config),
        test_category_concentration(entries, config),
        # Tier 3 — Advanced
        test_duplicate_items(entries, config),
        test_zero_value_items(entries, config),
        test_lcm_nrv_indicator(entries, config),  # Sprint 682: IN-T10
    ]


def calculate_inv_composite_score(
    test_results: list[InvTestResult],
    total_entries: int,
) -> InvCompositeScore:
    """Calculate composite diagnostic score from inventory test results.

    Delegates to shared test aggregator (Sprint 152).
    """
    result = _shared_calc_cs(test_results, total_entries)

    return InvCompositeScore(
        score=result.score,
        risk_tier=result.risk_tier,
        tests_run=result.tests_run,
        total_entries=result.total_entries,
        total_flagged=result.total_flagged,
        flag_rate=result.flag_rate,
        flags_by_severity=result.flags_by_severity,
        top_findings=result.top_findings,
        top_flags=[{**f, "tool": "inventory_testing"} for f in result.top_flags],
        score_basis=result.score_basis,
    )


# =============================================================================
# MAIN ENTRY POINT
# =============================================================================


_INV_OVERRIDABLE_COLUMNS: tuple[str, ...] = (
    "item_id_column",
    "description_column",
    "quantity_column",
    "unit_cost_column",
    "extended_value_column",
    "location_column",
    "last_movement_date_column",
    "category_column",
    "selling_price_column",  # Sprint 829: IN-T10 was not overridable either
)


class InventoryTestingEngine(AuditEngineBase):
    """Inventory testing engine — Sprint 727a migration onto AuditEngineBase.

    Behavioral parity with the pre-migration ``run_inventory_testing`` is
    guaranteed by the fact that each abstract method delegates to the same
    module-level helpers the procedural function used. The subclass adds no
    new logic; it only conforms the call sequence to the shared 10-step
    pipeline so the engine inherits future framework improvements (e.g.,
    instrumentation hooks, error semantics) without per-engine plumbing.
    """

    methodology_tool = "inventory_testing"

    def __init__(self, config: Optional[InventoryTestingConfig] = None):
        super().__init__(config or InventoryTestingConfig())

    def detect_columns(self, column_names: list[str]) -> Any:
        return detect_inv_columns(column_names)

    OVERRIDABLE_COLUMNS = _INV_OVERRIDABLE_COLUMNS

    def parse_data(self, rows: list[dict], detection: Any) -> list:
        return parse_inv_entries(rows, detection)

    def run_quality_checks(self, entries: list, detection: Any) -> Any:
        return assess_inv_data_quality(entries, detection)

    def run_tests(self, entries: list) -> Any:
        return run_inv_test_battery(entries, self.config)

    def compute_score(self, test_results: list, entry_count: int) -> Any:
        return calculate_inv_composite_score(test_results, entry_count)

    def build_result(
        self,
        composite: Any,
        test_output: Any,
        data_quality: Any,
        detection: Any,
        entries: list,
        enrichment: Any,
    ) -> Any:
        return InvTestingResult(
            composite_score=composite,
            test_results=test_output,
            data_quality=data_quality,
            column_detection=detection,
        )


@with_parse_memo
def run_inventory_testing(
    rows: list[dict],
    column_names: list[str],
    config: Optional[InventoryTestingConfig] = None,
    column_mapping: Optional[dict] = None,
) -> InvTestingResult:
    """Run the complete inventory testing pipeline.

    Sprint 727a: refactored to construct ``InventoryTestingEngine`` and call
    ``run_pipeline()``. Caller-facing signature and behavior unchanged — the
    procedural body became the engine's abstract-method delegations.
    """
    engine = InventoryTestingEngine(config)
    result: InvTestingResult = engine.run_pipeline(rows, column_names, column_mapping)
    return result


# =============================================================================
# Sprint 700/703: Anomaly-framework contract registration
# =============================================================================
from shared.engine_contract import DetectionPreconditions, EngineInputContract

ENGINE_CONTRACT = EngineInputContract(
    tool="inventory",
    required_columns=frozenset({"Unit Cost", "Quantity"}),
    optional_columns=frozenset({"Item ID", "Description", "Category", "Extended Value", "Last Transaction Date"}),
    entry_point="inventory_testing_engine.run_inventory_testing",
    detection_targets={
        "missing_fields": DetectionPreconditions(
            requires_columns=frozenset(),
            scope="standalone",
            description=(
                "IN-01: identifier (item_id OR description), quantity, and "
                "cost/value are all required. Category and date are optional."
            ),
            emits_fields=frozenset({"entries_flagged", "flagged_entries"}),
        ),
        "duplicate_items": DetectionPreconditions(
            requires_columns=frozenset({"Unit Cost", "Description"}),
            scope="standalone",
            description=(
                "IN-08: dedups on (unit_cost, description). A distinct "
                "Item ID with the same tuple is flagged as double-counted."
            ),
            emits_fields=frozenset({"entries_flagged", "flagged_entries"}),
        ),
    },
)
