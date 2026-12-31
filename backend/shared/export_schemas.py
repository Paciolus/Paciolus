"""
Pydantic models for Paciolus export endpoints.

All 18 export input models live here; routes/export.py re-exports them.
"""

from datetime import date
from decimal import Decimal
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field, field_validator

from shared.export_compact import CompactExportInput
from shared.methodology_schemas import MethodologyCarrier, MethodologyRecordModel
from shared.schemas import ExportAmount, _ExportItem

# --- Workpaper Metadata Base ---


class WorkpaperMetadata(BaseModel):
    """Common workpaper signoff fields shared across all testing/memo export models."""

    filename: str = "export"
    source_document_title: Optional[str] = None
    source_context_note: Optional[str] = None
    client_name: Optional[str] = None
    period_tested: Optional[str] = None
    # Deprecated: signoff fields are ignored unless include_signoff=True.
    prepared_by: Optional[str] = None
    reviewed_by: Optional[str] = None
    workpaper_date: Optional[str] = None
    fiscal_year_end: Optional[str] = None
    include_signoff: bool = False
    # The engagement (or client) the run belongs to. The
    # memo's reporting framework is resolved from it, after an access check.
    engagement_id: Optional[int] = Field(default=None, ge=1)
    client_id: Optional[int] = Field(default=None, ge=1)


# --- Diagnostics Models ---


class FluxItemInput(BaseModel):
    account: str
    type: str
    current: float
    prior: float
    delta_amount: float
    delta_percent: Optional[float] = None
    display_percent: Optional[str] = None
    account_label: Optional[str] = None
    display_change_amount: Optional[float] = None
    display_change_percent: Optional[float] = None
    is_new: bool
    is_removed: bool
    sign_flip: bool
    risk_level: str
    variance_indicators: list[str] = []


class FluxResultSummary(BaseModel):
    total_items: int
    high_risk_count: int
    medium_risk_count: int
    new_accounts: int
    removed_accounts: int
    threshold: float


class FluxResultInput(BaseModel):
    items: list[FluxItemInput]
    summary: FluxResultSummary
    reading_notes: list[str] = []


class ReconScoreInput(BaseModel):
    account: str
    score: int
    band: str
    factors: list[str]
    action: str


class ReconStats(BaseModel):
    high: int
    medium: int
    low: int


class ReconResultInput(BaseModel):
    scores: list[ReconScoreInput]
    stats: ReconStats


class LeadSheetInput(BaseModel):
    flux: FluxResultInput
    recon: ReconResultInput
    filename: str


# --- Flux Expectations Memo ---


class ExpectationEntry(BaseModel):
    """Single auditor-authored expectation for one flux item."""

    auditor_expectation: str = ""
    auditor_explanation: str = ""


class FluxExpectationsMemoInput(WorkpaperMetadata):
    """Input for ISA 520 flux expectations memo PDF export."""

    flux: FluxResultInput
    expectations: dict[str, ExpectationEntry] = {}  # keyed by account name


class LeadSheetAccountInput(_ExportItem):
    """One account inside a lead-sheet summary."""

    account: Optional[str] = None
    name: Optional[str] = None
    debit: ExportAmount = None
    credit: ExportAmount = None


class LeadSheetSummaryInput(_ExportItem):
    """One lead sheet (A–Z) of the grouping the financial statements are built from."""

    lead_sheet: str = ""
    name: Optional[str] = None
    net_balance: ExportAmount = None
    accounts: list[LeadSheetAccountInput] = []


class LeadSheetGroupingInput(_ExportItem):
    """The TB analysis ``lead_sheet_grouping``: its summaries are typed."""

    summaries: list[LeadSheetSummaryInput] = []


