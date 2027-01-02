"""
Paciolus API — Testing Tool Response Models

Typed Pydantic models replacing response_model=dict for:
- Journal Entry Testing (JE)
- AP Payment Testing (AP)
- Bank Reconciliation
- Three-Way Match (TWM)
- AR Aging Analysis
- Payroll Testing
- Revenue Testing
- Fixed Asset Testing
- Inventory Testing
"""

from decimal import Decimal
from typing import Any, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

# Amounts validate as Decimal and go out as exact JSON numbers (a float field would round to 17 digits).
from shared.exact_json import ExactMoney
from shared.methodology_schemas import MethodologyRecordModel

# ═══════════════════════════════════════════════════════════════
# Shared Models (reused across tools)
# ═══════════════════════════════════════════════════════════════


class RuleParameterResponse(BaseModel):
    """One threshold a test or rule ran with, as labelled text."""

    label: str
    value: str


class TopFlagResponse(BaseModel):
    """One listed flag with explicit tool and test identifiers."""

    tool: str
    test_key: str
    text: str


class CompositeScoreResponse(BaseModel):
    """Testing composite score — shared by JE and AP."""

    score: float
    risk_tier: Literal["low", "moderate", "elevated", "high"]
    tests_run: int
    total_entries: int
    total_flagged: int
    flag_rate: float
    flags_by_severity: dict[str, int]
    top_findings: list[str]
    top_flags: list[TopFlagResponse] = []
    # Reasons a severity floor raised the score (Paciolus convention).
    score_basis: list[str] = []


class DataQualityResponse(BaseModel):
    """Data quality assessment — shared by JE and AP."""

    # A percentage, 0–100, for every tool.
    completeness_score: float = Field(ge=0, le=100)
    field_fill_rates: dict[str, float]
    detected_issues: list[str]
    total_rows: int


class BenfordAnalysisResponse(BaseModel):
    """Benford's Law first-digit analysis — shared by JE, Payroll and Revenue."""

    passed_prechecks: bool
    precheck_message: Optional[str] = None
    eligible_count: int
    total_count: int
    expected_distribution: dict[str, float]
    actual_distribution: dict[str, float]
    actual_counts: dict[str, int]
    deviation_by_digit: dict[str, float]
    mad: float
    chi_squared: float
    conformity_level: str
    most_deviated_digits: list[int]


# ═══════════════════════════════════════════════════════════════
# Journal Entry Testing
# ═══════════════════════════════════════════════════════════════


class JournalEntryResponse(BaseModel):
    """Individual parsed journal entry."""

    entry_id: Optional[str] = None
    entry_date: Optional[str] = None
    posting_date: Optional[str] = None
    account: str
    description: Optional[str] = None
    debit: Optional[ExactMoney] = None
    credit: Optional[ExactMoney] = None
    posted_by: Optional[str] = None
    source: Optional[str] = None
    reference: Optional[str] = None
    currency: Optional[str] = None
    row_number: int


class JEFlaggedEntryResponse(BaseModel):
    """Flagged journal entry with test metadata."""

    entry: JournalEntryResponse
    test_name: str
    test_key: str
    test_tier: Literal["structural", "statistical", "advanced"]
    severity: Literal["high", "medium", "low"]
    issue: str
    confidence: float
    details: Optional[dict[str, Any]] = None


class JEPairGroupMemberResponse(BaseModel):
    """One row of a reciprocal pair group."""

    row_number: int
    side: Literal["debit", "credit", "both"]
    date: str
    entry_id: Optional[str] = None
    account: str


class JEPairGroupResponse(BaseModel):
    """Rows of one amount that pair with one another, listed once.

    Every pair is rebuilt from ``members`` with ``rule``: each flagged entry of
    the test names its group in ``details.pair_group`` and carries its
    ``details.partner_count``; no pair is listed separately.
    """

    group_id: str
    amount: ExactMoney
    window_days: int
    dates: list[str]
    rule: str
    members: list[JEPairGroupMemberResponse]
    pair_count: int


class FlagListingResponse(BaseModel):
    """How many flags a capped list shows of how many the test flagged.

    Present only on a test whose list was cut at its cap; ``cap`` is the run's
    value and ``selection`` the rule that chose the listed flags.
    """

    shown: int
    flagged: int
    cap: int
    selection: str
    # Every flag of the test by severity, listed or not.
    by_severity: Optional[dict[str, int]] = None


class RepresentativeGroupResponse(BaseModel):
    """A group of which a test flags only the largest few entries."""

    group: str
    shown: int
    of: int
    text: str


class JETestResultResponse(BaseModel):
    """Single JE test result with flagged entries."""

    test_name: str
    test_key: str
    test_tier: Literal["structural", "statistical", "advanced"]
    entries_flagged: int
    total_entries: int
    flag_rate: float
    severity: Literal["high", "medium", "low"]
    description: str
    flagged_entries: list[JEFlaggedEntryResponse]
    skipped: bool = False
    skip_reason: Optional[str] = None
    # Groups of which only the largest few are flagged.
    representative: Optional[list[RepresentativeGroupResponse]] = None
    # Present when the list was cut at its cap.
    listing: Optional[FlagListingResponse] = None
    # The reciprocal-entries test's pair groups (absent on other tests).
    pair_groups: Optional[list[JEPairGroupResponse]] = None
    # The thresholds this test ran with (shared/rule_basis.py).
    parameters: list[RuleParameterResponse] = []


