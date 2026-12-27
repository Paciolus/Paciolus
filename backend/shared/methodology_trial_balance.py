"""What trial balance diagnostics records about its methodology (Sprint 1107)."""

from __future__ import annotations

from collections.abc import Callable, Iterable
from typing import Any

import accrual_completeness_engine as accrual
import classification_rules as rules
import classification_validator as validator
import expense_category_engine as expense
import going_concern_engine as gc
import lead_sheet_mapping
import lease_diagnostic_engine as lease
import population_profile_engine as profile
import ratio_engine as ratio
from audit import classification, pipeline
from audit.rules import gaps, relationships, rounding, suspense
from services.audit.cutoff_risk import analysis as cutoff
from shared import monetary
from shared import tb_diagnostic_constants as score
from shared.materiality_resolver import ORIGIN_LABELS, software_default_materiality
from shared.methodology_common import AMOUNT, SHARE, benford_bands, tier_bands
from shared.methodology_record import (
    SCORING_KEY,
    FixedRuleSpec,
    MethodologySpec,
    RanTest,
    constant,
    fixed,
    setting,
    withheld,
)
from tools_registry import BatteryTest

MATERIALITY = "Materiality"
INPUT = "Input"
CLASSIFYING = "Classifying accounts"

PRIOR = "prior-period balances, which this analysis does not take"
_ACCOUNTS = "accounts"
_PERCENT = "percent"
_TIMES = "times materiality"


def _defaults(settings: pipeline.TBSettings) -> pipeline.TBSettings:
    """The page starts at the software default; an analysis called without a threshold uses none."""
    if settings.materiality_threshold <= 0:
        return pipeline.TBSettings()
    return pipeline.TBSettings(
        materiality_threshold=software_default_materiality(), materiality_origin=ORIGIN_LABELS["software_default"]
    )


def _pairs(items: Iterable[tuple[Any, ...]]) -> list[str]:
    return [f"{word} {weight:g}" for word, weight, *_ in items]


def _words(*lists: Iterable[str]) -> list[str]:
    return [word for words in lists for word in (sorted(words) if isinstance(words, (set, frozenset)) else words)]


def _structural_signals() -> list[str]:
    s = suspense
    return [
        f"symbols only {s.SYMBOLIC_ONLY_WEIGHT:g}",
        f"letters below {s.MOSTLY_SYMBOLIC_ALPHA_SHARE:g} of the name {s.MOSTLY_SYMBOLIC_WEIGHT:g}",
        f"{s._ANNOTATION_QMARK_RE.pattern} {s.ANNOTATION_WEIGHT:g}",
        f"{s._TRAILING_QMARK_RE.pattern} {s.TRAILING_QMARK_WEIGHT:g}",
        f"{s._FX_PREFIX_RE.pattern} {s.FX_PREFIX_WEIGHT:g}",
    ]


def _related_party_patterns() -> list[str]:
    r = relationships
    return [f"{p.pattern} {r._RP_PATTERN_WEIGHT:g}" for p in (r._RP_INSTRUMENT_RE, r._RP_PARTY_RE)]


def _round_name_words() -> list[str]:
    r = rules
    return _words(
        r.ROUND_NUMBER_TIER1_SUPPRESS,
        r.ROUND_NUMBER_TIER1_SUBTYPE_SUPPRESS,
        r.ROUND_NUMBER_TIER1_CARVEOUTS,
        r.ROUND_NUMBER_TIER2_INFORMATIONAL,
        r.ROUND_NUMBER_TIER2_MINOR,
        r.ROUND_NUMBER_TIER3_MISC,
        r.ROUND_NUMBER_COGS_SUBTYPES,
        r.ROUND_NUMBER_CONTRA_REVENUE,
    )


def _classifier_words() -> list[str]:
    return [f"{r.keyword} = {r.category.value} {r.weight:g}" for r in rules.DEFAULT_RULES]