class FinancialStatementsInput(MethodologyCarrier):
    """Input model for financial statements export."""

    lead_sheet_grouping: LeadSheetGroupingInput
    prior_lead_sheet_grouping: Optional[LeadSheetGroupingInput] = None
    filename: str = "financial_statements"
    # The TB page sends its Engagement Details (client, fiscal year end,
    # prepared by, reviewer, status); the PDF cover prints them ("—" when blank).
    entity_name: Optional[str] = Field(default=None, max_length=200)
    period_end: Optional[str] = Field(default=None, max_length=200)
    report_status: Optional[Literal["Draft", "Final"]] = None
    # The cover prints these; the signoff block still needs include_signoff=True (deprecated).
    prepared_by: Optional[str] = Field(default=None, max_length=200)
    reviewed_by: Optional[str] = Field(default=None, max_length=200)
    workpaper_date: Optional[date] = None  # A date, not free text
    include_signoff: bool = False


# --- Testing CSV Models ---


class SettingIgnoredInput(BaseModel):
    """A saved testing setting the run did not apply."""

    key: str = Field(max_length=100)
    reason: str = Field(max_length=300)


class SavedSettingsDisclosure(BaseModel):
    """Saved-settings transparency echoed back from the tool result.

    ``settings_applied`` lists thresholds that differed from the Paciolus
    defaults for this run; the memo's methodology section states them.
    """

    settings_applied: Optional[dict[str, bool | int | float | list[float]]] = Field(default=None, max_length=100)
    settings_ignored: Optional[list[SettingIgnoredInput]] = Field(default=None, max_length=100)


# --- Supplemental schedules ---
# Typed copies of what the engines emit and the memos print. Absent stays absent:
# the memo then omits the section rather than printing zeros.


class DuplicatePaymentVendorRateInput(BaseModel):
    vendor: str
    duplicate_payments: int = Field(ge=0)
    total_payments: int = Field(ge=0)
    duplicate_rate: float = Field(ge=0, le=1)


class DuplicatePaymentMonthInput(BaseModel):
    month: str
    duplicate_payments: int = Field(ge=0)


class DuplicatePaymentSummaryInput(BaseModel):
    """AP ``duplicate_payment_summary``."""

    exact_duplicate_count: int = Field(ge=0)
    fuzzy_duplicate_count: int = Field(ge=0)
    recovery_value_total: Decimal
    vendor_rates: list[DuplicatePaymentVendorRateInput] = []
    monthly_trend: list[DuplicatePaymentMonthInput] = []
    distinct_flagged_payments: int = Field(default=0, ge=0)


class PayrollDepartmentSummaryInput(BaseModel):
    department: str
    employee_count: int = Field(ge=0)
    total_gross_pay: Decimal
    pct_of_total: float


class HeadcountRollforwardInput(BaseModel):
    period_start: str
    period_end: str
    beginning_headcount: int = Field(ge=0)
    new_hires: int = Field(ge=0)
    terminations: int = Field(ge=0)
    computed_ending: int
    final_period_headcount: int = Field(ge=0)
    variance: int


class ARAgingBucketInput(BaseModel):
    bucket: str
    count: int = Field(ge=0)
    amount: Decimal
    percentage: float


class _CompletenessInRange(BaseModel):
    """``data_quality.completeness_score`` is a percentage, 0–100, for every tool.

    Payroll sent 0–1 (complete data printed as 1%); a value outside 0–100 is refused.
    """

    @field_validator("data_quality", check_fields=False)
    @classmethod
    def _completeness_is_a_percentage(cls, value: object) -> object:
        if isinstance(value, dict) and value.get("completeness_score") is not None:
            score = value["completeness_score"]
            if isinstance(score, bool) or not isinstance(score, (int, float)) or not 0 <= score <= 100:
                raise ValueError("data_quality.completeness_score must be a percentage from 0 to 100")
        return value


class JETestingExportInput(
    CompactExportInput, _CompletenessInRange, SavedSettingsDisclosure, MethodologyCarrier, WorkpaperMetadata
):
    """Input model for JE testing exports."""

    compact_routes = ("/export/je-testing-memo", "/export/csv/je-testing")

    composite_score: dict
    test_results: list
    data_quality: dict
    column_detection: Optional[dict] = None
    multi_currency_warning: Optional[dict] = None
    benford_result: Optional[dict] = None
    filename: str = "je_testing"


