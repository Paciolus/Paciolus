"""
1099 Vendor Threshold Review Engine.

Aggregates AP payments by vendor across a tax year, applies the common
1099 reporting thresholds (1099-NEC, 1099-MISC, 1099-INT), and produces
a candidate listing ready for IRS filing. Also emits a data-quality
report flagging vendors that are missing TINs, addresses, or have
inconsistent records.

Zero-storage: form-input only. The engine is deliberately conservative —
it flags candidates for practitioner review rather than asserting a
filing obligation. 1099 rules are IRS-defined and outside platform
judgment.

Reporting thresholds are keyed by tax year; see
``THRESHOLDS_BY_TABLE_YEAR`` and ``thresholds_for_year()``:
  * Tax years through 2025: 1099-NEC $600; 1099-MISC boxes 1/3/6/10 $600,
    box 2 (royalties) $10.
  * Tax year 2026: 1099-NEC and 1099-MISC boxes 1/3/6 $2,000 (One Big
    Beautiful Bill Act, 2025, for payments made after December 31, 2025);
    royalties stay $10; box 10 attorney gross proceeds stays
    $600 (IRS Instructions for Forms 1099-MISC and 1099-NEC).
  * Tax year 2027: the same boxes at $2,100, the first inflation adjustment
    (Rev. Proc. 2026-35); the others are unchanged.
  * 1099-INT: interest a business pays in the course of its trade follows the
    general threshold ($600, $2,000, $2,100). Interest paid by a bank, broker,
    insurer or similar payer, or on publicly offered or registered debt, is
    reportable from $10. The run states which payer it is (``InterestPayer``).
  * Later years: the inflation-indexed figure is not tabulated; the latest
    figures are applied with a notice (an indexed threshold can only be equal
    or higher, so applying them cannot miss a required filing).
  * The result carries the thresholds applied and their basis, and lists
    payees at or above $600 but below the year's threshold separately.
  * Corporations are generally exempt, except for medical/legal payments
  * Credit-card / third-party network payments are reportable by the
    payment processor on 1099-K, not by the payer — we exclude those.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field, replace
from decimal import ROUND_HALF_UP, Decimal
from enum import Enum
from typing import Any

from shared.methodology_record import MethodologyRecord, build_methodology_record, ran
from shared.parsing_helpers import parse_date
from shared.plurals import counted, pick
from tax_tables import TABLES as TAX_TABLES
from tax_tables import ThresholdFigure
from tax_tables._schema import TRADE_OR_BUSINESS

CENT = Decimal("0.01")
ZERO = Decimal("0")


class FormType(str, Enum):
    NEC = "1099-NEC"
    MISC = "1099-MISC"
    INT = "1099-INT"


class PaymentCategory(str, Enum):
    NONEMPLOYEE_COMP = "nonemployee_comp"  # → 1099-NEC box 1
    RENTS = "rents"  # → 1099-MISC box 1
    ROYALTIES = "royalties"  # → 1099-MISC box 2
    MEDICAL = "medical"  # → 1099-MISC box 6
    LEGAL = "legal"  # Gross proceeds paid to an attorney → 1099-MISC box 10
    # Fees paid to an attorney for legal services are nonemployee compensation (1099-NEC box 1), reportable
    # even when the firm is a corporation. "legal" is MISC box 10, which is for gross proceeds, and
    # "nonemployee_comp" excludes corporate law firms.
    ATTORNEY_FEES = "attorney_fees"  # → 1099-NEC box 1
    INTEREST = "interest"  # → 1099-INT box 1
    OTHER = "other"


class InterestPayer(str, Enum):
    """Who pays the interest: it decides the 1099-INT threshold."""

    TRADE_OR_BUSINESS = "trade_or_business"  # IRC §6041: the general threshold of the year
    BANK_OR_SIMILAR = "bank_or_similar"  # IRC §6049: $10


INTEREST_PAYER_LABELS: dict[InterestPayer, str] = {
    InterestPayer.TRADE_OR_BUSINESS: "a business paying interest in the course of its trade",
    InterestPayer.BANK_OR_SIMILAR: (
        "a bank, broker, insurer or similar payer, or an issuer of publicly offered or registered debt"
    ),
}


class EntityType(str, Enum):
    INDIVIDUAL = "individual"
    PARTNERSHIP = "partnership"
    LLC = "llc"
    CORPORATION = "corporation"
    S_CORPORATION = "s_corporation"
    GOVERNMENT = "government"
    TAX_EXEMPT = "tax_exempt"
    UNKNOWN = "unknown"


class PaymentMethod(str, Enum):
    CHECK = "check"
    ACH = "ach"
    WIRE = "wire"
    CASH = "cash"
    CREDIT_CARD = "credit_card"
    PAYPAL = "paypal"
    UNKNOWN = "unknown"


# Payment methods excluded from payer reporting (reported by processor on 1099-K).
PROCESSOR_REPORTED_METHODS: frozenset[PaymentMethod] = frozenset({PaymentMethod.CREDIT_CARD, PaymentMethod.PAYPAL})

# Corporation-exempt categories — payments to corporations generally do
# not require 1099 filing except in these two categories.
NON_EXEMPT_CORPORATION_CATEGORIES: frozenset[PaymentCategory] = frozenset(
    {PaymentCategory.MEDICAL, PaymentCategory.LEGAL, PaymentCategory.ATTORNEY_FEES}
)


CATEGORY_TO_FORM_BOX: dict[PaymentCategory, tuple[FormType, int]] = {
    PaymentCategory.NONEMPLOYEE_COMP: (FormType.NEC, 1),
    PaymentCategory.ATTORNEY_FEES: (FormType.NEC, 1),
    PaymentCategory.RENTS: (FormType.MISC, 1),
    PaymentCategory.ROYALTIES: (FormType.MISC, 2),
    PaymentCategory.MEDICAL: (FormType.MISC, 6),
    PaymentCategory.LEGAL: (FormType.MISC, 10),
    PaymentCategory.INTEREST: (FormType.INT, 1),
    # "other income" is 1099-MISC box 3.
    PaymentCategory.OTHER: (FormType.MISC, 3),
}

# Filing thresholds in dollars for tax years through 2025. Each form type
# aggregates per-vendor dollars across all boxes within that form type.
# Kept as the pre-2026 figures; the engine resolves the run's
# thresholds through ``thresholds_for_year()``.
FORM_THRESHOLDS: dict[FormType, Decimal] = {
    FormType.NEC: Decimal("600"),
    FormType.MISC: Decimal("600"),
    FormType.INT: Decimal("600"),
}

# 1099-MISC thresholds apply per box, not to the form's
# combined total — rents $400 plus medical $300 is not a $700 filing, and a
# $450 royalty *is* one, because royalties (box 2) report at $10. A MISC is
# due when any box reaches its own threshold.
MISC_BOX_THRESHOLDS: dict[int, Decimal] = {
    1: Decimal("600"),  # rents
    2: Decimal("10"),  # royalties
    3: Decimal("600"),  # other income
    6: Decimal("600"),  # medical and health care payments
    10: Decimal("600"),  # gross proceeds paid to an attorney
}

# The pre-2026 general threshold. A payee at or above it but below the run
# year's threshold is listed for review rather than silently dropped.
LEGACY_GENERAL_THRESHOLD = Decimal("600")


# =============================================================================
# Thresholds keyed by tax year
# =============================================================================
#
# For payments made after December 31, 2025 the One Big Beautiful Bill Act (2025) sets the 1099-NEC and
# 1099-MISC reporting threshold at $2,000 (it was $600), indexed for inflation from 2027; the IRS
# instructions confirm the figure. Interest a business pays in the course of its trade follows it (IRC
# §6041(a)). Royalties ($10, IRC §6050N) and interest under IRC §6049 ($10) are not affected. Attorney gross proceeds (1099-MISC box 10, IRC §6045(f)) stay at $600: the IRS Instructions for
# Forms 1099-MISC and 1099-NEC list them under "At least $600".
#
# The thresholds, with their citations, source URLs and the sentences they were read from, live in one file
# per tax year in ``backend/tax_tables`` (``ty2025.py`` also serves every earlier year). Each year needs a
# practitioner sign-off; the routes refuse an unsigned year after 2026-12-15 and refuse a year after the
# latest table (``tax_figures_status.enforce_tax_year_signed_off``). This engine applies the latest table to
# a later year with a notice, for direct callers.
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class ThresholdItem:
    """One reporting threshold with the authority it restates."""

    form_type: FormType
    box: int
    description: str
    amount: Decimal
    basis: str
    needs_confirmation: bool = False
    # The one kind of payer the threshold holds for; None when it holds for every payer.
    interest_payer: InterestPayer | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "form_type": self.form_type.value,
            "box": self.box,
            "description": self.description,
            "amount": str(self.amount.quantize(CENT)),
            "basis": self.basis,
            "needs_confirmation": self.needs_confirmation,
        }


def _interest_payer(figure: ThresholdFigure) -> InterestPayer | None:
    if figure.form != FormType.INT.value:
        return None
    return InterestPayer.TRADE_OR_BUSINESS if figure.payer == TRADE_OR_BUSINESS else InterestPayer.BANK_OR_SIMILAR


def _items_from_table(figures: tuple[ThresholdFigure, ...]) -> tuple[ThresholdItem, ...]:
    """Build one year's thresholds from its table (``backend/tax_tables``)."""
    return tuple(
        ThresholdItem(
            FormType(f.form),
            f.box,
            f.description,
            f.amount.value,
            f.amount.citation,
            needs_confirmation=f.needs_confirmation,
            interest_payer=_interest_payer(f),
        )
        for f in figures
    )