def _contra_words() -> list[str]:
    r = rules
    return _words(
        r.CONTRA_ASSET_KEYWORDS,
        r.CONTRA_REVENUE_KEYWORDS,
        r.CONTRA_EQUITY_KEYWORDS,
        r.CONTRA_EXPENSE_KEYWORDS,
        r.CONTRA_LIABILITY_KEYWORDS,
        validator.CONTRA_ACCOUNT_PATTERNS,
    )


def _accrual_words() -> list[str]:
    a = accrual
    expected = [word for item in a.EXPECTED_ACCRUALS for word in item["keywords"]]
    return _words(
        a.ACCRUAL_KEYWORDS, a.PROVISION_KEYWORDS, a.DEFERRED_REVENUE_KEYWORDS, a.DEFERRED_LIABILITY_KEYWORDS, expected
    )


def _number_ranges() -> str:
    return "; ".join(f"{start}-{end} {c.value}" for start, end, c, _w in rules.ACCOUNT_NUMBER_RANGES)


def _round_multiples() -> str:
    return "; ".join(f"{severity} at multiples of {int(d)}" for d, _name, severity in rules.ROUNDING_PATTERNS)


def _gini_bands() -> str:
    bands = "; ".join(f"{label} below {limit:g}" for limit, label in profile.GINI_THRESHOLDS)
    return f"{bands}; {profile.GINI_HIGH_LABEL} from there up"


def _ratio(key: str, name: str, good: str, middle: str, unit: str = "", *, high_is_good: bool = True) -> FixedRuleSpec:
    """How a ratio's threshold status is set: the loosest bound of each status."""

    def read() -> str:
        a, b = (f"{float(getattr(ratio, n)):g}" if n else "0" for n in (good, middle))
        word = "from" if high_is_good else "up to"
        return f"above threshold {word} {a}{unit}; at threshold {word} {b}{unit}; otherwise below threshold"

    return fixed(f"ratio_{key}", "ratios", name, "", read)


def _cash_cycle() -> str:
    r = ratio
    return (
        f"above threshold from {r.CCC_NEGATIVE_THRESHOLD} to {r.CCC_MODERATE} days; at threshold below "
        f"{r.CCC_NEGATIVE_THRESHOLD} days or up to {r.CCC_EXTENDED} days; otherwise below threshold"
    )


def _points(key: str, name: str, attribute: str) -> FixedRuleSpec:
    return constant(key, SCORING_KEY, name, "points", score, attribute)


_RATIOS = (
    _ratio("current", "Current ratio", "CURRENT_RATIO_ADEQUATE", "CURRENT_RATIO_WARNING"),
    _ratio("quick", "Quick ratio", "QUICK_RATIO_STRONG", "QUICK_RATIO_WARNING"),
    _ratio("debt_to_equity", "Debt-to-equity", "DTE_BALANCED", "DTE_MODERATE", high_is_good=False),
    _ratio("gross_margin", "Gross margin", "GROSS_MARGIN_MODERATE", "GROSS_MARGIN_LOW", "%"),
    _ratio("net_margin", "Net profit margin", "NET_MARGIN_MODERATE", "", "%"),
    _ratio("operating_margin", "Operating margin", "OP_MARGIN_ADEQUATE", "", "%"),
    _ratio("interest_coverage", "Interest coverage", "INTEREST_COVERAGE_ADEQUATE", "INTEREST_COVERAGE_WATCH"),
    _ratio("roa", "Return on assets", "ROA_ADEQUATE", "", "%"),
    _ratio("roe", "Return on equity", "ROE_ADEQUATE", "", "%"),
    _ratio("dso", "Days sales outstanding", "DSO_GOOD", "DSO_POOR", " days", high_is_good=False),
    _ratio("dpo", "Days payable outstanding", "DPO_MODERATE", "DPO_EXTENDED", " days", high_is_good=False),
    _ratio("dio", "Days inventory outstanding", "DIO_MODERATE", "DIO_EXTENDED", " days", high_is_good=False),
    fixed("ratio_ccc", "ratios", "Cash conversion cycle", "", _cash_cycle),
    _ratio("equity", "Equity ratio", "EQUITY_RATIO_STRONG", "EQUITY_RATIO_MODERATE"),
    _ratio("long_term_debt", "Long-term debt ratio", "LT_DEBT_CONSERVATIVE", "LT_DEBT_MODERATE", high_is_good=False),
    _ratio("asset_turnover", "Asset turnover", "ASSET_TURNOVER_STRONG", "ASSET_TURNOVER_ADEQUATE"),
    _ratio("inventory_turnover", "Inventory turnover", "INV_TURNOVER_STRONG", "INV_TURNOVER_ADEQUATE"),
    _ratio("receivables_turnover", "Receivables turnover", "REC_TURNOVER_STRONG", "REC_TURNOVER_ADEQUATE"),
    fixed("period_basis", "ratios", "Period", "", lambda: ratio.PERIOD_BASIS_NOTE),
)

