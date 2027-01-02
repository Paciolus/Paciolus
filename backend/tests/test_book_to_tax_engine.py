"""Book-to-Tax Adjustment engine tests."""

from decimal import Decimal

import pytest

from book_to_tax_engine import (
    BEGINNING_BALANCE_RATE_NOTE,
    M3_THRESHOLD_TOTAL_ASSETS,
    STANDARD_ADJUSTMENTS,
    AdjustmentDirection,
    AdjustmentEntry,
    BookToTaxConfig,
    BookToTaxInputError,
    DeferredTaxRollforwardInput,
    DifferenceType,
    calculate_book_to_tax,
)


def _meals_50pct() -> AdjustmentEntry:
    return AdjustmentEntry(
        label="Meals — 50% disallowance",
        amount=Decimal("5000"),
        difference_type=DifferenceType.PERMANENT,
        direction=AdjustmentDirection.ADD,
        code="meals_50pct",
    )


def _tax_exempt_interest() -> AdjustmentEntry:
    return AdjustmentEntry(
        label="Municipal bond interest",
        amount=Decimal("2000"),
        difference_type=DifferenceType.PERMANENT,
        direction=AdjustmentDirection.SUBTRACT,
        code="tax_exempt_interest",
    )


def _bad_debt_reserve(amount: str = "10000") -> AdjustmentEntry:
    return AdjustmentEntry(
        label="Bad debt reserve increase",
        amount=Decimal(amount),
        difference_type=DifferenceType.TEMPORARY,
        direction=AdjustmentDirection.ADD,
        code="bad_debt_reserve",
    )


def _depreciation_timing(amount: str = "15000") -> AdjustmentEntry:
    return AdjustmentEntry(
        label="Tax depreciation in excess of book",
        amount=Decimal(amount),
        difference_type=DifferenceType.TEMPORARY,
        direction=AdjustmentDirection.SUBTRACT,
        code="depreciation_timing",
    )


def _config(**overrides) -> BookToTaxConfig:
    defaults = dict(
        tax_year=2026,
        book_pretax_income=Decimal("500000"),
        total_assets=Decimal("5000000"),
        federal_tax_rate=Decimal("0.21"),
        adjustments=[
            _meals_50pct(),
            _tax_exempt_interest(),
            _bad_debt_reserve(),
            _depreciation_timing(),
        ],
    )
    defaults.update(overrides)
    return BookToTaxConfig(**defaults)


class TestScheduleM1:
    def test_reconciliation_matches_signed_total(self):
        result = calculate_book_to_tax(_config())
        # 500_000 + 5_000 (meals) - 2_000 (tax-exempt) + 10_000 (bad debt) - 15_000 (depr)
        assert result.schedule_m1.taxable_income == Decimal("498000.00")

    def test_permanent_vs_temporary_partitioned(self):
        result = calculate_book_to_tax(_config())
        m1 = result.schedule_m1
        assert len(m1.permanent_additions) == 1
        assert len(m1.permanent_subtractions) == 1
        assert len(m1.temporary_additions) == 1
        assert len(m1.temporary_subtractions) == 1


class TestScheduleM3:
    def test_entity_size_gates_on_total_assets(self):
        small = calculate_book_to_tax(_config(total_assets=Decimal("5000000")))
        large = calculate_book_to_tax(_config(total_assets=M3_THRESHOLD_TOTAL_ASSETS))
        assert small.entity_size == "small"
        assert large.entity_size == "large"

    def test_m3_income_and_expense_split(self):
        result = calculate_book_to_tax(_config())
        m3 = result.schedule_m3
        # SUBTRACT adjustments → income items (2: tax-exempt + depreciation)
        # ADD adjustments → expense items (2: meals + bad debt)
        assert len(m3.income_items) == 2
        assert len(m3.expense_items) == 2

    def test_m3_sections_separate_permanent_and_temporary(self):
        result = calculate_book_to_tax(_config())
        meals = [s for s in result.schedule_m3.expense_items if s.code == "meals_50pct"][0]
        assert meals.permanent != Decimal("0")
        assert meals.temporary == Decimal("0")


