"""
Multi-Period Trial Balance Comparison Engine - Sprint 61 / Sprint 63

Compares two or three trial balance datasets at the account level to identify
movements, new/closed accounts, sign changes, and significant variances.
Groups results by lead sheet for organized workpaper presentation.

Sprint 63 addition: Three-way comparison (Prior + Current + Budget/Forecast)
with budget variance analysis.

ZERO-STORAGE COMPLIANCE:
- All trial balances processed in-memory only
- Comparison results are ephemeral (computed on demand)
- No raw account data is stored

GAAP/IFRS Notes:
- ASC 205-10: Comparative financial statements preferred for two periods
- IAS 1.38: Requires comparative information for prior period minimum
- Movement classification supports both frameworks' disclosure requirements
"""

import re
from dataclasses import dataclass, field, replace
from decimal import Decimal
from enum import Enum
from typing import Any, ClassVar, Optional

from classification_rules import AccountCategory, is_contra_account
from lead_sheet_mapping import (
    LEAD_SHEET_CATEGORY,
    LEAD_SHEET_NAMES,
    assign_lead_sheet_following_classifier,
)
from ratio_engine import (
    OTHER_INCOME_KEYWORDS,
    RatioEngine,
    extract_category_totals,
    summarize_unclassified,
)
from shared.filenames import number_cell, safe_csv_writer, sanitize_csv_value
from shared.methodology_record import MethodologyRecord, build_methodology_record, ran
from shared.methodology_render import write_methodology_csv
from shared.monetary import quantize_monetary
from shared.parsing_helpers import safe_decimal


def _money(value: float | Decimal | None) -> Optional[float]:
    """Sprint 767: serialize a monetary value at the response boundary.

    Quantizes to 2dp ROUND_HALF_UP via ``quantize_monetary`` and returns
    a Python float so JSON wire format is unchanged.  ``None`` is
    preserved (e.g., percent_variance when prior is near-zero — but
    that's percent, not money; this helper only touches dollar fields).
    """
    if value is None:
        return None
    return float(quantize_monetary(value))


def _exact(value: float | Decimal) -> Decimal:
    """An amount or cut-off as the decimal it is written as, not its binary neighbour."""
    return value if isinstance(value, Decimal) else Decimal(str(value))


# =============================================================================
# CONSTANTS
# =============================================================================

NEAR_ZERO = 0.005  # Below any meaningful financial balance; guards division-by-near-zero

# Sprint 765 (RPT-02/RPT-14 variance basis declaration): the denominator
# used to compute change_percent (and budget variance_percent) is
# ``abs(prior)``.  Emitted on every comparison response so memos / PDFs /
# downstream consumers can disclose the formula. See
# ``docs/04-compliance/variance-formula-policy.md``.
VARIANCE_BASIS = "absolute_prior"
VARIANCE_FORMULA = "(current - prior) / abs(prior) * 100"

# Significance thresholds — DEFAULTS.  These constants preserve the historical
# behaviour (10% / $10,000) and are used when no override is supplied.  Callers
# that need engagement-specific thresholds should pass them via ``compare_*``
# functions' ``significant_variance_percent`` / ``significant_variance_amount``
# parameters.  The API exposes these overrides through route params so settings
# can be driven by engagement materiality.  Active thresholds are emitted in
# ``MovementSummary.active_thresholds`` for auditability.
SIGNIFICANT_VARIANCE_PERCENT = 10.0  # Flag variances > 10%
SIGNIFICANT_VARIANCE_AMOUNT = 10000.0  # Flag variances > $10,000

# Sprint 917 (MP-15, CEO 2026-12-05): de minimis floor. A movement is significant
# only if its absolute change reaches the clearly-trivial amount — the
# engagement's clearly-trivial threshold when the run is linked to one, otherwise
# this fraction of the materiality supplied (the ISA 320 / AU-C 320 default:
# clearly trivial = 5% of overall materiality). New and closed accounts under the
# floor are minor. With no materiality there is no floor.
DE_MINIMIS_FRACTION_OF_MATERIALITY = 0.05
DE_MINIMIS_BASIS_ENGAGEMENT = "engagement_clearly_trivial"
DE_MINIMIS_BASIS_MATERIALITY = "five_percent_of_materiality"
DE_MINIMIS_BASIS_NONE = "none"

# Sprint 917 (MP-8): a period whose debits and credits differ by this much or more
# is out of balance (the trial balance upload's tolerance).
PERIOD_BALANCE_TOLERANCE = 0.01

# Sprint 1099 (pre-launch order 22): cut-offs that were literals, named so the comparison and the
# methodology record read the same value.
UNCHANGED_BELOW = 0.01  # a smaller change is "unchanged"; a balance under it counts as zero
ON_BUDGET_BELOW = 0.01  # a smaller variance is "on budget"

# Sprint 917 (MP-1): marketing spend for the ratio trends. Matched by name, and only
# on accounts the trial balance typed as an expense or left unclassified — an
# accrual ("Accrued Advertising", a liability) is not spend.
MARKETING_KEYWORDS = ("advertising", "marketing", "promotion", "trade show", "sponsorship")
_RATIO_ACCOUNT_TYPES = frozenset({"asset", "liability", "equity", "revenue", "expense"})


def resolve_de_minimis(
    materiality_threshold: float,
    de_minimis: Optional[float] = None,
    de_minimis_basis: Optional[str] = None,
) -> tuple[float, str]:
    """Sprint 917 (MP-15): the floor below which no movement is significant, and its basis.

    An explicit positive ``de_minimis`` (the engagement's clearly-trivial threshold,
    resolved by the route) wins; otherwise 5% of ``materiality_threshold``; with no
    materiality, no floor.
    """
    if de_minimis is not None and de_minimis > 0:
        return float(de_minimis), de_minimis_basis or DE_MINIMIS_BASIS_ENGAGEMENT
    if materiality_threshold > 0:
        floor = _exact(materiality_threshold) * _exact(DE_MINIMIS_FRACTION_OF_MATERIALITY)
        return float(floor), DE_MINIMIS_BASIS_MATERIALITY
    return 0.0, DE_MINIMIS_BASIS_NONE


@dataclass(frozen=True)
class SignificanceThresholds:
    """Configurable significance thresholds for multi-period comparison.

    RPT-02 remediation (2026-04-20): previously hard-coded in module-level
    constants.  Keeping the constants intact preserves every existing call
    site while adding an explicit, validated override path for new callers.
    """

    variance_percent: float = SIGNIFICANT_VARIANCE_PERCENT
    variance_amount: float = SIGNIFICANT_VARIANCE_AMOUNT

    def __post_init__(self) -> None:  # pragma: no cover — trivial
        if self.variance_percent < 0 or self.variance_amount < 0:
            raise ValueError(
                "SignificanceThresholds values must be non-negative; got "
                f"percent={self.variance_percent}, amount={self.variance_amount}"
            )

    def to_dict(self) -> dict[str, float]:
        return {
            "significant_variance_percent": self.variance_percent,
            "significant_variance_amount": self.variance_amount,
        }


DE_MINIMIS_BASIS_TEXT = {
    DE_MINIMIS_BASIS_ENGAGEMENT: "the engagement's clearly trivial amount",
    DE_MINIMIS_BASIS_MATERIALITY: "share of the materiality threshold",
}


@dataclass(frozen=True)
class ComparisonSettings:
    """Sprint 1099: everything a user or engagement set for one comparison, as it was applied."""

    variance_percent: float = SIGNIFICANT_VARIANCE_PERCENT
    variance_amount: float = SIGNIFICANT_VARIANCE_AMOUNT
    materiality_threshold: Optional[float] = None  # None: not supplied
    de_minimis: Optional[float] = None  # None: no floor
    de_minimis_basis: str = DE_MINIMIS_BASIS_NONE


def _comparison_settings(
    thresholds: Optional[SignificanceThresholds],
    materiality_threshold: float,
    de_minimis: Optional[float],
    de_minimis_basis: Optional[str],
) -> ComparisonSettings:
    t = thresholds or SignificanceThresholds()
    floor, basis = resolve_de_minimis(materiality_threshold, de_minimis, de_minimis_basis)
    return ComparisonSettings(
        t.variance_percent, t.variance_amount, materiality_threshold or None, floor or None, basis
    )


def _methodology(settings: ComparisonSettings, *comparisons: str) -> MethodologyRecord:
    """The record of one comparison, from the settings it applied."""
    from shared.methodology_specs import SPECS  # the specs read the engines' constants

    basis = DE_MINIMIS_BASIS_TEXT.get(settings.de_minimis_basis, settings.de_minimis_basis)
    return build_methodology_record(SPECS["multi_period"], replace(settings, de_minimis_basis=basis), ran(*comparisons))