class GLColumnDetectionResponse(BaseModel):
    """GL column auto-detection result."""

    date_column: Optional[str] = None
    account_column: Optional[str] = None
    debit_column: Optional[str] = None
    credit_column: Optional[str] = None
    amount_column: Optional[str] = None
    entry_date_column: Optional[str] = None
    posting_date_column: Optional[str] = None
    description_column: Optional[str] = None
    reference_column: Optional[str] = None
    posted_by_column: Optional[str] = None
    source_column: Optional[str] = None
    currency_column: Optional[str] = None
    entry_id_column: Optional[str] = None
    has_dual_dates: bool
    has_separate_debit_credit: bool
    overall_confidence: float
    requires_mapping: bool
    all_columns: list[str]
    detection_notes: list[str]


class MultiCurrencyWarningResponse(BaseModel):
    """Multi-currency detection warning."""

    currencies_found: list[str]
    primary_currency: Optional[str] = None
    entry_counts_by_currency: dict[str, int]
    warning_message: str


class SamplingStratumResponse(BaseModel):
    """Stratified sampling stratum."""

    name: str
    criteria: str
    population_size: int
    sample_size: int
    sampled_rows: list[int]


class SamplingResultResponse(BaseModel):
    """Stratified sampling result — standalone endpoint response."""

    total_population: int
    total_sampled: int
    strata: list[SamplingStratumResponse]
    sampled_entries: list[JournalEntryResponse]
    sampling_seed: str
    parameters: dict[str, Any]


class SettingIgnoredResponse(BaseModel):
    """A saved testing setting that was not applied, and why."""

    key: str
    reason: str


# Saved practice-settings thresholds that differ from the engine
# default (field -> value), and saved keys that were not applied.
SettingsAppliedValue = bool | int | float | list[float]


class JETestingResponse(BaseModel):
    """Complete journal entry testing response.

    Uses extra='ignore' — unknown fields silently dropped.
    """

    model_config = ConfigDict(extra="ignore")

    composite_score: CompositeScoreResponse
    test_results: list[JETestResultResponse]
    data_quality: Optional[DataQualityResponse] = None
    multi_currency_warning: Optional[MultiCurrencyWarningResponse] = None
    column_detection: Optional[GLColumnDetectionResponse] = None
    benford_result: Optional[BenfordAnalysisResponse] = None
    sampling_result: Optional[dict[str, Any]] = None
    # What this run applied; the exports print it.
    methodology: Optional[MethodologyRecordModel] = None
    settings_applied: dict[str, SettingsAppliedValue] = {}
    settings_ignored: list[SettingIgnoredResponse] = []


# ═══════════════════════════════════════════════════════════════
# AP Payment Testing
# ═══════════════════════════════════════════════════════════════


class APPaymentResponse(BaseModel):
    """Individual parsed AP payment entry."""

    invoice_number: Optional[str] = None
    invoice_date: Optional[str] = None
    payment_date: Optional[str] = None
    vendor_name: str
    vendor_id: Optional[str] = None
    amount: ExactMoney
    check_number: Optional[str] = None
    description: Optional[str] = None
    gl_account: Optional[str] = None
    payment_method: Optional[str] = None
    row_number: int


class APFlaggedEntryResponse(BaseModel):
    """Flagged AP payment entry with test metadata."""

    entry: APPaymentResponse
    test_name: str
    test_key: str
    test_tier: Literal["structural", "statistical", "advanced"]
    severity: Literal["high", "medium", "low"]
    issue: str
    confidence: float
    details: Optional[dict[str, Any]] = None


class APTestResultResponse(BaseModel):
    """Single AP test result with flagged entries."""

    test_name: str
    test_key: str
    test_tier: Literal["structural", "statistical", "advanced"]
    entries_flagged: int
    total_entries: int
    flag_rate: float
    severity: Literal["high", "medium", "low"]
    description: str
    flagged_entries: list[APFlaggedEntryResponse]
    skipped: bool = False
    skip_reason: Optional[str] = None
    # Present when the list was cut at its cap.
    listing: Optional[FlagListingResponse] = None


class APColumnDetectionResponse(BaseModel):
    """AP column auto-detection result."""

    vendor_name_column: Optional[str] = None
    amount_column: Optional[str] = None
    payment_date_column: Optional[str] = None
    invoice_number_column: Optional[str] = None
    invoice_date_column: Optional[str] = None
    vendor_id_column: Optional[str] = None
    check_number_column: Optional[str] = None
    description_column: Optional[str] = None
    gl_account_column: Optional[str] = None
    payment_method_column: Optional[str] = None
    po_number_column: Optional[str] = None
    has_dual_dates: bool
    has_check_numbers: bool
    overall_confidence: float
    requires_mapping: bool
    all_columns: list[str]
    detection_notes: list[str]


class DuplicatePaymentVendorRateResponse(BaseModel):
    """One vendor's duplicate-payment rate."""

    vendor: str
    duplicate_payments: int
    total_payments: int
    duplicate_rate: float


class DuplicatePaymentMonthResponse(BaseModel):
    month: str
    duplicate_payments: int


class DuplicatePaymentSummaryResponse(BaseModel):
    """AP ``duplicate_payment_summary`` — the memo's Duplicate Payment Recovery Summary."""

    exact_duplicate_count: int
    fuzzy_duplicate_count: int
    recovery_value_total: ExactMoney
    vendor_rates: list[DuplicatePaymentVendorRateResponse] = []
    monthly_trend: list[DuplicatePaymentMonthResponse] = []
    distinct_flagged_payments: int = 0


class APTestingResponse(BaseModel):
    """Complete AP payment testing response.

    Uses extra='ignore' — unknown fields silently dropped.
    """

    model_config = ConfigDict(extra="ignore")

    composite_score: CompositeScoreResponse
    test_results: list[APTestResultResponse]
    data_quality: Optional[DataQualityResponse] = None
    column_detection: Optional[APColumnDetectionResponse] = None
    methodology: Optional[MethodologyRecordModel] = None
    settings_applied: dict[str, SettingsAppliedValue] = {}
    settings_ignored: list[SettingIgnoredResponse] = []
    # Declared so the response model does not drop it.
    duplicate_payment_summary: Optional[DuplicatePaymentSummaryResponse] = None