# Keyed by table year. A tax year uses the latest table year not after it.
# The figures live in one file per tax year (``backend/tax_tables``).
THRESHOLDS_BY_TABLE_YEAR: dict[int, tuple[ThresholdItem, ...]] = {
    year: _items_from_table(table.form_1099) for year, table in TAX_TABLES.items() if table.form_1099 is not None
}
LATEST_TABULATED_YEAR = max(THRESHOLDS_BY_TABLE_YEAR)


@dataclass(frozen=True)
class ThresholdSchedule:
    """The thresholds applied to one run, with their provenance."""

    tax_year: int
    table_year: int
    items: tuple[ThresholdItem, ...]
    notices: tuple[str, ...]
    interest_payer: InterestPayer = InterestPayer.TRADE_OR_BUSINESS

    def box_threshold(self, form_type: FormType, box: int) -> Decimal:
        for item in self.items:
            if item.form_type == form_type and item.box == box:
                return item.amount
        # Unmapped MISC box: the general (other income) figure.
        return self.form_threshold(FormType.MISC)

    def form_threshold(self, form_type: FormType) -> Decimal:
        """Threshold for NEC / INT, or the general 1099-MISC figure (box 3)."""
        box = 3 if form_type == FormType.MISC else 1
        for item in self.items:
            if item.form_type == form_type and item.box == box:
                return item.amount
        raise KeyError(f"no threshold tabulated for {form_type.value} box {box}")

    def confirm_against(self) -> str:
        return f"Confirm against the IRS Instructions for Forms 1099-MISC, 1099-NEC and 1099-INT for {self.tax_year}."

    def to_dict(self) -> dict[str, Any]:
        return {
            "tax_year": self.tax_year,
            "figures_from_tax_year": self.table_year,
            "items": [i.to_dict() for i in self.items],
            "confirm_against": self.confirm_against(),
        }


