"""
Paciolus Classification Rules
Weighted Heuristic Account Classification

All keywords are derived from publicly available accounting terminology:
- GAAP standard categories (public domain)
- Investopedia, AccountingCoach.com (public educational)
- GnuCash/Odoo/ERPNext schemas (GPL/LGPL licensed)

See: logs/dev-log.md for full IP documentation

IFRS/GAAP Classification Compatibility
--------------------------------------
These classification rules use terminology common to both US GAAP and IFRS.
Key differences to be aware of:

DEFERRED REVENUE / UNEARNED REVENUE:
- Both: Classified as LIABILITY until performance obligation satisfied
- IFRS 15 may accelerate recognition for certain contract modifications
- Classification confidence: 0.90 for "deferred revenue"

LEASES (Post-2019):
- Both frameworks recognize right-of-use assets and lease liabilities
- US GAAP (ASC 842): Operating leases may show single expense line
- IFRS 16: Almost all leases show depreciation + interest expense
- Classification: "right-of-use" → ASSET, "lease liability" → LIABILITY

DEVELOPMENT COSTS:
- US GAAP: Expensed as incurred (classified as EXPENSE)
- IFRS: May be capitalized if 6 criteria met (classified as ASSET)
- Classification: "development costs" → EXPENSE (conservative default)
- Note: IFRS-prepared statements may show as intangible asset

PROVISIONS / CONTINGENT LIABILITIES:
- US GAAP: Recognize when "probable" (~75%+ likelihood)
- IFRS: Recognize when "more likely than not" (>50% likelihood)
- Result: IFRS may recognize more provisions as liabilities
- Classification rules do not distinguish; treats "provision" as LIABILITY

See docs/STANDARDS.md for detailed framework comparison.
"""

import logging
import re
from dataclasses import dataclass, field
from decimal import Decimal
from enum import Enum
from typing import Optional

from shared.keyword_match import any_word_in

logger = logging.getLogger(__name__)


class AccountCategory(str, Enum):
    """Primary account categories following standard chart of accounts."""

    ASSET = "asset"
    LIABILITY = "liability"
    EQUITY = "equity"
    REVENUE = "revenue"
    EXPENSE = "expense"
    UNKNOWN = "unknown"


class NormalBalance(str, Enum):
    """Expected normal balance direction per accounting fundamentals."""

    DEBIT = "debit"  # Assets, Expenses increase with debits
    CREDIT = "credit"  # Liabilities, Equity, Revenue increase with credits


@dataclass
class ClassificationRule:
    """A single weighted keyword rule for account classification."""

    keyword: str  # Keyword to match (case-insensitive)
    category: AccountCategory  # Target category
    weight: float  # Confidence contribution (0.0 to 1.0)
    is_phrase: bool = False  # True if multi-word phrase (stricter match)


@dataclass
class ClassificationSuggestion:
    """
    A suggested alternative classification for low-confidence accounts.

    Classification Intelligence feature.
    """

    category: AccountCategory
    confidence: float  # Estimated confidence if this category were applied
    reason: str  # Why this suggestion is offered
    matched_keywords: list[str]  # Keywords that support this suggestion


@dataclass
class ClassificationResult:
    """Result of account classification."""

    account_name: str
    category: AccountCategory
    confidence: float  # 0.0 to 1.0
    normal_balance: NormalBalance
    matched_keywords: list[str]
    is_abnormal: bool  # Balance direction opposite of normal
    requires_review: bool  # True if confidence below threshold
    suggestions: list[ClassificationSuggestion] = field(default_factory=list)  # Alternative classifications


# Confidence thresholds
CONFIDENCE_HIGH = 0.7  # Confident classification
CONFIDENCE_MEDIUM = 0.4  # Probable classification (flag for review)


# =============================================================================
# NORMAL BALANCE MAPPING (Standard Double-Entry Bookkeeping)
# =============================================================================

NORMAL_BALANCE_MAP: dict[AccountCategory, NormalBalance] = {
    AccountCategory.ASSET: NormalBalance.DEBIT,
    AccountCategory.LIABILITY: NormalBalance.CREDIT,
    AccountCategory.EQUITY: NormalBalance.CREDIT,
    AccountCategory.REVENUE: NormalBalance.CREDIT,
    AccountCategory.EXPENSE: NormalBalance.DEBIT,
    AccountCategory.UNKNOWN: NormalBalance.DEBIT,  # Default assumption
}


# =============================================================================
# WEIGHTED KEYWORD RULES (~80 keywords, standard accounting terminology)
# =============================================================================