# ═══════════════════════════════════════════════════════════════
# Bank Reconciliation
# ═══════════════════════════════════════════════════════════════


class TransactionResponse(BaseModel):
    """Bank or ledger transaction."""

    date: Optional[str] = None
    description: str
    amount: ExactMoney
    reference: Optional[str] = None
    row_number: int


class ReconciliationMatchResponse(BaseModel):
    """Single reconciliation match pair."""

    bank_txn: Optional[TransactionResponse] = None
    ledger_txn: Optional[TransactionResponse] = None
    # Includes "split" (one bank txn to 2-4 ledger txns): without it here, a result containing a split fails
    # response validation.
    match_type: Literal["matched", "bank_only", "ledger_only", "split"]
    match_confidence: float
    # Every ledger txn in a split (ledger_txn is the first).
    ledger_txns: Optional[list[TransactionResponse]] = None
    # Set on a bank_only item whose split search was capped.
    split_search_limited: Optional[bool] = None


class ReconciliationSummaryResponse(BaseModel):
    """Reconciliation summary with match statistics."""

    matched_count: int
    matched_amount: ExactMoney
    bank_only_count: int
    bank_only_amount: ExactMoney
    ledger_only_count: int
    ledger_only_amount: ExactMoney
    reconciling_difference: ExactMoney
    total_bank: ExactMoney
    total_ledger: ExactMoney
    matches: list[ReconciliationMatchResponse]


class BankColumnDetectionResponse(BaseModel):
    """Bank/ledger column auto-detection result."""

    date_column: Optional[str] = None
    amount_column: Optional[str] = None
    description_column: Optional[str] = None
    reference_column: Optional[str] = None
    balance_column: Optional[str] = None
    overall_confidence: float
    requires_mapping: bool
    all_columns: list[str]
    detection_notes: list[str]


class SplitSearchDisclosureResponse(BaseModel):
    """Bounds the split-match search ran under (Paciolus convention)."""

    date_window_days: int
    max_candidates: int
    max_set_size: int
    limited_count: int
    note: str


class SuggestedJournalEntryResponse(BaseModel):
    """A proposed JE for an unmatched bank-only item.

    The engine classifies the bank description and proposes a generic
    debit / credit pair; it books nothing -- the practitioner reviews,
    maps to the client's chart of accounts, and posts.
    """

    bank_txn: TransactionResponse
    kind: Literal[
        "bank_fee",
        "interest_income",
        "interest_expense",
        "nsf_charge",
        "wire_fee",
        "service_charge",
        "overdraft",
        "other",
    ]
    debit_account: str
    credit_account: str
    amount: ExactMoney
    description: str
    confidence: float


class BankRecResponse(BaseModel):
    """Complete bank reconciliation response."""

    summary: ReconciliationSummaryResponse
    bank_column_detection: BankColumnDetectionResponse
    ledger_column_detection: BankColumnDetectionResponse
    rec_tests: Optional[list[dict]] = None
    outstanding_aging: Optional[list[dict]] = None
    composite_score: Optional[dict] = None
    # The thresholds the engine actually applied (materiality / performance materiality / amount tolerance /
    # date tolerance) plus a ``materiality_source`` tag of "caller" or "default".  Decimal values are
    # stringified to preserve precision.
    active_thresholds: Optional[dict] = None
    split_search: Optional[SplitSearchDisclosureResponse] = None
    # Declared so FastAPI's response_model does not drop them.
    suggested_journal_entries: Optional[list[SuggestedJournalEntryResponse]] = None
    methodology: Optional[MethodologyRecordModel] = None


# ═══════════════════════════════════════════════════════════════
# Three-Way Match
# ═══════════════════════════════════════════════════════════════


class PurchaseOrderResponse(BaseModel):
    """Individual purchase order."""

    po_number: Optional[str] = None
    vendor: str
    description: str
    quantity: float
    unit_price: ExactMoney
    total_amount: ExactMoney
    order_date: Optional[str] = None
    expected_delivery: Optional[str] = None
    approver: Optional[str] = None
    department: Optional[str] = None
    row_number: int


class InvoiceResponse(BaseModel):
    """Individual invoice."""

    invoice_number: Optional[str] = None
    po_reference: Optional[str] = None
    vendor: str
    description: str
    quantity: float
    unit_price: ExactMoney
    total_amount: ExactMoney
    invoice_date: Optional[str] = None
    due_date: Optional[str] = None
    row_number: int


class ReceiptResponse(BaseModel):
    """Individual receipt."""

    receipt_number: Optional[str] = None
    po_reference: Optional[str] = None
    invoice_reference: Optional[str] = None
    vendor: str
    description: str
    quantity_received: float
    receipt_date: Optional[str] = None
    received_by: Optional[str] = None
    condition: Optional[str] = None
    row_number: int


class MatchVarianceResponse(BaseModel):
    """Variance between matched documents."""

    field: str
    vendor: Optional[str] = None
    po_number: Optional[str] = None
    invoice_number: Optional[str] = None
    po_value: Optional[float] = None
    invoice_value: Optional[float] = None
    receipt_value: Optional[float] = None
    variance_amount: float
    variance_pct: float
    severity: Literal["high", "medium", "low"]