# Account matching
ABBREVIATION_MAP: dict[str, str] = {
    "a/r": "accounts receivable",
    "a/p": "accounts payable",
    "ar": "accounts receivable",
    "ap": "accounts payable",
    "pp&e": "property plant and equipment",
    "ppe": "property plant and equipment",
    "cogs": "cost of goods sold",
    "sg&a": "selling general and administrative",
    "wip": "work in progress",
    "r&d": "research and development",
    "g&a": "general and administrative",
}

# Characters to strip during normalization
STRIP_PATTERN = re.compile(r"[^a-z0-9\s]")


# =============================================================================
# ENUMS
# =============================================================================


class MovementType(str, Enum):
    """Classification of account movement between periods."""

    NEW_ACCOUNT = "new_account"
    CLOSED_ACCOUNT = "closed_account"
    SIGN_CHANGE = "sign_change"
    INCREASE = "increase"
    DECREASE = "decrease"
    UNCHANGED = "unchanged"


# Sprint 917 (MP-3): three-way only — a budget line with no actuals in either period.
# Not a MovementType member, so two-way counts and responses are unchanged.
BUDGET_ONLY_MOVEMENT_TYPE = "budget_only"


class SignificanceTier(str, Enum):
    """Significance level of an account movement."""

    MATERIAL = "material"  # Exceeds materiality threshold
    SIGNIFICANT = "significant"  # >10% or >$10K but below materiality
    MINOR = "minor"  # Below both thresholds


# Sprint 945: the response lists at most this many reclassified account names; the
# count is always the full number.
RECLASSIFIED_ACCOUNTS_LIST_CAP = 200


def reclassified_fields(names: list[str]) -> dict[str, Any]:
    """Sprint 945: the reclassified-account names (capped) and their full count."""
    return {
        "reclassified_accounts": names[:RECLASSIFIED_ACCOUNTS_LIST_CAP],
        "reclassified_account_count": len(names),
    }


def _normalize_type(value: Any) -> str:
    """An account type as the classifier writes it ("asset" ...); blank means unknown."""
    text = str(value or "").strip().lower()
    return text or AccountCategory.UNKNOWN.value


# =============================================================================
# DATA CLASSES
# =============================================================================


@dataclass
class AccountMovement:
    """Movement analysis for a single account between two periods."""

    account_name: str
    account_type: str
    prior_balance: float
    current_balance: float
    change_amount: float
    change_percent: Optional[float]
    movement_type: MovementType
    significance: SignificanceTier
    lead_sheet: str
    lead_sheet_name: str
    lead_sheet_category: str
    is_dormant: bool = False
    # Sprint 945: the classifier's type in each period (None where the account is absent)
    # and whether the two differ. A reclassified account is placed by the current
    # period's type, its prior balance in the same lead sheet (comparatives on the
    # current basis, IAS 1.41 / ASC 205), never split across two sheets.
    prior_type: Optional[str] = None
    current_type: Optional[str] = None
    classification_changed: bool = False

    # Sprint 535 P3-2: Credit-normal categories where an increase in
    # the account (more credit) produces a negative raw change_percent.
    # Display values flip the sign so "liability went up" shows positive.
    _CREDIT_NORMAL_CATEGORIES: ClassVar[frozenset[str]] = frozenset(
        {
            "Current Liabilities",
            "Non-Current Liabilities",
            "Equity",
            "Revenue",
        }
    )

    @property
    def _is_credit_normal(self) -> bool:
        """Check if the account follows credit-normal conventions.

        Sprint 538 F-005: contra-equity accounts (treasury stock, accumulated
        deficit) carry debit-normal balances despite being classified under
        Equity. Exclude them from the credit-normal sign flip.
        """
        if self.lead_sheet_category not in self._CREDIT_NORMAL_CATEGORIES:
            return False
        # Contra-equity accounts are debit-normal — do not flip
        if self.lead_sheet_category == "Equity":
            try:
                acct_type = AccountCategory(self.account_type.lower())
            except ValueError:
                acct_type = AccountCategory.UNKNOWN
            if is_contra_account(self.account_name, acct_type):
                return False
        return True

    def to_dict(self) -> dict[str, Any]:
        # Sprint 535 P3-2: display_* fields flip sign for credit-normal accounts
        if self._is_credit_normal:
            display_change = -self.change_amount
            display_pct = -self.change_percent if self.change_percent is not None else None
        else:
            display_change = self.change_amount
            display_pct = self.change_percent
        return {
            "account_name": self.account_name,
            "account_type": self.account_type,
            # Sprint 767: monetary outputs quantized 2dp HALF_UP at the
            # response boundary.  Percent fields stay float (non-monetary).
            "prior_balance": _money(self.prior_balance),
            "current_balance": _money(self.current_balance),
            "change_amount": _money(self.change_amount),
            "change_percent": self.change_percent,
            "display_change_amount": _money(display_change),
            "display_change_percent": display_pct,
            "movement_type": self.movement_type.value,
            "significance": self.significance.value,
            "lead_sheet": self.lead_sheet,
            "lead_sheet_name": self.lead_sheet_name,
            "lead_sheet_category": self.lead_sheet_category,
            "is_credit_normal": self._is_credit_normal,
            "is_dormant": self.is_dormant,
            "prior_type": self.prior_type,
            "current_type": self.current_type,
            "classification_changed": self.classification_changed,
        }


@dataclass
class LeadSheetMovementSummary:
    """Summary of movements within a single lead sheet."""

    lead_sheet: str
    lead_sheet_name: str
    lead_sheet_category: str
    prior_total: float
    current_total: float
    net_change: float
    change_percent: Optional[float]
    account_count: int
    movements: list[AccountMovement] = field(default_factory=list)

    @property
    def _is_credit_normal(self) -> bool:
        return self.lead_sheet_category in AccountMovement._CREDIT_NORMAL_CATEGORIES

    def to_dict(self) -> dict[str, Any]:
        # Sprint 535 P3-2: display_* fields flip sign for credit-normal lead sheets
        if self._is_credit_normal:
            display_change = -self.net_change
            display_pct = -self.change_percent if self.change_percent is not None else None
        else:
            display_change = self.net_change
            display_pct = self.change_percent
        return {
            "lead_sheet": self.lead_sheet,
            "lead_sheet_name": self.lead_sheet_name,
            "lead_sheet_category": self.lead_sheet_category,
            # Sprint 767: monetary aggregates quantized 2dp HALF_UP.
            "prior_total": _money(self.prior_total),
            "current_total": _money(self.current_total),
            "net_change": _money(self.net_change),
            "change_percent": self.change_percent,
            "display_net_change": _money(display_change),
            "display_change_percent": display_pct,
            "is_credit_normal": self._is_credit_normal,
            "account_count": self.account_count,
            "movements": [m.to_dict() for m in self.movements],
        }


@dataclass
class MovementSummary:
    """Complete comparison between two trial balance periods."""

    prior_label: str
    current_label: str
    total_accounts: int
    movements_by_type: dict[str, int] = field(default_factory=dict)
    movements_by_significance: dict[str, int] = field(default_factory=dict)
    all_movements: list[AccountMovement] = field(default_factory=list)
    lead_sheet_summaries: list[LeadSheetMovementSummary] = field(default_factory=list)
    significant_movements: list[AccountMovement] = field(default_factory=list)
    new_accounts: list[str] = field(default_factory=list)
    closed_accounts: list[str] = field(default_factory=list)
    dormant_accounts: list[str] = field(default_factory=list)
    # Sprint 945: accounts the classifier typed differently in the two periods.
    reclassified_accounts: list[str] = field(default_factory=list)
    prior_total_debits: float = 0.0
    prior_total_credits: float = 0.0
    current_total_debits: float = 0.0
    current_total_credits: float = 0.0

    # Framework comparability metadata (Sprint 378)
    framework_note: Optional[str] = None

    # Duplicate account coalescing warnings (FIX-2A)
    duplicate_account_warnings: list[dict] = field(default_factory=list)

    # Active significance thresholds (RPT-02, 2026-04-20).  Populated by
    # compare_trial_balances so downstream consumers — memos, PDFs, audit
    # workpapers — can disclose the thresholds that shaped the classification.
    active_thresholds: Optional[dict] = None

    # Sprint 917 (MP-8): each period's debits, credits and whether they balance.
    period_balances: list[dict] = field(default_factory=list)
    # Sprint 917 (MP-1): each period's ratio inputs over every account (the memo's Ratio Trends).
    ratio_trends: Optional[dict] = None
    methodology: Optional[MethodologyRecord] = None  # Sprint 1099: what this comparison applied

    def to_dict(self) -> dict[str, Any]:
        return {
            "prior_label": self.prior_label,
            "current_label": self.current_label,
            "total_accounts": self.total_accounts,
            "movements_by_type": self.movements_by_type,
            "movements_by_significance": self.movements_by_significance,
            "all_movements": [m.to_dict() for m in self.all_movements],
            "lead_sheet_summaries": [s.to_dict() for s in self.lead_sheet_summaries],
            "significant_movements": [m.to_dict() for m in self.significant_movements],
            "new_accounts": self.new_accounts,
            "closed_accounts": self.closed_accounts,
            "dormant_accounts": self.dormant_accounts,
            **reclassified_fields(self.reclassified_accounts),
            # Sprint 767: TB total quantization at the boundary.
            "prior_total_debits": _money(self.prior_total_debits),
            "prior_total_credits": _money(self.prior_total_credits),
            "current_total_debits": _money(self.current_total_debits),
            "current_total_credits": _money(self.current_total_credits),
            "framework_note": self.framework_note,
            "duplicate_account_warnings": self.duplicate_account_warnings,
            "active_thresholds": self.active_thresholds,
            "period_balances": self.period_balances,
            "ratio_trends": self.ratio_trends,
            # Sprint 765: declarative variance basis on the response.
            "variance_basis": VARIANCE_BASIS,
            "variance_formula": VARIANCE_FORMULA,
            **({"methodology": self.methodology.to_dict()} if self.methodology is not None else {}),
        }