BATTERY = (
    BatteryTest("balance", "Debits equal credits", "structural"),
    BatteryTest("equation", "Balance sheet equation", "structural"),
    BatteryTest("abnormal", "Abnormal balance direction", "structural"),
    BatteryTest("suspense", "Suspense and clearing accounts", "structural"),
    BatteryTest("concentration", "Concentration within a category", "statistical"),
    BatteryTest("revenue_concentration", "Revenue concentration", "statistical"),
    BatteryTest("expense_concentration", "Expense concentration", "statistical"),
    BatteryTest("rounding", "Round-number balances", "statistical"),
    BatteryTest("related_party", "Related party balances", "structural"),
    BatteryTest("intercompany", "Intercompany balances", "structural"),
    BatteryTest("equity", "Deficit with dividends declared", "structural"),
    BatteryTest("chart", "Chart of accounts checks", "structural"),
    BatteryTest("population", "Population profile", "statistical"),
    BatteryTest("benford", "Benford's Law on account balances", "statistical"),
    BatteryTest("expense_categories", "Expense categories", "structural"),
    BatteryTest("expense_change", "Expense categories against the prior period", "statistical", requires=PRIOR),
    BatteryTest("accrual_checklist", "Expected accruals", "structural"),
    BatteryTest("accrual_run_rate", "Accruals against the prior run-rate", "statistical", requires=PRIOR),
    BatteryTest("lease", "Lease accounts", "structural"),
    BatteryTest("lease_trend", "Lease amortization trend", "statistical", requires=PRIOR),
    BatteryTest("cutoff_round", "Cut-off: round balances", "structural"),
    BatteryTest("cutoff_prior", "Cut-off: zero balances and spikes", "statistical", requires=PRIOR),
    BatteryTest("gc_net_liability", "Going concern: net liability position", "structural"),
    BatteryTest("gc_working_capital", "Going concern: working capital deficit", "structural"),
    BatteryTest("gc_net_loss", "Going concern: net loss", "structural"),
    BatteryTest("gc_leverage", "Going concern: high leverage", "structural"),
    BatteryTest("gc_revenue_decline", "Going concern: revenue decline", "statistical", requires=PRIOR),
    BatteryTest(
        "gc_cash_flow",
        "Going concern: negative operating cash flow",
        "structural",
        requires="operating cash flow, which a trial balance does not give",
    ),
    BatteryTest(
        "gc_covenants",
        "Going concern: covenant breach",
        "structural",
        requires="covenant limits, which this analysis does not take",
    ),
    BatteryTest("ratios", "Financial ratios", "statistical"),
    BatteryTest("lead_sheets", "Lead sheet mapping", "structural"),
)

_BOTH_PATHS = (
    "balance",
    "equation",
    "abnormal",
    "suspense",
    "concentration",
    "revenue_concentration",
    "expense_concentration",
    "rounding",
    "related_party",
    "intercompany",
    "equity",
    "population",
    "ratios",
    "lead_sheets",
)
_ONE_SHEET_ONLY = ("chart", "expense_categories", "accrual_checklist", "lease", "cutoff_round")
_GOING_CONCERN = ("gc_net_liability", "gc_working_capital", "gc_net_loss", "gc_leverage")

COMBINED_SHEETS = "Not run when the analysis combines selected sheets."