def thresholds_for_year(
    tax_year: int, interest_payer: InterestPayer = InterestPayer.TRADE_OR_BUSINESS
) -> ThresholdSchedule:
    """Resolve the reporting thresholds for ``tax_year`` and the kind of payer of any interest.

    Years up to 2025 use the 2025 table (the $600 rules applied for decades).
    Years after the latest table use the latest table with a notice: an
    inflation-indexed threshold can only equal or exceed that figure, so
    applying it cannot miss a required filing.
    """
    eligible = [y for y in THRESHOLDS_BY_TABLE_YEAR if y <= tax_year]
    table_year = max(eligible) if eligible else min(THRESHOLDS_BY_TABLE_YEAR)
    notices: list[str] = []
    if tax_year == 2026:
        notices.append(
            "For payments made after December 31, 2025, the 1099-NEC and 1099-MISC (rents, other income, "
            "medical) reporting threshold is $2,000 under the One Big Beautiful Bill Act (2025), per the IRS "
            "Instructions for Forms 1099-MISC and 1099-NEC. Royalties remain $10, and attorney "
            "gross proceeds (1099-MISC box 10) remain $600."
        )
    if table_year >= 2027 and tax_year == table_year:
        general = THRESHOLDS_BY_TABLE_YEAR[table_year][0].amount
        notices.append(
            f"For payments made in {tax_year}, the 1099-NEC and 1099-MISC (rents, other income, medical) reporting "
            f"threshold is ${general:,.0f}: the $2,000 set by the One Big Beautiful Bill Act (2025), adjusted for "
            "inflation. Royalties remain $10, and attorney gross proceeds (1099-MISC box 10) remain $600."
        )
    if tax_year > LATEST_TABULATED_YEAR:
        notices.append(
            f"The inflation-adjusted 1099-NEC / 1099-MISC threshold for {tax_year} is not in Paciolus. "
            f"The {LATEST_TABULATED_YEAR} figures are applied "
            f"(${THRESHOLDS_BY_TABLE_YEAR[LATEST_TABULATED_YEAR][0].amount:,.0f} for 1099-NEC and 1099-MISC boxes 1, 3 "
            "and 6). An indexed threshold can only be equal or higher, so no required filing is missed, but "
            f"some candidates may fall below the actual {tax_year} threshold. Confirm the {tax_year} figure "
            f"against the IRS Instructions for Forms 1099-MISC and 1099-NEC for {tax_year}."
        )
    return ThresholdSchedule(
        tax_year=tax_year,
        table_year=table_year,
        items=tuple(
            item for item in THRESHOLDS_BY_TABLE_YEAR[table_year] if item.interest_payer in (None, interest_payer)
        ),
        notices=tuple(notices),
        interest_payer=interest_payer,
    )