# =============================================================================
# PERIOD BALANCE CHECK AND RATIO INPUTS (Sprint 917)
# =============================================================================


def period_balance(role: str, label: str, accounts: list[dict]) -> dict[str, Any]:
    """Sprint 917 (MP-8): one period's debit and credit totals and whether they balance."""
    debits = sum((safe_decimal(a.get("debit", 0)) for a in accounts), Decimal("0"))
    credits = sum((safe_decimal(a.get("credit", 0)) for a in accounts), Decimal("0"))
    difference = debits - credits
    return {
        "period": role,
        "label": label,
        "total_debits": _money(debits),
        "total_credits": _money(credits),
        "difference": _money(difference),
        "balanced": abs(difference) < Decimal(str(PERIOD_BALANCE_TOLERANCE)),
    }


def _ratio_float(value: Decimal) -> float:
    return float(quantize_monetary(value))


def compute_period_ratio_inputs(accounts: list[dict]) -> dict[str, Any]:
    """Sprint 917 (MP-1): one period's ratio inputs, from every account in it.

    Uses the trial balance tool's own engine — ``extract_category_totals`` over
    each account's type and signed balance, then ``RatioEngine`` — so contra
    revenue (returns, discounts) nets against sales and gross margin is computed
    exactly as the trial balance tool computes it. Accounts the trial balance
    left unclassified are excluded from the totals and counted.
    """
    balances: dict[str, dict[str, Decimal]] = {}
    classified: dict[str, str] = {}
    raw_types: dict[str, str] = {}
    for acct in accounts:
        name = str(acct.get("account") or "").strip()
        if not name:
            continue
        bal = balances.setdefault(name, {"debit": Decimal("0"), "credit": Decimal("0")})
        bal["debit"] += safe_decimal(acct.get("debit", 0))
        bal["credit"] += safe_decimal(acct.get("credit", 0))
        acct_type = str(acct.get("type") or "unknown").strip().lower()
        raw_types.setdefault(name, acct_type)
        if acct_type in _RATIO_ACCOUNT_TYPES and name not in classified:
            classified[name] = acct_type

    totals = extract_category_totals(balances, classified)
    gross_margin = RatioEngine(totals).calculate_gross_margin()
    net_sales = totals.net_sales

    marketing = Decimal("0")
    largest_sales_account = Decimal("0")
    for name, bal in balances.items():
        lower = name.lower()
        net = bal["debit"] - bal["credit"]
        if raw_types.get(name) in ("expense", "unknown") and any(kw in lower for kw in MARKETING_KEYWORDS):
            marketing += net
        if classified.get(name) == "revenue" and not any(kw in lower for kw in OTHER_INCOME_KEYWORDS):
            largest_sales_account = max(largest_sales_account, -net)

    unclassified = summarize_unclassified(balances, classified)
    return {
        "net_sales": _ratio_float(net_sales),
        "cost_of_goods_sold": _ratio_float(totals.cost_of_goods_sold),
        "gross_margin_percent": gross_margin.value if gross_margin.is_calculable else None,
        "marketing_expense": _ratio_float(marketing),
        "largest_sales_account_share": (float(largest_sales_account / net_sales) if net_sales > 0 else None),
        "unclassified_account_count": unclassified["count"],
        "unclassified_abs_balance": unclassified["total_abs_balance"],
    }


def build_ratio_trends(prior_accounts: list[dict], current_accounts: list[dict]) -> dict[str, Any]:
    """Sprint 917 (MP-1): ratio inputs for both periods, with the basis stated."""
    return {
        "basis": (
            "Every account in each period, classified by the trial balance; net sales are revenue "
            "less contra-revenue, leaving out income that does not come from sales; gross margin is the "
            "trial balance tool's own calculation."
        ),
        "prior": compute_period_ratio_inputs(prior_accounts),
        "current": compute_period_ratio_inputs(current_accounts),
    }


# =============================================================================
# ACCOUNT NAME NORMALIZATION
# =============================================================================


def normalize_account_name(name: str) -> str:
    """
    Normalize an account name for fuzzy matching between periods.

    Strips whitespace, lowercases, removes special characters,
    and expands common abbreviations.
    """
    normalized = name.lower().strip()

    # Check abbreviation map first (exact match on normalized)
    if normalized in ABBREVIATION_MAP:
        return ABBREVIATION_MAP[normalized]

    # Remove special characters except spaces
    normalized = STRIP_PATTERN.sub("", normalized)

    # Collapse multiple spaces
    normalized = re.sub(r"\s+", " ", normalized).strip()

    # Expand abbreviations that appear as parts of longer names
    for abbrev, expansion in ABBREVIATION_MAP.items():
        clean_abbrev = STRIP_PATTERN.sub("", abbrev)
        if clean_abbrev and clean_abbrev in normalized:
            normalized = normalized.replace(clean_abbrev, expansion)

    return normalized


def match_accounts(
    prior_accounts: list[dict],
    current_accounts: list[dict],
) -> tuple[list[tuple[Optional[dict], Optional[dict], str]], list[dict]]:
    """
    Match accounts between prior and current trial balances.

    Returns:
        (matched, duplicate_account_warnings) where matched is a list of
        (prior_account, current_account, display_name) tuples and
        duplicate_account_warnings surfaces cases where distinct original
        account names were coalesced under the same normalized name.
    """
    duplicate_account_warnings: list[dict] = []

    # Collect original account names per normalized name for duplicate detection
    prior_names_by_norm: dict[str, list[str]] = {}
    current_names_by_norm: dict[str, list[str]] = {}

    # Build normalized name → account mapping for both periods.
    # Aggregate duplicates: if multiple rows share the same normalized name,
    # sum their debits/credits to avoid silently dropping balances.
    prior_by_norm: dict[str, dict] = {}
    for acct in prior_accounts:
        name = acct.get("account", "")
        norm = normalize_account_name(name)
        prior_names_by_norm.setdefault(norm, []).append(name)
        if norm in prior_by_norm:
            existing = prior_by_norm[norm]
            existing["debit"] = safe_decimal(existing.get("debit", 0)) + safe_decimal(acct.get("debit", 0))
            existing["credit"] = safe_decimal(existing.get("credit", 0)) + safe_decimal(acct.get("credit", 0))
        else:
            prior_by_norm[norm] = {**acct}

    current_by_norm: dict[str, dict] = {}
    for acct in current_accounts:
        name = acct.get("account", "")
        norm = normalize_account_name(name)
        current_names_by_norm.setdefault(norm, []).append(name)
        if norm in current_by_norm:
            existing = current_by_norm[norm]
            existing["debit"] = safe_decimal(existing.get("debit", 0)) + safe_decimal(acct.get("debit", 0))
            existing["credit"] = safe_decimal(existing.get("credit", 0)) + safe_decimal(acct.get("credit", 0))
        else:
            current_by_norm[norm] = {**acct}

    # Detect duplicate account coalescing across both periods
    for norm, names in prior_names_by_norm.items():
        unique_names = sorted(set(names))
        if len(unique_names) > 1:
            duplicate_account_warnings.append(
                {
                    "normalized_name": norm,
                    "original_accounts": unique_names,
                    "period": "prior",
                    "description": (
                        f"Accounts {', '.join(repr(n) for n in unique_names)} share the "
                        f"normalized name '{norm}' and were combined for comparison purposes"
                    ),
                }
            )
    for norm, names in current_names_by_norm.items():
        unique_names = sorted(set(names))
        if len(unique_names) > 1:
            duplicate_account_warnings.append(
                {
                    "normalized_name": norm,
                    "original_accounts": unique_names,
                    "period": "current",
                    "description": (
                        f"Accounts {', '.join(repr(n) for n in unique_names)} share the "
                        f"normalized name '{norm}' and were combined for comparison purposes"
                    ),
                }
            )

    matched: list[tuple[Optional[dict], Optional[dict], str]] = []
    matched_current_norms: set[str] = set()

    # Match prior accounts to current
    for norm, prior_acct in prior_by_norm.items():
        current_acct = current_by_norm.get(norm)
        display_name = prior_acct.get("account", "")

        if current_acct is not None:
            matched_current_norms.add(norm)
            # Prefer current name for display if available
            display_name = current_acct.get("account", display_name)

        matched.append((prior_acct, current_acct, display_name))

    # Add unmatched current accounts (new accounts)
    for norm, current_acct in current_by_norm.items():
        if norm not in matched_current_norms:
            display_name = current_acct.get("account", "")
            matched.append((None, current_acct, display_name))

    return matched, duplicate_account_warnings