DEFAULT_RULES: list[ClassificationRule] = [
    # -------------------------------------------------------------------------
    # ASSETS (25 keywords)
    # Source: GAAP standard terminology, Investopedia, GnuCash schema
    #
    # IFRS/GAAP Notes:
    # - Inventory: LIFO permitted (US GAAP) vs prohibited (IFRS)
    # - PPE revaluation: Permitted (IFRS) vs prohibited (US GAAP)
    # - Development costs: May be asset (IFRS) vs expense (US GAAP)
    # - Right-of-use assets: Both frameworks post-2019 (ASC 842 / IFRS 16)
    # -------------------------------------------------------------------------
    # High confidence (0.85-0.95) - definitive asset terms
    ClassificationRule("cash", AccountCategory.ASSET, 0.95),
    ClassificationRule("petty cash", AccountCategory.ASSET, 0.95, is_phrase=True),
    ClassificationRule("bank", AccountCategory.ASSET, 0.85),
    ClassificationRule("checking", AccountCategory.ASSET, 0.90),
    ClassificationRule("savings", AccountCategory.ASSET, 0.90),
    ClassificationRule("accounts receivable", AccountCategory.ASSET, 0.95, is_phrase=True),
    ClassificationRule("a/r", AccountCategory.ASSET, 0.85),
    ClassificationRule("receivable", AccountCategory.ASSET, 0.80),
    ClassificationRule("inventory", AccountCategory.ASSET, 0.90),
    ClassificationRule("prepaid", AccountCategory.ASSET, 0.85),
    ClassificationRule("equipment", AccountCategory.ASSET, 0.85),
    ClassificationRule("furniture", AccountCategory.ASSET, 0.85),
    ClassificationRule("vehicle", AccountCategory.ASSET, 0.85),
    ClassificationRule("land", AccountCategory.ASSET, 0.90),
    ClassificationRule("building", AccountCategory.ASSET, 0.85),
    ClassificationRule("property", AccountCategory.ASSET, 0.70),
    ClassificationRule("machinery", AccountCategory.ASSET, 0.85),
    ClassificationRule("goodwill", AccountCategory.ASSET, 0.90),
    ClassificationRule("patent", AccountCategory.ASSET, 0.85),
    ClassificationRule("trademark", AccountCategory.ASSET, 0.85),
    ClassificationRule("investment", AccountCategory.ASSET, 0.75),
    ClassificationRule("securities", AccountCategory.ASSET, 0.80),
    ClassificationRule("deposit", AccountCategory.ASSET, 0.70),
    # Deposits paid, so "deposit" is not their only match and the number
    # range does not decide them. Kept light on purpose: they only need to mark the
    # name as qualified, and must not outvote a liability qualifier such as
    # "Security Deposits Payable" or "Tenant Security Deposits" (see LIABILITIES).
    ClassificationRule("security deposit", AccountCategory.ASSET, 0.10, is_phrase=True),
    ClassificationRule("utility deposit", AccountCategory.ASSET, 0.10, is_phrase=True),
    ClassificationRule("deposit in transit", AccountCategory.ASSET, 0.10, is_phrase=True),
    ClassificationRule("due from", AccountCategory.ASSET, 0.80, is_phrase=True),
    ClassificationRule(
        "accumulated depreciation", AccountCategory.ASSET, 2.0, is_phrase=True
    ),  # Over any expense words
    # Contra and advance forms of the expense names stay assets.
    ClassificationRule(
        "accumulated amortization", AccountCategory.ASSET, 2.0, is_phrase=True
    ),  # Over any expense words
    ClassificationRule("allowance for bad debt", AccountCategory.ASSET, 1.5, is_phrase=True),
    ClassificationRule("allowance for doubtful", AccountCategory.ASSET, 0.95, is_phrase=True),
    ClassificationRule("allowance for uncollectible", AccountCategory.ASSET, 0.95, is_phrase=True),
    ClassificationRule("travel advance", AccountCategory.ASSET, 0.85, is_phrase=True),
    # Balance-sheet names that a single word would leave unknown or put in another category. Phrases, so
    # each needs its own words.
    ClassificationRule("allowance for credit loss", AccountCategory.ASSET, 1.5, is_phrase=True),  # over "loss"
    ClassificationRule("accumulated depletion", AccountCategory.ASSET, 2.0, is_phrase=True),  # Over any expense words
    ClassificationRule("accumulated impairment", AccountCategory.ASSET, 2.0, is_phrase=True),  # Over any expense words
    ClassificationRule("reserve for obsolescence", AccountCategory.ASSET, 0.90, is_phrase=True),
    ClassificationRule("obsolescence reserve", AccountCategory.ASSET, 0.90, is_phrase=True),
    ClassificationRule("inventory reserve", AccountCategory.ASSET, 0.90, is_phrase=True),
    ClassificationRule("deferred tax asset", AccountCategory.ASSET, 1.2, is_phrase=True),
    ClassificationRule("right-of-use", AccountCategory.ASSET, 0.95, is_phrase=True),
    ClassificationRule("right of use", AccountCategory.ASSET, 0.95, is_phrase=True),
    ClassificationRule("intangible", AccountCategory.ASSET, 0.85, is_phrase=True),
    ClassificationRule("customer relationship", AccountCategory.ASSET, 0.85, is_phrase=True),
    ClassificationRule("customer list", AccountCategory.ASSET, 0.85, is_phrase=True),
    ClassificationRule("capitalized software", AccountCategory.ASSET, 0.95, is_phrase=True),  # over "software"
    ClassificationRule("accrued revenue", AccountCategory.ASSET, 1.0, is_phrase=True),  # earned, not yet billed
    ClassificationRule("accrued income", AccountCategory.ASSET, 1.0, is_phrase=True),
    ClassificationRule("unbilled revenue", AccountCategory.ASSET, 1.0, is_phrase=True),
    ClassificationRule("advances to supplier", AccountCategory.ASSET, 0.85, is_phrase=True),
    ClassificationRule("advances to vendor", AccountCategory.ASSET, 0.85, is_phrase=True),
    ClassificationRule("input vat", AccountCategory.ASSET, 0.85, is_phrase=True),
    ClassificationRule("leasehold improvement", AccountCategory.ASSET, 0.95, is_phrase=True),
    ClassificationRule("construction in progress", AccountCategory.ASSET, 0.95, is_phrase=True),
    ClassificationRule("raw material", AccountCategory.ASSET, 0.90, is_phrase=True),
    ClassificationRule("work in process", AccountCategory.ASSET, 0.90, is_phrase=True),
    ClassificationRule("work in progress", AccountCategory.ASSET, 0.90, is_phrase=True),
    ClassificationRule("finished goods", AccountCategory.ASSET, 0.90, is_phrase=True),
    ClassificationRule("money market", AccountCategory.ASSET, 0.90, is_phrase=True),
    ClassificationRule("employee advance", AccountCategory.ASSET, 0.90, is_phrase=True),
    ClassificationRule("payroll advance", AccountCategory.ASSET, 0.90, is_phrase=True),
    ClassificationRule("equity method investment", AccountCategory.ASSET, 1.0, is_phrase=True),  # over "equity"
    ClassificationRule("equity securities", AccountCategory.ASSET, 1.0, is_phrase=True),  # over "equity"
    ClassificationRule("equity investment", AccountCategory.ASSET, 1.0, is_phrase=True),
    ClassificationRule("capital improvement", AccountCategory.ASSET, 0.90, is_phrase=True),
    # A loan *to* someone is a receivable; "loan" alone (0.75) reads as a liability.
    ClassificationRule("loan to", AccountCategory.ASSET, 1.0, is_phrase=True),
    ClassificationRule("loans to", AccountCategory.ASSET, 1.0, is_phrase=True),
    ClassificationRule("employee loan", AccountCategory.ASSET, 1.0, is_phrase=True),
    ClassificationRule("allowance for loan loss", AccountCategory.ASSET, 1.5, is_phrase=True),  # over "loan", "loss"
    # ASC 606 / construction: the contract asset ("costs ... in excess of billings").
    ClassificationRule("in excess of billing", AccountCategory.ASSET, 1.5, is_phrase=True),  # over "cost"
    # Bare "asset" is an object noun (see OBJECT_NOUNS): it classifies "Fixed Assets"
    # and "Other Assets" but yields to a word saying what the account is.
    ClassificationRule("asset", AccountCategory.ASSET, 0.60),
    # -------------------------------------------------------------------------
    # LIABILITIES (20 keywords)
    # Source: GAAP standard terminology, Investopedia, Odoo schema
    #
    # IFRS/GAAP Notes:
    # - "Deferred revenue" / "Unearned revenue": Liability under both frameworks
    # - "Provision": IFRS has lower recognition threshold (>50% vs ~75%)
    # - Lease liabilities: Both frameworks post-2019 (ASC 842 / IFRS 16)
    # - Redeemable preferred may be liability (IFRS) vs equity (US GAAP)
    # -------------------------------------------------------------------------
    ClassificationRule("accounts payable", AccountCategory.LIABILITY, 0.95, is_phrase=True),
    ClassificationRule("a/p", AccountCategory.LIABILITY, 0.85),
    ClassificationRule("payable", AccountCategory.LIABILITY, 0.75),
    ClassificationRule("accrued", AccountCategory.LIABILITY, 0.75),
    ClassificationRule("accrued expense", AccountCategory.LIABILITY, 0.90, is_phrase=True),
    ClassificationRule("wages payable", AccountCategory.LIABILITY, 0.90, is_phrase=True),
    ClassificationRule("salaries payable", AccountCategory.LIABILITY, 0.90, is_phrase=True),
    ClassificationRule("interest payable", AccountCategory.LIABILITY, 0.90, is_phrase=True),
    ClassificationRule("tax payable", AccountCategory.LIABILITY, 0.85, is_phrase=True),
    ClassificationRule("unearned", AccountCategory.LIABILITY, 0.85),
    ClassificationRule("deferred revenue", AccountCategory.LIABILITY, 0.90, is_phrase=True),
    ClassificationRule("customer deposit", AccountCategory.LIABILITY, 0.85, is_phrase=True),
    # Deposits received and held for others are liabilities
    ClassificationRule("deposit payable", AccountCategory.LIABILITY, 0.90, is_phrase=True),
    ClassificationRule("deposits payable", AccountCategory.LIABILITY, 0.90, is_phrase=True),
    ClassificationRule("deposits held", AccountCategory.LIABILITY, 0.90, is_phrase=True),
    ClassificationRule("tenant deposit", AccountCategory.LIABILITY, 0.90, is_phrase=True),
    ClassificationRule("tenant security deposit", AccountCategory.LIABILITY, 0.90, is_phrase=True),
    ClassificationRule("loan", AccountCategory.LIABILITY, 0.75),
    ClassificationRule("note payable", AccountCategory.LIABILITY, 0.90, is_phrase=True),
    ClassificationRule("notes payable", AccountCategory.LIABILITY, 0.90, is_phrase=True),
    ClassificationRule("mortgage", AccountCategory.LIABILITY, 0.90),
    ClassificationRule("bonds payable", AccountCategory.LIABILITY, 0.90, is_phrase=True),
    ClassificationRule("debt", AccountCategory.LIABILITY, 0.75),
    ClassificationRule("credit card", AccountCategory.LIABILITY, 0.80, is_phrase=True),
    ClassificationRule("due to", AccountCategory.LIABILITY, 0.80, is_phrase=True),
    # A revolving facility is a liability.
    ClassificationRule("line of credit", AccountCategory.LIABILITY, 0.90, is_phrase=True),
    # "bank" (asset, 0.85) outvoted "loan" (0.75) — a bank loan or
    # overdraft read as an asset.
    ClassificationRule("bank loan", AccountCategory.LIABILITY, 1.0, is_phrase=True),
    ClassificationRule("bank overdraft", AccountCategory.LIABILITY, 1.0, is_phrase=True),
    # ASC 840 straight-line rent liability (not rent expense).
    ClassificationRule("deferred rent", AccountCategory.LIABILITY, 0.85, is_phrase=True),
    ClassificationRule("loan from", AccountCategory.LIABILITY, 1.0, is_phrase=True),
    ClassificationRule("loans from", AccountCategory.LIABILITY, 1.0, is_phrase=True),
    ClassificationRule("lease liabilit", AccountCategory.LIABILITY, 0.95),
    ClassificationRule("deferred tax liabilit", AccountCategory.LIABILITY, 1.2),
    ClassificationRule("payroll liabilit", AccountCategory.LIABILITY, 1.0),
    ClassificationRule("tax liabilit", AccountCategory.LIABILITY, 0.95),
    ClassificationRule("liabilit", AccountCategory.LIABILITY, 0.80),  # liability / liabilities
    ClassificationRule("withholding", AccountCategory.LIABILITY, 0.85, is_phrase=True),
    ClassificationRule("customer credit", AccountCategory.LIABILITY, 0.85, is_phrase=True),
    ClassificationRule("warranty reserve", AccountCategory.LIABILITY, 0.95, is_phrase=True),
    ClassificationRule("warranty liabilit", AccountCategory.LIABILITY, 0.95),
    ClassificationRule("billings in excess", AccountCategory.LIABILITY, 1.5, is_phrase=True),  # contract liability
    ClassificationRule("asset retirement obligation", AccountCategory.LIABILITY, 1.5, is_phrase=True),
    ClassificationRule("obligation", AccountCategory.LIABILITY, 0.80, is_phrase=True),
    # ...and the accrued/payable forms of the expense keywords added below, so
    # "Accrued Salaries" and "Payroll Taxes Payable" stay liabilities.
    ClassificationRule("accrued salaries", AccountCategory.LIABILITY, 0.95, is_phrase=True),
    ClassificationRule("accrued wage", AccountCategory.LIABILITY, 0.95, is_phrase=True),
    ClassificationRule("accrued payroll", AccountCategory.LIABILITY, 0.95, is_phrase=True),
    ClassificationRule("payroll taxes payable", AccountCategory.LIABILITY, 0.95, is_phrase=True),
    ClassificationRule("payroll tax payable", AccountCategory.LIABILITY, 0.95, is_phrase=True),
    ClassificationRule("taxes payable", AccountCategory.LIABILITY, 0.90, is_phrase=True),
    ClassificationRule("accrued property tax", AccountCategory.LIABILITY, 0.95, is_phrase=True),
    ClassificationRule("accrued income tax", AccountCategory.LIABILITY, 2.0, is_phrase=True),  # over "accrued income"
    ClassificationRule("output vat", AccountCategory.LIABILITY, 0.85, is_phrase=True),
    # -------------------------------------------------------------------------
    # EQUITY (12 keywords)
    # Source: GAAP standard terminology, ERPNext schema
    # -------------------------------------------------------------------------
    ClassificationRule("common stock", AccountCategory.EQUITY, 0.95, is_phrase=True),
    ClassificationRule("preferred stock", AccountCategory.EQUITY, 0.95, is_phrase=True),
    ClassificationRule("capital stock", AccountCategory.EQUITY, 0.90, is_phrase=True),
    ClassificationRule("paid-in capital", AccountCategory.EQUITY, 0.90, is_phrase=True),
    ClassificationRule("retained earnings", AccountCategory.EQUITY, 0.95, is_phrase=True),
    ClassificationRule("treasury stock", AccountCategory.EQUITY, 0.90, is_phrase=True),
    ClassificationRule("owner's equity", AccountCategory.EQUITY, 0.90, is_phrase=True),
    ClassificationRule("owner equity", AccountCategory.EQUITY, 0.85, is_phrase=True),
    ClassificationRule("capital", AccountCategory.EQUITY, 0.65),
    ClassificationRule("drawing", AccountCategory.EQUITY, 0.80),
    ClassificationRule("distribution", AccountCategory.EQUITY, 0.70),
    ClassificationRule("dividend", AccountCategory.EQUITY, 0.75),
    # "Owner's Investment" is equity, not an asset via "investment"; also LLC, nonprofit and QuickBooks
    # equity names.
    ClassificationRule("owner's investment", AccountCategory.EQUITY, 1.2, is_phrase=True),
    ClassificationRule("owners investment", AccountCategory.EQUITY, 1.2, is_phrase=True),
    ClassificationRule("owner investment", AccountCategory.EQUITY, 1.2, is_phrase=True),
    ClassificationRule("owner's contribution", AccountCategory.EQUITY, 1.2, is_phrase=True),
    ClassificationRule("owner contribution", AccountCategory.EQUITY, 1.2, is_phrase=True),
    ClassificationRule("owner's draw", AccountCategory.EQUITY, 0.95, is_phrase=True),
    ClassificationRule("owners draw", AccountCategory.EQUITY, 0.95, is_phrase=True),
    ClassificationRule("owner draw", AccountCategory.EQUITY, 0.95, is_phrase=True),
    ClassificationRule("partner draw", AccountCategory.EQUITY, 0.95, is_phrase=True),
    ClassificationRule("member draw", AccountCategory.EQUITY, 0.95, is_phrase=True),
    ClassificationRule("withdrawal", AccountCategory.EQUITY, 0.80, is_phrase=True),
    ClassificationRule("accumulated deficit", AccountCategory.EQUITY, 0.95, is_phrase=True),
    ClassificationRule("accumulated other comprehensive", AccountCategory.EQUITY, 1.5, is_phrase=True),
    ClassificationRule("other comprehensive", AccountCategory.EQUITY, 1.2, is_phrase=True),  # over "income"
    ClassificationRule("aoci", AccountCategory.EQUITY, 1.5, is_phrase=True),  # over "gain", "loss", "securities"
    ClassificationRule("share premium", AccountCategory.EQUITY, 0.85, is_phrase=True),
    ClassificationRule("revaluation surplus", AccountCategory.EQUITY, 0.85, is_phrase=True),
    ClassificationRule("noncontrolling interest", AccountCategory.EQUITY, 1.2, is_phrase=True),
    ClassificationRule("non-controlling interest", AccountCategory.EQUITY, 1.2, is_phrase=True),
    ClassificationRule("minority interest", AccountCategory.EQUITY, 1.2, is_phrase=True),
    ClassificationRule("net assets", AccountCategory.EQUITY, 1.2, is_phrase=True),  # nonprofit (ASC 958)
    ClassificationRule("equity", AccountCategory.EQUITY, 0.80),  # members', opening balance, partners'
    # -------------------------------------------------------------------------
    # REVENUE (12 keywords)
    # Source: GAAP standard terminology, Investopedia
    # -------------------------------------------------------------------------
    ClassificationRule("revenue", AccountCategory.REVENUE, 0.85),
    ClassificationRule("sales", AccountCategory.REVENUE, 0.80),
    ClassificationRule("service revenue", AccountCategory.REVENUE, 0.90, is_phrase=True),
    ClassificationRule("service income", AccountCategory.REVENUE, 0.90, is_phrase=True),
    ClassificationRule("fee income", AccountCategory.REVENUE, 0.85, is_phrase=True),
    ClassificationRule("consulting revenue", AccountCategory.REVENUE, 0.90, is_phrase=True),
    ClassificationRule("interest income", AccountCategory.REVENUE, 0.85, is_phrase=True),
    ClassificationRule("dividend income", AccountCategory.REVENUE, 0.85, is_phrase=True),
    ClassificationRule("rental income", AccountCategory.REVENUE, 0.85, is_phrase=True),
    # Income forms of the expense names ("income" alone is 0.55).
    ClassificationRule("rent income", AccountCategory.REVENUE, 0.85, is_phrase=True),
    ClassificationRule("rent revenue", AccountCategory.REVENUE, 0.85, is_phrase=True),
    ClassificationRule("commission income", AccountCategory.REVENUE, 0.90, is_phrase=True),
    ClassificationRule("commission revenue", AccountCategory.REVENUE, 0.90, is_phrase=True),
    ClassificationRule("commissions earned", AccountCategory.REVENUE, 0.90, is_phrase=True),
    ClassificationRule("fees earned", AccountCategory.REVENUE, 0.90, is_phrase=True),  # over "fee"
    ClassificationRule("freight income", AccountCategory.REVENUE, 0.85, is_phrase=True),
    ClassificationRule("insurance proceeds", AccountCategory.REVENUE, 0.85, is_phrase=True),
    ClassificationRule("bad debt recovery", AccountCategory.REVENUE, 1.2, is_phrase=True),
    ClassificationRule("recovery of bad debt", AccountCategory.REVENUE, 1.2, is_phrase=True),
    ClassificationRule("investment income", AccountCategory.REVENUE, 0.90, is_phrase=True),
    ClassificationRule("equity in earnings", AccountCategory.REVENUE, 1.2, is_phrase=True),  # over "equity"
    ClassificationRule("program service fee", AccountCategory.REVENUE, 1.2, is_phrase=True),  # over "fee"
    ClassificationRule("program service revenue", AccountCategory.REVENUE, 1.2, is_phrase=True),
    ClassificationRule("gain", AccountCategory.REVENUE, 0.70, is_phrase=True),
    # Ambiguous (AMBIGUOUS_KEYWORDS): nonprofit revenue, a for-profit expense, or capital.
    # Below CONFIDENCE_MEDIUM, so the chart's number range decides; with no number the
    # account stays unclassified rather than guessed.
    ClassificationRule("contribution", AccountCategory.REVENUE, 0.30, is_phrase=True),
    ClassificationRule("donation", AccountCategory.REVENUE, 0.30, is_phrase=True),
    ClassificationRule("gain on sale", AccountCategory.REVENUE, 0.80, is_phrase=True),
    ClassificationRule("other income", AccountCategory.REVENUE, 0.75, is_phrase=True),
    ClassificationRule("income", AccountCategory.REVENUE, 0.55),
    # -------------------------------------------------------------------------
    # EXPENSES (20 keywords)
    # Source: GAAP standard terminology, AccountingCoach.com
    #
    # IFRS/GAAP Notes:
    # - R&D: US GAAP expenses all; IFRS may capitalize development costs
    # - Lease expense: Single line (US GAAP operating) vs split (IFRS 16)
    # - Extraordinary items: Prohibited under both frameworks (post-2015)
    # - Interest expense: May be operating (US GAAP) or financing (IFRS)
    # -------------------------------------------------------------------------
    ClassificationRule("cost of goods sold", AccountCategory.EXPENSE, 0.95, is_phrase=True),
    ClassificationRule("cogs", AccountCategory.EXPENSE, 0.90),
    ClassificationRule("cost of sales", AccountCategory.EXPENSE, 0.90, is_phrase=True),
    ClassificationRule("salary expense", AccountCategory.EXPENSE, 0.90, is_phrase=True),
    ClassificationRule("wage expense", AccountCategory.EXPENSE, 0.90, is_phrase=True),
    ClassificationRule("payroll expense", AccountCategory.EXPENSE, 0.90, is_phrase=True),
    ClassificationRule("rent expense", AccountCategory.EXPENSE, 0.90, is_phrase=True),
    ClassificationRule("utilities expense", AccountCategory.EXPENSE, 0.90, is_phrase=True),
    ClassificationRule("insurance expense", AccountCategory.EXPENSE, 0.85, is_phrase=True),
    ClassificationRule("depreciation expense", AccountCategory.EXPENSE, 0.90, is_phrase=True),
    ClassificationRule("advertising expense", AccountCategory.EXPENSE, 0.90, is_phrase=True),
    ClassificationRule("office expense", AccountCategory.EXPENSE, 0.85, is_phrase=True),
    ClassificationRule("supplies expense", AccountCategory.EXPENSE, 0.85, is_phrase=True),
    ClassificationRule("professional fees", AccountCategory.EXPENSE, 0.85, is_phrase=True),
    ClassificationRule("interest expense", AccountCategory.EXPENSE, 0.90, is_phrase=True),
    ClassificationRule("bad debt expense", AccountCategory.EXPENSE, 0.90, is_phrase=True),
    ClassificationRule("tax expense", AccountCategory.EXPENSE, 0.75, is_phrase=True),
    ClassificationRule("loss on sale", AccountCategory.EXPENSE, 0.85, is_phrase=True),
    # Common expense names. "Salaries - Sales" must not read as revenue because "sales" matches.
    ClassificationRule("salaries", AccountCategory.EXPENSE, 0.85),
    ClassificationRule("salary", AccountCategory.EXPENSE, 0.85),
    ClassificationRule("wages", AccountCategory.EXPENSE, 0.85),
    ClassificationRule("payroll tax", AccountCategory.EXPENSE, 0.90, is_phrase=True),
    ClassificationRule("advertising", AccountCategory.EXPENSE, 0.85),
    ClassificationRule("legal fee", AccountCategory.EXPENSE, 0.85, is_phrase=True),
    ClassificationRule("service charge", AccountCategory.EXPENSE, 0.90, is_phrase=True),
    ClassificationRule("bank fee", AccountCategory.EXPENSE, 0.90, is_phrase=True),
    ClassificationRule("property tax", AccountCategory.EXPENSE, 0.85, is_phrase=True),
    ClassificationRule("licenses and permit", AccountCategory.EXPENSE, 0.85, is_phrase=True),
    ClassificationRule("subscription", AccountCategory.EXPENSE, 0.75),
    # Manufacturing cost-of-sales names (Freight In, Manufacturing Overhead Applied, Purchase Price
    # Variance; Inventory Shrinkage is not an asset). Left unclassified, they would fall out of cost of
    # goods sold and overstate gross margin. "Sponsorships" is an operating expense.
    ClassificationRule("freight in", AccountCategory.EXPENSE, 0.90, is_phrase=True),
    ClassificationRule("freight-in", AccountCategory.EXPENSE, 0.90, is_phrase=True),
    ClassificationRule("inbound freight", AccountCategory.EXPENSE, 0.85, is_phrase=True),
    ClassificationRule("manufacturing overhead", AccountCategory.EXPENSE, 0.90, is_phrase=True),
    ClassificationRule("factory overhead", AccountCategory.EXPENSE, 0.90, is_phrase=True),
    ClassificationRule("purchase price variance", AccountCategory.EXPENSE, 0.90, is_phrase=True),
    ClassificationRule("cost variance", AccountCategory.EXPENSE, 0.85, is_phrase=True),
    ClassificationRule("shrinkage", AccountCategory.EXPENSE, 1.0),  # outweighs "inventory" (asset, 0.90)
    ClassificationRule("sponsorship", AccountCategory.EXPENSE, 0.85),
    # Common expense names, including those another word would misread ("Bank Charges" -> asset via "bank",
    # "Bad Debt" -> liability via "debt"). Whole-word phrases, so "rent" never matches "Current" or
    # "Parent". Bare words weigh 0.70: under "accrued" / "payable" (0.75), "receivable" (0.80) and "prepaid"
    # (0.85), so "Accrued Utilities", "Rent Receivable" and "Prepaid Insurance" keep their balance-sheet
    # category.
    ClassificationRule("utilities", AccountCategory.EXPENSE, 0.70, is_phrase=True),
    ClassificationRule("utility", AccountCategory.EXPENSE, 0.65, is_phrase=True),  # under "Utility Deposit" (0.80)
    ClassificationRule("electricity", AccountCategory.EXPENSE, 0.70, is_phrase=True),
    ClassificationRule("insurance", AccountCategory.EXPENSE, 0.70, is_phrase=True),
    ClassificationRule("rent", AccountCategory.EXPENSE, 0.70, is_phrase=True),
    ClassificationRule("telephone", AccountCategory.EXPENSE, 0.70, is_phrase=True),
    ClassificationRule("internet", AccountCategory.EXPENSE, 0.70, is_phrase=True),
    ClassificationRule("office supplies", AccountCategory.EXPENSE, 0.85, is_phrase=True),
    ClassificationRule("supplies", AccountCategory.EXPENSE, 0.60, is_phrase=True),  # review: "Supplies" may be on hand
    ClassificationRule("repair", AccountCategory.EXPENSE, 0.70, is_phrase=True),
    ClassificationRule("maintenance", AccountCategory.EXPENSE, 0.70, is_phrase=True),
    ClassificationRule("postage", AccountCategory.EXPENSE, 0.70, is_phrase=True),
    ClassificationRule("travel", AccountCategory.EXPENSE, 0.70, is_phrase=True),
    ClassificationRule("freight", AccountCategory.EXPENSE, 0.70, is_phrase=True),
    ClassificationRule("commission", AccountCategory.EXPENSE, 0.70, is_phrase=True),
    ClassificationRule("sales commission", AccountCategory.EXPENSE, 0.95, is_phrase=True),  # over "sales"
    ClassificationRule("software", AccountCategory.EXPENSE, 0.70, is_phrase=True),
    ClassificationRule("fuel", AccountCategory.EXPENSE, 0.70, is_phrase=True),
    ClassificationRule("contract labor", AccountCategory.EXPENSE, 0.85, is_phrase=True),
    ClassificationRule("bank charge", AccountCategory.EXPENSE, 1.0, is_phrase=True),  # over "bank" (asset, 0.85)
    ClassificationRule("bank service charge", AccountCategory.EXPENSE, 1.0, is_phrase=True),
    ClassificationRule("bad debt", AccountCategory.EXPENSE, 0.95, is_phrase=True),  # over "debt" (liability, 0.75)
    # Expense names that another word would misread or leave unknown.
    ClassificationRule("income tax", AccountCategory.EXPENSE, 0.95, is_phrase=True),  # over "income" (0.55)
    ClassificationRule("credit card fee", AccountCategory.EXPENSE, 1.2, is_phrase=True),  # over "credit card"
    ClassificationRule("merchant fee", AccountCategory.EXPENSE, 0.90, is_phrase=True),
    ClassificationRule("processing fee", AccountCategory.EXPENSE, 0.90, is_phrase=True),
    ClassificationRule("accounting fee", AccountCategory.EXPENSE, 0.90, is_phrase=True),
    ClassificationRule("audit fee", AccountCategory.EXPENSE, 0.90, is_phrase=True),
    ClassificationRule("liability insurance", AccountCategory.EXPENSE, 1.2, is_phrase=True),  # over "liabilit"
    ClassificationRule("equipment rental", AccountCategory.EXPENSE, 0.90, is_phrase=True),
    ClassificationRule("vehicle rental", AccountCategory.EXPENSE, 0.90, is_phrase=True),
    ClassificationRule("charitable contribution", AccountCategory.EXPENSE, 0.90, is_phrase=True),
    ClassificationRule("depreciation", AccountCategory.EXPENSE, 0.70, is_phrase=True),
    ClassificationRule("amortization", AccountCategory.EXPENSE, 0.70, is_phrase=True),
    ClassificationRule("depletion", AccountCategory.EXPENSE, 0.70, is_phrase=True),
    ClassificationRule("impairment", AccountCategory.EXPENSE, 0.75, is_phrase=True),
    ClassificationRule("loss on disposal", AccountCategory.EXPENSE, 0.90, is_phrase=True),
    ClassificationRule("unrealized loss", AccountCategory.EXPENSE, 0.90, is_phrase=True),
    ClassificationRule("realized loss", AccountCategory.EXPENSE, 0.90, is_phrase=True),
    ClassificationRule("interest paid", AccountCategory.EXPENSE, 0.90, is_phrase=True),
    ClassificationRule("interest", AccountCategory.EXPENSE, 0.60, is_phrase=True),
    ClassificationRule("purchase", AccountCategory.EXPENSE, 0.75, is_phrase=True),  # purchases; not "purchased"
    ClassificationRule("payroll", AccountCategory.EXPENSE, 0.75, is_phrase=True),
    ClassificationRule("employee benefit", AccountCategory.EXPENSE, 0.85, is_phrase=True),
    ClassificationRule("marketing", AccountCategory.EXPENSE, 0.85, is_phrase=True),
    ClassificationRule("meal", AccountCategory.EXPENSE, 0.85, is_phrase=True),
    ClassificationRule("entertainment", AccountCategory.EXPENSE, 0.85, is_phrase=True),
    ClassificationRule("subcontractor", AccountCategory.EXPENSE, 0.85, is_phrase=True),
    ClassificationRule("subcontract", AccountCategory.EXPENSE, 0.85, is_phrase=True),
    ClassificationRule("direct labor", AccountCategory.EXPENSE, 0.90, is_phrase=True),
    ClassificationRule("labor", AccountCategory.EXPENSE, 0.75, is_phrase=True),
    ClassificationRule("general and administrative", AccountCategory.EXPENSE, 0.90, is_phrase=True),
    ClassificationRule("administrative", AccountCategory.EXPENSE, 0.75, is_phrase=True),
    ClassificationRule("research and development", AccountCategory.EXPENSE, 0.90, is_phrase=True),
    ClassificationRule("bonus", AccountCategory.EXPENSE, 0.75, is_phrase=True),
    ClassificationRule("exchange loss", AccountCategory.EXPENSE, 0.90, is_phrase=True),
    ClassificationRule("fx loss", AccountCategory.EXPENSE, 0.90, is_phrase=True),
    ClassificationRule("provision for credit loss", AccountCategory.EXPENSE, 0.90, is_phrase=True),
    ClassificationRule("provision for loan loss", AccountCategory.EXPENSE, 1.0, is_phrase=True),  # over "loan"
    ClassificationRule("guaranteed payment", AccountCategory.EXPENSE, 0.90, is_phrase=True),  # to partners
    ClassificationRule("penalties", AccountCategory.EXPENSE, 0.50, is_phrase=True),  # under "income" (0.55)
    ClassificationRule("workers comp", AccountCategory.EXPENSE, 0.85, is_phrase=True),
    ClassificationRule("workers compensation", AccountCategory.EXPENSE, 0.85, is_phrase=True),
    ClassificationRule("workers' compensation", AccountCategory.EXPENSE, 0.85, is_phrase=True),
    ClassificationRule("worker's compensation", AccountCategory.EXPENSE, 0.85, is_phrase=True),
    ClassificationRule("training", AccountCategory.EXPENSE, 0.75, is_phrase=True),
    ClassificationRule("dues", AccountCategory.EXPENSE, 0.75, is_phrase=True),
    ClassificationRule("management and general", AccountCategory.EXPENSE, 0.95, is_phrase=True),  # nonprofit
    ClassificationRule("fundraising", AccountCategory.EXPENSE, 0.85, is_phrase=True),
    # Ambiguous (AMBIGUOUS_KEYWORDS): "Consulting Fees" is revenue to a consulting firm
    # and an expense to its client. Classified an expense at review confidence; a
    # number range (4xxx) decides instead.
    ClassificationRule("fee", AccountCategory.EXPENSE, 0.55, is_phrase=True),
    ClassificationRule("expense", AccountCategory.EXPENSE, 0.50),
    ClassificationRule("cost", AccountCategory.EXPENSE, 0.45),
]