class APTestingExportInput(
    CompactExportInput, _CompletenessInRange, SavedSettingsDisclosure, MethodologyCarrier, WorkpaperMetadata
):
    """Input model for AP testing exports."""

    compact_routes = ("/export/ap-testing-memo", "/export/csv/ap-testing")

    composite_score: dict
    test_results: list
    data_quality: dict
    column_detection: Optional[dict] = None
    duplicate_payment_summary: Optional[DuplicatePaymentSummaryInput] = None
    filename: str = "ap_testing"


class PayrollTestingExportInput(
    CompactExportInput, _CompletenessInRange, SavedSettingsDisclosure, MethodologyCarrier, WorkpaperMetadata
):
    """Input model for payroll testing exports."""

    compact_routes = ("/export/payroll-testing-memo", "/export/csv/payroll-testing")

    composite_score: dict
    test_results: list
    data_quality: dict
    column_detection: Optional[dict] = None
    payroll_register_total: Optional[Decimal] = None
    department_summary: Optional[list[PayrollDepartmentSummaryInput]] = None
    headcount_rollforward: Optional[HeadcountRollforwardInput] = None
    filename: str = "payroll_testing"


class ThreeWayMatchExportInput(CompactExportInput, SavedSettingsDisclosure, MethodologyCarrier, WorkpaperMetadata):
    """Input model for three-way match exports."""

    compact_routes = ("/export/three-way-match-memo", "/export/csv/three-way-match")

    summary: dict
    full_matches: list
    partial_matches: list
    unmatched_pos: list = []
    unmatched_invoices: list = []
    unmatched_receipts: list = []
    variances: list = []
    data_quality: dict = {}
    column_detection: dict = {}
    config: dict = {}
    # Tolerances supplied for this run only; the memo states them.
    settings_run_overrides: Optional[dict[str, bool | int | float]] = Field(default=None, max_length=20)
    filename: str = "three_way_match"


class RevenueTestingExportInput(CompactExportInput, _CompletenessInRange, MethodologyCarrier, WorkpaperMetadata):
    """Input model for revenue testing exports."""

    compact_routes = ("/export/revenue-testing-memo", "/export/csv/revenue-testing")

    composite_score: dict
    test_results: list
    data_quality: dict
    column_detection: Optional[dict] = None
    # Engine totals for the memo's Revenue Quality Indicators.
    total_revenue: Optional[float] = None
    amount_tested: Optional[float] = None
    filename: str = "revenue_testing"


class ARAgingExportInput(CompactExportInput, _CompletenessInRange, MethodologyCarrier, WorkpaperMetadata):
    """Input model for AR aging exports."""

    compact_routes = ("/export/ar-aging-memo", "/export/csv/ar-aging")

    composite_score: dict
    test_results: list
    data_quality: dict
    tb_column_detection: Optional[dict] = None
    sl_column_detection: Optional[dict] = None
    ar_summary: Optional[dict] = None
    aging_schedule: Optional[list[ARAgingBucketInput]] = None
    filename: str = "ar_aging"


class FixedAssetExportInput(CompactExportInput, _CompletenessInRange, MethodologyCarrier, WorkpaperMetadata):
    """Input model for fixed asset testing exports."""

    compact_routes = ("/export/fixed-asset-memo", "/export/csv/fixed-assets")

    composite_score: dict
    test_results: list
    data_quality: Optional[dict] = None
    column_detection: Optional[dict] = None
    filename: str = "fixed_asset_testing"


class InventoryExportInput(CompactExportInput, _CompletenessInRange, MethodologyCarrier, WorkpaperMetadata):
    """Input model for inventory testing exports."""

    compact_routes = ("/export/inventory-memo", "/export/csv/inventory")

    composite_score: dict
    test_results: list
    data_quality: Optional[dict] = None
    column_detection: Optional[dict] = None
    filename: str = "inventory_testing"


# --- Memo-Only Models ---


class RecFlaggedItemInput(_ExportItem):
    """One item a reconciliation test flagged (kept as sent; the exports read the counts)."""