# =============================================================================
# MOVEMENT CLASSIFICATION
# =============================================================================


def _get_net_balance(account: dict) -> Decimal:
    """Calculate net balance from an account dict."""
    debit = safe_decimal(account.get("debit", 0))
    credit = safe_decimal(account.get("credit", 0))
    return debit - credit


def calculate_movement(
    prior_balance: float | Decimal,
    current_balance: float | Decimal,
    is_new: bool = False,
    is_closed: bool = False,
) -> tuple[MovementType, float, Optional[float]]:
    """
    Classify the movement between prior and current balance.

    Returns:
        (movement_type, change_amount, change_percent)
    """
    # The change is taken between the exact amounts, then handed on as the float nearest to it.
    current, prior = safe_decimal(current_balance), safe_decimal(prior_balance)
    change_amount = float(current - prior)
    current_balance, prior_balance = float(current), float(prior)

    # Calculate percent change
    if abs(prior_balance) > NEAR_ZERO:
        change_percent = (change_amount / abs(prior_balance)) * 100
    else:
        change_percent = None

    # Classify movement type
    if is_new:
        return MovementType.NEW_ACCOUNT, change_amount, change_percent

    if is_closed:
        return MovementType.CLOSED_ACCOUNT, change_amount, change_percent

    # Sign change: balance flipped from positive to negative or vice versa
    if abs(prior_balance) > NEAR_ZERO and abs(current_balance) > NEAR_ZERO:
        if (prior_balance > 0) != (current_balance > 0):
            return MovementType.SIGN_CHANGE, change_amount, change_percent

    # Standard movement classification
    if abs(change_amount) < UNCHANGED_BELOW:  # Effectively unchanged (floating point)
        return MovementType.UNCHANGED, 0.0, 0.0

    if change_amount > 0:
        return MovementType.INCREASE, change_amount, change_percent

    return MovementType.DECREASE, change_amount, change_percent


def classify_significance(
    change_amount: float,
    change_percent: Optional[float],
    materiality_threshold: float = 0.0,
    movement_type: MovementType = MovementType.UNCHANGED,
    thresholds: Optional[SignificanceThresholds] = None,
    de_minimis: float = 0.0,
) -> SignificanceTier:
    """
    Determine the significance tier of a movement.

    Material: exceeds materiality threshold (if set)
    Significant: > configured variance % or > configured variance $ but below
        materiality.  Defaults preserve historical behaviour (10% / $10,000).
    Minor: below both thresholds, or (Sprint 917, MP-15) an absolute change
        under the de minimis floor — whatever its percentage or movement type.
    """
    t = thresholds or SignificanceThresholds()
    abs_change = abs(_exact(change_amount))
    materiality, variance_amount = _exact(materiality_threshold), _exact(t.variance_amount)

    if de_minimis > 0 and abs_change < _exact(de_minimis):
        return SignificanceTier.MINOR

    # New and closed accounts are always at least significant
    if movement_type in (MovementType.NEW_ACCOUNT, MovementType.CLOSED_ACCOUNT):
        if materiality > 0 and abs_change >= materiality:
            return SignificanceTier.MATERIAL
        if abs_change >= variance_amount:
            return SignificanceTier.SIGNIFICANT
        return SignificanceTier.SIGNIFICANT  # Always significant regardless of amount

    # Sign changes are always at least significant
    if movement_type == MovementType.SIGN_CHANGE:
        if materiality > 0 and abs_change >= materiality:
            return SignificanceTier.MATERIAL
        return SignificanceTier.SIGNIFICANT

    # Material threshold check
    if materiality > 0 and abs_change >= materiality:
        return SignificanceTier.MATERIAL

    # Standard significance thresholds
    if abs_change >= variance_amount:
        return SignificanceTier.SIGNIFICANT
    if change_percent is not None and abs(change_percent) >= t.variance_percent:
        return SignificanceTier.SIGNIFICANT

    return SignificanceTier.MINOR


# =============================================================================
# LEAD SHEET GROUPING
# =============================================================================


def _get_lead_sheet_info(
    account_name: str,
    account_type: str,
    subtype: Optional[str] = None,
) -> tuple[str, str, str]:
    """
    Get lead sheet assignment for an account.

    Sprint 945: placed exactly as the financial statements place it
    (``assign_lead_sheet_following_classifier``) — the classifier's type decides the
    section, an unclassified account goes to Z, and the current / non-current side
    follows the file's subtype where it supplied one.

    Returns (lead_sheet_letter, lead_sheet_name, lead_sheet_category).
    """
    try:
        category = AccountCategory(_normalize_type(account_type))
    except ValueError:
        category = AccountCategory.UNKNOWN

    assignment = assign_lead_sheet_following_classifier(account_name, category, subtype)
    return (
        assignment.lead_sheet.value,
        LEAD_SHEET_NAMES[assignment.lead_sheet],
        LEAD_SHEET_CATEGORY[assignment.lead_sheet],
    )


def _group_movements_by_lead_sheet(
    movements: list[AccountMovement],
) -> list[LeadSheetMovementSummary]:
    """Group account movements by their lead sheet assignment."""
    groups: dict[str, list[AccountMovement]] = {}

    for movement in movements:
        ls = movement.lead_sheet
        if ls not in groups:
            groups[ls] = []
        groups[ls].append(movement)

    summaries: list[LeadSheetMovementSummary] = []

    for ls_letter in sorted(groups.keys()):
        ls_movements = groups[ls_letter]
        first = ls_movements[0]

        prior_total = sum(m.prior_balance for m in ls_movements)
        current_total = sum(m.current_balance for m in ls_movements)
        net_change = current_total - prior_total

        if abs(prior_total) > NEAR_ZERO:
            change_percent = (net_change / abs(prior_total)) * 100
        else:
            change_percent = None

        summaries.append(
            LeadSheetMovementSummary(
                lead_sheet=ls_letter,
                lead_sheet_name=first.lead_sheet_name,
                lead_sheet_category=first.lead_sheet_category,
                prior_total=prior_total,
                current_total=current_total,
                net_change=net_change,
                change_percent=change_percent,
                account_count=len(ls_movements),
                movements=ls_movements,
            )
        )

    return summaries


# =============================================================================
# MAIN COMPARISON FUNCTION
# =============================================================================