# =============================================================================
# ACCOUNT NUMBER PATTERNS (Supplementary Signal)
# Source: Standard Chart of Accounts numbering (GnuCash, academic textbooks)
# =============================================================================

# Keywords that name both an asset and a liability in practice — a
# security or utility deposit paid is an asset, a customer deposit received is a
# liability. When such a keyword is the only one an account name matches, the
# chart-of-accounts number range decides the category (at review confidence),
# and the lead sheet follows that category instead of the keyword's sheet.
AMBIGUOUS_KEYWORDS: frozenset[str] = frozenset({"deposit", "deposits", "fee", "contribution", "donation"})
# Words that name the object an account is about, not what the account is. "Vehicle Expense", "Equipment
# Loan", "Investment Income" and "Gain on Sale of Equipment" would read as assets because the object word
# (0.75-0.90) outweighs the word saying what the account is. When another category scores at least
# OBJECT_NOUN_YIELD_SCORE and more than the asset score left after removing these words, that category wins.
# "Equipment" alone, "Accumulated Depreciation - Equipment" and "Equipment at Cost" ("cost" 0.45) stay
# assets.
OBJECT_NOUNS: frozenset[str] = frozenset(
    {"equipment", "vehicle", "furniture", "building", "machinery", "property", "land", "investment", "asset"}
)
OBJECT_NOUN_YIELD_SCORE = 0.5
# Words too general to overturn an object noun on their own.
# "Capital Improvements - Building", "Purchase of Equipment" and "Equity Investments"
# are assets; "capital" (equity), "purchase" (expense) and "equity" do not say otherwise.
OBJECT_NOUN_WEAK_RIVALS: frozenset[str] = frozenset({"capital", "purchase", "equity"})
AMBIGUOUS_NUMBER_RANGE_CONFIDENCE = 0.5
# The number range never overrides the name. It classifies only an account whose name gives no usable
# signal, at a confidence that is classified but flagged for review.
NUMBER_ONLY_CONFIDENCE = 0.45
# A balance-sheet qualifier outranks an expense reading of
# the same name — "Office Supplies Payable", "Prepaid Office Supplies" and "Accrued
# Repairs and Maintenance" are a liability, an asset and a liability, however many
# expense words they also contain. Applied only when the qualifier's own rule matched.
BALANCE_SHEET_QUALIFIERS: tuple[tuple[str, AccountCategory], ...] = (
    ("payable", AccountCategory.LIABILITY),
    ("accrued", AccountCategory.LIABILITY),
    ("prepaid", AccountCategory.ASSET),
    ("receivable", AccountCategory.ASSET),
)

