"""
Book-to-Tax Adjustment Engine.

Reconciles book income (per GAAP) to taxable income by classifying
adjustments into permanent and temporary differences, produces an
IRS Schedule M-1 / M-3 layout, and rolls the timing differences into
a deferred tax asset / liability summary.

Zero-storage: form-input only. The engine is a calculator, not a tax
opinion — the practitioner remains responsible for whether a given
adjustment is permanent vs temporary for the entity's facts.

Entity-size heuristic for M-1 vs M-3 output: assets under $10M → M-1;
$10M and above → M-3 (IRS Schedule M-3 threshold for corporations). The
engine emits both schedules so the caller can render whichever is
appropriate for the engagement.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal
from enum import Enum
from typing import Any

from shared.methodology_record import MethodologyRecord, build_methodology_record, ran

CENT = Decimal("0.01")
ZERO = Decimal("0")

M3_THRESHOLD_TOTAL_ASSETS = Decimal("10000000")  # IRS Schedule M-3 trigger

# NOL recognition is out of scope. A loss year says so and is never presented as a complete provision; every
# run carries the scope note, because the tool has no input for carryforwards from earlier years.
LOSS_YEAR_LIMITATION = (
    "Taxable loss for the year: no net operating loss deferred tax asset or valuation allowance has been "
    "computed, so this tax provision is not complete."
)
NOL_CARRYFORWARD_SCOPE_NOTE = (
    "This tool has no input for net operating loss carryforwards from earlier years. In a profitable year "
    "after a loss, current tax is computed before any NOL deduction and may be overstated."
)
NET_DEFERRED_TAX_NOTE = (
    "The ending deferred tax balance is one net figure. Temporary differences in opposite directions offset in it, so "
    "it does not give the gross deferred tax asset and liability a tax footnote discloses."
)
BEGINNING_BALANCE_RATE_NOTE = (
    "Beginning deferred tax balances are used as entered. This year's movement includes state tax, so a beginning "
    "balance measured at the federal rate alone is not on the same basis."
)


class DifferenceType(str, Enum):
    PERMANENT = "permanent"
    TEMPORARY = "temporary"


class AdjustmentDirection(str, Enum):
    # Direction describes how the adjustment moves book toward tax.
    ADD = "add"  # Add to book income to arrive at taxable income
    SUBTRACT = "subtract"


DIVIDENDS_RECEIVED_CODE = "dividends_received_deduction"


# Catalog of common permanent and temporary book-to-tax differences.
# The engine accepts either a free-form label or one of these standard
# codes. Permanent items never reverse — they create a permanent gap
# between the effective and statutory rates. Temporary items reverse
# over time and drive the deferred tax balance.
@dataclass(frozen=True)
class StandardAdjustment:
    code: str
    description: str
    difference_type: DifferenceType
    # None: neither direction is usual, so the user has to choose; ``direction_note`` explains the choice.
    typical_direction: AdjustmentDirection | None
    direction_note: str = ""


STANDARD_ADJUSTMENTS: tuple[StandardAdjustment, ...] = (
    # --- Permanent differences ---
    StandardAdjustment(
        code="meals_50pct",
        description="Meals — 50% disallowance",
        difference_type=DifferenceType.PERMANENT,
        typical_direction=AdjustmentDirection.ADD,
    ),
    StandardAdjustment(
        code="fines_penalties",
        description="Fines and penalties",
        difference_type=DifferenceType.PERMANENT,
        typical_direction=AdjustmentDirection.ADD,
    ),
    StandardAdjustment(
        code="officer_life_insurance",
        description="Officer life insurance premiums",
        difference_type=DifferenceType.PERMANENT,
        typical_direction=AdjustmentDirection.ADD,
    ),
    StandardAdjustment(
        code="tax_exempt_interest",
        description="Tax-exempt interest income",
        difference_type=DifferenceType.PERMANENT,
        typical_direction=AdjustmentDirection.SUBTRACT,
    ),
    StandardAdjustment(
        code="political_contributions",
        description="Political contributions / lobbying",
        difference_type=DifferenceType.PERMANENT,
        typical_direction=AdjustmentDirection.ADD,
    ),
    StandardAdjustment(
        code=DIVIDENDS_RECEIVED_CODE,
        description="Dividends received deduction (Form 1120 line 29b)",
        difference_type=DifferenceType.PERMANENT,
        typical_direction=AdjustmentDirection.SUBTRACT,
    ),
    # --- Temporary differences ---
    StandardAdjustment(
        code="depreciation_timing",
        description="Depreciation timing (book vs MACRS)",
        difference_type=DifferenceType.TEMPORARY,
        typical_direction=AdjustmentDirection.SUBTRACT,
    ),
    StandardAdjustment(
        code="bad_debt_reserve",
        description="Bad debt reserve (book allowance vs tax write-off)",
        difference_type=DifferenceType.TEMPORARY,
        typical_direction=AdjustmentDirection.ADD,
    ),
    StandardAdjustment(
        code="prepaid_expenses",
        description="Prepaid expenses timing",
        difference_type=DifferenceType.TEMPORARY,
        typical_direction=None,
        direction_note=(
            "Subtract when tax deducts the payment before the books expense it (the 12-month rule); "
            "add when the books expense a prepayment that tax deducted in an earlier year."
        ),
    ),
    StandardAdjustment(
        code="accrued_vacation",
        description="Accrued vacation (not paid within 2.5 months)",
        difference_type=DifferenceType.TEMPORARY,
        typical_direction=AdjustmentDirection.ADD,
    ),
    StandardAdjustment(
        code="unicap",
        description="UNICAP adjustment (Section 263A)",
        difference_type=DifferenceType.TEMPORARY,
        typical_direction=AdjustmentDirection.ADD,
    ),
    StandardAdjustment(
        code="stock_compensation",
        description="Stock-based compensation timing",
        difference_type=DifferenceType.TEMPORARY,
        typical_direction=AdjustmentDirection.ADD,
    ),
    StandardAdjustment(
        code="warranty_reserve",
        description="Warranty reserve accrual",
        difference_type=DifferenceType.TEMPORARY,
        typical_direction=AdjustmentDirection.ADD,
    ),
)


class BookToTaxInputError(ValueError):
    """Raised for invalid book-to-tax inputs."""


# =============================================================================
# Inputs
# =============================================================================


@dataclass
class AdjustmentEntry:
    """A single book-to-tax adjustment."""

    label: str
    amount: Decimal  # Always positive; direction drives the sign
    difference_type: DifferenceType
    direction: AdjustmentDirection
    code: str | None = None  # Optional reference to STANDARD_ADJUSTMENTS

    def __post_init__(self) -> None:
        if isinstance(self.amount, (int, float)):
            self.amount = Decimal(str(self.amount))
        if self.amount < ZERO:
            raise BookToTaxInputError(f"Adjustment amount must be non-negative ({self.label}: {self.amount})")


@dataclass
class DeferredTaxRollforwardInput:
    """Prior-period deferred balances that the new activity rolls onto."""

    beginning_dta: Decimal = ZERO
    beginning_dtl: Decimal = ZERO


@dataclass
class BookToTaxConfig:
    tax_year: int
    book_pretax_income: Decimal
    total_assets: Decimal
    federal_tax_rate: Decimal  # e.g. Decimal("0.21")
    adjustments: list[AdjustmentEntry]
    rollforward: DeferredTaxRollforwardInput = field(default_factory=DeferredTaxRollforwardInput)
    state_tax_rate: Decimal = ZERO


@dataclass(frozen=True)
class BookToTaxSettings:
    """What one run applied, for its methodology record. ``None``: not supplied."""

    tax_year: int | None = None
    federal_tax_rate: Decimal | None = None
    state_tax_rate: Decimal = ZERO


# The steps of every run, in the order the record lists them.
STEPS = ("schedule_m1", "schedule_m3", "deferred_tax", "tax_provision")


def _methodology(config: BookToTaxConfig) -> MethodologyRecord:
    from shared.methodology_specs import SPECS  # the specs read the engine's constants

    applied = BookToTaxSettings(
        tax_year=config.tax_year, federal_tax_rate=config.federal_tax_rate, state_tax_rate=config.state_tax_rate
    )
    return build_methodology_record(SPECS["book_to_tax"], applied, ran(*STEPS))


# =============================================================================
# Outputs
# =============================================================================


@dataclass
class AdjustmentLine:
    label: str
    code: str | None
    difference_type: str
    direction: str
    amount: Decimal
    signed_amount: Decimal

    def to_dict(self) -> dict[str, Any]:
        return {
            "label": self.label,
            "code": self.code,
            "difference_type": self.difference_type,
            "direction": self.direction,
            "amount": str(self.amount),
            "signed_amount": str(self.signed_amount),
        }


@dataclass
class ScheduleM1:
    net_income_per_books: Decimal
    federal_income_tax_per_books: Decimal
    permanent_additions: list[AdjustmentLine]
    temporary_additions: list[AdjustmentLine]
    permanent_subtractions: list[AdjustmentLine]
    temporary_subtractions: list[AdjustmentLine]
    taxable_income: Decimal

    def to_dict(self) -> dict[str, Any]:
        return {
            "net_income_per_books": str(self.net_income_per_books),
            "federal_income_tax_per_books": str(self.federal_income_tax_per_books),
            "permanent_additions": [a.to_dict() for a in self.permanent_additions],
            "temporary_additions": [a.to_dict() for a in self.temporary_additions],
            "permanent_subtractions": [a.to_dict() for a in self.permanent_subtractions],
            "temporary_subtractions": [a.to_dict() for a in self.temporary_subtractions],
            "taxable_income": str(self.taxable_income),
        }


@dataclass
class ScheduleM3Section:
    """M-3 splits each adjustment into permanent vs temporary columns."""

    label: str
    code: str | None
    permanent: Decimal
    temporary: Decimal

    @property
    def total(self) -> Decimal:
        return self.permanent + self.temporary

    def to_dict(self) -> dict[str, Any]:
        return {
            "label": self.label,
            "code": self.code,
            "permanent": str(self.permanent),
            "temporary": str(self.temporary),
            "total": str(self.total),
        }


@dataclass
class ScheduleM3:
    income_per_books: Decimal
    income_items: list[ScheduleM3Section]
    expense_items: list[ScheduleM3Section]
    taxable_income: Decimal

    def to_dict(self) -> dict[str, Any]:
        return {
            "income_per_books": str(self.income_per_books),
            "income_items": [s.to_dict() for s in self.income_items],
            "expense_items": [s.to_dict() for s in self.expense_items],
            "taxable_income": str(self.taxable_income),
        }


@dataclass
class DeferredTaxRollforward:
    beginning_dta: Decimal
    beginning_dtl: Decimal
    current_year_temporary_adjustments: Decimal  # Signed — adds to taxable income
    tax_rate: Decimal
    current_year_movement: Decimal  # Signed dollars hitting DTA/DTL
    ending_dta: Decimal
    ending_dtl: Decimal

    def to_dict(self) -> dict[str, Any]:
        return {
            "beginning_dta": str(self.beginning_dta),
            "beginning_dtl": str(self.beginning_dtl),
            "current_year_temporary_adjustments": str(self.current_year_temporary_adjustments),
            "tax_rate": str(self.tax_rate),
            "current_year_movement": str(self.current_year_movement),
            "ending_dta": str(self.ending_dta),
            "ending_dtl": str(self.ending_dtl),
        }


@dataclass
class TaxProvision:
    taxable_income: Decimal
    federal_taxable_income: Decimal  # taxable income less current state tax, never below zero
    current_federal_tax: Decimal
    current_state_tax: Decimal
    deferred_tax_expense: Decimal  # Change in DTL less change in DTA
    total_tax_expense: Decimal
    effective_rate: Decimal  # total_tax_expense / book_pretax_income
    # False for a loss year (no NOL asset or valuation allowance computed).
    is_complete: bool = True
    limitations: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "taxable_income": str(self.taxable_income),
            "federal_taxable_income": str(self.federal_taxable_income),
            "current_federal_tax": str(self.current_federal_tax),
            "current_state_tax": str(self.current_state_tax),
            "deferred_tax_expense": str(self.deferred_tax_expense),
            "total_tax_expense": str(self.total_tax_expense),
            "effective_rate": str(self.effective_rate),
            "is_complete": self.is_complete,
            "limitations": list(self.limitations),
        }


@dataclass
class BookToTaxResult:
    tax_year: int
    entity_size: str  # "small" (M-1) or "large" (M-3)
    schedule_m1: ScheduleM1
    schedule_m3: ScheduleM3
    deferred_tax: DeferredTaxRollforward
    tax_provision: TaxProvision
    methodology: MethodologyRecord | None = None  # What this run applied

    def to_dict(self) -> dict[str, Any]:
        return {
            **({"methodology": self.methodology.to_dict()} if self.methodology is not None else {}),
            "tax_year": self.tax_year,
            "entity_size": self.entity_size,
            "schedule_m1": self.schedule_m1.to_dict(),
            "schedule_m3": self.schedule_m3.to_dict(),
            "deferred_tax": self.deferred_tax.to_dict(),
            "tax_provision": self.tax_provision.to_dict(),
        }


# =============================================================================
# Helpers
# =============================================================================


def deferred_tax_rate(federal: Decimal, state: Decimal) -> Decimal:
    """Federal and state rate together, with state tax deductible for federal tax (IRC §164(a)(3)).

    Temporary differences are measured at this rate, the one current tax bears. At the federal rate alone a
    temporary difference, which only moves tax between years, would change the effective rate.
    """
    return federal + state * (1 - federal)


def _quantise(value: Decimal) -> Decimal:
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


def _signed(entry: AdjustmentEntry) -> Decimal:
    """Signed contribution of the adjustment toward taxable income."""
    if entry.direction == AdjustmentDirection.ADD:
        return entry.amount
    return -entry.amount


def _to_line(entry: AdjustmentEntry) -> AdjustmentLine:
    return AdjustmentLine(
        label=entry.label,
        code=entry.code,
        difference_type=entry.difference_type.value,
        direction=entry.direction.value,
        amount=_quantise(entry.amount),
        signed_amount=_quantise(_signed(entry)),
    )


# =============================================================================
# Public entry point
# =============================================================================


def calculate_book_to_tax(config: BookToTaxConfig) -> BookToTaxResult:
    """Produce a full Schedule M-1 / M-3 reconciliation plus deferred tax."""
    if config.tax_year < 2000 or config.tax_year > 2099:
        raise BookToTaxInputError(f"Tax year must be 4-digit year between 2000 and 2099 ({config.tax_year})")
    if config.federal_tax_rate < ZERO or config.federal_tax_rate > Decimal("1"):
        raise BookToTaxInputError(f"Federal tax rate must be between 0 and 1 ({config.federal_tax_rate})")
    # A bound on the state rate: "5" (meaning 5%) would produce 500% state tax and a 500% effective rate.
    if config.state_tax_rate < ZERO or config.state_tax_rate > Decimal("1"):
        raise BookToTaxInputError(
            f"State tax rate must be a decimal between 0 and 1, e.g. 0.05 for 5% ({config.state_tax_rate})"
        )

    # ── Schedule M-1 composition ──
    permanent_adds: list[AdjustmentLine] = []
    permanent_subs: list[AdjustmentLine] = []
    temporary_adds: list[AdjustmentLine] = []
    temporary_subs: list[AdjustmentLine] = []
    temporary_net = ZERO
    signed_total = ZERO

    catalog = {s.code: s for s in STANDARD_ADJUSTMENTS}
    for entry in config.adjustments:
        # A coded adjustment must keep its catalog nature. "fines_penalties" entered as temporary/subtract
        # would reduce taxable income and create a DTL. Difference type is a property of the item; direction
        # is checked for permanent items only — temporary ones legitimately reverse, which is why the
        # catalog calls it the *typical* direction.
        standard = catalog.get(entry.code) if entry.code else None
        if standard is not None:
            if entry.difference_type != standard.difference_type:
                raise BookToTaxInputError(
                    f"Adjustment '{entry.label}' uses code '{entry.code}', which is a "
                    f"{standard.difference_type.value} difference, but was entered as {entry.difference_type.value}."
                )
            if standard.difference_type == DifferenceType.PERMANENT and entry.direction != standard.typical_direction:
                always = "added to" if standard.typical_direction == AdjustmentDirection.ADD else "subtracted from"
                raise BookToTaxInputError(
                    f"Adjustment '{entry.label}' uses code '{entry.code}', which is always {always} "
                    f"taxable income, but was entered as {entry.direction.value}."
                )
        line = _to_line(entry)
        signed = _signed(entry)
        signed_total += signed
        if entry.difference_type == DifferenceType.PERMANENT:
            if entry.direction == AdjustmentDirection.ADD:
                permanent_adds.append(line)
            else:
                permanent_subs.append(line)
        else:
            temporary_net += signed
            if entry.direction == AdjustmentDirection.ADD:
                temporary_adds.append(line)
            else:
                temporary_subs.append(line)

    # Book federal tax per books is a book-only amount — we don't compute
    # it here, we include a zero line for the caller to override in the
    # PDF. Book income already reflects book tax expense.
    book_fit = ZERO

    taxable_income = config.book_pretax_income + signed_total

    schedule_m1 = ScheduleM1(
        net_income_per_books=_quantise(config.book_pretax_income),
        federal_income_tax_per_books=_quantise(book_fit),
        permanent_additions=permanent_adds,
        temporary_additions=temporary_adds,
        permanent_subtractions=permanent_subs,
        temporary_subtractions=temporary_subs,
        taxable_income=_quantise(taxable_income),
    )

    # ── Schedule M-3 composition ──
    # M-3 groups each adjustment into income or expense items and splits
    # permanent vs temporary across the two columns.
    income_items: list[ScheduleM3Section] = []
    expense_items: list[ScheduleM3Section] = []

    # Classify by direction: SUBTRACT items reduce taxable income, which
    # typically corresponds to income-side differences (tax-exempt
    # interest, dividends received deduction, depreciation where tax >
    # book). ADD items are typically expense-side (meals disallowance,
    # bad debt reserve, etc.).
    for entry in config.adjustments:
        section = ScheduleM3Section(
            label=entry.label,
            code=entry.code,
            permanent=(_quantise(_signed(entry)) if entry.difference_type == DifferenceType.PERMANENT else ZERO),
            temporary=(_quantise(_signed(entry)) if entry.difference_type == DifferenceType.TEMPORARY else ZERO),
        )
        if entry.direction == AdjustmentDirection.SUBTRACT:
            income_items.append(section)
        else:
            expense_items.append(section)

    schedule_m3 = ScheduleM3(
        income_per_books=_quantise(config.book_pretax_income),
        income_items=income_items,
        expense_items=expense_items,
        taxable_income=_quantise(taxable_income),
    )

    # ── Deferred tax rollforward ──
    # Net temporary adjustment × rate = current-year deferred movement.
    # A positive temporary adjustment (ADD to taxable income) means the
    # entity paid more tax this year; the expected reversal in future
    # years creates a deferred tax asset.
    deferred_rate = deferred_tax_rate(config.federal_tax_rate, config.state_tax_rate)
    movement = _quantise(temporary_net * deferred_rate)

    # Beginning balances roll forward; net the movement against the DTA
    # side (positive temporary) or the DTL side (negative temporary).
    ending_dta = config.rollforward.beginning_dta
    ending_dtl = config.rollforward.beginning_dtl
    if temporary_net >= ZERO:
        # A positive movement first reverses any DTL, then builds a DTA — the mirror of the branch below.
        # Adding it straight to the DTA would leave a beginning $30,000 DTL untouched by a $50,000 reversal
        # (DTA $10,500 / DTL $30,000 instead of DTL $19,500): the net would be right and the gross balances
        # wrong.
        if ending_dtl >= movement:
            ending_dtl = _quantise(ending_dtl - movement)
        else:
            ending_dta = _quantise(ending_dta + movement - ending_dtl)
            ending_dtl = ZERO
    else:
        # Negative movement reduces DTA first; any residual builds DTL.
        residual = movement.copy_abs()
        if ending_dta >= residual:
            ending_dta = _quantise(ending_dta - residual)
        else:
            residual -= ending_dta
            ending_dta = ZERO
            ending_dtl = _quantise(ending_dtl + residual)

    deferred = DeferredTaxRollforward(
        beginning_dta=_quantise(config.rollforward.beginning_dta),
        beginning_dtl=_quantise(config.rollforward.beginning_dtl),
        current_year_temporary_adjustments=_quantise(temporary_net),
        tax_rate=deferred_rate,
        current_year_movement=movement,
        ending_dta=ending_dta,
        ending_dtl=ending_dtl,
    )

    # ── Tax provision ──
    # State income tax is deductible for federal tax (IRC §164(a)(3)), so it comes off first. The state tax is
    # on taxable income before that deduction.
    current_state = _quantise(max(taxable_income, ZERO) * config.state_tax_rate)
    federal_base = _quantise(max(taxable_income - current_state, ZERO))
    current_fed = _quantise(federal_base * config.federal_tax_rate)
    # Deferred tax expense = change in DTL - change in DTA.
    change_dtl = ending_dtl - config.rollforward.beginning_dtl
    change_dta = ending_dta - config.rollforward.beginning_dta
    deferred_expense = _quantise(change_dtl - change_dta)
    total_tax = _quantise(current_fed + current_state + deferred_expense)

    if config.book_pretax_income != ZERO:
        effective = (total_tax / config.book_pretax_income).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)
    else:
        effective = ZERO

    loss_year = taxable_income < ZERO
    limitations = ([LOSS_YEAR_LIMITATION] if loss_year else []) + [NOL_CARRYFORWARD_SCOPE_NOTE]
    if temporary_adds or temporary_subs or config.rollforward.beginning_dta or config.rollforward.beginning_dtl:
        limitations.append(NET_DEFERRED_TAX_NOTE)
    if config.state_tax_rate and (config.rollforward.beginning_dta or config.rollforward.beginning_dtl):
        limitations.append(BEGINNING_BALANCE_RATE_NOTE)
    dividends_received = sum(
        (_signed(entry) for entry in config.adjustments if entry.code == DIVIDENDS_RECEIVED_CODE), ZERO
    )
    if dividends_received != ZERO:
        limitations.append(
            "The dividends received deduction is a special deduction on Form 1120 line 29b, not a Schedule M-1 "
            "item. Taxable income here is after it. Schedule M-1 line 10 is before it: "
            f"${taxable_income - dividends_received:,.2f}."
        )

    provision = TaxProvision(
        taxable_income=_quantise(taxable_income),
        federal_taxable_income=federal_base,
        current_federal_tax=current_fed,
        current_state_tax=current_state,
        deferred_tax_expense=deferred_expense,
        total_tax_expense=total_tax,
        effective_rate=effective,
        is_complete=not loss_year,
        limitations=limitations,
    )

    entity_size = "large" if config.total_assets >= M3_THRESHOLD_TOTAL_ASSETS else "small"

    return BookToTaxResult(
        tax_year=config.tax_year,
        entity_size=entity_size,
        schedule_m1=schedule_m1,
        schedule_m3=schedule_m3,
        deferred_tax=deferred,
        tax_provision=provision,
        methodology=_methodology(config),
    )