def compare_trial_balances(
    prior_accounts: list[dict],
    current_accounts: list[dict],
    prior_label: str = "Prior Period",
    current_label: str = "Current Period",
    materiality_threshold: float = 0.0,
    thresholds: Optional[SignificanceThresholds] = None,
    de_minimis: Optional[float] = None,
    de_minimis_basis: Optional[str] = None,
) -> MovementSummary:
    """
    Compare two trial balance datasets at the account level.

    Args:
        prior_accounts: List of account dicts from prior period.
            Each dict must have 'account', 'debit', 'credit', 'type' keys.
        current_accounts: List of account dicts from current period.
            Same structure as prior_accounts.
        prior_label: Display label for the prior period (e.g., "FY2024").
        current_label: Display label for the current period (e.g., "FY2025").
        materiality_threshold: Dollar threshold for material classification.
        thresholds: Optional override for significance thresholds.  When None,
            preserves historical defaults (10% / $10,000).  Emitted in
            ``MovementSummary.active_thresholds`` for auditability.
        de_minimis: Sprint 917 (MP-15) — the clearly-trivial floor (the
            engagement's, resolved by the route). When None, 5% of
            ``materiality_threshold`` (no floor without materiality).
        de_minimis_basis: where an explicit ``de_minimis`` came from.

    Returns:
        MovementSummary with all movements classified and grouped by lead sheet.
    """
    active_thresholds = thresholds or SignificanceThresholds()
    settings = _comparison_settings(active_thresholds, materiality_threshold, de_minimis, de_minimis_basis)
    floor = settings.de_minimis or 0.0
    matched, duplicate_account_warnings = match_accounts(prior_accounts, current_accounts)

    all_movements: list[AccountMovement] = []
    type_counts: dict[str, int] = {mt.value: 0 for mt in MovementType}
    sig_counts: dict[str, int] = {st.value: 0 for st in SignificanceTier}
    new_accounts: list[str] = []
    closed_accounts: list[str] = []
    dormant_accounts: list[str] = []
    reclassified_accounts: list[str] = []

    for prior_acct, current_acct, display_name in matched:
        is_new = prior_acct is None
        # Sprint 534: Only classify as CLOSED if the account is truly absent
        # from the current period file, not if its parsed balance is zero.
        is_closed = current_acct is None

        prior_exact = _get_net_balance(prior_acct) if prior_acct else Decimal("0")
        current_exact = _get_net_balance(current_acct) if current_acct else Decimal("0")
        prior_balance, current_balance = float(prior_exact), float(current_exact)

        # Sprint 945: each period's own type. The account is placed by the current
        # period's type (the prior period's when it is closed) and flagged when the
        # classifier typed it differently in the two periods.
        prior_type = _normalize_type(prior_acct.get("type")) if prior_acct else None
        current_type = _normalize_type(current_acct.get("type")) if current_acct else None
        placing = current_acct or prior_acct or {}
        account_type = current_type or prior_type or AccountCategory.UNKNOWN.value
        subtype = placing.get("subtype") or None
        classification_changed = prior_type is not None and current_type is not None and prior_type != current_type

        # Classify movement
        movement_type, change_amount, change_percent = calculate_movement(prior_exact, current_exact, is_new, is_closed)

        # Classify significance
        significance = classify_significance(
            change_amount,
            change_percent,
            materiality_threshold,
            movement_type,
            thresholds=active_thresholds,
            de_minimis=floor,
        )

        # Get lead sheet info
        ls_letter, ls_name, ls_category = _get_lead_sheet_info(display_name, account_type, subtype)

        # Detect dormant accounts (unchanged with zero balance)
        is_dormant = (
            movement_type == MovementType.UNCHANGED
            and abs(current_balance) < UNCHANGED_BELOW
            and abs(prior_balance) < UNCHANGED_BELOW
        )

        movement = AccountMovement(
            account_name=display_name,
            account_type=account_type,
            prior_balance=float(prior_balance),
            current_balance=float(current_balance),
            change_amount=float(change_amount),
            change_percent=float(change_percent) if change_percent is not None else None,
            movement_type=movement_type,
            significance=significance,
            lead_sheet=ls_letter,
            lead_sheet_name=ls_name,
            lead_sheet_category=ls_category,
            is_dormant=is_dormant,
            prior_type=prior_type,
            current_type=current_type,
            classification_changed=classification_changed,
        )
        # Sprint 893: increase / decrease follow the display basis. The net balance is
        # debit-positive, so revenue falling from 100 to 40 credit is +60 raw and was
        # labelled "increase" beside a display change of -60%. For credit-normal
        # accounts (the same rule the display_* fields use) the label flips.
        if movement._is_credit_normal and movement_type in (MovementType.INCREASE, MovementType.DECREASE):
            movement_type = MovementType.DECREASE if movement_type == MovementType.INCREASE else MovementType.INCREASE
            movement.movement_type = movement_type

        all_movements.append(movement)

        # Track counts
        type_counts[movement_type.value] += 1
        sig_counts[significance.value] += 1

        # Track lists
        if is_new:
            new_accounts.append(display_name)
        elif is_closed:
            closed_accounts.append(display_name)
        if is_dormant:
            dormant_accounts.append(display_name)
        if classification_changed:
            reclassified_accounts.append(display_name)

    # Calculate totals
    prior_total_debits = sum((safe_decimal(a.get("debit", 0)) for a in prior_accounts), Decimal("0"))
    prior_total_credits = sum((safe_decimal(a.get("credit", 0)) for a in prior_accounts), Decimal("0"))
    current_total_debits = sum((safe_decimal(a.get("debit", 0)) for a in current_accounts), Decimal("0"))
    current_total_credits = sum((safe_decimal(a.get("credit", 0)) for a in current_accounts), Decimal("0"))

    # Group by lead sheet
    lead_sheet_summaries = _group_movements_by_lead_sheet(all_movements)

    # Filter significant movements
    significant = [
        m for m in all_movements if m.significance in (SignificanceTier.MATERIAL, SignificanceTier.SIGNIFICANT)
    ]
    # Sort by absolute change amount descending
    significant.sort(key=lambda m: abs(m.change_amount), reverse=True)

    # Sprint 887: the materiality threshold applied is disclosed with the others.
    # Sprint 917 (MP-15): so is the de minimis floor and its basis.
    applied = {
        **active_thresholds.to_dict(),
        "materiality_threshold": settings.materiality_threshold or 0.0,
        "de_minimis_amount": _money(floor),
        "de_minimis_basis": settings.de_minimis_basis,
    }
    return MovementSummary(
        prior_label=prior_label,
        current_label=current_label,
        total_accounts=len(all_movements),
        movements_by_type=type_counts,
        movements_by_significance=sig_counts,
        all_movements=all_movements,
        lead_sheet_summaries=lead_sheet_summaries,
        significant_movements=significant,
        new_accounts=new_accounts,
        closed_accounts=closed_accounts,
        dormant_accounts=dormant_accounts,
        reclassified_accounts=reclassified_accounts,
        prior_total_debits=float(prior_total_debits),
        prior_total_credits=float(prior_total_credits),
        current_total_debits=float(current_total_debits),
        current_total_credits=float(current_total_credits),
        duplicate_account_warnings=duplicate_account_warnings,
        active_thresholds=applied,
        methodology=_methodology(settings, "prior"),
        period_balances=[
            period_balance("prior", prior_label, prior_accounts),
            period_balance("current", current_label, current_accounts),
        ],
        ratio_trends=build_ratio_trends(prior_accounts, current_accounts),
    )


# =============================================================================
# THREE-WAY COMPARISON (Sprint 63)
# =============================================================================


@dataclass
class BudgetVariance:
    """Budget variance data for a single account.

    Sprint 640: ``variance_direction`` classifies the variance as
    favorable / unfavorable / on_budget / neutral by combining the raw
    amount with the account's income-statement role. Balance-sheet
    accounts use ``neutral`` because favorability for assets,
    liabilities, and equity is context-dependent (a growing asset
    balance can be favorable or not depending on engagement).
    """

    budget_balance: float
    variance_amount: float  # current - budget
    variance_percent: Optional[float]
    variance_significance: SignificanceTier
    variance_direction: str = "neutral"  # "favorable" | "unfavorable" | "on_budget" | "neutral"
    commentary_prompt: Optional[str] = None

    def to_dict(self) -> dict[str, Any]:
        d = {
            # Sprint 767: budget variance dollar fields quantized at the
            # boundary; variance_percent is non-monetary and stays raw.
            "budget_balance": _money(self.budget_balance),
            "variance_amount": _money(self.variance_amount),
            "variance_percent": self.variance_percent,
            "variance_significance": self.variance_significance.value,
            "variance_direction": self.variance_direction,
        }
        if self.commentary_prompt is not None:
            d["commentary_prompt"] = self.commentary_prompt
        return d


# Sprint 640: Categories where the favorable / unfavorable distinction
# is meaningful on the income statement. Balance-sheet categories default
# to "neutral" because favorability depends on engagement context.
_INCOME_STATEMENT_CATEGORIES: frozenset[str] = frozenset(
    {
        "Revenue",
        "Cost of Goods Sold",
        "Operating Expenses",
        "Other Income and Expense",
    }
)


def _classify_variance_direction(
    variance_amount: float,
    lead_sheet_category: str,
    on_budget_tolerance: float = ON_BUDGET_BELOW,
) -> str:
    """Return favorable / unfavorable / on_budget / neutral.

    For income-statement categories the signed raw ``variance_amount``
    (current − budget, in debit-positive terms) is interpreted:

      * Revenue — credit-normal; raw variance < 0 means actual is more
        credit-heavy than budget (more revenue) → favorable.
      * COGS / Expense / Other — debit-normal; raw variance > 0 means
        over-spent → unfavorable; < 0 means under-spent → favorable.
      * Both cases collapse to: favorable = variance < 0 in raw debit-
        positive terms. On-budget when within tolerance.

    Balance-sheet categories (Assets, Liabilities, Equity, etc.) return
    ``neutral`` — favorability is engagement-dependent.
    """
    if lead_sheet_category not in _INCOME_STATEMENT_CATEGORIES:
        return "neutral"
    if abs(variance_amount) < on_budget_tolerance:
        return "on_budget"
    return "favorable" if variance_amount < 0 else "unfavorable"