# Phrases that say an account is a cost of the period, whatever the cost relates to. "Amortization of
# Intangibles", "Goodwill Impairment", "Inventory Write-down", "Mortgage Interest" and "Cost of Revenue" name
# an asset, a debt or a sale after the word that says what the account is; without this rule the object word
# scores higher and the expense is reported on the balance sheet or against revenue.
_BORROWING = (
    r"(?:loans?|mortgages?|debts?|notes?|bonds?|debentures?|borrowings?|overdrafts?|lines? of credit|"
    r"credit (?:line|facility|cards?)|(?:finance |capital )?leases?|lease liabilit(?:y|ies))"
)
EXPENSE_PHRASES: tuple[tuple[str, re.Pattern[str]], ...] = tuple(
    (label, re.compile(pattern))
    for label, pattern in (
        (
            "cost of revenue",
            r"\bcosts? of (?:[\w&/,'()-]+ ){0,4}?(?:revenues?|sales|services?|goods sold|products? sold)\b",
        ),
        ("amortization", r"\bamorti[sz]ation\b"),
        ("depreciation", r"\bdepreciation\b"),
        ("depletion", r"\bdepletion\b"),
        ("impairment", r"\bimpairments?\b"),
        ("write-down", r"\bwrite[- ]?(?:downs?|offs?)\b"),
        ("interest", rf"\binterest on (?:[\w&/,'()-]+ ){{0,4}}?{_BORROWING}\b"),
        ("interest", rf"\b{_BORROWING} interest\b"),
        ("interest", rf"\binterest\s*[-\u2013\u2014:(/]\s*(?:[\w&,'-]+ ){{0,3}}?{_BORROWING}\b"),
        ("loan fee", r"\bloan fees?\b"),
        (
            "compensation",
            r"\b(?:officers?'?s?'?|executive|employee|directors?'?s?'?|(?:stock|share|equity)(?:[- ]based)?) "
            r"compensation\b",
        ),
        ("401(k) match", r"401\s?\(?k\)? (?:employer )?match"),
        ("expense", r"\bexpenses?\s*(?:[-\u2013\u2014:(/].*)?$"),
    )
)
# Words that keep such a name off the income statement, or make it income: "Accumulated Amortization",
# "Goodwill, net of amortization", "Allowance for Impairment", "Mortgage Interest Payable", "Loan Interest
# Income". With one of these the ordinary weights decide.
_NOT_A_PERIOD_COST = re.compile(
    r"\b(?:accum\w*|accrued?|payables?|receivables?|prepaid|allowances?|reserves?|deferred|unearned|unamorti[sz]ed|"
    r"capitali[sz]ed|net of|less|income|revenues?|sales|gains?|recover(?:y|ies)|reversals?|refunds?|reimburse\w*|"
    r"proceeds|suspense|clearing|deposits?|advances?|due (?:to|from)|loans? to|"
    r"non-?controlling|minority)\b|\bliabilit"
)
_INTEREST_NOT_A_COST = re.compile(
    r"\binterest[- ](?:free|only|bearing|rates?|swaps?|in)\b|\b(?:low|zero|no|non)[- ]interest"
)
_LENT = re.compile(r"\bloans? to\b|\breceivables?\b")
# Costs of obtaining debt or a deferred cost amortized to expense are expenses of the period.
_AMORTIZED_OVER_TIME = re.compile(
    r"\bamorti[sz]ation of (?:deferred|capitali[sz]ed|prepaid)\b(?!.*\b(?:revenues?|income|gains?|grants?|credits?)\b)"
)
EXPENSE_PHRASE_CONFIDENCE = 0.85