def _interest_notice(schedule: ThresholdSchedule) -> str:
    other = next(p for p in InterestPayer if p != schedule.interest_payer)
    other_amount = thresholds_for_year(schedule.tax_year, other).form_threshold(FormType.INT)
    return (
        f"Interest is measured against ${schedule.form_threshold(FormType.INT):,.0f}, the 1099-INT threshold for "
        f"{INTEREST_PAYER_LABELS[schedule.interest_payer]}. For {INTEREST_PAYER_LABELS[other]}, it is "
        f"${other_amount:,.0f}."
    )


@dataclass(frozen=True)
class Form1099Settings:
    """What one run applied, for its methodology record. ``None``: no run."""

    tax_year: int | None = None
    table_year: int | None = None
    nec_1: Decimal | None = None
    misc_1: Decimal | None = None
    misc_2: Decimal | None = None
    misc_3: Decimal | None = None
    misc_6: Decimal | None = None
    misc_10: Decimal | None = None
    int_1: Decimal | None = None
    interest_payer: str | None = None


THRESHOLD_FIELDS: dict[str, tuple[FormType, int]] = {
    "nec_1": (FormType.NEC, 1),
    "misc_1": (FormType.MISC, 1),
    "misc_2": (FormType.MISC, 2),
    "misc_3": (FormType.MISC, 3),
    "misc_6": (FormType.MISC, 6),
    "misc_10": (FormType.MISC, 10),
    "int_1": (FormType.INT, 1),
}

# The steps of every run, in the order the record lists them.
NEC_STEP, MISC_STEP, INT_STEP, DATA_QUALITY_STEP = "form_1099_nec", "form_1099_misc", "form_1099_int", "data_quality"


def applied_settings(schedule: ThresholdSchedule) -> Form1099Settings:
    amounts = {name: schedule.box_threshold(form, box) for name, (form, box) in THRESHOLD_FIELDS.items()}
    return Form1099Settings(
        tax_year=schedule.tax_year,
        table_year=schedule.table_year,
        interest_payer=INTEREST_PAYER_LABELS[schedule.interest_payer],
        **amounts,
    )


def _methodology(schedule: ThresholdSchedule) -> MethodologyRecord:
    from shared.methodology_specs import SPECS  # the specs read the engine's constants

    steps = ran(NEC_STEP, MISC_STEP, INT_STEP, DATA_QUALITY_STEP)
    return build_methodology_record(SPECS["form_1099"], applied_settings(schedule), steps)


class Form1099InputError(ValueError):
    """Raised for invalid 1099 threshold review inputs."""


# =============================================================================
# Input dataclasses
# =============================================================================


@dataclass
class VendorRecord:
    vendor_id: str
    vendor_name: str
    tin: str | None = None  # EIN or SSN, unformatted or formatted
    entity_type: EntityType = EntityType.UNKNOWN
    address_line_1: str | None = None
    city: str | None = None
    state: str | None = None
    postal_code: str | None = None