def _commentary_prompt(
    account_name: str,
    variance_amount: float,
    variance_direction: str,
    lead_sheet_category: str,
) -> str:
    """Sprint 640: Placeholder prompt for the practitioner on CRITICAL variances.

    The platform does not generate commentary — that is auditor judgment
    based on supporting documentation. The prompt structures what the
    commentary needs to cover so the practitioner can fill it in.
    """
    direction_label = variance_direction.replace("_", " ")
    amount_label = f"${abs(variance_amount):,.2f}"
    return (
        f"Critical {direction_label} variance of {amount_label} on "
        f"{account_name} ({lead_sheet_category}). Document the driver: "
        "timing difference, estimate change, one-time item, or ongoing "
        "run-rate shift. Cite supporting evidence if material."
    )


@dataclass
class ThreeWayLeadSheetSummary:
    """Lead sheet summary with optional budget totals."""

    lead_sheet: str
    lead_sheet_name: str
    lead_sheet_category: str
    prior_total: float
    current_total: float
    net_change: float
    change_percent: Optional[float]
    budget_total: Optional[float]
    budget_variance: Optional[float]
    budget_variance_percent: Optional[float]
    account_count: int
    movements: list[dict] = field(default_factory=list)
    # Sprint 917 (MP-9): favorable / unfavorable / on_budget / neutral, as for accounts.
    budget_variance_direction: str = "neutral"

    def to_dict(self) -> dict[str, Any]:
        # Sprint 917 (MP-4): the same display basis the two-way lead sheet carries.
        credit_normal = self.lead_sheet_category in AccountMovement._CREDIT_NORMAL_CATEGORIES
        d: dict = {
            "lead_sheet": self.lead_sheet,
            "lead_sheet_name": self.lead_sheet_name,
            "lead_sheet_category": self.lead_sheet_category,
            # Sprint 767: monetary aggregates quantized; percent stays raw.
            "prior_total": _money(self.prior_total),
            "current_total": _money(self.current_total),
            "net_change": _money(self.net_change),
            "change_percent": self.change_percent,
            "display_net_change": _money(-self.net_change if credit_normal else self.net_change),
            "display_change_percent": (
                -self.change_percent if credit_normal and self.change_percent is not None else self.change_percent
            ),
            "is_credit_normal": credit_normal,
            "budget_total": _money(self.budget_total),
            "budget_variance": _money(self.budget_variance),
            "budget_variance_percent": self.budget_variance_percent,
            "budget_variance_direction": self.budget_variance_direction,
            "account_count": self.account_count,
            "movements": self.movements,
        }
        return d


@dataclass
class ThreeWayMovementSummary:
    """
    Complete three-way comparison: Prior vs Current vs Budget.

    Wraps a standard two-way MovementSummary and adds budget variance data.
    """

    prior_label: str
    current_label: str
    budget_label: str
    total_accounts: int
    movements_by_type: dict[str, int] = field(default_factory=dict)
    movements_by_significance: dict[str, int] = field(default_factory=dict)
    # Each movement dict includes budget_variance (may be None if no budget match)
    all_movements: list[dict] = field(default_factory=list)
    lead_sheet_summaries: list[ThreeWayLeadSheetSummary] = field(default_factory=list)
    significant_movements: list[dict] = field(default_factory=list)
    new_accounts: list[str] = field(default_factory=list)
    closed_accounts: list[str] = field(default_factory=list)
    dormant_accounts: list[str] = field(default_factory=list)
    # Sprint 945: as on the two-way summary (prior vs current types).
    reclassified_accounts: list[str] = field(default_factory=list)
    prior_total_debits: float = 0.0
    prior_total_credits: float = 0.0
    current_total_debits: float = 0.0
    current_total_credits: float = 0.0
    budget_total_debits: float = 0.0
    budget_total_credits: float = 0.0
    # Budget-specific aggregates
    budget_variances_by_significance: dict[str, int] = field(default_factory=dict)
    # Sprint 917 (MP-9): income-statement accounts only, on the economic basis —
    # revenue above budget is "over", an expense below budget is "under".
    # Balance-sheet accounts are not tallied (``accounts_budget_neutral``).
    accounts_over_budget: int = 0
    accounts_under_budget: int = 0
    accounts_on_budget: int = 0
    accounts_favorable: int = 0
    accounts_unfavorable: int = 0
    accounts_budget_neutral: int = 0
    # Sprint 917 (MP-3): budget lines with no actuals in either period.
    budget_only_accounts: list[str] = field(default_factory=list)
    # Sprint 917 (MP-8 / MP-1): as on the two-way summary (budget included in the balance check).
    period_balances: list[dict] = field(default_factory=list)
    ratio_trends: Optional[dict] = None

    # Framework comparability metadata (Sprint 378)
    framework_note: Optional[str] = None

    # Duplicate account coalescing warnings (FIX-2A)
    duplicate_account_warnings: list[dict] = field(default_factory=list)

    # Active significance thresholds (RPT-02, 2026-04-20).
    active_thresholds: Optional[dict] = None
    methodology: Optional[MethodologyRecord] = None  # Sprint 1099: what this comparison applied

    def to_dict(self) -> dict[str, Any]:
        return {
            "prior_label": self.prior_label,
            "current_label": self.current_label,
            "budget_label": self.budget_label,
            "total_accounts": self.total_accounts,
            "movements_by_type": self.movements_by_type,
            "movements_by_significance": self.movements_by_significance,
            "all_movements": self.all_movements,
            "lead_sheet_summaries": [s.to_dict() for s in self.lead_sheet_summaries],
            "significant_movements": self.significant_movements,
            "new_accounts": self.new_accounts,
            "closed_accounts": self.closed_accounts,
            "dormant_accounts": self.dormant_accounts,
            **reclassified_fields(self.reclassified_accounts),
            # Sprint 767: TB-total aggregates quantized at the boundary.
            "prior_total_debits": _money(self.prior_total_debits),
            "prior_total_credits": _money(self.prior_total_credits),
            "current_total_debits": _money(self.current_total_debits),
            "current_total_credits": _money(self.current_total_credits),
            "budget_total_debits": _money(self.budget_total_debits),
            "budget_total_credits": _money(self.budget_total_credits),
            "budget_variances_by_significance": self.budget_variances_by_significance,
            "accounts_over_budget": self.accounts_over_budget,
            "accounts_under_budget": self.accounts_under_budget,
            "accounts_on_budget": self.accounts_on_budget,
            "accounts_favorable": self.accounts_favorable,
            "accounts_unfavorable": self.accounts_unfavorable,
            "accounts_budget_neutral": self.accounts_budget_neutral,
            "budget_only_accounts": self.budget_only_accounts,
            "period_balances": self.period_balances,
            "ratio_trends": self.ratio_trends,
            "framework_note": self.framework_note,
            "duplicate_account_warnings": self.duplicate_account_warnings,
            "active_thresholds": self.active_thresholds,
            # Sprint 765: declarative variance basis (applies to both
            # prior↔current and current↔budget comparisons).
            "variance_basis": VARIANCE_BASIS,
            "variance_formula": VARIANCE_FORMULA,
            **({"methodology": self.methodology.to_dict()} if self.methodology is not None else {}),
        }


def _economic_budget_position(
    variance_amount: float, lead_sheet_category: str, tolerance: float = ON_BUDGET_BELOW
) -> str:
    """Sprint 917 (MP-9): "over" / "under" / "on" budget on the economic basis.

    Debit-positive ``variance_amount`` is current − budget. Revenue is credit-normal,
    so revenue above budget is a negative raw variance. Balance-sheet categories
    return "neutral" and are not tallied.
    """
    if lead_sheet_category not in _INCOME_STATEMENT_CATEGORIES:
        return "neutral"
    if abs(variance_amount) < tolerance:
        return "on"
    economic = -variance_amount if lead_sheet_category in AccountMovement._CREDIT_NORMAL_CATEGORIES else variance_amount
    return "over" if economic > 0 else "under"