def expense_phrase(account_name: str) -> Optional[str]:
    """The phrase that makes this name a cost of the period, or None when the name's other words decide."""
    name = " ".join(account_name.lower().replace("\u2019", "'").split())
    for label, pattern in EXPENSE_PHRASES:
        found = pattern.search(name)
        if found is None:
            continue
        if label == "amortization" and _AMORTIZED_OVER_TIME.search(name) and "accum" not in name:
            return label
        if label in ("cost of revenue", "interest"):
            # The words inside the phrase itself ("Revenue", "Notes Payable") do not turn it round.
            rest = name[: found.start()] + " " + name[found.end() :]
            if label == "interest":
                if _INTEREST_NOT_A_COST.search(name) or _LENT.search(name):
                    continue
                if name[found.start() :].startswith("interest on"):
                    rest = re.sub(r"\bpayables?\b", " ", rest)
        else:
            rest = name
        if label == "write-down" and "obsolete" in name:
            continue  # "Inventory - Obsolete/Write-off" may be the stock itself
        if label in ("cost of revenue", "expense"):
            rest = re.sub(r"\b(?:sales|revenues?)\b", " ", rest)
        if not _NOT_A_PERIOD_COST.search(rest):
            return label
    return None


ACCOUNT_NUMBER_RANGES: list[tuple[str, str, AccountCategory, float]] = [
    # (start, end, category, weight)
    ("1000", "1999", AccountCategory.ASSET, 0.30),
    ("2000", "2999", AccountCategory.LIABILITY, 0.30),
    ("3000", "3999", AccountCategory.EQUITY, 0.30),
    ("4000", "4999", AccountCategory.REVENUE, 0.30),
    ("5000", "5999", AccountCategory.EXPENSE, 0.30),
    ("6000", "6999", AccountCategory.EXPENSE, 0.30),
    ("7000", "7999", AccountCategory.EXPENSE, 0.25),
    ("8000", "8999", AccountCategory.EXPENSE, 0.20),
]