class TestDeferredTaxRollforward:
    def test_positive_net_temporary_builds_dta(self):
        # Only add temporary: +10,000. At 21% → +2,100 DTA.
        cfg = _config(adjustments=[_bad_debt_reserve("10000")])
        result = calculate_book_to_tax(cfg)
        assert result.deferred_tax.current_year_movement == Decimal("2100.00")
        assert result.deferred_tax.ending_dta == Decimal("2100.00")
        assert result.deferred_tax.ending_dtl == Decimal("0.00")

    def test_negative_net_temporary_reduces_dta_then_builds_dtl(self):
        # Temporary net = -15,000 (depreciation only). Movement = -3,150.
        cfg = _config(
            adjustments=[_depreciation_timing("15000")],
            rollforward=DeferredTaxRollforwardInput(
                beginning_dta=Decimal("2000"),
                beginning_dtl=Decimal("0"),
            ),
        )
        result = calculate_book_to_tax(cfg)
        # 2,000 DTA gets fully consumed, 1,150 spills to DTL.
        assert result.deferred_tax.ending_dta == Decimal("0.00")
        assert result.deferred_tax.ending_dtl == Decimal("1150.00")

    def test_rollforward_onto_existing_dta(self):
        cfg = _config(
            adjustments=[_bad_debt_reserve("10000")],
            rollforward=DeferredTaxRollforwardInput(
                beginning_dta=Decimal("500"),
                beginning_dtl=Decimal("0"),
            ),
        )
        result = calculate_book_to_tax(cfg)
        assert result.deferred_tax.beginning_dta == Decimal("500.00")
        assert result.deferred_tax.ending_dta == Decimal("2600.00")


class TestTaxProvision:
    def test_current_federal_tax_uses_taxable_income(self):
        result = calculate_book_to_tax(_config())
        # Taxable income 498,000 × 21% = 104,580.
        assert result.tax_provision.current_federal_tax == Decimal("104580.00")

    def test_total_includes_deferred_expense(self):
        result = calculate_book_to_tax(_config())
        total = (
            result.tax_provision.current_federal_tax
            + result.tax_provision.current_state_tax
            + result.tax_provision.deferred_tax_expense
        )
        assert total == result.tax_provision.total_tax_expense

    def test_effective_rate_computed_on_book_income(self):
        result = calculate_book_to_tax(_config())
        # Worked by hand — not derived from the tax the code returned:
        # current 498,000 x 21% = 104,580.00; temporary net -5,000 x 21% builds a 1,050.00 DTL,
        # so deferred expense 1,050.00; total 105,630.00; 105,630 / 500,000 = 0.21126 -> 0.2113.
        assert result.tax_provision.deferred_tax_expense == Decimal("1050.00")
        assert result.tax_provision.total_tax_expense == Decimal("105630.00")
        assert result.tax_provision.effective_rate == Decimal("0.2113")

    def test_state_tax_applied_on_top(self):
        cfg = _config(state_tax_rate=Decimal("0.05"))
        result = calculate_book_to_tax(cfg)
        assert result.tax_provision.current_state_tax == Decimal("24900.00")

    def test_state_tax_is_deducted_before_federal_tax(self):
        # Taxable income 1,000,000. State 5% = 50,000. Federal 21% x (1,000,000 - 50,000) = 199,500.
        # Total 249,500; effective rate 24.95%.
        cfg = BookToTaxConfig(
            tax_year=2026,
            book_pretax_income=Decimal("1000000"),
            total_assets=Decimal("5000000"),
            federal_tax_rate=Decimal("0.21"),
            state_tax_rate=Decimal("0.05"),
            adjustments=[],
        )
        provision = calculate_book_to_tax(cfg).tax_provision
        assert provision.current_state_tax == Decimal("50000.00")
        assert provision.federal_taxable_income == Decimal("950000.00")
        assert provision.current_federal_tax == Decimal("199500.00")
        assert provision.total_tax_expense == Decimal("249500.00")
        assert provision.effective_rate == Decimal("0.2495")