class ThreeWayMatchItemResponse(BaseModel):
    """Single three-way match result (full or partial)."""

    po: Optional[PurchaseOrderResponse] = None
    invoice: Optional[InvoiceResponse] = None
    receipt: Optional[ReceiptResponse] = None
    match_type: Literal["exact_po", "fuzzy", "partial"]
    match_confidence: float
    variances: list[MatchVarianceResponse]


class UnmatchedDocumentResponse(BaseModel):
    """Unmatched PO, invoice, or receipt."""

    document: dict[str, Any]
    document_type: Literal["purchase_order", "invoice", "receipt"]
    reason: str


class ThreeWayMatchSummaryResponse(BaseModel):
    """Summary statistics for three-way match."""

    total_pos: int
    total_invoices: int
    total_receipts: int
    full_match_count: int
    partial_match_count: int
    full_match_rate: float
    partial_match_rate: float
    total_po_amount: ExactMoney
    total_invoice_amount: ExactMoney
    total_receipt_amount: Optional[ExactMoney] = None  # receipt files carry quantities, not amounts
    net_variance: ExactMoney
    material_variances_count: int
    risk_assessment: Literal["low", "medium", "high"]


class ThreeWayMatchDataQualityResponse(BaseModel):
    """Data quality assessment for three-way match."""

    po_count: int
    invoice_count: int
    receipt_count: int
    po_vendor_fill_rate: float
    po_amount_fill_rate: float
    po_number_fill_rate: float
    invoice_vendor_fill_rate: float
    invoice_amount_fill_rate: float
    invoice_number_fill_rate: float
    invoice_po_ref_fill_rate: float
    receipt_vendor_fill_rate: float
    receipt_qty_fill_rate: float
    receipt_po_ref_fill_rate: float
    overall_quality_score: float
    detected_issues: list[str]


class ThreeWayMatchConfigResponse(BaseModel):
    """Three-way match configuration parameters."""

    amount_tolerance: float
    quantity_tolerance: float
    date_window_days: int
    fuzzy_vendor_threshold: float
    enable_fuzzy_matching: bool
    price_variance_threshold: float
    fuzzy_composite_threshold: float


class POColumnDetectionResponse(BaseModel):
    """PO column auto-detection result."""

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
    overall_confidence: float
    all_columns: list[str]
    detection_notes: list[str]
    requires_mapping: bool


class InvoiceColumnDetectionResponse(BaseModel):
    """Invoice column auto-detection result."""

    invoice_number_column: Optional[str] = None
    po_reference_column: Optional[str] = None
    vendor_column: Optional[str] = None
    description_column: Optional[str] = None
    quantity_column: Optional[str] = None
    unit_price_column: Optional[str] = None
    total_amount_column: Optional[str] = None
    invoice_date_column: Optional[str] = None
    due_date_column: Optional[str] = None
    overall_confidence: float
    all_columns: list[str]
    detection_notes: list[str]
    requires_mapping: bool


class ReceiptColumnDetectionResponse(BaseModel):
    """Receipt column auto-detection result."""

    receipt_number_column: Optional[str] = None
    po_reference_column: Optional[str] = None
    invoice_reference_column: Optional[str] = None
    vendor_column: Optional[str] = None
    description_column: Optional[str] = None
    quantity_received_column: Optional[str] = None
    receipt_date_column: Optional[str] = None
    received_by_column: Optional[str] = None
    condition_column: Optional[str] = None
    overall_confidence: float
    all_columns: list[str]
    detection_notes: list[str]
    requires_mapping: bool


class TWMColumnDetectionResponse(BaseModel):
    """Typed column detection for all three document types."""

    po: POColumnDetectionResponse
    invoice: InvoiceColumnDetectionResponse
    receipt: ReceiptColumnDetectionResponse


class ThreeWayMatchResponse(BaseModel):
    """Complete three-way match response.

    Uses extra='ignore' — unknown fields silently dropped.
    """

    model_config = ConfigDict(extra="ignore")

    full_matches: list[ThreeWayMatchItemResponse]
    partial_matches: list[ThreeWayMatchItemResponse]
    unmatched_pos: list[UnmatchedDocumentResponse]
    unmatched_invoices: list[UnmatchedDocumentResponse]
    unmatched_receipts: list[UnmatchedDocumentResponse]
    summary: ThreeWayMatchSummaryResponse
    variances: list[MatchVarianceResponse]
    data_quality: ThreeWayMatchDataQualityResponse
    column_detection: TWMColumnDetectionResponse
    config: ThreeWayMatchConfigResponse
    settings_applied: dict[str, SettingsAppliedValue] = {}
    settings_ignored: list[SettingIgnoredResponse] = []
    # Values supplied for this run only (they win over saved
    # settings; the saved value each replaced is listed in settings_ignored).
    settings_run_overrides: dict[str, SettingsAppliedValue] = {}
    methodology: Optional[MethodologyRecordModel] = None


# ═══════════════════════════════════════════════════════════════
# AR Aging Analysis
# ═══════════════════════════════════════════════════════════════


class AREntryResponse(BaseModel):
    """Individual AR entry (from TB or sub-ledger)."""

    account_name: Optional[str] = None
    account_number: Optional[str] = None
    customer_name: Optional[str] = None
    invoice_number: Optional[str] = None
    date: Optional[str] = None
    amount: ExactMoney
    aging_days: Optional[int] = None
    row_number: int
    entry_source: Literal["tb", "subledger", "reconciliation", "analysis"]


class ARFlaggedEntryResponse(BaseModel):
    """Flagged AR entry with test metadata."""

    entry: AREntryResponse
    test_name: str
    test_key: str
    test_tier: Literal["structural", "statistical", "advanced"]
    severity: Literal["high", "medium", "low"]
    issue: str
    confidence: float
    details: Optional[dict[str, Any]] = None