# Human-readable category names for API responses
CATEGORY_DISPLAY_NAMES: dict[AccountCategory, str] = {
    AccountCategory.ASSET: "Asset",
    AccountCategory.LIABILITY: "Liability",
    AccountCategory.EQUITY: "Equity",
    AccountCategory.REVENUE: "Revenue",
    AccountCategory.EXPENSE: "Expense",
    AccountCategory.UNKNOWN: "Unknown",
}


# =============================================================================
# SUSPENSE ACCOUNT DETECTION
# =============================================================================
# Suspense accounts indicate items awaiting proper classification.
# Their existence in a trial balance is a potential control weakness.
#
# GAAP/IFRS Notes:
# - Both frameworks require proper account classification
# - Suspense accounts should be temporary and cleared regularly
# - Material suspense balances may indicate internal control deficiencies
# =============================================================================

# Keywords that indicate a suspense or clearing account
# Tuple format: (keyword, weight, is_phrase)
# Weight indicates confidence that the account is truly a suspense account
SUSPENSE_KEYWORDS: list[tuple[str, float, bool]] = [
    # Specific terms only: vague ones match standard operating accounts (e.g. "holding" matches "Holding
    # Company", "other" matches "Other Revenue", "general" matches "General Ledger"). High confidence
    # (0.90+) — definitive suspense terms
    ("suspense", 0.95, False),
    ("suspense account", 0.98, True),
    ("susp-", 0.90, False),  # Covers "SUSP-001" style codes
    ("clearing account", 0.95, True),
    ("clearing", 0.85, False),
    ("unallocated", 0.90, False),
    ("unidentified", 0.95, False),  # "????-UNIDENTIFIED"
    ("unclassified", 0.85, False),  # "Revenue - MISC (unclassified)"
    ("pending classification", 0.95, True),
    ("awaiting classification", 0.95, True),
    # Explicit "do not use" / disposition markers
    ("do not use", 0.95, True),
    ("not for use", 0.95, True),
    ("do_not_use", 0.95, True),
    ("disputed", 0.85, False),  # "A/R - DISPUTED (see note)"
    ("obsolete", 0.85, False),  # "Inventory - OBSOLETE/WRITE-OFF"
    ("write-off", 0.80, False),
    ("writeoff", 0.80, False),
    ("write off", 0.80, False),
    # Round-number housekeeping & catch-all accounts
    ("rounding adj", 0.80, False),
    ("rounding adjustment", 0.85, False),
    ("misc unclassified", 0.90, True),
    # Evaluation P2-7: QuickBooks's own holding accounts for unsorted transactions.
    ("ask my accountant", 0.95, True),
    ("uncategorized", 0.90, False),
    # Owner draws / contributions are legitimate but warrant review
    # since they often hide personal expenses or related-party items.
    ("owner draw", 0.75, False),
    ("owner contribution", 0.75, False),
    ("owner contrib", 0.75, False),
    # Medium confidence (0.70–0.89) — likely suspense terms. Match "temporary account" as a phrase to avoid
    # classifying temporary labor and staffing expenses.
    ("temporary account", 0.80, True),
    ("temporary balance", 0.80, True),
    ("temp clearing", 0.85, True),  # "Temp Clearing - DO NOT USE"
    ("hold account", 0.85, True),
    ("in transit", 0.80, True),
    ("intercompany clearing", 0.90, True),
    ("bank clearing", 0.85, True),
    ("payroll clearing", 0.85, True),
    ("cash clearing", 0.85, True),
    ("to be allocated", 0.85, True),
    ("wash account", 0.85, True),
    # Lower confidence
]

# Minimum confidence to flag as suspense account
SUSPENSE_CONFIDENCE_THRESHOLD = 0.60

# "Allowance for Obsolete Inventory" is not a suspense account, although it says
# "obsolete". In a valuation reserve these words describe what is reserved, not an
# uncleared balance, so they do not count when the name says allowance / reserve / provision.
SUSPENSE_DISPOSITION_KEYWORDS: frozenset[str] = frozenset(
    {"disputed", "obsolete", "write-off", "writeoff", "write off"}
)
VALUATION_RESERVE_MARKERS: tuple[str, ...] = ("allowance", "reserve", "provision")


# =============================================================================
# CONCENTRATION RISK DETECTION
# =============================================================================
# Concentration risk occurs when a single account represents an unusually
# large percentage of its category total, indicating:
# - Over-reliance on a single customer/vendor
# - Potential collection/payment risk
# - Audit sampling risk
#
# GAAP/IFRS Notes:
# - Both frameworks require disclosure of significant concentrations
# - US GAAP: ASC 275 (Risks and Uncertainties)
# - IFRS: IFRS 7 (Financial Instruments: Disclosures)
# =============================================================================

# Threshold for flagging concentration risk (percentage of category total)
# An account exceeding this percentage of its category total is flagged
CONCENTRATION_THRESHOLD_HIGH = 0.50  # 50% - high severity
CONCENTRATION_THRESHOLD_MEDIUM = 0.25  # 25% - medium severity

# Minimum category total to apply concentration analysis
# Avoids false positives on small categories
CONCENTRATION_MIN_CATEGORY_TOTAL = 1000.0