@dataclass
class VendorPayment:
    vendor_id: str
    amount: Decimal
    payment_category: PaymentCategory = PaymentCategory.NONEMPLOYEE_COMP
    payment_method: PaymentMethod = PaymentMethod.CHECK
    payment_date: str | None = None
    invoice_number: str | None = None

    def __post_init__(self) -> None:
        if isinstance(self.amount, (int, float)):
            self.amount = Decimal(str(self.amount))


@dataclass
class Form1099Config:
    tax_year: int
    vendors: list[VendorRecord]
    payments: list[VendorPayment]
    interest_payer: InterestPayer = InterestPayer.TRADE_OR_BUSINESS


# =============================================================================
# Output dataclasses
# =============================================================================


@dataclass
class VendorBoxAmount:
    category: str
    form_type: str
    box: int
    amount: Decimal

    def to_dict(self) -> dict[str, Any]:
        return {
            "category": self.category,
            "form_type": self.form_type,
            "box": self.box,
            "amount": str(self.amount),
        }


@dataclass
class VendorDataQuality:
    vendor_id: str
    vendor_name: str
    missing_tin: bool
    invalid_tin_format: bool
    missing_address: bool
    unknown_entity_type: bool
    notes: list[str] = field(default_factory=list)

    @property
    def has_issue(self) -> bool:
        return self.missing_tin or self.invalid_tin_format or self.missing_address or self.unknown_entity_type

    def to_dict(self) -> dict[str, Any]:
        return {
            "vendor_id": self.vendor_id,
            "vendor_name": self.vendor_name,
            "missing_tin": self.missing_tin,
            "invalid_tin_format": self.invalid_tin_format,
            "missing_address": self.missing_address,
            "unknown_entity_type": self.unknown_entity_type,
            "has_issue": self.has_issue,
            "notes": list(self.notes),
        }


@dataclass
class Form1099Candidate:
    vendor_id: str
    vendor_name: str
    form_type: str
    total_reportable: Decimal
    box_amounts: list[VendorBoxAmount]
    payment_count: int
    excluded_amount: Decimal  # Processor-reported or below-threshold dollars
    flagged_for_review: bool
    review_reasons: list[str]

    def to_dict(self) -> dict[str, Any]:
        return {
            "vendor_id": self.vendor_id,
            "vendor_name": self.vendor_name,
            "form_type": self.form_type,
            "total_reportable": str(self.total_reportable),
            "box_amounts": [b.to_dict() for b in self.box_amounts],
            "payment_count": self.payment_count,
            "excluded_amount": str(self.excluded_amount),
            "flagged_for_review": self.flagged_for_review,
            "review_reasons": list(self.review_reasons),
        }


@dataclass
class W9CollectionRow:
    """A vendor that needs a W-9 on file before filing."""

    vendor_id: str
    vendor_name: str
    reason: str  # e.g. "missing TIN", "invalid TIN format"

    def to_dict(self) -> dict[str, Any]:
        return {
            "vendor_id": self.vendor_id,
            "vendor_name": self.vendor_name,
            "reason": self.reason,
        }


@dataclass
class BelowThresholdPayee:
    """A payee at or above $600 but below the year's threshold.

    Not a filing candidate. Listed so that a change in the threshold (2026:
    $600 to $2,000) never removes a payee from view silently.
    """

    vendor_id: str
    vendor_name: str
    form_type: str
    total: Decimal
    box_amounts: list[VendorBoxAmount]
    reason: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "vendor_id": self.vendor_id,
            "vendor_name": self.vendor_name,
            "form_type": self.form_type,
            "total": str(self.total),
            "box_amounts": [b.to_dict() for b in self.box_amounts],
            "reason": self.reason,
        }