class ARTestResultResponse(BaseModel):
    """Single AR test result with flagged entries."""

    test_name: str
    test_key: str
    test_tier: Literal["structural", "statistical", "advanced"]
    entries_flagged: int
    total_entries: int
    flag_rate: float
    severity: Literal["high", "medium", "low"]
    description: str
    flagged_entries: list[ARFlaggedEntryResponse]
    skipped: bool
    skip_reason: Optional[str] = None
    # Groups of which only the largest few are flagged.
    representative: Optional[list[RepresentativeGroupResponse]] = None


class ARCompositeScoreResponse(BaseModel):
    """AR composite score — differs from shared (tests_skipped, has_subledger)."""

    score: float
    risk_tier: Literal["low", "moderate", "elevated", "high"]
    tests_run: int
    tests_skipped: int
    total_flagged: int
    flags_by_severity: dict[str, int]
    top_findings: list[str]
    top_flags: list[TopFlagResponse] = []
    has_subledger: bool
    # Reasons a severity floor raised the score (Paciolus convention).
    score_basis: list[str] = []


class ARDataQualityResponse(BaseModel):
    """AR data quality — differs from shared (tb/subledger counts)."""

    completeness_score: float = Field(ge=0, le=100)  # 0–100
    field_fill_rates: dict[str, float]
    detected_issues: list[str]
    total_tb_accounts: int
    total_subledger_entries: int
    has_subledger: bool


class ARTBColumnDetectionResponse(BaseModel):
    """AR trial balance column auto-detection result."""

    account_name_column: Optional[str] = None
    account_number_column: Optional[str] = None
    balance_column: Optional[str] = None
    debit_column: Optional[str] = None
    credit_column: Optional[str] = None
    has_debit_credit: bool
    overall_confidence: float
    all_columns: list[str]
    detection_notes: list[str]


class ARSLColumnDetectionResponse(BaseModel):
    """AR sub-ledger column auto-detection result."""

    customer_name_column: Optional[str] = None
    customer_id_column: Optional[str] = None
    invoice_number_column: Optional[str] = None
    invoice_date_column: Optional[str] = None
    due_date_column: Optional[str] = None
    amount_column: Optional[str] = None
    aging_days_column: Optional[str] = None
    aging_bucket_column: Optional[str] = None
    credit_limit_column: Optional[str] = None
    overall_confidence: float
    all_columns: list[str]
    detection_notes: list[str]


class ARSummaryResponse(BaseModel):
    """AR aging summary — 6 required + 6 conditional fields."""

    total_ar_balance: ExactMoney
    ar_account_count: int
    total_allowance: ExactMoney
    allowance_account_count: int
    total_revenue: ExactMoney
    has_subledger: bool
    # Conditional fields (present only when data allows calculation)
    dso: Optional[float] = None
    allowance_ratio: Optional[float] = None
    subledger_entry_count: Optional[int] = None
    subledger_total: Optional[ExactMoney] = None
    aging_distribution: Optional[dict[str, float]] = None
    unique_customers: Optional[int] = None


class ARAgingBucketResponse(BaseModel):
    """One bucket of the AR ``aging_schedule`` (sub-ledger runs only)."""

    bucket: str
    count: int
    amount: ExactMoney
    percentage: float


class ARAgingResponse(BaseModel):
    """Complete AR aging analysis response.

    Uses extra='ignore' — unknown fields silently dropped.
    """

    model_config = ConfigDict(extra="ignore")

    composite_score: ARCompositeScoreResponse
    test_results: list[ARTestResultResponse]
    data_quality: Optional[ARDataQualityResponse] = None
    tb_column_detection: Optional[ARTBColumnDetectionResponse] = None
    sl_column_detection: Optional[ARSLColumnDetectionResponse] = None
    ar_summary: Optional[ARSummaryResponse] = None
    # Declared so the response model does not drop it.
    aging_schedule: Optional[list[ARAgingBucketResponse]] = None
    methodology: Optional[MethodologyRecordModel] = None


# ═══════════════════════════════════════════════════════════════
# Payroll Testing
# ═══════════════════════════════════════════════════════════════


class PayrollEntryResponse(BaseModel):
    """Individual parsed payroll entry."""

    employee_id: Optional[str] = None
    employee_name: str
    department: Optional[str] = None
    pay_date: Optional[str] = None
    gross_pay: ExactMoney
    net_pay: ExactMoney
    deductions: ExactMoney
    check_number: Optional[str] = None
    pay_type: Optional[str] = None
    hours: float
    rate: ExactMoney
    term_date: Optional[str] = None
    bank_account: Optional[str] = None
    address: Optional[str] = None
    tax_id: Optional[str] = None
    row_index: int


class PayrollFlaggedEntryResponse(BaseModel):
    """Flagged payroll entry with test metadata."""

    entry: PayrollEntryResponse
    test_name: str
    test_key: str
    test_tier: Literal["structural", "statistical", "advanced"]
    severity: Literal["high", "medium", "low"]
    issue: str
    confidence: float
    details: Optional[dict[str, Any]] = None


class PayrollSharedAccountGroupResponse(BaseModel):
    """One bank account used by more than one employee name, listed once.

    Each PR-T10 bank-account flag names its group in ``details.account_group`` and
    carries ``details.employee_count``; the names are listed here, not on every flag.
    ``account_masked`` is the same masked value the flags carry.
    """

    group_id: str
    match_type: Literal["bank_account"]
    account_masked: str
    employees: list[str]
    employee_count: int
    flagged_rows: int
    rule: str