class RecTestInput(_ExportItem):
    """One reconciliation test of the bank rec run (``BankRecResult.rec_tests``)."""

    test_name: str
    # Absent → the memo lists the test with no suggested procedure.
    test_key: Optional[str] = None
    flagged_count: int = Field(ge=0)
    severity: str = "low"
    flagged_items: list[RecFlaggedItemInput] = []
    # The same-day transfer test's pair groups (each transaction once).
    pair_groups: Optional[list[dict[str, Any]]] = None
    pair_flags_by_severity: Optional[dict[str, int]] = None


class OutstandingAgingInput(_ExportItem):
    """Aging of one category of unmatched items (``BankRecResult.outstanding_aging``)."""

    category: Literal["bank_only", "ledger_only"]
    total_count: int = Field(ge=0)
    over_10_days: int = Field(ge=0)
    over_30_days: int = Field(ge=0)
    oldest_item_days: Optional[int] = None
    oldest_item_date: Optional[str] = None
    oldest_item_amount: ExportAmount = None


class BankRecCompositeInput(_ExportItem):
    """The bank rec composite diagnostic score (``compute_bank_rec_diagnostic_score``)."""

    score: float = Field(ge=0, le=100)
    risk_tier: Literal["low", "moderate", "elevated", "high"]
    total_flagged: int = Field(ge=0)
    flag_rate: float = 0.0
    flags_by_severity: dict[str, int] = {}
    tests_run: int = Field(ge=0)
    total_entries: int = 0
    top_findings: list[str] = []


class BankRecThresholdSourcesInput(_ExportItem):
    """Per threshold: supplied for this run ("caller") or the Paciolus default."""

    materiality: Literal["caller", "default"]
    performance_materiality: Literal["caller", "default"]


class BankRecThresholdsInput(_ExportItem):
    """The thresholds the bank rec engine applied (``BankRecResult.active_thresholds``)."""

    materiality: Decimal
    performance_materiality: Decimal
    amount_tolerance: Optional[Decimal] = None
    date_tolerance_days: Optional[int] = None
    split_match_max_candidates: Optional[int] = None
    # The same-day transfer pair test (each side at or above the
    # threshold; amounts agree within the tolerance). Absent on older exports.
    interbank_transfer_threshold: Optional[Decimal] = None
    interbank_pair_tolerance: Optional[Decimal] = None
    materiality_source: Literal["caller", "default"]
    threshold_sources: Optional[BankRecThresholdSourcesInput] = None


class BankRecExportResult(MethodologyCarrier):
    """One model for everything a bank rec run produced.

    The memo and the CSV both take it, so neither can silently drop a result
    the screen shows. Every result block is optional: one the request did not
    carry prints as "Not available", never as a LOW tier, a zero score or an
    empty aging.
    """

    summary: dict
    bank_column_detection: Optional[dict] = None
    ledger_column_detection: Optional[dict] = None
    # Split-match search bounds, disclosed in the memo methodology.
    split_search: Optional[dict] = None
    rec_tests: Optional[list[RecTestInput]] = None
    outstanding_aging: Optional[list[OutstandingAgingInput]] = None
    composite_score: Optional[BankRecCompositeInput] = None
    active_thresholds: Optional[BankRecThresholdsInput] = None


class BankRecMemoInput(CompactExportInput, BankRecExportResult, WorkpaperMetadata):
    """Input model for bank reconciliation memo export."""

    compact_routes = ("/export/bank-rec-memo",)

    filename: str = "bank_reconciliation"


class MultiPeriodThresholdsInput(BaseModel):
    """The thresholds the comparison applied, as the engine reports them."""

    significant_variance_percent: float = Field(ge=0)
    significant_variance_amount: float = Field(ge=0)
    # 0 (or absent) means no materiality threshold was supplied for the run.
    materiality_threshold: Optional[float] = Field(default=None, ge=0)
    # The de minimis floor applied, and its basis.
    de_minimis_amount: Optional[float] = Field(default=None, ge=0)
    de_minimis_basis: Optional[str] = Field(default=None, max_length=64)