def _budget_variance(
    account_name: str,
    current_balance: float,
    budget_balance: float,
    lead_sheet_category: str,
    materiality_threshold: float,
    thresholds: SignificanceThresholds,
    de_minimis: float,
) -> BudgetVariance:
    """One account's variance against budget (Sprint 640 direction + commentary prompt)."""
    variance_amount = float(_exact(current_balance) - _exact(budget_balance))
    variance_percent = (variance_amount / abs(budget_balance)) * 100 if budget_balance != 0 else None
    variance_sig = classify_significance(
        variance_amount,
        variance_percent,
        materiality_threshold,
        thresholds=thresholds,
        de_minimis=de_minimis,
    )
    variance_direction = _classify_variance_direction(variance_amount, lead_sheet_category)
    commentary_prompt: Optional[str] = None
    # Sprint 640: the sprint brief referenced a "CRITICAL" tier; this codebase's
    # top tier is ``MATERIAL`` and is the correct threshold for auditor commentary.
    if variance_sig == SignificanceTier.MATERIAL:
        commentary_prompt = _commentary_prompt(account_name, variance_amount, variance_direction, lead_sheet_category)
    return BudgetVariance(
        budget_balance=budget_balance,
        variance_amount=variance_amount,
        variance_percent=variance_percent,
        variance_significance=variance_sig,
        variance_direction=variance_direction,
        commentary_prompt=commentary_prompt,
    )


def compare_three_periods(
    prior_accounts: list[dict],
    current_accounts: list[dict],
    budget_accounts: list[dict],
    prior_label: str = "Prior Year",
    current_label: str = "Current Year",
    budget_label: str = "Budget",
    materiality_threshold: float = 0.0,
    thresholds: Optional[SignificanceThresholds] = None,
    de_minimis: Optional[float] = None,
    de_minimis_basis: Optional[str] = None,
) -> ThreeWayMovementSummary:
    """
    Compare three trial balance datasets: Prior vs Current vs Budget/Forecast.

    Performs the standard two-way (prior vs current) comparison first, then
    enriches each account movement with budget variance data.

    Sprint 917 (MP-3): a budget line that matches no account in either period is
    added as a ``budget_only`` movement (prior 0, current 0, variance −budget), is
    counted in its lead sheet's budget total and listed in ``budget_only_accounts``.

    Args:
        prior_accounts: List of account dicts from prior period.
        current_accounts: List of account dicts from current period.
        budget_accounts: List of account dicts from budget/forecast.
        prior_label: Display label for prior period.
        current_label: Display label for current period.
        budget_label: Display label for budget/forecast.
        materiality_threshold: Dollar threshold for material classification.
        de_minimis / de_minimis_basis: as for ``compare_trial_balances``.

    Returns:
        ThreeWayMovementSummary with movements, budget variances, and lead sheet grouping.
    """
    # Step 1: Run standard two-way comparison.  Threshold overrides are
    # threaded through so budget-variance classification uses the same
    # policy as the prior/current comparison.
    active_thresholds = thresholds or SignificanceThresholds()
    settings = _comparison_settings(active_thresholds, materiality_threshold, de_minimis, de_minimis_basis)
    floor = settings.de_minimis or 0.0
    two_way = compare_trial_balances(
        prior_accounts,
        current_accounts,
        prior_label,
        current_label,
        materiality_threshold,
        thresholds=active_thresholds,
        de_minimis=de_minimis,
        de_minimis_basis=de_minimis_basis,
    )

    # Step 2: Build budget lookup and pre-compute balances (single pass)
    budget_by_norm: dict[str, dict] = {}
    budget_balance_by_norm: dict[str, Decimal] = {}
    for acct in budget_accounts:
        name = acct.get("account", "")
        norm = normalize_account_name(name)
        budget_by_norm[norm] = acct
        budget_balance_by_norm[norm] = _get_net_balance(acct)

    # Step 3: Enrich all movements with budget variance and build lookups
    enriched_movements: list[dict] = []
    enriched_by_name: dict[str, dict] = {}
    norm_cache: dict[str, str] = {}
    budget_sig_counts: dict[str, int] = {st.value: 0 for st in SignificanceTier}
    position_counts = {"over": 0, "under": 0, "on": 0, "neutral": 0}
    direction_counts = {"favorable": 0, "unfavorable": 0}

    def _tally(bv: BudgetVariance, lead_sheet_category: str) -> None:
        budget_sig_counts[bv.variance_significance.value] += 1
        position_counts[_economic_budget_position(bv.variance_amount, lead_sheet_category)] += 1
        if bv.variance_direction in direction_counts:
            direction_counts[bv.variance_direction] += 1

    for movement in two_way.all_movements:
        m_dict = movement.to_dict()
        norm = normalize_account_name(movement.account_name)
        norm_cache[movement.account_name] = norm

        if norm in budget_by_norm:
            bv = _budget_variance(
                movement.account_name,
                movement.current_balance,
                float(budget_balance_by_norm[norm]),
                movement.lead_sheet_category,
                materiality_threshold,
                active_thresholds,
                floor,
            )
            m_dict["budget_variance"] = bv.to_dict()
            _tally(bv, movement.lead_sheet_category)
        else:
            m_dict["budget_variance"] = None

        enriched_movements.append(m_dict)
        enriched_by_name[movement.account_name] = m_dict

    # Step 3b (Sprint 917, MP-3): budget lines that match no account in either period.
    matched_norms = set(norm_cache.values())
    budget_only: list[AccountMovement] = []
    budget_only_dicts: dict[str, dict] = {}
    for norm, acct in budget_by_norm.items():
        if norm in matched_norms:
            continue
        name = acct.get("account", "")
        # Sprint 945: a budget-only line is placed by the budget's own type and subtype.
        account_type = _normalize_type(acct.get("type"))
        ls_letter, ls_name, ls_category = _get_lead_sheet_info(name, account_type, acct.get("subtype") or None)
        movement = AccountMovement(
            account_name=name,
            account_type=account_type,
            prior_balance=0.0,
            current_balance=0.0,
            change_amount=0.0,
            change_percent=None,
            movement_type=MovementType.UNCHANGED,
            significance=SignificanceTier.MINOR,
            lead_sheet=ls_letter,
            lead_sheet_name=ls_name,
            lead_sheet_category=ls_category,
        )
        m_dict = movement.to_dict()
        m_dict["movement_type"] = BUDGET_ONLY_MOVEMENT_TYPE
        bv = _budget_variance(
            name,
            0.0,
            float(budget_balance_by_norm[norm]),
            ls_category,
            materiality_threshold,
            active_thresholds,
            floor,
        )
        m_dict["budget_variance"] = bv.to_dict()
        _tally(bv, ls_category)
        norm_cache[name] = norm
        budget_only.append(movement)
        budget_only_dicts[name] = m_dict
        enriched_movements.append(m_dict)

    # Step 4: Derive significant movements from enriched lookup (no recomputation)
    enriched_significant: list[dict] = [
        enriched_by_name[movement.account_name]
        for movement in two_way.significant_movements
        if movement.account_name in enriched_by_name
    ]

    # Step 5: Build three-way lead sheet summaries (budget-only lines included)
    ls_members: dict[str, list[tuple[AccountMovement, dict]]] = {}
    ls_meta: dict[str, tuple[str, str]] = {}
    for ls in two_way.lead_sheet_summaries:
        ls_meta[ls.lead_sheet] = (ls.lead_sheet_name, ls.lead_sheet_category)
        ls_members[ls.lead_sheet] = [(m, enriched_by_name[m.account_name]) for m in ls.movements]
    for movement in budget_only:
        ls_meta.setdefault(movement.lead_sheet, (movement.lead_sheet_name, movement.lead_sheet_category))
        ls_members.setdefault(movement.lead_sheet, []).append((movement, budget_only_dicts[movement.account_name]))

    three_way_ls: list[ThreeWayLeadSheetSummary] = []
    for ls_letter in sorted(ls_members):
        members = ls_members[ls_letter]
        ls_name, ls_category = ls_meta[ls_letter]
        prior_total = sum(m.prior_balance for m, _ in members)
        current_total = sum(m.current_balance for m, _ in members)
        net_change = current_total - prior_total
        change_percent = (net_change / abs(prior_total)) * 100 if abs(prior_total) > NEAR_ZERO else None
        budget_total = sum(
            (budget_balance_by_norm.get(norm_cache.get(m.account_name, ""), Decimal("0")) for m, _ in members),
            Decimal("0"),
        )
        budget_total_f = float(budget_total)
        budget_variance = current_total - budget_total_f
        budget_variance_pct = (budget_variance / abs(budget_total_f)) * 100 if budget_total_f != 0 else None

        three_way_ls.append(
            ThreeWayLeadSheetSummary(
                lead_sheet=ls_letter,
                lead_sheet_name=ls_name,
                lead_sheet_category=ls_category,
                prior_total=prior_total,
                current_total=current_total,
                net_change=net_change,
                change_percent=change_percent,
                budget_total=budget_total_f,
                budget_variance=budget_variance,
                budget_variance_percent=budget_variance_pct,
                account_count=len(members),
                movements=[d for _, d in members],
                budget_variance_direction=_classify_variance_direction(budget_variance, ls_category),
            )
        )

    # Step 6: Calculate budget totals
    budget_total_debits = sum((safe_decimal(a.get("debit", 0)) for a in budget_accounts), Decimal("0"))
    budget_total_credits = sum((safe_decimal(a.get("credit", 0)) for a in budget_accounts), Decimal("0"))

    movements_by_type = dict(two_way.movements_by_type)
    if budget_only:
        movements_by_type[BUDGET_ONLY_MOVEMENT_TYPE] = len(budget_only)
    movements_by_significance = dict(two_way.movements_by_significance)
    movements_by_significance[SignificanceTier.MINOR.value] += len(budget_only)

    return ThreeWayMovementSummary(
        prior_label=two_way.prior_label,
        current_label=two_way.current_label,
        budget_label=budget_label,
        total_accounts=two_way.total_accounts + len(budget_only),
        movements_by_type=movements_by_type,
        movements_by_significance=movements_by_significance,
        all_movements=enriched_movements,
        lead_sheet_summaries=three_way_ls,
        significant_movements=enriched_significant,
        new_accounts=two_way.new_accounts,
        closed_accounts=two_way.closed_accounts,
        dormant_accounts=two_way.dormant_accounts,
        reclassified_accounts=two_way.reclassified_accounts,
        prior_total_debits=two_way.prior_total_debits,
        prior_total_credits=two_way.prior_total_credits,
        current_total_debits=two_way.current_total_debits,
        current_total_credits=two_way.current_total_credits,
        budget_total_debits=float(budget_total_debits),
        budget_total_credits=float(budget_total_credits),
        budget_variances_by_significance=budget_sig_counts,
        accounts_over_budget=position_counts["over"],
        accounts_under_budget=position_counts["under"],
        accounts_on_budget=position_counts["on"],
        accounts_favorable=direction_counts["favorable"],
        accounts_unfavorable=direction_counts["unfavorable"],
        accounts_budget_neutral=position_counts["neutral"],
        budget_only_accounts=[m.account_name for m in budget_only],
        period_balances=[*two_way.period_balances, period_balance("budget", budget_label, budget_accounts)],
        ratio_trends=two_way.ratio_trends,
        duplicate_account_warnings=two_way.duplicate_account_warnings,
        # Sprint 887: the materiality threshold applied is disclosed with the others.
        active_thresholds=two_way.active_thresholds,
        methodology=_methodology(settings, "prior", "budget"),
    )