def step_results(result: dict[str, Any]) -> list[RanTest]:
    """Which steps ran, from the finished analysis result."""
    out = [RanTest(key) for key in _BOTH_PATHS]
    digits = (result.get("population_profile") or {}).get("benford_analysis")
    if digits and digits["passed_prechecks"]:
        out.append(RanTest("benford"))
    else:
        out.append(RanTest("benford", True, (digits or {}).get("precheck_message") or "No account has a balance."))

    if result.get("is_consolidated"):
        return out + [RanTest(key, True, COMBINED_SHEETS) for key in (*_ONE_SHEET_ONLY, *_GOING_CONCERN)]

    out += [RanTest(key) for key in _ONE_SHEET_ONLY]
    indicators = result["going_concern"]
    if not indicators["evaluated"]:
        reason = "Unclassified balances exceed materiality, so the indicators were not evaluated."
    elif not indicators["indicators_checked"]:
        reason = "The classified accounts have no balances."
    else:
        reason = ""
    return out + [RanTest(key, bool(reason), reason) for key in _GOING_CONCERN]


def _material_rule() -> str:
    return "material at or above the materiality threshold, unless the rules of its test say otherwise"


def _lists() -> tuple[FixedRuleSpec, ...]:
    """Word and pattern lists. Outputs state each list's size and version only (owner 2026-12-26)."""
    entries: tuple[tuple[str, str, str, str, Callable[[], list[str]]], ...] = (
        ("classifier_words", CLASSIFYING, "Account type from the name", "keywords with weights", _classifier_words),
        ("contra_words", CLASSIFYING, "Contra accounts", "name patterns", _contra_words),
        (
            "suspense_words",
            "suspense",
            "Words that mark such an account",
            "keywords with weights",
            lambda: _pairs(rules.SUSPENSE_KEYWORDS),
        ),
        ("suspense_shapes", "suspense", "Name shapes that mark one", "patterns with weights", _structural_signals),
        ("rounding_names", "rounding", "Account names that lower or raise a flag", "name words", _round_name_words),
        (
            "related_party_words",
            "related_party",
            "Words that mark such a balance",
            "keywords with weights",
            lambda: _pairs(rules.RELATED_PARTY_KEYWORDS),
        ),
        (
            "related_party_patterns",
            "related_party",
            "Word pairs that mark one",
            "patterns with weights",
            _related_party_patterns,
        ),
        (
            "related_party_exclusions",
            "related_party",
            "Names left out",
            "name words",
            lambda: list(rules.RELATED_PARTY_EXCLUSION_KEYWORDS),
        ),
        (
            "intercompany_words",
            "intercompany",
            "Words that mark such a balance",
            "keywords with weights",
            lambda: _pairs(rules.INTERCOMPANY_KEYWORDS),
        ),
        (
            "equity_words",
            "equity",
            "Words that identify the accounts compared",
            "keywords with weights",
            lambda: _pairs(
                (
                    *rules.EQUITY_RETAINED_EARNINGS_KEYWORDS,
                    *rules.EQUITY_DIVIDEND_KEYWORDS,
                    *rules.EQUITY_TREASURY_KEYWORDS,
                )
            ),
        ),
        (
            "expense_words",
            "expense_categories",
            "Category from the name",
            "keywords",
            lambda: _words(
                ratio.COGS_KEYWORDS,
                expense.PAYROLL_KEYWORDS,
                expense.DEPRECIATION_KEYWORDS,
                expense.INTEREST_TAX_KEYWORDS,
            ),
        ),
        ("accrual_words", "accrual_checklist", "Words that identify an accrual", "keywords", _accrual_words),
        (
            "lease_words",
            "lease",
            "Words that identify such an account",
            "keywords",
            lambda: _words(lease.LEASE_ROU_KEYWORDS, lease.LEASE_LIABILITY_KEYWORDS, lease.LEASE_EXPENSE_KEYWORDS),
        ),
        (
            "cutoff_words",
            "cutoff_round",
            "Accounts looked at, by name",
            "keywords",
            lambda: list(cutoff.CUTOFF_SENSITIVE_KEYWORDS),
        ),
        (
            "lead_sheet_words",
            "lead_sheets",
            "Lead sheet from the name",
            "rules with weights",
            lambda: [f"{r.keyword} = {r.lead_sheet.value} {r.weight:g}" for r in lead_sheet_mapping.LEAD_SHEET_RULES],
        ),
    )
    return tuple(withheld(*entry) for entry in entries)