class MultiPeriodPeriodBalanceInput(BaseModel):
    """One period's balance check, as the comparison reports it."""

    period: str = Field(max_length=16)
    label: str = Field(max_length=100)
    total_debits: float
    total_credits: float
    difference: float
    balanced: bool


class MultiPeriodCombinedAccountInput(BaseModel):
    """Lines of one file that the comparison added together under one name."""

    period: str = Field(max_length=16)
    original_accounts: list[str] = Field(default_factory=list, max_length=500)
    line_count: int = Field(default=0, ge=0)


class MultiPeriodRatioInputsInput(BaseModel):
    """One period's ratio inputs, as the comparison reports them."""

    net_sales: float
    cost_of_goods_sold: float
    gross_margin_percent: Optional[float] = None
    marketing_expense: float = 0.0
    largest_sales_account_share: Optional[float] = None
    unclassified_account_count: int = 0
    unclassified_abs_balance: float = 0.0


class MultiPeriodRatioTrendsInput(BaseModel):
    """The comparison's ratio trends (every account, both periods)."""

    basis: str = Field(default="", max_length=1000)
    prior: MultiPeriodRatioInputsInput
    current: MultiPeriodRatioInputsInput


class MultiPeriodMemoInput(MethodologyCarrier, WorkpaperMetadata):
    """Input model for multi-period comparison memo export (MovementSummaryResponse shape)."""

    prior_label: str = "Prior"
    current_label: str = "Current"
    budget_label: Optional[str] = None
    total_accounts: int = 0
    movements_by_type: dict = {}
    movements_by_significance: dict = {}
    significant_movements: list = []
    lead_sheet_summaries: list = []
    dormant_account_count: int = 0
    dormant_accounts: list[str] = []
    # Accounts typed differently in the two periods (placed by the current type).
    reclassified_accounts: list[str] = Field(default_factory=list, max_length=500)
    reclassified_account_count: int = Field(default=0, ge=0)
    # The summary states the thresholds applied ("Not available" when absent).
    active_thresholds: Optional[MultiPeriodThresholdsInput] = None
    # MP-1 ratio trends over every account (absent → the section is omitted);
    # MP-8 each period's balance check (a line in the scope).
    ratio_trends: Optional[MultiPeriodRatioTrendsInput] = None
    period_balances: list[MultiPeriodPeriodBalanceInput] = Field(default_factory=list, max_length=3)
    # Lines added together under one name; the memo names the first of them and states how many there are.
    duplicate_account_warnings: list[MultiPeriodCombinedAccountInput] = Field(default_factory=list, max_length=500)
    combined_account_count: int = Field(default=0, ge=0)
    filename: str = "multi_period_comparison"


class CurrencyConversionMemoInput(WorkpaperMetadata):
    """Input model for currency conversion memo export."""

    conversion_performed: bool = True
    presentation_currency: str = "USD"
    total_accounts: int = 0
    converted_count: int = 0
    unconverted_count: int = 0
    unconverted_items: list = []
    currencies_found: list = []
    rates_applied: dict = {}
    balance_check_passed: bool = True
    balance_imbalance: float = 0.0
    conversion_summary: str = ""
    currency_exposure: list = []
    filename: str = "currency_conversion"


# --- Sampling Models ---


class SamplingDesignMemoInput(MethodologyCarrier, WorkpaperMetadata):
    """Input model for sampling design memo export."""

    method: str = "mus"
    # None when the request leaves a figure out: the memo prints "Not provided", never a default as a fact.
    confidence_level: Optional[float] = None
    confidence_factor: Optional[float] = None
    tolerable_misstatement: Optional[float] = None
    expected_misstatement: Optional[float] = None
    population_size: Optional[int] = None
    population_value: Optional[float] = None
    sampling_interval: Optional[float] = None
    calculated_sample_size: Optional[int] = None
    actual_sample_size: Optional[int] = None
    high_value_count: int = 0
    high_value_total: float = 0.0
    remainder_count: int = 0
    remainder_sample_size: int = 0
    strata_summary: list = []
    selected_items: list = []
    population_type: str = ""
    # Credit balances MUS could not select.
    # Declared here or model_dump() drops them before the generator sees them.
    mus_negative_excluded_count: int = 0
    mus_negative_excluded_value: float = 0.0
    reading_notes: list[str] = []
    filename: str = "sampling_design"