class PayrollTestResultResponse(BaseModel):
    """Single payroll test result with flagged entries."""

    test_name: str
    test_key: str
    test_tier: Literal["structural", "statistical", "advanced"]
    entries_flagged: int
    total_entries: int
    flag_rate: float
    severity: Literal["high", "medium", "low"]
    description: str
    flagged_entries: list[PayrollFlaggedEntryResponse]
    skipped: bool = False
    skip_reason: Optional[str] = None
    # Present when the list was cut at its cap.
    listing: Optional[FlagListingResponse] = None
    # PR-T10's shared bank accounts, each listed once.
    shared_account_groups: Optional[list[PayrollSharedAccountGroupResponse]] = None


class PayrollColumnDetectionResponse(BaseModel):
    """Payroll column auto-detection result."""

    employee_name_column: Optional[str] = None
    gross_pay_column: Optional[str] = None
    pay_date_column: Optional[str] = None
    employee_id_column: Optional[str] = None
    department_column: Optional[str] = None
    net_pay_column: Optional[str] = None
    deductions_column: Optional[str] = None
    check_number_column: Optional[str] = None
    pay_type_column: Optional[str] = None
    hours_column: Optional[str] = None
    rate_column: Optional[str] = None
    term_date_column: Optional[str] = None
    bank_account_column: Optional[str] = None
    address_column: Optional[str] = None
    tax_id_column: Optional[str] = None
    has_check_numbers: bool
    has_term_dates: bool
    has_bank_accounts: bool
    has_addresses: bool
    has_tax_ids: bool
    overall_confidence: float
    requires_mapping: bool
    all_columns: list[str]
    detection_notes: list[str]


class PayrollCompositeScoreResponse(BaseModel):
    """Payroll composite score — top_findings are dicts, not strings."""

    score: float
    risk_tier: str
    tests_run: int
    total_entries: int
    total_flagged: int
    flag_rate: float
    flags_by_severity: dict[str, int]
    top_findings: list[dict[str, Any]]
    # Reasons a severity floor raised the score (Paciolus convention).
    score_basis: list[str] = []


class PayrollDepartmentSummaryResponse(BaseModel):
    """One department of the payroll ``department_summary``."""

    department: str
    employee_count: int
    total_gross_pay: ExactMoney
    pct_of_total: float


class HeadcountRollforwardResponse(BaseModel):
    """The payroll ``headcount_rollforward`` (needs hire and termination dates)."""

    period_start: str
    period_end: str
    beginning_headcount: int
    new_hires: int
    terminations: int
    computed_ending: int
    final_period_headcount: int
    variance: int


class PayrollTestingResponse(BaseModel):
    """Complete payroll testing response.

    Uses extra='ignore' — unknown fields silently dropped.
    """

    model_config = ConfigDict(extra="ignore")

    composite_score: PayrollCompositeScoreResponse
    test_results: list[PayrollTestResultResponse]
    data_quality: Optional[DataQualityResponse] = None
    column_detection: Optional[PayrollColumnDetectionResponse] = None
    filename: str
    settings_applied: dict[str, SettingsAppliedValue] = {}
    settings_ignored: list[SettingIgnoredResponse] = []
    # Declared so the response model does not drop them.
    payroll_register_total: Optional[ExactMoney] = None
    department_summary: Optional[list[PayrollDepartmentSummaryResponse]] = None
    headcount_rollforward: Optional[HeadcountRollforwardResponse] = None
    methodology: Optional[MethodologyRecordModel] = None


# ═══════════════════════════════════════════════════════════════
# Revenue Testing
# ═══════════════════════════════════════════════════════════════


class RevenueEntryResponse(BaseModel):
    """Individual parsed revenue GL entry."""

    date: Optional[str] = None
    amount: ExactMoney
    account_name: Optional[str] = None
    account_number: Optional[str] = None
    description: Optional[str] = None
    entry_type: Optional[str] = None
    reference: Optional[str] = None
    posted_by: Optional[str] = None
    row_number: int
    # Contract-aware fields (ASC 606 / IFRS 15)
    contract_id: Optional[str] = None
    performance_obligation_id: Optional[str] = None
    recognition_method: Optional[str] = None
    contract_modification: Optional[str] = None
    allocation_basis: Optional[str] = None
    obligation_satisfaction_date: Optional[str] = None


class RevenueFlaggedEntryResponse(BaseModel):
    """Flagged revenue entry with test metadata."""

    entry: RevenueEntryResponse
    test_name: str
    test_key: str
    test_tier: Literal["structural", "statistical", "advanced", "contract"]
    severity: Literal["high", "medium", "low"]
    issue: str
    confidence: float
    details: Optional[dict[str, Any]] = None


class RevenueTestResultResponse(BaseModel):
    """Single revenue test result with flagged entries."""

    test_name: str
    test_key: str
    test_tier: Literal["structural", "statistical", "advanced", "contract"]
    entries_flagged: int
    total_entries: int
    flag_rate: float
    severity: Literal["high", "medium", "low"]
    description: str
    flagged_entries: list[RevenueFlaggedEntryResponse]
    skipped: bool = False
    skip_reason: Optional[str] = None
    # Present when the list was cut at its cap.
    listing: Optional[FlagListingResponse] = None
    # What the analysis used (RT-02 period end and window; RT-08 grouping).
    analysis_basis: Optional[dict[str, Any]] = None


class RevenueColumnDetectionResponse(BaseModel):
    """Revenue GL column auto-detection result."""

    date_column: Optional[str] = None
    amount_column: Optional[str] = None
    account_name_column: Optional[str] = None
    account_number_column: Optional[str] = None
    description_column: Optional[str] = None
    entry_type_column: Optional[str] = None
    reference_column: Optional[str] = None
    posted_by_column: Optional[str] = None
    # Contract-aware columns (ASC 606 / IFRS 15)
    contract_id_column: Optional[str] = None
    performance_obligation_id_column: Optional[str] = None
    recognition_method_column: Optional[str] = None
    contract_modification_column: Optional[str] = None
    allocation_basis_column: Optional[str] = None
    obligation_satisfaction_date_column: Optional[str] = None
    overall_confidence: float
    requires_mapping: bool
    all_columns: list[str]
    detection_notes: list[str]