class TestInputValidation:
    def test_negative_amount_rejected(self):
        try:
            AdjustmentEntry(
                label="bad",
                amount=Decimal("-5"),
                difference_type=DifferenceType.PERMANENT,
                direction=AdjustmentDirection.ADD,
            )
        except BookToTaxInputError:
            return
        raise AssertionError("expected BookToTaxInputError")

    def test_tax_rate_out_of_range_rejected(self):
        try:
            calculate_book_to_tax(_config(federal_tax_rate=Decimal("1.5")))
        except BookToTaxInputError:
            return
        raise AssertionError("expected BookToTaxInputError")

    def test_invalid_tax_year_rejected(self):
        try:
            calculate_book_to_tax(_config(tax_year=1999))
        except BookToTaxInputError:
            return
        raise AssertionError("expected BookToTaxInputError")


class TestStandardCatalog:
    def test_standard_catalog_exposes_both_types(self):
        types = {s.difference_type for s in STANDARD_ADJUSTMENTS}
        assert DifferenceType.PERMANENT in types
        assert DifferenceType.TEMPORARY in types

    def test_standard_catalog_has_unique_codes(self):
        codes = [s.code for s in STANDARD_ADJUSTMENTS]
        assert len(codes) == len(set(codes))

    def test_prepaid_expenses_have_no_usual_direction_and_say_why(self):
        prepaid = next(s for s in STANDARD_ADJUSTMENTS if s.code == "prepaid_expenses")
        assert prepaid.typical_direction is None
        assert "Subtract" in prepaid.direction_note and "add" in prepaid.direction_note
        assert [s.code for s in STANDARD_ADJUSTMENTS if s.typical_direction is None] == ["prepaid_expenses"]

    @pytest.mark.parametrize(
        ("direction", "taxable"), [(AdjustmentDirection.ADD, "510000.00"), (AdjustmentDirection.SUBTRACT, "490000.00")]
    )
    def test_prepaid_expenses_can_go_either_way(self, direction, taxable):
        entry = AdjustmentEntry("Prepaid", Decimal("10000"), DifferenceType.TEMPORARY, direction, "prepaid_expenses")
        result = calculate_book_to_tax(_config(adjustments=[entry]))
        assert result.schedule_m1.taxable_income == Decimal(taxable)

    def test_dividends_received_deduction_is_shown_as_outside_schedule_m1(self):
        """500,000 - 40,000 = 460,000 taxable. Schedule M-1 line 10 agrees with line 28, before line 29b: 500,000."""
        entry = AdjustmentEntry(
            "DRD",
            Decimal("40000"),
            DifferenceType.PERMANENT,
            AdjustmentDirection.SUBTRACT,
            "dividends_received_deduction",
        )
        result = calculate_book_to_tax(_config(adjustments=[entry]))
        assert result.schedule_m1.taxable_income == Decimal("460000.00")
        (note,) = [n for n in result.tax_provision.limitations if "line 29b" in n]
        assert "Schedule M-1 line 10 is before it: $500,000.00." in note
        assert not [n for n in calculate_book_to_tax(_config()).tax_provision.limitations if "line 29b" in n]


class TestSerialisation:
    def test_to_dict_roundtrip(self):
        result = calculate_book_to_tax(_config())
        d = result.to_dict()
        assert d["tax_year"] == 2026
        assert set(d).issuperset({"schedule_m1", "schedule_m3", "deferred_tax", "tax_provision"})
        assert "permanent_additions" in d["schedule_m1"]


@pytest.mark.parametrize("rate", ["5", "-0.01"])
def test_state_rate_outside_zero_to_one_is_rejected(rate):
    """ "5" meant 5% and produced 500% state tax."""
    with pytest.raises(BookToTaxInputError, match="State tax rate"):
        calculate_book_to_tax(_config(state_tax_rate=Decimal(rate)))