TRIAL_BALANCE_METHODOLOGY = MethodologySpec(
    tool="trial_balance",
    prefix="TB",
    config_cls=pipeline.TBSettings,
    default_for=_defaults,
    pinned=software_default_materiality,
    run_inputs=frozenset(
        {"materiality_threshold", "materiality_origin", "account_type_overrides", "column_mapping", "selected_sheets"}
    ),
    standards=(
        "ISA 520",
        "AU-C 520",
        "AS 2305",
        "AU-C 530",
        "ISA 570",
        "AU-C 570",
        "ASC 205-40",
        "ASC 275-10",
        "ASC 450-20",
        "ASC 606",
        "ASC 842",
        "ASC 850",
    ),
    logic_sources=(
        "account_classifier.py",
        "accrual_completeness_engine.py",
        "audit/classification.py",
        "audit/pipeline.py",
        "audit/risk_summary.py",
        "audit/rules/balance.py",
        "audit/rules/concentration.py",
        "audit/rules/equity.py",
        "audit/rules/gaps.py",
        "audit/rules/merger.py",
        "audit/rules/relationships.py",
        "audit/rules/rounding.py",
        "audit/rules/suspense.py",
        "audit/streaming_auditor.py",
        "classification_rules.py",
        "classification_validator.py",
        "expense_category_engine.py",
        "going_concern_engine.py",
        "lead_sheet_mapping.py",
        "lease_diagnostic_engine.py",
        "population_profile_engine.py",
        "ratio_engine.py",
        "services/audit/cutoff_risk/analysis.py",
        "shared/benford.py",
        "shared/monetary.py",
        "shared/tb_diagnostic_constants.py",
    ),
    battery=BATTERY,
    groups=(MATERIALITY, INPUT, CLASSIFYING),
    settings=(
        setting("materiality_threshold", MATERIALITY, "Materiality threshold", AMOUNT),
        setting("materiality_origin", MATERIALITY, "Where the threshold came from"),
        setting("selected_sheets", INPUT, "Sheets analysed", "sheets"),
        setting("column_mapping", INPUT, "Columns"),
        setting("account_type_overrides", CLASSIFYING, "Account types set by the user", _ACCOUNTS),
    ),
    fixed_rules=(
        fixed("materiality_rule", MATERIALITY, "A flagged balance is", "", _material_rule),
        constant("confident", CLASSIFYING, "Confident from", SHARE, classification, "CONFIDENCE_HIGH"),
        constant(
            "probable",
            CLASSIFYING,
            "Unclassified below; for review up to confident",
            SHARE,
            classification,
            "CONFIDENCE_MEDIUM",
        ),
        fixed("number_ranges", CLASSIFYING, "Account number ranges, when the name does not decide", "", _number_ranges),
        constant(
            "number_only",
            CLASSIFYING,
            "Confidence when only the number decides",
            SHARE,
            rules,
            "NUMBER_ONLY_CONFIDENCE",
        ),
        constant("balance_tolerance", "balance", "In balance: difference below", AMOUNT, monetary, "BALANCE_TOLERANCE"),
        constant(
            "equation_low",
            "equation",
            "Low severity: difference below",
            AMOUNT,
            classification,
            "BS_IMBALANCE_THRESHOLD_LOW",
        ),
        constant(
            "equation_high",
            "equation",
            "High severity: difference from",
            AMOUNT,
            classification,
            "BS_IMBALANCE_THRESHOLD_HIGH",
        ),
        constant(
            "suspense_confidence",
            "suspense",
            "Flagged from a confidence of",
            SHARE,
            rules,
            "SUSPENSE_CONFIDENCE_THRESHOLD",
        ),
        constant(
            "concentration_medium",
            "concentration",
            "Medium severity from",
            "share of the category",
            rules,
            "CONCENTRATION_THRESHOLD_MEDIUM",
        ),
        constant(
            "concentration_high",
            "concentration",
            "High severity from",
            "share of the category",
            rules,
            "CONCENTRATION_THRESHOLD_HIGH",
        ),
        constant(
            "concentration_minimum",
            "concentration",
            "Categories tested: total at least",
            AMOUNT,
            rules,
            "CONCENTRATION_MIN_CATEGORY_TOTAL",
        ),
        constant(
            "revenue_share",
            "revenue_concentration",
            "One account from",
            "share of revenue",
            rules,
            "REVENUE_CONCENTRATION_THRESHOLD",
        ),
        constant(
            "expense_share",
            "expense_concentration",
            "One account from",
            "share of expenses",
            rules,
            "EXPENSE_CONCENTRATION_THRESHOLD",
        ),
        constant("rounding_minimum", "rounding", "Balances tested: at least", AMOUNT, rules, "ROUNDING_MIN_AMOUNT"),
        fixed("rounding_multiples", "rounding", "Severity by multiple", "", _round_multiples),
        constant(
            "rounding_share",
            "rounding",
            "Material above",
            "share of the trial balance total",
            rules,
            "ROUND_NUMBER_TB_SHARE",
        ),
        constant(
            "rounding_repeats",
            "rounding",
            "One amount repeated on at least",
            _ACCOUNTS,
            rounding,
            "REPEATED_AMOUNT_MIN_ACCOUNTS",
        ),
        constant("rounding_listed", "rounding", "Listed, at most", _ACCOUNTS, rules, "ROUNDING_MAX_ANOMALIES"),
        constant("chart_zero", "chart", "Zero balance: debit and credit both below", AMOUNT, validator, "ZERO_BELOW"),
        constant(
            "chart_unclassified",
            "chart",
            "Unclassified account, high severity from",
            AMOUNT,
            validator,
            "UNCLASSIFIED_MATERIAL_THRESHOLD",
        ),
        constant(
            "chart_gap", "chart", "Numbering gap: at least", "account numbers", validator, "DEFAULT_GAP_THRESHOLD"
        ),
        constant(
            "chart_gap_step",
            "chart",
            "Numbering gap: and at least",
            "times the median step",
            validator,
            "GAP_MEDIAN_STEP_MULTIPLE",
        ),
        constant(
            "chart_sequence",
            "chart",
            "Gap between close accounts: at least",
            "account numbers",
            gaps,
            "DEFAULT_MIN_GAP",
        ),
        constant(
            "chart_cluster",
            "chart",
            "Close accounts: numbers apart, at most",
            "account numbers",
            gaps,
            "DEFAULT_CLUSTER_STEP",
        ),
        constant(
            "chart_sequence_medium",
            "chart",
            "Gap between close accounts: medium severity from",
            "account numbers",
            gaps,
            "MEDIUM_GAP",
        ),
        constant(
            "chart_sequence_high",
            "chart",
            "Gap between close accounts: high severity from",
            "account numbers",
            gaps,
            "HIGH_GAP",
        ),
        constant(
            "chart_naming_group",
            "chart",
            "Naming check: category of at least",
            _ACCOUNTS,
            validator,
            "MIN_NAMING_GROUP_SIZE",
        ),
        constant(
            "chart_naming_share",
            "chart",
            "Naming check: a first word shared by at least",
            "share of the category",
            validator,
            "PREFIX_DOMINANCE_RATIO",
        ),
        constant(
            "chart_naming_similarity",
            "chart",
            "Naming check: different when similarity is below",
            SHARE,
            validator,
            "SIMILARITY_THRESHOLD",
        ),
        constant(
            "chart_mismatch",
            "chart",
            "Number and name disagree: not reported above",
            "share of numbered accounts",
            validator,
            "NUMBER_RANGE_MISMATCH_SUPPRESS_RATIO",
        ),
        constant(
            "chart_penalty_high",
            "chart",
            "Quality score of 100, less for each high issue",
            "points",
            validator,
            "PENALTY_HIGH",
        ),
        constant("chart_penalty_medium", "chart", "Less for each medium issue", "points", validator, "PENALTY_MEDIUM"),
        constant("chart_penalty_low", "chart", "Less for each other issue", "points", validator, "PENALTY_LOW"),
        fixed("gini_bands", "population", "Concentration by Gini coefficient", "", _gini_bands),
        constant("near_zero", "population", "Near-zero balance: up to", AMOUNT, profile, "NEAR_ZERO_THRESHOLD"),
        constant(
            "dominant", "population", "Dominant account above", "percent of the total", profile, "DOMINANT_ACCOUNT_PCT"
        ),
        constant(
            "fence",
            "population",
            "Upper fence above the 75th percentile",
            "interquartile ranges",
            profile,
            "FENCE_IQR_MULTIPLE",
        ),
        constant("top_accounts", "population", "Largest accounts listed", _ACCOUNTS, profile, "TOP_ACCOUNTS"),
        constant(
            "quality_completeness",
            "population",
            "Data quality score: completeness",
            SHARE,
            profile,
            "QUALITY_WEIGHT_COMPLETENESS",
        ),
        constant(
            "quality_direction",
            "population",
            "Data quality score: normal balances",
            SHARE,
            profile,
            "QUALITY_WEIGHT_NORMAL_BALANCE",
        ),
        constant(
            "quality_zero",
            "population",
            "Data quality score: non-zero balances",
            SHARE,
            profile,
            "QUALITY_WEIGHT_ZERO_BALANCE",
        ),
        constant("benford_accounts", "benford", "Minimum population", _ACCOUNTS, profile, "BENFORD_MIN_ENTRIES"),
        constant(
            "benford_magnitude",
            "benford",
            "Minimum range of amounts",
            "orders of magnitude",
            profile,
            "BENFORD_MIN_MAGNITUDE_RANGE",
        ),
        *benford_bands("benford"),
        constant(
            "change_both", "expense_change", "Change with materiality exceeded", _PERCENT, expense, "CHANGE_PCT_BOTH"
        ),
        constant("change_either", "expense_change", "Change on its own", _PERCENT, expense, "CHANGE_PCT_EITHER"),
        fixed(
            "accrual_types",
            "accrual_checklist",
            "Accruals looked for",
            "",
            lambda: "; ".join(str(e["name"]) for e in accrual.EXPECTED_ACCRUALS),
        ),
        constant(
            "accruals_missing",
            "accrual_checklist",
            "Moderate up to; high above",
            "missing types",
            accrual,
            "MISSING_TYPES_MODERATE_MAX",
        ),
        constant(
            "run_rate",
            "accrual_run_rate",
            "Accruals at least",
            "percent of one month",
            accrual,
            "DEFAULT_THRESHOLD_PCT",
        ),
        constant(
            "run_rate_reasonable",
            "accrual_run_rate",
            "Reasonable: variance up to",
            SHARE,
            accrual,
            "REASONABLE_VARIANCE_PCT",
        ),
        constant(
            "run_rate_moderate", "accrual_run_rate", "Moderate: variance up to", SHARE, accrual, "MODERATE_VARIANCE_PCT"
        ),
        constant(
            "driver_payroll",
            "accrual_run_rate",
            "Payroll driver",
            "share of operating expenses",
            accrual,
            "PAYROLL_DRIVER_SHARE",
        ),
        constant(
            "driver_utilities",
            "accrual_run_rate",
            "Utilities driver",
            "share of operating expenses",
            accrual,
            "UTILITIES_DRIVER_SHARE",
        ),
        constant(
            "driver_rent",
            "accrual_run_rate",
            "Rent driver",
            "share of operating expenses",
            accrual,
            "RENT_DRIVER_SHARE",
        ),
        constant(
            "lease_reduction",
            "lease_trend",
            "Low reduction of the asset: below",
            _PERCENT,
            lease,
            "MIN_ROU_REDUCTION_PCT",
        ),
        constant(
            "cutoff_multiple", "cutoff_round", "A round balance is a multiple of", AMOUNT, cutoff, "ROUND_MULTIPLE"
        ),
        constant(
            "cutoff_severity", "cutoff_round", "Medium severity from; low below", _TIMES, cutoff, "MATERIALITY_MULTIPLE"
        ),
        constant("cutoff_spike", "cutoff_prior", "Spike above", "times the prior balance", cutoff, "SPIKE_RATIO"),
        constant(
            "cutoff_spike_high",
            "cutoff_prior",
            "Spike, high severity above",
            "times the prior balance",
            cutoff,
            "SPIKE_RATIO_HIGH",
        ),
        constant(
            "gc_deficit_high",
            "gc_working_capital",
            "High: deficit above current assets divided by",
            "",
            gc,
            "WORKING_CAPITAL_HIGH_DIVISOR",
        ),
        constant("gc_leverage_limit", "gc_leverage", "Debt-to-equity above", "times", gc, "LEVERAGE_THRESHOLD"),
        constant("gc_leverage_high", "gc_leverage", "High: debt-to-equity above", "times", gc, "LEVERAGE_HIGH"),
        constant(
            "gc_decline",
            "gc_revenue_decline",
            "Decline above",
            "share of prior revenue",
            gc,
            "REVENUE_DECLINE_THRESHOLD",
        ),
        constant(
            "gc_decline_high",
            "gc_revenue_decline",
            "High: decline above",
            "share of prior revenue",
            gc,
            "REVENUE_DECLINE_HIGH",
        ),
        constant(
            "gc_cash_high", "gc_cash_flow", "High: outflow above", _TIMES, gc, "CASH_FLOW_HIGH_MATERIALITY_MULTIPLE"
        ),
        constant(
            "gc_covenant_high",
            "gc_covenants",
            "High: limits breached, at least",
            "limits",
            gc,
            "COVENANT_HIGH_BREACHES",
        ),
        *_RATIOS,
        constant(
            "lead_sheet_last_word",
            "lead_sheets",
            "Confidence when the last word decides",
            SHARE,
            lead_sheet_mapping,
            "TERMINAL_TOKEN_CONFIDENCE",
        ),
        *_lists(),
        _points(
            "points_out_of_balance", "Out of balance (not scored when sheets are combined)", "POINTS_OUT_OF_BALANCE"
        ),
        _points("points_material", "Each material exception", "POINTS_MATERIAL"),
        _points("points_minor", "Each minor observation", "POINTS_MINOR"),
        _points("points_informational", "Informational notes, 1 each, at most", "POINTS_INFORMATIONAL_MAX"),
        constant(
            "coverage_high",
            SCORING_KEY,
            "High coverage: material exceptions from",
            "percent of total debits",
            score,
            "COVERAGE_HIGH_PCT",
        ),
        _points("points_coverage_high", "High coverage", "POINTS_COVERAGE_HIGH"),
        constant(
            "coverage_moderate",
            SCORING_KEY,
            "Moderate coverage: material exceptions from",
            "percent of total debits",
            score,
            "COVERAGE_MODERATE_PCT",
        ),
        _points("points_coverage_moderate", "Moderate coverage", "POINTS_COVERAGE_MODERATE"),
        _points("points_suspense", "Suspense balance", "POINTS_SUSPENSE"),
        _points(
            "points_credit_asset", "Credit balance in an asset account, none material", "POINTS_CREDIT_BALANCE_ASSET"
        ),
        _points("points_related_party", "Any related party balance", "POINTS_RELATED_PARTY"),
        _points("points_intercompany", "Any intercompany gap", "POINTS_INTERCOMPANY"),
        _points("points_equity", "Deficit with dividends declared", "POINTS_EQUITY_SIGNAL"),
        _points("score_max", "Highest score", "SCORE_MAX"),
        fixed("tier_bands", SCORING_KEY, "Diagnostic tiers, by score", "", tier_bands),
    ),
)