class ContractEvidenceLevelResponse(BaseModel):
    """Contract data availability assessment (ASC 606 / IFRS 15)."""

    level: Literal["full", "partial", "minimal", "none"]
    confidence_modifier: float
    detected_fields: list[str]
    total_contract_fields: int
    detected_count: int


class RevenueTestingResponse(BaseModel):
    """Complete revenue testing response.

    Uses extra='ignore' — unknown fields silently dropped.
    """

    model_config = ConfigDict(extra="ignore")

    composite_score: CompositeScoreResponse
    test_results: list[RevenueTestResultResponse]
    data_quality: Optional[DataQualityResponse] = None
    column_detection: Optional[RevenueColumnDetectionResponse] = None
    contract_evidence: Optional[ContractEvidenceLevelResponse] = None
    # The memo's Revenue Quality Indicators divide by
    # these; without them here extra="ignore" would drop both on the way to the page.
    total_revenue: Optional[ExactMoney] = None
    amount_tested: Optional[ExactMoney] = None
    # The memo's High-Risk Entries amount (entries by their own severity).
    high_severity_amount: Optional[ExactMoney] = None
    methodology: Optional[MethodologyRecordModel] = None


# ═══════════════════════════════════════════════════════════════
# Fixed Asset Testing
# ═══════════════════════════════════════════════════════════════


class FixedAssetEntryResponse(BaseModel):
    """Individual parsed fixed asset entry."""

    asset_id: Optional[str] = None
    description: Optional[str] = None
    cost: ExactMoney
    accumulated_depreciation: ExactMoney
    acquisition_date: Optional[str] = None
    useful_life: Optional[float] = None
    depreciation_method: Optional[str] = None
    residual_value: ExactMoney
    location: Optional[str] = None
    category: Optional[str] = None
    net_book_value: Optional[ExactMoney] = None
    row_number: int


class FAFlaggedEntryResponse(BaseModel):
    """Flagged fixed asset entry with test metadata."""

    entry: FixedAssetEntryResponse
    test_name: str
    test_key: str
    test_tier: Literal["structural", "statistical", "advanced"]
    severity: Literal["high", "medium", "low"]
    issue: str
    confidence: float
    details: Optional[dict[str, Any]] = None


class FATestResultResponse(BaseModel):
    """Single fixed asset test result with flagged entries."""

    test_name: str
    test_key: str
    test_tier: Literal["structural", "statistical", "advanced"]
    entries_flagged: int
    total_entries: int
    flag_rate: float
    severity: Literal["high", "medium", "low"]
    description: str
    flagged_entries: list[FAFlaggedEntryResponse]
    # A test that did not run says so (as JE, AP and payroll results do).
    skipped: bool = False
    skip_reason: Optional[str] = None


class FAColumnDetectionResponse(BaseModel):
    """Fixed asset column auto-detection result."""

    asset_id_column: Optional[str] = None
    description_column: Optional[str] = None
    cost_column: Optional[str] = None
    accumulated_depreciation_column: Optional[str] = None
    acquisition_date_column: Optional[str] = None
    useful_life_column: Optional[str] = None
    depreciation_method_column: Optional[str] = None
    residual_value_column: Optional[str] = None
    location_column: Optional[str] = None
    category_column: Optional[str] = None
    net_book_value_column: Optional[str] = None
    overall_confidence: float
    requires_mapping: bool
    all_columns: list[str]
    detection_notes: list[str]


class FATestingResponse(BaseModel):
    """Complete fixed asset testing response.

    Uses extra='ignore' — unknown fields silently dropped.
    """

    model_config = ConfigDict(extra="ignore")

    composite_score: CompositeScoreResponse
    test_results: list[FATestResultResponse]
    data_quality: Optional[DataQualityResponse] = None
    column_detection: Optional[FAColumnDetectionResponse] = None
    methodology: Optional[MethodologyRecordModel] = None


# ═══════════════════════════════════════════════════════════════
# Inventory Testing
# ═══════════════════════════════════════════════════════════════


class InventoryEntryResponse(BaseModel):
    """Individual parsed inventory entry."""

    item_id: Optional[str] = None
    description: Optional[str] = None
    quantity: float
    unit_cost: ExactMoney
    extended_value: ExactMoney
    location: Optional[str] = None
    last_movement_date: Optional[str] = None
    category: Optional[str] = None
    row_number: int


class InvFlaggedEntryResponse(BaseModel):
    """Flagged inventory entry with test metadata."""

    entry: InventoryEntryResponse
    test_name: str
    test_key: str
    test_tier: Literal["structural", "statistical", "advanced"]
    severity: Literal["high", "medium", "low"]
    issue: str
    confidence: float
    details: Optional[dict[str, Any]] = None


class InvTestResultResponse(BaseModel):
    """Single inventory test result with flagged entries."""

    test_name: str
    test_key: str
    test_tier: Literal["structural", "statistical", "advanced"]
    entries_flagged: int
    total_entries: int
    flag_rate: float
    severity: Literal["high", "medium", "low"]
    description: str
    flagged_entries: list[InvFlaggedEntryResponse]
    # A test that did not run says so (as JE, AP and payroll results do).
    skipped: bool = False
    skip_reason: Optional[str] = None