# Revenue/Expense-specific concentration thresholds
# Used in detect_revenue_concentration() and detect_expense_concentration()
REVENUE_CONCENTRATION_THRESHOLD = 0.30  # 30% - single account at 30% or more of total revenue
EXPENSE_CONCENTRATION_THRESHOLD = 0.40  # 40% - single account at 40% or more of total expenses

# Categories to analyze for concentration risk
# (Revenue and Receivables are most common concerns)
CONCENTRATION_CATEGORIES = [
    AccountCategory.ASSET,
    AccountCategory.LIABILITY,
    AccountCategory.REVENUE,
    AccountCategory.EXPENSE,
]


# =============================================================================
# ROUNDING ANOMALY DETECTION
# =============================================================================
# Round numbers in financial data may indicate:
# - Estimates rather than actual transactions
# - Journal entry manipulation
# - Placeholder amounts awaiting final figures
#
# GAAP/IFRS Notes:
# - Both frameworks require transactions to be recorded at actual amounts
# - Benford's Law analysis is a common fraud detection technique
# - Round numbers are not inherently wrong, but clusters warrant investigation
# =============================================================================

# Minimum amount to consider for rounding analysis
# Small amounts are often legitimately round (e.g., $50 subscription)
ROUNDING_MIN_AMOUNT = 10000.0

# Rounding patterns to detect (trailing zeros)
# Format: (divisor, name, severity)
# An amount divisible by the divisor with no remainder is flagged
ROUNDING_PATTERNS: list[tuple[float, str, str]] = [
    (100000.0, "hundred_thousand", "high"),  # $100,000, $200,000, etc.
    (50000.0, "fifty_thousand", "medium"),  # $50,000, $150,000, etc.
    (10000.0, "ten_thousand", "low"),  # $10,000, $20,000, etc.
]

# Maximum number of rounding anomalies to report (prevent noise)
ROUNDING_MAX_ANOMALIES = 20

# Accounts to exclude from rounding analysis (common legitimate round amounts). NOTE: the tiered constants
# below do most of this; the list stays for code that references it.
ROUNDING_EXCLUDE_KEYWORDS: list[str] = [
    "loan",
    "mortgage",
    "bond",
    "note payable",
    "capital stock",
    "common stock",
    "preferred stock",
    "paid-in capital",
    "credit line",
    "line of credit",
]


# =============================================================================
# ROUND-NUMBER DETECTION TIERING
# =============================================================================
# Three-tier framework replacing flat round-number flagging.
#   Tier 1 — Suppress:  accounts where round balances are standard practice
#   Tier 2 — Minor:     round balances worth noting but not escalating
#   Tier 3 — Material:  round amounts in genuinely anomalous contexts

# ── Tier 1: Suppress entirely ──────────────────────────────────────────
ROUND_NUMBER_TIER1_SUPPRESS: list[str] = [
    # Fixed assets
    "land",
    "building",
    "machinery",
    "equipment",
    "vehicle",
    "fleet",
    "furniture",
    "leasehold improvement",
    "construction in progress",
    "capital lease asset",
    "right-of-use asset",
    # Long-term debt (principal amounts are set contractually)
    "long-term debt",
    "long term debt",
    "term loan",
    "loan",
    # Current portion of long-term obligations (amortization schedule amounts)
    "current portion",
    "mortgage",
    "bond payable",
    "note payable",
    "debenture",
    "line of credit",
    "revolving credit",
    # Equity
    "common stock",
    "preferred stock",
    "additional paid-in capital",
    "paid-in capital",
    "retained earnings",
    "partners capital",
    "members equity",
    # Intangibles acquired at round amounts
    "goodwill",
    # Standard payroll round amounts
    "salary",
    "salaries",
    "wages",
    "payroll",
    "base salary",
    "annual salary",
    # Depreciation — round amounts are calculation artifacts
    "depreciation",
    "amortization",
    "accumulated depreciation",
    # Subordinated / senior debt
    "subordinated debt",
    "senior notes",
]

ROUND_NUMBER_TIER1_SUBTYPE_SUPPRESS: set[str] = {
    "non-current asset",
    "equity",
}

# Carve-outs: do NOT suppress even if keyword matches Tier 1
ROUND_NUMBER_TIER1_CARVEOUTS: list[str] = [
    "note payable — shareholder",
    "note payable — officer",
    "note payable — director",
    "note payable — related",
    "note payable - shareholder",
    "note payable - officer",
    "note payable - director",
    "note payable - related",
    # Related-party loan variants (align with RELATED_PARTY_KEYWORDS)
    "shareholder loan",
    "officer loan",
    "employee loan",
    "director loan",
    "related party loan",
]

# ── Tier 2 Informational: transactional accounts where round balances
# are expected in practice — surfaced for awareness only
ROUND_NUMBER_TIER2_INFORMATIONAL: list[str] = [
    # Narrowed "cash" to specific variants to avoid
    # matching cash clearing (suspense) or cash — intercompany (related party)
    "cash and cash equivalents",
    "operating cash",
    "petty cash",
    "cash on hand",
    "cash in bank",
    "accounts receivable — trade",
    "accounts receivable - trade",
    "accounts payable — trade",
    "accounts payable - trade",
    "rent",
    "rental",
    "utilities",
    "telephone",
    "internet",
    "bank charges",
    "bank fees",
    "standard insurance",  # but NOT D&O, NOT specialty coverage
    "recurring fee",
]

# ── Tier 2: Minor observation only ────────────────────────────────────
ROUND_NUMBER_TIER2_MINOR: list[str] = [
    # Accrued liabilities — often estimated in round amounts
    "accrued",
    "accrual",
    # Reserves — management estimates
    "reserve",
    "allowance",
    # Standard compensation and benefits
    "bonus",
    "commission",
    "incentive compensation",
    "profit sharing",
    "health insurance",
    "employee benefit",
    "payroll tax",
    # Lease expense — contractually round (rent moved to informational tier)
    "lease expense",
    # Standard recurring professional fees
    "audit fee",
    "accounting fee",
    "legal retainer",
    # Environmental and remediation — often management estimates
    "environmental",
    "remediation",
    # Post-retirement and pension obligations
    "pension",
    "post-retirement",
    "retirement benefit",
    "defined benefit",
    # Finance lease obligations — set contractually
    "finance lease obligation",
    "capital lease obligation",
    # Warranty reserves
    "warranty",
    # Standard insurance premiums
    "insurance",
    # Restructuring charges — management estimates
    "restructuring",
    # Asset retirement — decommissioning estimates
    "asset retirement",
    # Workers compensation reserves
    "workers compensation",
]

# ── Tier 3: Material finding triggers ─────────────────────────────────
# Miscellaneous / catch-all account keywords
ROUND_NUMBER_TIER3_MISC: list[str] = [
    "miscellaneous",
    "misc",
    "catch-all",
    "sundry",
    "unclassified",
    "other expense",
    "other income",
]

# COGS subtype strings (lowercase) for Tier 3 COGS detection
ROUND_NUMBER_COGS_SUBTYPES: set[str] = {
    "cost of goods sold",
    "cost of revenue",
    "cogs",
}

# Contra-revenue keywords: round balances are Tier 2, not Tier 3
ROUND_NUMBER_CONTRA_REVENUE: list[str] = [
    "sales discount",
    "sales return",
    "discounts and allowance",
    "returns and allowance",
]


# A round balance above this share of the trial balance total is material whatever its account.
ROUND_NUMBER_TB_SHARE = 0.10