# =============================================================================
# CSV EXPORT (Sprint 63)
# =============================================================================


def _economic_lead_sheet_change(ls_d: dict[str, Any]) -> tuple[Optional[float], Optional[float]]:
    """Sprint 917 (MP-4): a lead sheet's net change and % on the economic basis."""
    if "display_net_change" in ls_d:
        return ls_d["display_net_change"], ls_d.get("display_change_percent")
    return ls_d["net_change"], ls_d["change_percent"]


def export_movements_csv(
    summary: MovementSummary,
    include_budget: bool = False,
    budget_data: Optional[dict] = None,
    methodology: Optional[dict[str, Any]] = None,
) -> str:
    """
    Generate CSV content for movement comparison data.

    Args:
        summary: A MovementSummary from compare_trial_balances().
        include_budget: Whether to include budget columns.
        budget_data: Optional dict mapping account_name → budget_balance.
        methodology: The record to print after the summary (Sprint 1099).

    Returns:
        CSV string content (encode with utf-8-sig for Excel compatibility).
    """
    from io import StringIO

    output = StringIO()
    writer = safe_csv_writer(output)

    # Header row. Sprint 917 (MP-4): balances stay debit-positive (credits negative)
    # and say so; the change columns are on the economic basis — for a credit-normal
    # account (liability, equity, revenue) growth in the balance is a positive change —
    # so the number agrees with the Movement Type beside it.
    headers = [
        "Account",
        "Lead Sheet",
        "Category",
        "Prior Balance (Dr +, Cr -)",
        "Current Balance (Dr +, Cr -)",
        "Change Amount",
        "Change %",
        "Movement Type",
        "Significance",
    ]
    if include_budget and budget_data is not None:
        headers.extend(["Budget Balance (Dr +, Cr -)", "Budget Variance", "Budget Variance %", "Budget Direction"])
    # Sprint 945: each period's classifier type, and the reclassification flag.
    headers.extend(["Prior Type", "Current Type", "Reclassified Between Periods"])
    writer.writerow(headers)

    # Data rows
    for movement in summary.all_movements:
        m: dict[str, Any] = movement.to_dict() if isinstance(movement, AccountMovement) else movement
        change_amount = m.get("display_change_amount", m["change_amount"])
        change_percent = m.get("display_change_percent", m["change_percent"])
        row = [
            sanitize_csv_value(m["account_name"]),
            sanitize_csv_value(f"{m['lead_sheet']}: {m['lead_sheet_name']}"),
            sanitize_csv_value(m["lead_sheet_category"]),
            number_cell(m["prior_balance"], ".2f"),
            number_cell(m["current_balance"], ".2f"),
            number_cell(change_amount, ".2f"),
            number_cell(change_percent, ".1f", "%") if change_percent is not None else "N/A",
            sanitize_csv_value(m["movement_type"]),
            sanitize_csv_value(m["significance"]),
        ]
        if include_budget and budget_data is not None:
            bv = m.get("budget_variance") if isinstance(m, dict) else None
            if bv:
                row.extend(
                    [
                        number_cell(bv["budget_balance"], ".2f"),
                        number_cell(bv["variance_amount"], ".2f"),
                        number_cell(bv["variance_percent"], ".1f", "%")
                        if bv["variance_percent"] is not None
                        else "N/A",
                        sanitize_csv_value(str(bv.get("variance_direction", "neutral")).replace("_", " ")),
                    ]
                )
            else:
                row.extend(["", "", "", ""])
        row.extend(
            [
                sanitize_csv_value(m.get("prior_type") or ""),
                sanitize_csv_value(m.get("current_type") or ""),
                "Yes" if m.get("classification_changed") else "",
            ]
        )
        writer.writerow(row)

    # Blank separator
    writer.writerow([])

    # Lead sheet summary rows
    writer.writerow(["LEAD SHEET SUMMARY"])  # Sprint 840: no leading "=" (a formula trigger)
    ls_headers = [
        "Lead Sheet",
        "Category",
        "",
        "Prior Total",
        "Current Total",
        "Net Change",
        "Change %",
        "",
        "Account Count",
    ]
    if include_budget and budget_data is not None:
        ls_headers.extend(["Budget Total", "Budget Variance", "Budget Variance %"])
    writer.writerow(ls_headers)

    summaries = summary.lead_sheet_summaries
    for ls in summaries:
        ls_d: dict[str, Any] = ls.to_dict() if hasattr(ls, "to_dict") else ls  # type: ignore[assignment]
        # Sprint 917 (MP-4): the lead sheet's change on the economic basis, as for accounts.
        ls_change, ls_pct = _economic_lead_sheet_change(ls_d)
        row = [
            sanitize_csv_value(f"{ls_d['lead_sheet']}: {ls_d['lead_sheet_name']}"),
            sanitize_csv_value(ls_d["lead_sheet_category"]),
            "",
            number_cell(ls_d["prior_total"], ".2f"),
            number_cell(ls_d["current_total"], ".2f"),
            number_cell(ls_change, ".2f"),
            number_cell(ls_pct, ".1f", "%") if ls_pct is not None else "N/A",
            "",
            number_cell(ls_d["account_count"]),
        ]
        if include_budget and budget_data is not None:
            bt = ls_d.get("budget_total")
            bv = ls_d.get("budget_variance")
            bvp = ls_d.get("budget_variance_percent")
            row.extend(
                [
                    number_cell(bt, ".2f") if bt is not None else "",
                    number_cell(bv, ".2f") if bv is not None else "",
                    number_cell(bvp, ".1f", "%") if bvp is not None else "N/A",
                ]
            )
        writer.writerow(row)

    # Summary statistics
    writer.writerow([])
    writer.writerow(["SUMMARY STATISTICS"])
    writer.writerow(
        ["Total Accounts", number_cell(summary.total_accounts if hasattr(summary, "total_accounts") else "")]
    )
    mbt = summary.movements_by_type if hasattr(summary, "movements_by_type") else {}
    for mt_key, mt_val in mbt.items() if isinstance(mbt, dict) else []:
        writer.writerow([f"  {mt_key}", number_cell(mt_val)])
    # Sprint 945: accounts placed on the current period's type, prior balance alongside.
    reclassified = getattr(summary, "reclassified_accounts", None) or []
    writer.writerow(["Reclassified Between Periods", number_cell(len(reclassified))])
    write_methodology_csv(writer, methodology)

    return output.getvalue()