class InvColumnDetectionResponse(BaseModel):
    """Inventory column auto-detection result."""

    item_id_column: Optional[str] = None
    description_column: Optional[str] = None
    quantity_column: Optional[str] = None
    unit_cost_column: Optional[str] = None
    extended_value_column: Optional[str] = None
    location_column: Optional[str] = None
    last_movement_date_column: Optional[str] = None
    category_column: Optional[str] = None
    overall_confidence: float
    requires_mapping: bool
    all_columns: list[str]
    detection_notes: list[str]


class InvTestingResponse(BaseModel):
    """Complete inventory testing response.

    Uses extra='ignore' — unknown fields silently dropped.
    """

    model_config = ConfigDict(extra="ignore")

    composite_score: CompositeScoreResponse
    test_results: list[InvTestResultResponse]
    data_quality: Optional[DataQualityResponse] = None
    column_detection: Optional[InvColumnDetectionResponse] = None
    methodology: Optional[MethodologyRecordModel] = None


# ═══════════════════════════════════════════════════════════════
# Statistical Sampling (Tool 12)
# ═══════════════════════════════════════════════════════════════


class SamplingSelectedItemResponse(BaseModel):
    """A single item selected for the sample."""

    row_index: int
    item_id: str
    description: str
    recorded_amount: ExactMoney
    stratum: Literal["high_value", "remainder"]
    selection_method: Literal["high_value_100pct", "mus_interval", "random"]
    interval_position: Optional[float] = None


class SamplingStratumSummaryResponse(BaseModel):
    """Summary of a stratification stratum."""

    stratum: str
    threshold: str
    count: int
    total_value: ExactMoney
    sample_size: int


class SamplingDesignResponse(BaseModel):
    """Complete sampling design result (Phase 1)."""

    method: Literal["mus", "random"]
    confidence_level: float
    confidence_factor: float
    tolerable_misstatement: ExactMoney
    expected_misstatement: ExactMoney
    population_size: int
    population_value: ExactMoney
    sampling_interval: Optional[ExactMoney] = None
    calculated_sample_size: int
    actual_sample_size: int
    high_value_count: int
    high_value_total: ExactMoney
    remainder_count: int
    remainder_sample_size: int
    selected_items: list[SamplingSelectedItemResponse]
    random_start: Optional[float] = None
    strata_summary: list[SamplingStratumSummaryResponse] = []
    # Set when the sample was stratified. The evaluation needs it, with high_value_total.
    stratification_threshold: Optional[ExactMoney] = None
    # Credit balances MUS could not select (count and value).
    mus_negative_excluded_count: int = 0
    mus_negative_excluded_value: ExactMoney = Decimal("0")
    # How the uploaded file was read, and what in it could not be.
    reading_notes: list[str] = []
    methodology: Optional[MethodologyRecordModel] = None


class SamplingErrorResponse(BaseModel):
    """A misstatement found during sample evaluation."""

    row_index: int
    item_id: str
    recorded_amount: ExactMoney
    audited_amount: ExactMoney
    misstatement: ExactMoney
    tainting: float
    stratum: Optional[Literal["high_value", "remainder"]] = None  # set for a stratified sample


class SamplingEvaluatedStratumResponse(BaseModel):
    """One stratum of an evaluated sample, both directions kept apart."""

    stratum: Literal["high_value", "remainder"]
    population_value: ExactMoney
    items_evaluated: int
    sample_value: ExactMoney
    errors_found: int
    overstatement_found: ExactMoney
    understatement_found: ExactMoney
    # The high-value stratum is tested in full, so these equal the misstatement found.
    overstatement_projected: ExactMoney
    understatement_projected: ExactMoney


class SamplingEvaluationResponse(BaseModel):
    """Complete sampling evaluation result (Phase 2)."""

    method: Literal["mus", "random"]
    confidence_level: float
    tolerable_misstatement: ExactMoney
    expected_misstatement: ExactMoney
    population_value: ExactMoney
    sample_size: int
    sample_value: ExactMoney
    errors_found: int
    total_misstatement: ExactMoney
    # These four, and taintings_ranked, are the OVERSTATEMENT
    # evaluation. Overstatements and understatements are bounded separately and
    # never netted (AICPA Audit Sampling Guide); the understatement side is in
    # the understatement_* fields below. `conclusion` is "fail" if either
    # side's upper limit exceeds tolerable misstatement.
    projected_misstatement: ExactMoney
    basic_precision: ExactMoney
    incremental_allowance: ExactMoney
    upper_error_limit: ExactMoney
    conclusion: Literal["pass", "fail"]
    conclusion_detail: str
    errors: list[SamplingErrorResponse]
    taintings_ranked: list[float]
    overstatement_errors_found: int = 0
    understatement_errors_found: int = 0
    total_overstatement: ExactMoney = Decimal("0")
    total_understatement: ExactMoney = Decimal("0")
    understatement_projected_misstatement: ExactMoney = Decimal("0")
    understatement_basic_precision: ExactMoney = Decimal("0")
    understatement_incremental_allowance: ExactMoney = Decimal("0")
    understatement_upper_error_limit: ExactMoney = Decimal("0")
    understatement_taintings_ranked: list[float] = []
    # Rows with a recorded amount but no readable audited amount: unassessed, and warned about past 10%.
    evaluated_count: int = 0
    skipped_missing_audited: int = 0
    missing_audited_warning: Optional[str] = None
    # A stratified sample: only the remainder is projected; the high-value stratum enters as found.
    stratification_threshold: Optional[ExactMoney] = None
    strata: list[SamplingEvaluatedStratumResponse] = []
    # How the uploaded file was read, and what in it could not be.
    reading_notes: list[str] = []
    methodology: Optional[MethodologyRecordModel] = None