class SamplingEvaluationMemoInput(MethodologyCarrier, WorkpaperMetadata):
    """Input model for sampling evaluation memo export."""

    method: str = "mus"
    confidence_level: float = 0.95
    tolerable_misstatement: float = 0.0
    expected_misstatement: float = 0.0
    population_value: float = 0.0
    sample_size: int = 0
    sample_value: float = 0.0
    errors_found: int = 0
    total_misstatement: float = 0.0
    projected_misstatement: float = 0.0
    basic_precision: float = 0.0
    incremental_allowance: float = 0.0
    upper_error_limit: float = 0.0
    conclusion: str = ""
    conclusion_detail: str = ""
    errors: list = []
    taintings_ranked: list = []
    # The understatement bound, evaluated separately from the
    # overstatement bound above. None = an older client that did not send it;
    # the memo then omits the understatement lines rather than printing $0.
    understatement_projected_misstatement: Optional[float] = None
    understatement_basic_precision: Optional[float] = None
    understatement_incremental_allowance: Optional[float] = None
    understatement_upper_error_limit: Optional[float] = None
    understatement_errors_found: Optional[int] = None
    total_overstatement: Optional[float] = None
    total_understatement: Optional[float] = None
    # A stratified sample: the threshold and one row per stratum.
    stratification_threshold: Optional[float] = None
    strata: list = []
    evaluated_count: Optional[int] = None
    missing_audited_warning: Optional[str] = None
    # Optional design context for combined memo
    design_result: Optional[dict] = None
    reading_notes: list[str] = []
    filename: str = "sampling_evaluation"

    @field_validator("design_result")
    @classmethod
    def _design_record_is_well_formed(cls, value: Optional[dict]) -> Optional[dict]:
        """The design's methodology record is printed, so it is checked like the evaluation's."""
        if value and value.get("methodology"):
            record = MethodologyRecordModel.model_validate(value["methodology"])
            return {**value, "methodology": record.model_dump()}
        return value


class SamplingSelectionCSVInput(MethodologyCarrier):
    """Input model for sampling selection CSV export."""

    selected_items: list
    method: str = "mus"
    population_size: int = 0
    population_value: float = 0.0
    sampling_interval: Optional[float] = None  # MUS: the evaluation needs it
    # Printed when the sample is stratified: the evaluation needs both figures.
    stratification_threshold: Optional[float] = None
    high_value_total: Optional[float] = None
    reading_notes: list[str] = []
    filename: str = "sampling_selection"


# --- Pre-Flight Models ---


class PreFlightMemoInput(WorkpaperMetadata):
    """Input model for pre-flight report memo export."""

    readiness_score: float = 0.0
    readiness_label: str = "Issues Found"
    row_count: int = 0
    column_count: int = 0
    columns: list = []
    issues: list = []
    balance_check: Optional[dict] = None
    score_breakdown: list = []
    filename: str = "preflight_report"


class PreFlightCSVInput(BaseModel):
    """Input model for pre-flight issues CSV export."""

    issues: list = []
    filename: str = "preflight_issues"


# --- Population Profile Models ---


class PopulationProfileMemoInput(MethodologyCarrier, WorkpaperMetadata):
    """Input model for population profile memo export."""

    account_count: int = 0
    total_abs_balance: float = 0.0
    mean_abs_balance: float = 0.0
    median_abs_balance: float = 0.0
    std_dev_abs_balance: float = 0.0
    min_abs_balance: float = 0.0
    max_abs_balance: float = 0.0
    p25: float = 0.0
    p75: float = 0.0
    # Absent -> "Skewness and outlier statistics: Not available."
    skewness: Optional[float] = None
    upper_fence: Optional[float] = None
    accounts_above_upper_fence: Optional[int] = None
    gini_coefficient: float = 0.0
    gini_interpretation: str = "Low"
    buckets: list = []
    top_accounts: list = []
    account_type_stratification: list = []
    benford_analysis: Optional[dict] = None
    exception_flags: Optional[dict] = None
    suggested_procedures: list = []
    data_quality: Optional[dict] = None
    reading_notes: list[str] = []
    filename: str = "population_profile"


