"""What AR aging analysis records about its methodology (Sprint 1094)."""

from __future__ import annotations

from services.audit.ar_aging import analysis as ar
from shared.methodology_common import AMOUNT, DAYS, SHARE, SHARED_LOGIC, SWITCH, WEIGHT, scoring_rules
from shared.methodology_record import SCORING_KEY, MethodologySpec, constant, fixed, setting, withheld

ITEMS = "sub-ledger items"
CLASSIFICATION = "Account classification and aging"


def _buckets() -> str:
    last = ar.STANDARD_AGING_BUCKETS[-1]
    return "; ".join(f"{low} to {high}" for _name, low, high in ar.STANDARD_AGING_BUCKETS[:-1]) + f"; {last[1]} or more"


def _account_names() -> list[str]:
    lists = (ar.AR_ACCOUNT_PATTERNS, ar.ALLOWANCE_PATTERNS, ar.REVENUE_ACCOUNT_PATTERNS)
    return [f"{pattern} {weight:g}" for patterns in lists for pattern, weight, _anchored in patterns]


def _top(key: str, test_key: str, attribute: str, group: str):  # type: ignore[no-untyped-def]
    return constant(key, test_key, f"Largest items listed for each {group}", ITEMS, ar, attribute)


AR_METHODOLOGY = MethodologySpec(
    tool="ar_aging",
    prefix="AR",
    config_cls=ar.ARAgingConfig,
    standards=("ISA 500", "ISA 540", "AS 2501", "ASC 326", "IFRS 9", "AS 2310"),
    logic_sources=("services/audit/ar_aging/analysis.py", "shared/column_detector.py", *SHARED_LOGIC),
    enabled_by={
        "ar_sign_anomalies": "sign_anomaly_enabled",
        "ar_sl_negative_invoice": "sign_anomaly_enabled",
        "missing_allowance": "missing_allowance_enabled",
        "negative_aging": "negative_aging_enabled",
        "credit_limit_breaches": "credit_limit_enabled",
    },
    groups=(CLASSIFICATION,),
    settings=(
        setting(
            "sign_anomaly_enabled",
            "ar_sign_anomalies",
            "Test switched on (also AR Sub-ledger Negative Invoice)",
            SWITCH,
        ),
        setting("missing_allowance_enabled", "missing_allowance", "Test switched on", SWITCH),
        setting("negative_aging_enabled", "negative_aging", "Test switched on", SWITCH),
        setting("reconciliation_threshold_pct", "unreconciled_detail", "Difference allowed, of the balance", SHARE),
        setting("reconciliation_threshold_abs", "unreconciled_detail", "Difference allowed, at least", AMOUNT),
        setting("bucket_concentration_threshold", "bucket_concentration", "One bucket flagged above", SHARE),
        setting("past_due_days", "past_due_concentration", "Past due when aged more than", DAYS),
        setting("past_due_threshold_pct", "past_due_concentration", "Past-due share flagged above", SHARE),
        setting("past_due_high_pct", "past_due_concentration", "High severity above", SHARE),
        setting("allowance_low_pct", "allowance_adequacy", "Allowance flagged below, of the balance", SHARE),
        setting("allowance_high_pct", "allowance_adequacy", "Allowance flagged above, of the balance", SHARE),
        setting("customer_concentration_threshold", "customer_concentration", "One customer flagged above", SHARE),
        setting("customer_concentration_high", "customer_concentration", "High severity above", SHARE),
        setting("dso_variance_threshold", "dso_trend", "Change flagged above", SHARE),
        setting("dso_high_threshold", "dso_trend", "High severity: change above", SHARE),
        setting("prior_period_dso", "dso_trend", "Prior-period DSO supplied", DAYS),
        setting("days_in_period", "dso_trend", "Days in the period", DAYS),
        setting("beginning_ar_balance", "rollforward_reconciliation", "Beginning balance supplied", AMOUNT),
        setting("collections_total", "rollforward_reconciliation", "Collections supplied", AMOUNT),
        setting("rollforward_threshold_pct", "rollforward_reconciliation", "Difference allowed, of the balance", SHARE),
        setting("credit_limit_enabled", "credit_limit_breaches", "Test switched on", SWITCH),
        setting("credit_limit_high_pct", "credit_limit_breaches", "High severity: balance above the limit times", ""),
        setting("as_of_date", CLASSIFICATION, "As-of date supplied for aging"),
    ),
    fixed_rules=(
        constant("sign_high", "ar_sign_anomalies", "High severity above", AMOUNT, ar, "SIGN_HIGH_AMOUNT"),
        constant(
            "negative_invoice_high", "ar_sl_negative_invoice", "High severity above", AMOUNT, ar, "SIGN_HIGH_AMOUNT"
        ),
        constant(
            "reconciliation_high",
            "unreconciled_detail",
            "High severity: difference above, of the balance",
            SHARE,
            ar,
            "RECONCILIATION_HIGH_SHARE",
        ),
        fixed(
            "aged_buckets",
            "bucket_concentration",
            "High severity when the bucket is",
            "",
            lambda: " or ".join(b.replace("over_120", "over 120") + " days" for b in ar.AGED_BUCKETS),
        ),
        _top("bucket_top", "bucket_concentration", "BUCKET_TOP_N", "bucket"),
        constant(
            "past_due_top", "past_due_concentration", "Largest past-due items listed", ITEMS, ar, "PAST_DUE_TOP_N"
        ),
        _top("customer_top", "customer_concentration", "CUSTOMER_TOP_N", "customer"),
        constant(
            "rollforward_min",
            "rollforward_reconciliation",
            "Difference allowed, at least",
            AMOUNT,
            ar,
            "ROLLFORWARD_MIN_DIFFERENCE",
        ),
        constant(
            "rollforward_high",
            "rollforward_reconciliation",
            "High severity: difference above, of the balance",
            SHARE,
            ar,
            "ROLLFORWARD_HIGH_SHARE",
        ),
        _top("credit_limit_top", "credit_limit_breaches", "CREDIT_LIMIT_TOP_N", "customer"),
        fixed("aging_buckets", CLASSIFICATION, "Aging buckets, in days", "", _buckets),
        constant(
            "bucket_current_days",
            CLASSIFICATION,
            "Days assumed when the file gives only a current bucket",
            DAYS,
            ar,
            "BUCKET_CURRENT_DAYS",
        ),
        constant(
            "bucket_open_ended_days",
            CLASSIFICATION,
            "Days added to the start of an open-ended bucket (a closed bucket uses its midpoint)",
            DAYS,
            ar,
            "BUCKET_OPEN_ENDED_EXTRA_DAYS",
        ),
        withheld(
            "account_names",
            CLASSIFICATION,
            "Account names read as trade balances, contra balances and turnover",
            "account-name patterns with weights",
            _account_names,
        ),
        withheld(
            "account_exclusions",
            CLASSIFICATION,
            "Account names never read as trade balances or turnover",
            "account-name patterns",
            lambda: [ar._NON_TRADE_RECEIVABLE.pattern, ar._NOT_EARNED_REVENUE.pattern],
        ),
        constant(
            "classification_min", CLASSIFICATION, "Minimum pattern weight", WEIGHT, ar, "CLASSIFICATION_MIN_WEIGHT"
        ),
        *scoring_rules(
            "items",
            multi_flag=constant(
                "multi_flag_min",
                SCORING_KEY,
                "Multiple flags: items with at least",
                "flags",
                ar,
                "MULTI_FLAG_MIN_FLAGS",
            ),
        ),
    ),
)