@dataclass
class Form1099Result:
    tax_year: int
    candidates: list[Form1099Candidate]
    data_quality: list[VendorDataQuality]
    w9_collection_list: list[W9CollectionRow]
    summary: dict[str, Any]
    # Transparency about the thresholds applied.
    thresholds: ThresholdSchedule | None = None
    below_threshold_payees: list[BelowThresholdPayee] = field(default_factory=list)
    methodology: MethodologyRecord | None = None  # What this run applied

    date_notices: list[str] = field(default_factory=list)  # Payment dates that could not be read

    @property
    def notices(self) -> list[str]:
        return [*(self.thresholds.notices if self.thresholds else []), *self.date_notices]

    def to_dict(self) -> dict[str, Any]:
        return {
            **({"methodology": self.methodology.to_dict()} if self.methodology is not None else {}),
            "tax_year": self.tax_year,
            "candidates": [c.to_dict() for c in self.candidates],
            "data_quality": [dq.to_dict() for dq in self.data_quality],
            "w9_collection_list": [w.to_dict() for w in self.w9_collection_list],
            "summary": self.summary,
            "thresholds": self.thresholds.to_dict() if self.thresholds else None,
            "notices": self.notices,
            "below_threshold_payees": [b.to_dict() for b in self.below_threshold_payees],
        }


# =============================================================================
# Helpers
# =============================================================================


def _quantise(value: Decimal) -> Decimal:
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


def _digits(value: str | None) -> str:
    if not value:
        return ""
    return "".join(ch for ch in value if ch.isdigit())


TIN_DIGITS = 9  # an EIN or an SSN


def _is_valid_tin_format(tin: str | None) -> bool:
    """EIN (9 digits, XX-XXXXXXX) or SSN (9 digits, XXX-XX-XXXX)."""
    digits = _digits(tin)
    return len(digits) == TIN_DIGITS


def _resolve_form_type(category: PaymentCategory) -> FormType:
    mapping = CATEGORY_TO_FORM_BOX.get(category)
    if mapping is None:
        return FormType.MISC
    return mapping[0]


def _resolve_box(category: PaymentCategory) -> int:
    mapping = CATEGORY_TO_FORM_BOX.get(category)
    if mapping is None:
        return 0
    return mapping[1]


def _vendor_is_corporation(entity: EntityType) -> bool:
    return entity in (EntityType.CORPORATION, EntityType.S_CORPORATION)


# Payments to tax-exempt organisations and to governments are
# listed exceptions to 1099-NEC/MISC reporting — without the medical and legal
# carve-back that applies to corporations.
EXEMPT_PAYEE_ENTITIES: frozenset[EntityType] = frozenset({EntityType.GOVERNMENT, EntityType.TAX_EXEMPT})


# =============================================================================
# Core engine
# =============================================================================


def _assess_vendor(vendor: VendorRecord) -> VendorDataQuality:
    notes: list[str] = []
    missing_tin = not (vendor.tin and vendor.tin.strip())
    invalid_format = False
    if not missing_tin:
        invalid_format = not _is_valid_tin_format(vendor.tin)
        if invalid_format:
            notes.append("TIN not in 9-digit EIN/SSN format")
    else:
        notes.append("TIN missing — request W-9")

    missing_address = not (vendor.address_line_1 and vendor.state and vendor.postal_code)
    if missing_address:
        notes.append("Mailing address incomplete — required for 1099 copy B")

    unknown_entity = vendor.entity_type == EntityType.UNKNOWN
    if unknown_entity:
        notes.append("Entity type unknown — cannot apply corporation exemption")

    return VendorDataQuality(
        vendor_id=vendor.vendor_id,
        vendor_name=vendor.vendor_name,
        missing_tin=missing_tin,
        invalid_tin_format=invalid_format,
        missing_address=missing_address,
        unknown_entity_type=unknown_entity,
        notes=notes,
    )