class PopulationProfileCSVInput(MethodologyCarrier):
    """Input model for population profile CSV export."""

    account_count: int = 0
    total_abs_balance: float = 0.0
    mean_abs_balance: float = 0.0
    median_abs_balance: float = 0.0
    std_dev_abs_balance: float = 0.0
    min_abs_balance: float = 0.0
    max_abs_balance: float = 0.0
    p25: float = 0.0
    p75: float = 0.0
    gini_coefficient: float = 0.0
    gini_interpretation: str = "Low"
    buckets: list = []
    top_accounts: list = []
    reading_notes: list[str] = []
    filename: str = "population_profile"


# --- Expense Category Models ---


class ExpenseCategoryMemoInput(MethodologyCarrier, WorkpaperMetadata):
    """Input model for expense category analytical procedures memo export."""

    categories: list = []
    total_expenses: float = 0.0
    total_revenue: float = 0.0
    revenue_available: bool = False
    prior_available: bool = False
    materiality_threshold: float = 0.0
    category_count: int = 0
    # The thresholds behind each category's change_band (absent → not printed).
    change_thresholds: Optional[dict] = None
    reading_notes: list[str] = []
    filename: str = "expense_category"


class ExpenseCategoryCSVInput(MethodologyCarrier):
    """Input model for expense category CSV export."""

    categories: list = []
    total_expenses: float = 0.0
    total_revenue: float = 0.0
    revenue_available: bool = False
    prior_available: bool = False
    materiality_threshold: float = 0.0
    category_count: int = 0
    # The thresholds behind each category's change_band (absent → not printed).
    change_thresholds: Optional[dict] = None
    reading_notes: list[str] = []
    filename: str = "expense_category"


# --- Accrual Completeness Models ---


class AccrualCompletenessMemoInput(MethodologyCarrier, WorkpaperMetadata):
    """Input model for accrual completeness estimator memo export."""

    accrual_accounts: list = []
    total_accrued_balance: float = 0.0
    accrual_account_count: int = 0
    deferred_revenue_accounts: list = []
    total_deferred_revenue: float = 0.0
    monthly_run_rate: Optional[float] = None
    accrual_to_run_rate_pct: Optional[float] = None
    threshold_pct: float = 50.0
    # Absent → the memo prints "Threshold source: Not available".
    threshold_source: Optional[Literal["default", "entered"]] = None
    meets_threshold: bool = False
    below_threshold: bool = False
    prior_operating_expenses: Optional[float] = None
    prior_available: bool = False
    narrative: str = ""
    reasonableness_results: list = []
    expected_accrual_checklist: list = []
    deferred_revenue_analysis: Optional[dict] = None
    findings: list = []
    suggested_procedures: list = []
    reading_notes: list[str] = []
    filename: str = "accrual_completeness"


class AccrualCompletenessCSVInput(MethodologyCarrier):
    """Input model for accrual completeness CSV export."""

    accrual_accounts: list = []
    total_accrued_balance: float = 0.0
    accrual_account_count: int = 0
    deferred_revenue_accounts: list = []
    total_deferred_revenue: float = 0.0
    monthly_run_rate: Optional[float] = None
    accrual_to_run_rate_pct: Optional[float] = None
    threshold_pct: float = 50.0
    meets_threshold: bool = False
    below_threshold: bool = False
    prior_operating_expenses: Optional[float] = None
    prior_available: bool = False
    narrative: str = ""
    reasonableness_results: list = []
    findings: list = []
    reading_notes: list[str] = []
    filename: str = "accrual_completeness"
