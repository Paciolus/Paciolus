"""
Tools Registry — Sprint 717 single source of truth for the Paciolus catalog.

Every tool that contributes to the marketing-canon "18 tools" claim must
appear in this registry. CI test `tests/test_catalog_consistency.py`
enforces:
  - registry tool count == frontend `tool-ledger.ts` length
  - registry test counts match each engine's actual test list length
  - every tool's cited standards are registered in `standards_registry.py`

Origin: agent-sweep 2026-04-24 — Hallucination Audit C-1 + MarketScout Top-1
launch-blocker found 11 surfaces with the "12 vs 18" tool-count drift after
Sprint 689g flipped the backend constant but didn't propagate to the frontend
catalog or the marketing/legal pages.

The 18 tools = original 12 (Sprint 706 catalog) + 6 NEW from Sprint 689b–g.
Multi-Currency (689a) is excluded from the 18 — it's a side-car panel
already wired into 4 other tools, promoted to a standalone page in 689a but
not a *new* audit tool. (Reflected in the `is_marketing_audit_tool` flag.)
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final


@dataclass(frozen=True)
class BatteryTest:
    """One test in a tool's battery, as the engine returns it.

    ``key`` and ``tier`` are the engine's ``test_key`` and ``test_tier``;
    ``name`` is its ``test_name``. ``requires`` names the optional supporting
    file or column the test needs (empty when it needs none). Any test can
    still be skipped for being switched off in settings or for too small a
    population; those are not declared here. ``when_unavailable`` says
    what the engine does without that input: ``"skipped"`` keeps the result
    slot and marks it skipped; ``"omitted"`` leaves the test out of the results.
    ``tests/test_battery_registry_contract.py`` compares this declaration with
    each engine's actual output.
    """

    key: str
    name: str
    tier: str  # 'structural' / 'statistical' / 'advanced' / 'contract'
    requires: str = ""
    when_unavailable: str = "skipped"  # 'skipped' / 'omitted'


def _t(key: str, name: str, tier: str, requires: str = "", when_unavailable: str = "skipped") -> BatteryTest:
    return BatteryTest(key, name, tier, requires, when_unavailable)


_SUBLEDGER = "AR sub-ledger file"
_CONTRACT = "contract data columns"

JE_BATTERY: Final[tuple[BatteryTest, ...]] = (
    _t("unbalanced_entries", "Unbalanced Entries", "structural"),
    _t("missing_fields", "Missing Fields", "structural"),
    _t("duplicate_entries", "Duplicate Entries", "structural"),
    _t("round_amounts", "Round Dollar Amounts", "structural"),
    _t("unusual_amounts", "Unusual Amounts", "structural"),
    _t("benford_law", "Benford's Law", "statistical"),
    _t("weekend_postings", "Weekend Postings", "statistical"),
    _t("month_end_clustering", "Month-End Clustering", "statistical"),
    _t("single_user_high_volume", "Single-User High Volume", "statistical", "posted-by column"),
    _t("after_hours_postings", "After-Hours Postings", "statistical", "posting times"),
    _t("numbering_gaps", "Sequential Numbering Gaps", "statistical", "numeric entry ID column"),
    _t("backdated_entries", "Backdated Entries", "statistical", "posting date and entry date columns"),
    _t("suspicious_keywords", "Suspicious Keywords", "statistical", "description column"),
    _t("holiday_postings", "Holiday Postings", "statistical"),
    _t("reciprocal_entries", "Reciprocal Entries", "advanced"),
    _t("just_below_threshold", "Just-Below-Threshold", "advanced"),
    _t("account_frequency_anomaly", "Account Frequency Anomaly", "advanced"),
    _t("description_length_anomaly", "Description Length Anomaly", "advanced", "description column"),
    _t("unusual_account_combinations", "Unusual Account Combinations", "advanced"),
)

AP_BATTERY: Final[tuple[BatteryTest, ...]] = (
    _t("exact_duplicate_payments", "Exact Duplicate Payments", "structural"),
    _t("missing_critical_fields", "Missing Critical Fields", "structural"),
    _t("check_number_gaps", "Check Number Gaps", "structural", "numeric check number column"),
    _t("round_dollar_amounts", "Round Dollar Amounts", "structural"),
    _t("payment_before_invoice", "Payment Before Invoice", "structural", "invoice date column"),
    _t("invoice_without_po", "Invoice Without PO", "structural", "PO number column"),
    _t("fuzzy_duplicate_payments", "Fuzzy Duplicate Payments", "statistical"),
    _t("invoice_number_reuse", "Invoice Number Reuse", "statistical"),
    _t("unusual_payment_amounts", "Unusual Payment Amounts", "statistical"),
    _t("weekend_payments", "Weekend Payments", "statistical"),
    _t("high_frequency_vendors", "High-Frequency Vendors", "statistical"),
    _t("vendor_name_variations", "Vendor Name Variations", "advanced"),
    _t("just_below_threshold", "Just-Below-Threshold", "advanced"),
    _t("suspicious_descriptions", "Suspicious Descriptions", "advanced"),
)

REVENUE_BATTERY: Final[tuple[BatteryTest, ...]] = (
    _t("large_manual_entries", "Large Manual Revenue Entries", "structural"),
    _t("year_end_concentration", "Year-End Revenue Concentration", "structural"),
    _t("round_revenue_amounts", "Round Revenue Amounts", "structural"),
    _t("sign_anomalies", "Revenue Sign Anomalies", "structural"),
    _t("unclassified_entries", "Unclassified Revenue Entries", "structural"),
    _t("zscore_outliers", "Z-Score Outliers", "statistical"),
    _t("trend_variance", "Revenue Trend Variance", "statistical"),
    _t("concentration_risk", "Revenue Concentration Risk", "statistical"),
    _t("cutoff_risk", "Cut-Off Risk", "statistical"),
    _t("prior_period_timing", "Prior-Period Timing", "statistical"),
    _t("benford_law", "Benford's Law Analysis", "advanced"),
    _t("duplicate_entries", "Duplicate Revenue Entries", "advanced"),
    _t("contra_revenue_anomalies", "Contra-Revenue Anomalies", "advanced"),
    _t("contract_validity", "Contract Data Completeness (ASC 606 Step 1)", "advanced", _CONTRACT),
    _t("recognition_before_satisfaction", "Recognition Before Satisfaction", "contract", _CONTRACT),
    _t("missing_obligation_linkage", "Missing Obligation Linkage", "contract", _CONTRACT),
    _t("modification_treatment_mismatch", "Modification Treatment Mismatch", "contract", _CONTRACT),
    _t("allocation_inconsistency", "Allocation Inconsistency", "contract", _CONTRACT),
)

AR_BATTERY: Final[tuple[BatteryTest, ...]] = (
    _t("ar_sign_anomalies", "AR Balance Sign Anomalies", "structural"),
    _t("missing_allowance", "Missing Contra-Account", "structural"),
    _t("ar_sl_negative_invoice", "AR Sub-ledger Negative Invoice", "structural", _SUBLEDGER),
    _t("negative_aging", "Negative Aging Buckets", "structural", _SUBLEDGER),
    _t("unreconciled_detail", "Unreconciled AR Detail", "structural", _SUBLEDGER),
    _t("bucket_concentration", "Aging Bucket Concentration", "statistical", _SUBLEDGER),
    _t("past_due_concentration", "Past-Due Concentration", "statistical", _SUBLEDGER),
    _t("allowance_adequacy", "Allowance Adequacy Ratio", "statistical"),
    _t("customer_concentration", "Customer Concentration", "statistical", _SUBLEDGER),
    _t("dso_trend", "DSO Trend Variance", "statistical"),
    _t("rollforward_reconciliation", "Roll-Forward Reconciliation", "advanced", _SUBLEDGER),
    _t("credit_limit_breaches", "Credit Limit Breaches", "advanced", _SUBLEDGER),
)

PAYROLL_BATTERY: Final[tuple[BatteryTest, ...]] = (
    _t("PR-T1", "Duplicate Employee IDs", "structural"),
    _t("PR-T12", "Duplicate Employee Names", "advanced"),
    _t("PR-T13", "Gross-to-Net Reconciliation", "structural", "deductions and net pay columns"),
    _t("PR-T2", "Missing Critical Fields", "structural"),
    _t("PR-T3", "Round Salary Amounts", "structural"),
    _t("PR-T4", "Pay After Termination", "structural", "termination date column", "omitted"),
    _t("PR-T5", "Check Number Gaps", "structural", "check number column", "omitted"),
    _t("PR-T6", "Unusual Pay Amounts", "statistical"),
    _t("PR-T7", "Pay Frequency Anomalies", "statistical"),
    _t("PR-T8", "Benford's Law — Gross Pay", "statistical"),
    _t("PR-T9", "Ghost Employee Indicators", "advanced"),
    _t("PR-T10", "Duplicate Bank Accounts / Addresses", "advanced", "bank account or address column", "omitted"),
    _t("PR-T11", "Duplicate Tax IDs", "advanced", "tax ID column", "omitted"),
)

FA_BATTERY: Final[tuple[BatteryTest, ...]] = (
    _t("fully_depreciated", "Fully Depreciated Assets", "structural"),
    _t("missing_fields", "Missing Required Fields", "structural"),
    _t("negative_values", "Negative Values", "structural"),
    _t("over_depreciation", "Over-Depreciation", "structural"),
    _t("useful_life_outliers", "Useful Life Outliers", "statistical"),
    _t("cost_zscore_outliers", "Cost Z-Score Outliers", "statistical"),
    _t("age_concentration", "Asset Age Concentration", "statistical"),
    _t("depreciation_recalc", "Depreciation Recalculation", "statistical"),
    _t("duplicate_assets", "Duplicate Assets", "advanced"),
    _t("residual_value_anomalies", "Residual Value Anomalies", "advanced"),
    _t("lease_indicators", "Lease Asset Indicators", "advanced"),
)

INVENTORY_BATTERY: Final[tuple[BatteryTest, ...]] = (
    _t("missing_fields", "Missing Required Fields", "structural"),
    _t("negative_values", "Negative Values", "structural"),
    _t("value_mismatch", "Extended Value Mismatch", "structural"),
    _t("unit_cost_outliers", "Unit Cost Outliers", "statistical"),
    _t("quantity_outliers", "Quantity Outliers", "statistical"),
    _t("slow_moving", "Slow-Moving Inventory", "statistical"),
    _t("category_concentration", "Category Concentration", "statistical"),
    _t("duplicate_items", "Duplicate Items", "advanced"),
    _t("zero_value_items", "Zero-Value Items", "advanced"),
    _t("lcm_nrv_indicator", "LCM / NRV Indicator", "advanced", "selling price column"),
)


@dataclass(frozen=True)
class Tool:
    """A single Paciolus tool."""

    slug: str  # canonical key matching `enforce_tool_access` and `ToolName` enum
    display_name: str  # short name as shown in nav / tool-ledger
    category: str  # 'Core Analysis' / 'Testing Suite' / 'Advanced'
    test_count: int | None  # number of automated tests in the engine, None for non-test-suite tools
    standards: tuple[str, ...]  # codes that must exist in standards_registry
    is_marketing_audit_tool: bool  # counts toward the "18 tools" marketing claim
    has_dedicated_page: bool  # has /tools/<slug> page (vs side-car only)
    summary: str  # one-liner for tool-ledger.ts
    # Sprint 891 (16A): what the dashboard, activity feed and command surfaces read.
    href: str | None = None  # page URL, None for tools without a dedicated page
    short_label: str = ""  # Quick Launch / activity-feed label
    dashboard_description: str = ""  # empty = not on the dashboard
    dashboard_icon: str = ""  # key in components/dashboard/ToolIcon.tsx
    # Order 23 (ROT-73): the tests the engine returns, in order. test_count must equal its length.
    battery: tuple[BatteryTest, ...] = ()


# ───────────────── Registry ─────────────────

TOOLS: Final[tuple[Tool, ...]] = (
    # ── Core Analysis (4) ───────────────────────────────
    Tool(
        slug="trial_balance",
        href="/tools/trial-balance",
        short_label="TB Diagnostics",
        dashboard_description="Ratio analysis, anomaly detection, lead sheets",
        dashboard_icon="chart",
        display_name="Trial Balance Diagnostics",
        category="Core Analysis",
        test_count=None,
        standards=("ISA 520", "ISA 315", "AU-C 520", "AS 2305", "ISA 570", "AU-C 570"),
        is_marketing_audit_tool=True,
        has_dedicated_page=True,
        summary="Ratio analysis, anomaly detection, lead-sheet mapping, and financial-statement generation from a single TB upload.",
    ),
    Tool(
        slug="multi_period",
        href="/tools/multi-period",
        short_label="Multi-Period",
        dashboard_description="Trend analysis across reporting periods",
        dashboard_icon="clock",
        display_name="Multi-Period Comparison",
        category="Core Analysis",
        test_count=None,
        standards=("ISA 520", "AS 2305"),
        is_marketing_audit_tool=True,
        has_dedicated_page=True,
        summary="Side-by-side variance analysis across up to three periods.",
    ),
    Tool(
        slug="bank_reconciliation",
        href="/tools/bank-rec",
        short_label="Bank Rec",
        dashboard_description="Bank-to-book reconciliation testing",
        dashboard_icon="banknotes",
        display_name="Bank Reconciliation",
        category="Core Analysis",
        test_count=None,
        # Sprint 837: ISA 505 removed. The tool reconciles the client's own bank and
        # ledger records (ISA 500); a bank confirmation (ISA 505 / AS 2310) is a
        # separate procedure the auditor may perform.
        standards=("ISA 500",),
        is_marketing_audit_tool=True,
        has_dedicated_page=True,
        summary="Match bank statements against book records to surface reconciling items and unexplained discrepancies.",
    ),
    Tool(
        slug="three_way_match",
        href="/tools/three-way-match",
        short_label="Three-Way Match",
        dashboard_description="PO, receipt, and invoice matching",
        dashboard_icon="receipt",
        display_name="Three-Way Match",
        category="Core Analysis",
        test_count=None,
        standards=("ISA 500", "AS 1105"),
        is_marketing_audit_tool=True,
        has_dedicated_page=True,
        summary="PO / receiving report / vendor invoice reconciliation to surface procurement anomalies.",
    ),
    # ── Testing Suite (7) ───────────────────────────────
    Tool(
        slug="journal_entry_testing",
        battery=JE_BATTERY,
        href="/tools/journal-entry-testing",
        short_label="JE Testing",
        dashboard_description=f"{len(JE_BATTERY)}-test battery incl. Benford and fraud-risk indicators",
        dashboard_icon="shield",
        display_name="Journal Entry Testing",
        category="Testing Suite",
        test_count=19,
        standards=("ISA 240", "AS 2401", "Nigrini 2012"),
        is_marketing_audit_tool=True,
        has_dedicated_page=True,
        summary=f"Benford's Law, structural validation, weekend/holiday posting, round-dollar, reversal-window — {len(JE_BATTERY)}-test battery over the GL.",
    ),
    Tool(
        slug="ap_testing",
        battery=AP_BATTERY,
        href="/tools/ap-testing",
        short_label="AP Testing",
        dashboard_description="Duplicate payments, vendor anomalies",
        dashboard_icon="calculator",
        display_name="AP Payment Testing",
        category="Testing Suite",
        test_count=14,
        standards=("ISA 240", "AS 2401", "ISA 500", "ACFE 2026"),
        is_marketing_audit_tool=True,
        has_dedicated_page=True,
        summary="Duplicate payments, vendor anomalies, ghost vendors, and invoice-without-PO flags across the AP register.",
    ),
    Tool(
        slug="revenue_testing",
        battery=REVENUE_BATTERY,
        href="/tools/revenue-testing",
        short_label="Revenue Testing",
        dashboard_description="ASC 606 / IFRS 15 contract analysis",
        dashboard_icon="banknotes",
        display_name="Revenue Testing",
        category="Testing Suite",
        test_count=18,
        standards=("ASC 606", "IFRS 15", "ISA 240", "AS 2401", "ISA 500", "Nigrini 2012"),
        is_marketing_audit_tool=True,
        has_dedicated_page=True,
        summary="ASC 606 / IFRS 15 contract-aware revenue testing including cut-off, prior-period timing, and contract validity.",
    ),
    Tool(
        slug="ar_aging",
        battery=AR_BATTERY,
        href="/tools/ar-aging",
        short_label="AR Aging",
        dashboard_description="Receivables aging and collectibility",
        dashboard_icon="clock",
        display_name="AR Aging",
        category="Testing Suite",
        test_count=12,
        standards=("ISA 540", "AS 2501", "ISA 500", "ASC 326", "IFRS 9", "AS 2310"),
        is_marketing_audit_tool=True,
        has_dedicated_page=True,
        summary="Aged receivables analysis with collectibility risk, concentration, and sign-anomaly detection.",
    ),
    Tool(
        slug="payroll_testing",
        battery=PAYROLL_BATTERY,
        href="/tools/payroll-testing",
        short_label="Payroll Testing",
        dashboard_description="Ghost-employee indicators, rate anomalies",
        dashboard_icon="calculator",
        display_name="Payroll Testing",
        category="Testing Suite",
        test_count=13,
        standards=("ISA 240", "AS 2401", "ISA 500", "ACFE 2026", "Nigrini 2012"),
        is_marketing_audit_tool=True,
        has_dedicated_page=True,
        summary="Ghost-employee indicators, rate anomalies, overtime spikes, gross-to-net reconciliation across the payroll register.",
    ),
    Tool(
        slug="fixed_asset_testing",
        battery=FA_BATTERY,
        href="/tools/fixed-assets",
        short_label="Fixed Assets",
        dashboard_description="Depreciation, disposals, lease flags",
        dashboard_icon="building",
        display_name="Fixed Assets",
        category="Testing Suite",
        test_count=11,
        standards=("ISA 500", "ISA 540", "AS 2501", "IAS 16", "ASC 360", "ASC 842", "IFRS 16"),
        is_marketing_audit_tool=True,
        has_dedicated_page=True,
        summary="Depreciation recalc, disposals, and lease-classification flags against the FA register.",
    ),
    Tool(
        slug="inventory_testing",
        battery=INVENTORY_BATTERY,
        href="/tools/inventory-testing",
        short_label="Inventory Testing",
        dashboard_description="Valuation, obsolescence, cutoff",
        dashboard_icon="box",
        display_name="Inventory Testing",
        category="Testing Suite",
        test_count=10,
        # Sprint 837: ISA 501 removed — no test involves attending a physical count.
        standards=("ISA 500", "ISA 540", "AS 2501", "IAS 2", "ASC 330"),
        is_marketing_audit_tool=True,
        has_dedicated_page=True,
        summary="Valuation anomalies, LCM/NRV, obsolescence indicators, and cutoff issues across inventory records.",
    ),
    # ── Advanced — Original (1) ─────────────────────────
    Tool(
        slug="statistical_sampling",
        href="/tools/statistical-sampling",
        short_label="Stat Sampling",
        dashboard_description="ISA 530 sample design and evaluation",
        dashboard_icon="percentage",
        display_name="Statistical Sampling",
        category="Advanced",
        test_count=None,
        standards=("ISA 530", "AS 2315", "AU-C 530", "AICPA Audit Sampling Guide"),
        is_marketing_audit_tool=True,
        has_dedicated_page=True,
        summary="Monetary unit sampling (Stringer bound) and simple random sampling per ISA 530, with stratification, projection and evaluation.",
    ),
    # ── Advanced — Promoted in 689b–g (6) ───────────────
    Tool(
        slug="sod_checker",
        href="/tools/sod",
        short_label="Segregation of Duties",
        dashboard_description="Conflicting roles and access combinations",
        dashboard_icon="shield",
        display_name="Segregation of Duties",
        category="Advanced",
        test_count=None,
        standards=("COSO 2013", "ISA 315"),
        is_marketing_audit_tool=True,
        has_dedicated_page=True,
        summary="Analyze user-role and role-permission matrices against a hardcoded SoD rule library — per-user risk ranking with mitigating control suggestions.",
    ),
    Tool(
        slug="intercompany_elimination",
        href="/tools/intercompany",
        short_label="Intercompany",
        dashboard_description="Elimination entries and mismatches",
        dashboard_icon="building",
        display_name="Intercompany Elimination",
        category="Advanced",
        test_count=None,
        standards=("ASC 810", "IFRS 10", "ISA 600"),
        is_marketing_audit_tool=True,
        has_dedicated_page=True,
        summary="Multi-entity TB upload to match reciprocal intercompany balances, propose elimination journal entries, and render a consolidation worksheet.",
    ),
    Tool(
        slug="w2_reconciliation",
        href="/tools/w2-reconciliation",
        short_label="W-2 / W-3",
        dashboard_description="W-2, W-3 and Form 941 reconciliation",
        dashboard_icon="receipt",
        display_name="W-2 / W-3 Reconciliation",
        category="Advanced",
        test_count=None,
        standards=("IRC §6051", "Form W-2", "Form W-3", "Form 941"),
        is_marketing_audit_tool=True,
        has_dedicated_page=True,
        summary="Reconcile payroll YTD to draft W-2s, and Form 941 quarterlies to payroll YTD and the W-3, before year-end filing.",
    ),
    Tool(
        slug="form_1099",
        href="/tools/form-1099",
        short_label="1099 Review",
        dashboard_description="Vendor payments against 1099 thresholds",
        dashboard_icon="receipt",
        display_name="1099 Vendor Threshold Review",
        category="Advanced",
        test_count=None,
        standards=("IRC §6041", "IRC §6041A"),
        is_marketing_audit_tool=True,
        has_dedicated_page=True,
        summary="Identify vendors meeting 1099-NEC / 1099-MISC / 1099-INT thresholds with corporate safe-harbor and processor-exemption logic.",
    ),
    Tool(
        slug="book_to_tax",
        href="/tools/book-to-tax",
        short_label="Book-to-Tax",
        dashboard_description="Schedule M-1 / M-3 and tax provision draft",
        dashboard_icon="calculator",
        display_name="Book-to-Tax Reconciliation",
        category="Advanced",
        test_count=None,
        standards=("Form 1120 Schedule M-1", "Form 1120 Schedule M-3", "ASC 740"),
        is_marketing_audit_tool=True,
        has_dedicated_page=True,
        summary="Bridge book pretax income to taxable income with Schedule M-1 / M-3 reconciliation and ASC 740 deferred-tax roll.",
    ),
    Tool(
        slug="cash_flow_projector",
        href="/tools/cash-flow-projector",
        short_label="Cash Flow",
        dashboard_description="90-day cash position across scenarios",
        dashboard_icon="banknotes",
        display_name="Cash Flow Projector",
        category="Advanced",
        test_count=None,
        # Sprint 837: ASC 230 removed — it governs historical cash flow statements,
        # not forecasts. No standard is cited for the projection itself.
        standards=("ISA 570", "AU-C 570"),
        is_marketing_audit_tool=True,
        has_dedicated_page=True,
        summary="Project 90-day cash position across base / stress / best scenarios with liquidity-breach flagging.",
    ),
    # ── Side-car (not counted toward the 18) ────────────
    Tool(
        slug="currency_rates",
        href="/tools/multi-currency",
        short_label="Multi-Currency",
        display_name="Multi-Currency Conversion",
        category="Advanced",
        test_count=None,
        standards=("IAS 21", "ASC 830"),
        is_marketing_audit_tool=False,  # Side-car panel promoted to standalone page in 689a, not a new audit tool
        has_dedicated_page=True,
        summary="Manage exchange-rate tables and manual rate entries — ISO 4217 validation, cohort-aware staleness detection.",
    ),
)

for _tool in TOOLS:
    if _tool.battery and _tool.test_count != len(_tool.battery):
        raise AssertionError(
            f"{_tool.slug}: test_count={_tool.test_count} but the declared battery has {len(_tool.battery)} tests"
        )

TOOLS_BY_SLUG: Final[dict[str, Tool]] = {t.slug: t for t in TOOLS}


# ───────────────── Public derived constants ─────────────

# The marketing canon — the "X tools" claim across pricing, terms, marketing pages.
MARKETING_AUDIT_TOOL_COUNT: Final[int] = sum(1 for t in TOOLS if t.is_marketing_audit_tool)


def marketing_audit_tools() -> tuple[Tool, ...]:
    """Return the tools that count toward the marketing-canon tool count."""
    return tuple(t for t in TOOLS if t.is_marketing_audit_tool)


def all_tools() -> tuple[Tool, ...]:
    """Return every tool in the registry, including side-cars."""
    return TOOLS


def get(slug: str) -> Tool:
    """Return the tool by slug or raise KeyError."""
    return TOOLS_BY_SLUG[slug]


def is_registered(slug: str) -> bool:
    """Return True if `slug` matches a registered tool."""
    return slug in TOOLS_BY_SLUG