def classify_round_number_tier(
    account_name: str,
    account_type: AccountCategory,
    subtype: str | None,
    balance: float,
    tb_total: float,
    materiality_threshold: float,
) -> str | None:
    """Classify a round-balance account into Tier 1/2/3 + Informational.

    Three-tier framework.
    Informational tier for transactional accounts.

    Returns:
        None            — Tier 1, suppress entirely (no finding generated)
        "informational" — Tier 2 Informational, awareness only (+1 risk)
        "minor"         — Tier 2, generate Minor Observation (+2 risk)
        "material"      — Tier 3, generate Material finding (+8 risk)
    """
    lower = account_name.lower()
    sub_lower = (subtype or "").lower().strip()

    # ── Step 2: Tier 1 suppress (with carve-out override) ─────────────
    # Checked before contra accounts so that Non-Current Assets
    # (including accumulated depreciation) are fully suppressed.
    has_carveout = any_word_in(account_name, ROUND_NUMBER_TIER1_CARVEOUTS)

    if not has_carveout:
        # Suppress by subtype
        if sub_lower in ROUND_NUMBER_TIER1_SUBTYPE_SUPPRESS:
            return None
        # Suppress by keyword
        if any_word_in(account_name, ROUND_NUMBER_TIER1_SUPPRESS):
            return None

    # ── Step 3: Contra accounts → at most "minor" ─────────────────────
    if is_contra_account(account_name, account_type):
        return "minor"

    # ── Step 5: Tier 3 triggers ───────────────────────────────────────
    # 5b. Miscellaneous / catch-all account names
    if any_word_in(account_name, ROUND_NUMBER_TIER3_MISC):
        return "material"

    # 5c. Revenue accounts (not contra-revenue)
    if account_type == AccountCategory.REVENUE:
        is_contra_rev = any_word_in(account_name, ROUND_NUMBER_CONTRA_REVENUE)
        if is_contra_rev:
            return "minor"
        return "material"

    # 5d. COGS above materiality (not depreciation/amortization)
    if sub_lower in ROUND_NUMBER_COGS_SUBTYPES:
        is_depr_amort = "depreciation" in lower or "amortization" in lower
        if is_depr_amort:
            return None  # Tier 1 suppress
        if materiality_threshold > 0 and balance >= materiality_threshold:
            return "material"
        if materiality_threshold == 0:
            return "material"
        return "minor"  # COGS below materiality → minor

    # ── Step 5e: Tier 2 Informational ─
    # Transactional accounts where round balances are common in practice.
    # Must fire BEFORE the 10%-of-TB escalation so explicitly listed
    # informational accounts are not promoted to "material" by the general rule.
    if any_word_in(account_name, ROUND_NUMBER_TIER2_INFORMATIONAL):
        return "informational"

    # 5f. Balance > 10% of TB total (general-purpose escalation)
    if tb_total > 0 and balance > Decimal(str(tb_total)) * Decimal(str(ROUND_NUMBER_TB_SHARE)):
        return "material"

    # ── Step 6: Tier 2 keyword list ───────────────────────────────────
    if any_word_in(account_name, ROUND_NUMBER_TIER2_MINOR):
        return "minor"

    # ── Step 7: Default → material (preserve current behavior) ────────
    return "material"


# =============================================================================
# RELATED PARTY DETECTION
# =============================================================================
# Keywords indicating related party activity requiring ASC 850 disclosure.
# Tuple format: (keyword, weight, is_phrase)

RELATED_PARTY_KEYWORDS: list[tuple[str, float, bool]] = [
    # Require explicit relationship language. Bare "officer", "director", "shareholder" would match
    # insurance and fees.
    ("related party", 0.95, True),
    ("related-party", 0.95, True),
    ("intercompany", 0.90, False),
    ("inter-company", 0.90, True),
    ("affiliate", 0.85, False),
    ("affiliated", 0.85, False),
    ("due to officer", 0.95, True),
    ("due from officer", 0.95, True),
    ("due to shareholder", 0.95, True),
    ("due from shareholder", 0.95, True),
    ("due to director", 0.95, True),
    ("due from director", 0.95, True),
    ("shareholder loan", 0.95, True),
    ("officer loan", 0.95, True),
    ("note receivable — officer", 0.95, True),
    ("note receivable — shareholder", 0.95, True),
    ("note receivable — director", 0.95, True),
    ("note payable — officer", 0.95, True),
    ("note payable — shareholder", 0.95, True),
    ("note payable — director", 0.95, True),
    ("due to parent", 0.90, True),
    ("due from parent", 0.90, True),
    ("due to subsidiary", 0.90, True),
    ("due from subsidiary", 0.90, True),
    ("employee loan", 0.90, True),
    ("ic receivable", 0.85, True),
    ("ic payable", 0.85, True),
    ("management fee", 0.90, True),
]

# Accounts matching these keywords are excluded from related party detection
# even if they match a related party keyword (e.g. "Directors and Officers Insurance").
RELATED_PARTY_EXCLUSION_KEYWORDS: list[str] = [
    "insurance",
    "d&o insurance",
    "board of directors fees",
    "board fees",
]


# =============================================================================
# INTERCOMPANY DETECTION
# =============================================================================
# Keywords indicating intercompany accounts for elimination gap analysis.
# Tuple format: (keyword, weight, is_phrase)

INTERCOMPANY_KEYWORDS: list[tuple[str, float, bool]] = [
    ("intercompany", 0.90, False),
    ("ic receivable", 0.85, True),
    ("ic payable", 0.85, True),
    ("due to", 0.80, True),
    ("due from", 0.80, True),
    ("affiliate", 0.85, False),
]


# =============================================================================
# EQUITY SIGNAL DETECTION
# =============================================================================
# Keywords for identifying equity components relevant to going concern
# and solvency analysis (ASC 205-40).
# Tuple format: (keyword, weight, is_phrase)

EQUITY_RETAINED_EARNINGS_KEYWORDS: list[tuple[str, float, bool]] = [
    ("retained earnings", 0.95, True),
    ("accumulated deficit", 0.95, True),
]

EQUITY_DIVIDEND_KEYWORDS: list[tuple[str, float, bool]] = [
    ("dividend", 0.90, False),
]

EQUITY_TREASURY_KEYWORDS: list[tuple[str, float, bool]] = [
    ("treasury", 0.85, False),
]


# =============================================================================
# CONTRA ACCOUNT RECOGNITION
# =============================================================================
# Contra accounts carry balances opposite their parent category's normal
# balance direction.  A contra-asset (e.g. Accumulated Depreciation) is
# expected to carry a credit balance; flagging it as "abnormal" is a false
# positive.  These keyword lists are used by `is_contra_account()` to
# invert the expected normal balance before the abnormal balance check.

CONTRA_ASSET_KEYWORDS: list[str] = [
    "accumulated depreciation",
    "accumulated amortization",
    "allowance for",
    "allowance — ",
    "allowance - ",
    "reserve — ",
    "reserve - ",
    "obsolescence reserve",
    # "Inventory Reserve for Obsolescence" (credit) is a contra asset, not a natural-balance violation or a
    # credit-balance risk factor.
    "reserve for",
    "inventory reserve",
    "provision for",  # IFRS wording: "Provision for doubtful debts"
    "accumulated impairment",
    "accumulated depletion",
    "valuation allowance",
    "contra asset",
    "contra-asset",
    "less accumulated",
]

CONTRA_REVENUE_KEYWORDS: list[str] = [
    "sales discount",
    "sales return",
    "discounts and allowance",
    "returns and allowance",
    "contra revenue",
    "contra-revenue",
    "revenue discount",
    "trade discount",
]

CONTRA_EQUITY_KEYWORDS: list[str] = [
    # Owner draws and withdrawals carry a debit balance.
    "owner's draw",
    "owners draw",
    "owner draw",
    "partner draw",
    "member draw",
    "withdrawal",
    "treasury stock",
    "dividends declared",
    # Evaluation P2-6: dividends and distributions (member / shareholder / owner) are debit-balance
    # equity; flagged "should be Credit" at high severity. Only an equity-classified account is
    # checked, so Dividends Payable (liability) and Dividend Income (revenue) are unaffected.
    "dividend",
    "distribution",
    "contra equity",
    "contra-equity",
    "stock subscription receivable",
    "drawing",
    # AOCI accounts carry debit balances (contra to equity)
    "accumulated other comprehensive",
    "other comprehensive income",
    "other comprehensive loss",
    "aoci",
    "oci loss",
    # Accumulated deficit is a debit-balance equity account
    "accumulated deficit",
]

# Purchase discounts and returns reduce cost of goods sold (credit balance).
CONTRA_EXPENSE_KEYWORDS: list[str] = [
    "purchase discount",
    "purchases discount",
    "purchase return",
    "purchases return",
    "purchase allowance",
    "purchases allowance",
]

CONTRA_LIABILITY_KEYWORDS: list[str] = [
    "discount on bonds payable",
    "discount on notes payable",
    "bond discount",
    "debt issuance cost",
    "debt issuance costs",
    "loan origination cost",
    "loan origination costs",
    "contra liability",
    "contra-liability",
]


def is_contra_account(account_name: str, account_type: AccountCategory) -> bool:
    """Return True if the account is a contra account for its parent category.

    Contra accounts carry the opposite of their parent category's normal
    balance.  Recognised patterns:
    - Contra-asset     (credit balance expected): accumulated depreciation, allowances, reserves
    - Contra-liability (debit balance expected): bond discounts, debt issuance costs
    - Contra-revenue   (debit balance expected): sales discounts, returns
    - Contra-equity    (debit balance expected): treasury stock, dividends declared
    """
    lower = account_name.lower()

    if account_type == AccountCategory.ASSET:
        return any(kw in lower for kw in CONTRA_ASSET_KEYWORDS)
    if account_type == AccountCategory.LIABILITY:
        return any(kw in lower for kw in CONTRA_LIABILITY_KEYWORDS)
    if account_type == AccountCategory.REVENUE:
        return any(kw in lower for kw in CONTRA_REVENUE_KEYWORDS)
    if account_type == AccountCategory.EQUITY:
        return any(kw in lower for kw in CONTRA_EQUITY_KEYWORDS)
    if account_type == AccountCategory.EXPENSE:
        return any(kw in lower for kw in CONTRA_EXPENSE_KEYWORDS)
    return False