def prepare_1099s(config: Form1099Config) -> Form1099Result:
    """Build 1099 filing candidates from vendor + payment inputs."""
    if config.tax_year < 2000 or config.tax_year > 2099:
        raise Form1099InputError(f"Tax year must be a reasonable 4-digit year (got {config.tax_year})")

    schedule = thresholds_for_year(config.tax_year, config.interest_payer)
    if any(p.payment_category == PaymentCategory.INTEREST for p in config.payments):
        schedule = replace(schedule, notices=(*schedule.notices, _interest_notice(schedule)))
    vendors_by_id: dict[str, VendorRecord] = {v.vendor_id: v for v in config.vendors}

    # The filing threshold applies per payee, and a payee is
    # a TIN. Two vendor records sharing a TIN with $400 each are one $800
    # payee; keyed by vendor ID they would be two sub-threshold vendors and no form.
    def _payee_key(vendor: VendorRecord) -> str:
        digits = _digits(vendor.tin)
        return f"tin:{digits}" if len(digits) == TIN_DIGITS else f"vendor:{vendor.vendor_id}"

    payee_vendor_ids: dict[str, list[str]] = defaultdict(list)
    for vendor in config.vendors:
        ids = payee_vendor_ids[_payee_key(vendor)]
        if vendor.vendor_id not in ids:
            ids.append(vendor.vendor_id)

    # Bucket: (payee_key, form_type) -> list[VendorPayment]
    grouped: dict[tuple[str, FormType], list[VendorPayment]] = defaultdict(list)
    excluded_dollars: dict[tuple[str, FormType], Decimal] = defaultdict(lambda: ZERO)
    payments_without_vendor: list[str] = []
    unread_dates = 0
    payments_outside_tax_year = 0

    for payment in config.payments:
        vendor = vendors_by_id.get(payment.vendor_id)
        if vendor is None:
            payments_without_vendor.append(payment.vendor_id)
            continue

        # A dated payment counts toward the year it was paid, so December and January payments either side
        # of the year do not land in it. Undated payments are kept: the practitioner supplied them for this
        # year.
        paid_on = parse_date(payment.payment_date) if payment.payment_date else None
        if paid_on is None and str(payment.payment_date or "").strip():
            unread_dates += 1
        if paid_on is not None and paid_on.year != config.tax_year:
            payments_outside_tax_year += 1
            continue

        payee = _payee_key(vendor)

        form_type = _resolve_form_type(payment.payment_category)

        # Processor-reported methods excluded from payer filing.
        if payment.payment_method in PROCESSOR_REPORTED_METHODS:
            excluded_dollars[(payee, form_type)] += payment.amount
            continue

        # Exempt payees: governments and tax-exempt organisations.
        if vendor.entity_type in EXEMPT_PAYEE_ENTITIES:
            excluded_dollars[(payee, form_type)] += payment.amount
            continue

        # Corporation exemption unless medical/legal.
        if _vendor_is_corporation(vendor.entity_type) and (
            payment.payment_category not in NON_EXEMPT_CORPORATION_CATEGORIES
        ):
            excluded_dollars[(payee, form_type)] += payment.amount
            continue

        grouped[(payee, form_type)].append(payment)

    candidates: list[Form1099Candidate] = []
    below_threshold: list[BelowThresholdPayee] = []
    summary_totals: dict[str, Decimal] = defaultdict(lambda: ZERO)
    summary_counts: dict[str, int] = defaultdict(int)

    for (payee, form_type), payments in grouped.items():
        payee_ids = [vid for vid in payee_vendor_ids[payee] if any(p.vendor_id == vid for p in payments)]
        vendor = vendors_by_id[payee_ids[0]]
        vendor_id = vendor.vendor_id
        # Sum by payment category.
        by_category: dict[PaymentCategory, Decimal] = defaultdict(lambda: ZERO)
        for p in payments:
            by_category[p.payment_category] += p.amount
        total = sum(by_category.values(), ZERO)

        box_amounts = [
            VendorBoxAmount(
                category=cat.value,
                form_type=form_type.value,
                box=_resolve_box(cat),
                amount=_quantise(amount),
            )
            for cat, amount in sorted(by_category.items(), key=lambda pair: pair[0].value)
        ]

        # Thresholds come from the run's tax year, not a fixed table.
        if form_type == FormType.MISC:
            by_box: dict[int, Decimal] = defaultdict(lambda: ZERO)
            for category, amount in by_category.items():
                by_box[_resolve_box(category)] += amount
            meets_threshold = any(
                amount >= schedule.box_threshold(FormType.MISC, box) for box, amount in by_box.items()
            )
            # Would have met the pre-2026 $600 figure in some box whose threshold is now higher.
            near_boxes = [
                (box, amount)
                for box, amount in sorted(by_box.items())
                if LEGACY_GENERAL_THRESHOLD <= amount < schedule.box_threshold(FormType.MISC, box)
            ]
            below_reason = "; ".join(
                f"box {box} ${amount:,.2f} is below the {config.tax_year} threshold of "
                f"${schedule.box_threshold(FormType.MISC, box):,.2f}"
                for box, amount in near_boxes
            )
        else:
            threshold = schedule.form_threshold(form_type)
            meets_threshold = total >= threshold
            near_boxes = [(1, total)] if LEGACY_GENERAL_THRESHOLD <= total < threshold else []
            below_reason = (
                f"${total:,.2f} is below the {config.tax_year} {form_type.value} threshold of ${threshold:,.2f}"
            )
        if not meets_threshold:
            # Below threshold: not a candidate, so the candidate list stays
            # focused on filings the practitioner needs to make. A payee that
            # reaches $600 is listed separately for review.
            excluded_dollars[(payee, form_type)] += total
            if near_boxes:
                below_threshold.append(
                    BelowThresholdPayee(
                        vendor_id=vendor.vendor_id,
                        vendor_name=vendor.vendor_name,
                        form_type=form_type.value,
                        total=_quantise(total),
                        box_amounts=box_amounts,
                        reason=(
                            f"Below the {config.tax_year} reporting threshold — not required, shown for review "
                            f"({below_reason})."
                        ),
                    )
                )
            continue

        dq = _assess_vendor(vendor)
        review_reasons: list[str] = []
        if len(payee_ids) > 1:
            review_reasons.append("Aggregated by TIN across vendor records " + ", ".join(payee_ids))
        if dq.missing_tin:
            review_reasons.append("TIN missing — W-9 required")
        if dq.invalid_tin_format:
            review_reasons.append("TIN format invalid")
        if dq.missing_address:
            review_reasons.append("Address incomplete")
        if dq.unknown_entity_type:
            review_reasons.append("Entity type unknown")

        candidates.append(
            Form1099Candidate(
                vendor_id=vendor.vendor_id,
                vendor_name=vendor.vendor_name,
                form_type=form_type.value,
                total_reportable=_quantise(total),
                box_amounts=box_amounts,
                payment_count=len(payments),
                excluded_amount=_quantise(excluded_dollars[(payee, form_type)]),
                flagged_for_review=bool(review_reasons),
                review_reasons=review_reasons,
            )
        )
        summary_totals[form_type.value] += total
        summary_counts[form_type.value] += 1

    # Deduplicate data-quality assessments across vendors (one per vendor).
    assessed: dict[str, VendorDataQuality] = {}
    for vendor in config.vendors:
        assessed[vendor.vendor_id] = _assess_vendor(vendor)

    # W-9 collection list — vendors with candidates AND missing/invalid TIN.
    vendors_with_candidates: set[str] = {c.vendor_id for c in candidates}
    w9_list: list[W9CollectionRow] = []
    for vendor_id in vendors_with_candidates:
        dq = assessed.get(vendor_id)
        if dq is None:
            continue
        if dq.missing_tin:
            w9_list.append(
                W9CollectionRow(
                    vendor_id=dq.vendor_id,
                    vendor_name=dq.vendor_name,
                    reason="TIN missing",
                )
            )
        elif dq.invalid_tin_format:
            w9_list.append(
                W9CollectionRow(
                    vendor_id=dq.vendor_id,
                    vendor_name=dq.vendor_name,
                    reason="TIN format invalid",
                )
            )

    summary = {
        "total_candidates": len(candidates),
        "totals_by_form": {k: str(_quantise(v)) for k, v in summary_totals.items()},
        "counts_by_form": dict(summary_counts),
        "w9_collection_count": len(w9_list),
        "data_quality_issue_count": sum(1 for dq in assessed.values() if dq.has_issue),
        "payments_without_vendor": len(payments_without_vendor),
        "payments_outside_tax_year": payments_outside_tax_year,
        "below_threshold_count": len(below_threshold),
    }

    # Deterministic output ordering — form type then vendor name.
    candidates.sort(key=lambda c: (c.form_type, c.vendor_name.lower()))

    date_notices: list[str] = []
    if unread_dates:
        date_notices.append(
            f"{counted(unread_dates, 'payment date')} could not be read. The {pick(unread_dates, 'payment is', 'payments are')} "
            f"counted in {config.tax_year}, as an undated payment is. Write dates as YYYY-MM-DD."
        )

    return Form1099Result(
        tax_year=config.tax_year,
        candidates=candidates,
        data_quality=sorted(assessed.values(), key=lambda dq: dq.vendor_name.lower()),
        w9_collection_list=sorted(w9_list, key=lambda w: w.vendor_name.lower()),
        summary=summary,
        thresholds=schedule,
        below_threshold_payees=sorted(below_threshold, key=lambda b: (b.form_type, b.vendor_name.lower())),
        methodology=_methodology(schedule),
        date_notices=date_notices,
    )