def test_temporary_reversal_reduces_the_beginning_dtl():
    """A $50,000 reversal of a $30,000 beginning DTL reduces the DTL to $19,500; it must not leave the DTL
    untouched and book a $10,500 DTA."""
    from book_to_tax_engine import DeferredTaxRollforwardInput

    config = _config(
        adjustments=[
            AdjustmentEntry(
                label="Depreciation reversal",
                amount=Decimal("50000"),
                difference_type=DifferenceType.TEMPORARY,
                direction=AdjustmentDirection.ADD,
            )
        ],
        rollforward=DeferredTaxRollforwardInput(beginning_dtl=Decimal("30000")),
    )
    deferred = calculate_book_to_tax(config).deferred_tax
    assert deferred.ending_dtl == Decimal("19500.00")
    assert deferred.ending_dta == Decimal("0")


class TestCatalogConsistency:
    """A coded adjustment must keep its catalog nature."""

    def _with(self, **kwargs):
        entry = AdjustmentEntry(
            label="Fines",
            amount=Decimal("5000"),
            difference_type=kwargs.get("difference_type", DifferenceType.PERMANENT),
            direction=kwargs.get("direction", AdjustmentDirection.ADD),
            code="fines_penalties",
        )
        return _config(adjustments=[entry])

    def test_permanent_item_entered_as_temporary_is_rejected(self):
        """It reduced taxable income and created a $1,050 DTL."""
        with pytest.raises(BookToTaxInputError, match="permanent difference"):
            calculate_book_to_tax(self._with(difference_type=DifferenceType.TEMPORARY))

    def test_permanent_item_entered_in_the_wrong_direction_is_rejected(self):
        with pytest.raises(BookToTaxInputError, match="always added to"):
            calculate_book_to_tax(self._with(direction=AdjustmentDirection.SUBTRACT))

    def test_catalog_consistent_entry_is_accepted(self):
        assert calculate_book_to_tax(self._with()).schedule_m1 is not None


class TestDeferredTaxIncludesStateTax:
    """Federal 21% + state 5% x (1 - 21%) = 24.95%."""

    @staticmethod
    def _run(direction, state="0.05", **extra):
        timing = AdjustmentEntry("Timing", Decimal("100000"), DifferenceType.TEMPORARY, direction)
        return calculate_book_to_tax(
            BookToTaxConfig(
                tax_year=2025,
                book_pretax_income=Decimal("1000000"),
                total_assets=Decimal("5000000"),
                federal_tax_rate=Decimal("0.21"),
                state_tax_rate=Decimal(state),
                adjustments=[timing],
                **extra,
            )
        )

    @pytest.mark.parametrize("direction", list(AdjustmentDirection))
    def test_a_temporary_difference_does_not_change_the_effective_rate(self, direction):
        result = self._run(direction)
        assert result.tax_provision.total_tax_expense == Decimal("249500.00")
        assert result.tax_provision.effective_rate == Decimal("0.2495")

    def test_the_movement_uses_the_combined_rate(self):
        # Tax deducts 100,000 more: 900,000 x 5% = 45,000 state; 855,000 x 21% = 179,550 federal; 24,950 deferred.
        result = self._run(AdjustmentDirection.SUBTRACT)
        assert result.deferred_tax.tax_rate == Decimal("0.2495")
        assert result.deferred_tax.ending_dtl == Decimal("24950.00")
        assert result.tax_provision.current_state_tax == Decimal("45000.00")
        assert result.tax_provision.current_federal_tax == Decimal("179550.00")

    def test_without_a_state_rate_the_federal_rate_applies(self):
        result = self._run(AdjustmentDirection.SUBTRACT, state="0")
        assert result.deferred_tax.ending_dtl == Decimal("21000.00")

    def test_beginning_balances_carry_a_note_only_when_a_state_rate_applies(self):
        opening = {"rollforward": DeferredTaxRollforwardInput(beginning_dtl=Decimal("21000"))}
        assert BEGINNING_BALANCE_RATE_NOTE in self._run(AdjustmentDirection.ADD, **opening).tax_provision.limitations
        assert (
            BEGINNING_BALANCE_RATE_NOTE
            not in self._run(AdjustmentDirection.ADD, state="0", **opening).tax_provision.limitations
        )
