"""Sprint 1161: monetary decisions and presented amounts that went through binary floating point.

Depreciation recalculation (F-002), checkout analytics (F-003), the PDF's Dr / Cr marker (F-004) and
the monetary float use reviewed with them, from Codex's full sweep of 2026-12-30. Every asset here is
measured to an explicit reference date, so nothing ages.
"""

from __future__ import annotations

from datetime import date, timedelta
from decimal import ROUND_CEILING, ROUND_FLOOR, Decimal, localcontext
from types import SimpleNamespace
from unittest.mock import patch

import pytest

from billing.subscription_manager import _extract_billing_interval, base_plan_interval
from billing.webhook_handler import handle_checkout_completed
from multi_period_comparison import SignificanceTier, compare_three_periods, compare_trial_balances, resolve_de_minimis
from pdf.sections.diagnostic import _balance_side
from pdf.sections.ratios import render_ratios
from pdf.styles import create_classical_styles
from population_profile_memo import _describe_distribution
from services.audit.fixed_asset_testing.analysis import (
    FixedAssetEntry,
    FixedAssetTestingConfig,
    _expected_accumulated,
)
from services.audit.fixed_asset_testing.analysis import test_depreciation_recalculation as recalculate
from subscription_model import BillingEvent, BillingInterval, Subscription

CENT = Decimal("0.01")

# ───────────────────────── F-002: depreciation recalculation ─────────────────────────

AS_OF = date(2025, 12, 31)
FOUR_YEARS = 1461  # exactly 4 x 365.25 days: acquired 31 December, so the half-year convention is further off


def _flag(cost, reported, life, method, *, days=FOUR_YEARS, residual="0"):
    entry = FixedAssetEntry(
        asset_id="FA1",
        cost=Decimal(cost),
        accumulated_depreciation=Decimal(reported),
        acquisition_date=(AS_OF - timedelta(days=days)).isoformat(),
        useful_life=float(life),
        depreciation_method=method,
        residual_value=Decimal(residual),
    )
    config = FixedAssetTestingConfig(reference_date=AS_OF, reference_date_source="as_of_date")
    result = recalculate([entry], config)
    assert not result.skipped
    return result.flagged_entries[0] if result.flagged_entries else None


SL, DB150, DDB = "Straight-Line", "150% Declining Balance", "Double Declining Balance"

# cost, life, method, residual, reported at the tolerance, reported at the HIGH cutoff
BOUNDARIES = [
    pytest.param("1200", 6, SL, "0", "760.00", "600.00", id="straight-line"),
    pytest.param("10000", 5, DB150, "0", "6459.15", "5699.25", id="150-declining"),
    pytest.param("10000", 10, DDB, "0", "5018.40", "4428.00", id="200-declining"),
    pytest.param("10000", 10, DDB, "5000", "4250.00", "3750.00", id="200-declining-salvage-cap"),
]


@pytest.mark.parametrize(("cost", "life", "method", "residual", "tolerance", "high"), BOUNDARIES)
def test_a_variance_is_judged_exactly_at_each_cutoff(cost, life, method, residual, tolerance, high):
    def severity(reported):
        flag = _flag(cost, reported, life, method, residual=residual)
        return flag.severity.value if flag else None

    # Under-depreciated, so a cent less reported is a cent more variance. Both cutoffs are exclusive.
    at, cutoff = Decimal(tolerance), Decimal(high)
    assert [severity(at + CENT), severity(at), severity(at - CENT)] == [None, None, "medium"]
    assert [severity(cutoff + CENT), severity(cutoff), severity(cutoff - CENT)] == ["medium", "medium", "high"]


def test_a_cutoff_is_exact_when_the_yearly_charge_is_not():
    # 2,000 / 6 years = 333.33... a year; 25% under 1,333.33... is exactly 1,000.00
    assert _flag("2000", "1000.00", 6, SL).severity.value == "medium"
    assert _flag("2000", "999.99", 6, SL).severity.value == "high"


@pytest.mark.parametrize("days", [100, 1000, 1461, 2060])
@pytest.mark.parametrize("factor", [None, "1.5", "2"])
def test_fractional_years_keep_their_digits(days, factor):
    cost, life = Decimal("6507717048426.37"), Decimal("10")
    with localcontext(prec=80):
        years = Decimal(days) / Decimal("365.25")
        if factor is None:
            exact = cost / life * years
        else:  # a different route from the engine's: exp(t x ln q)
            exact = cost * (1 - ((1 - Decimal(factor) / life).ln() * years).exp())
    with localcontext(prec=50):
        amount, divisor = _expected_accumulated(cost, cost, life, Decimal(factor) if factor else None, days)
        assert abs(amount / divisor - exact) < Decimal("1e-30")


def test_a_fractional_year_variance_falls_on_the_right_side():
    # 85% of the expected amount, to the cent either side, 5.14 years in. Bought in November, so the
    # half-year convention expects more and excuses neither.
    cost, days = Decimal("2841964097233"), 1877
    with localcontext(prec=80):
        exact = cost * (1 - (Decimal("0.8").ln() * Decimal(days) / Decimal("365.25")).exp())
        limit = exact * Decimal("0.85")
    assert _flag(cost, limit.quantize(CENT, rounding=ROUND_CEILING), 10, DDB, days=days) is None
    assert _flag(cost, limit.quantize(CENT, rounding=ROUND_FLOOR), 10, DDB, days=days) is not None


@pytest.mark.parametrize("method", [SL, DB150, DDB])
def test_expected_depreciation_stops_at_the_depreciable_base(method):
    flag = _flag("10000", "1000", 3, method, residual="4000")  # 4 years into a 3-year life
    assert flag.details["expected_accum"] == 6000.0


@pytest.mark.parametrize("method", [SL, DDB])
def test_a_life_that_is_not_a_finite_number_is_not_flagged(method):
    assert _flag("10000", "1", "inf", method) is None  # the register parser reads "$inf" as infinity


def test_the_closer_convention_is_chosen_when_both_are_close():
    # 40.00 a day: actual days expect 58,440 (1,461 days), half-year 65,720 (1,643 days from 2 July 2021).
    actual, half_year = Decimal(58440), Decimal(65720)
    with localcontext(prec=50):
        equal = 2 * actual * half_year / (actual + half_year)  # the same relative variance under both
    below = _flag("146100", equal.quantize(CENT, rounding=ROUND_FLOOR), 10, SL)
    above = _flag("146100", equal.quantize(CENT, rounding=ROUND_CEILING), 10, SL)
    assert (below.details["convention"], below.details["expected_accum"]) == ("actual days", 58440.0)
    assert (above.details["convention"], above.details["expected_accum"]) == ("half-year", 65720.0)


# ───────────────────────── F-003: checkout analytics ─────────────────────────

SEAT = {"price": {"id": "price_seat"}, "plan": {"interval": "month"}, "quantity": 3}


def _base(interval):
    return {"price": {"id": "price_solo"}, "plan": {"interval": interval} if interval else {}}


@pytest.fixture
def checkout(db_session, make_user):
    """Run a completed checkout; return the recorded analytics events and the synced subscription."""

    def run(items):
        user = make_user(email="sprint1161@example.com")
        stripe_sub = {"id": "sub_1161", "status": "active", "customer": "cus_1161", "items": {"data": items}}
        event = {
            "metadata": {"paciolus_user_id": str(user.id)},
            "subscription": "sub_1161",
            "customer": "cus_1161",
        }
        with (
            patch("billing.stripe_client.get_stripe") as stripe,
            patch("billing.price_config.get_all_seat_price_ids", return_value={"price_seat"}),
            patch(
                "billing.price_config._load_stripe_price_ids",
                return_value={"solo": {"monthly": "price_solo", "annual": "price_solo"}},
            ),
        ):
            stripe.return_value.Subscription.retrieve.return_value = stripe_sub
            handle_checkout_completed(db_session, event)
        events = db_session.query(BillingEvent).filter(BillingEvent.user_id == user.id).all()
        return events, db_session.query(Subscription).filter(Subscription.user_id == user.id).first()

    return run


@pytest.mark.parametrize(("stripe_interval", "recorded"), [("year", "annual"), ("month", "monthly")])
@pytest.mark.parametrize("seat_first", [True, False])
def test_the_event_carries_the_base_plan_interval_in_either_order(checkout, stripe_interval, recorded, seat_first):
    seat = {**SEAT, "plan": {"interval": "month" if stripe_interval == "year" else "year"}}
    items = [seat, _base(stripe_interval)] if seat_first else [_base(stripe_interval), seat]
    events, sub = checkout(items)
    assert [e.interval for e in events] == [recorded]
    assert sub.billing_interval.value == recorded


def test_a_missing_interval_is_recorded_as_missing(checkout, caplog):
    events, sub = checkout([SEAT, _base(None)])
    assert [(e.tier, e.interval) for e in events] == [("solo", None)]
    assert "no billing interval" in caplog.text
    assert sub is not None  # the checkout itself completed


@pytest.mark.parametrize("items", [[], [SEAT]], ids=["empty", "seat-only"])
def test_no_base_plan_ends_without_an_error_or_an_event(checkout, items):
    assert checkout(items) == ([], None)  # no plan can be read, so nothing is synced


def test_the_analytics_interval_never_defaults_and_the_sync_keeps_its_default():
    with patch("billing.price_config.get_all_seat_price_ids", return_value={"price_seat"}):
        for items in ([], [SEAT], [_base(None)], [_base("week")], [{"price": {"id": "price_solo"}, "plan": None}]):
            assert base_plan_interval(items) is None
            assert _extract_billing_interval(items) == BillingInterval.MONTHLY
        assert base_plan_interval([SEAT, _base("year")]) == BillingInterval.ANNUAL
        assert _extract_billing_interval([{**SEAT, "plan": {"interval": "year"}}]) == BillingInterval.ANNUAL


# ───────────────────────── F-004: the PDF's Dr / Cr marker ─────────────────────────

BIG, BIGGER = "1000000000000000.00", "1000000000000000.01"


@pytest.mark.parametrize(
    ("row", "side"),
    [
        ({"debit": BIGGER, "credit": BIG}, " Dr"),
        ({"debit": BIG, "credit": BIGGER}, " Cr"),
        ({"debit": Decimal(BIGGER), "credit": Decimal(BIG)}, " Dr"),
        ({"debit": BIG, "credit": BIG}, ""),
        ({"debit": "100", "credit": 100.0}, ""),
        ({"debit": 0.1, "credit": "0.1"}, ""),
        ({"debit": "250.00"}, " Dr"),
        ({"credit": "250.00"}, " Cr"),
        ({"debit": None, "credit": 5}, " Cr"),
        ({"debit": "", "credit": "0"}, ""),
        ({"amount": "23400.00"}, ""),  # unsigned: the side is unknown
        ({"amount": "-23400.00"}, " Cr"),
        ({"amount": 0}, ""),
        ({}, ""),
    ],
)
def test_the_side_is_read_from_the_exact_amounts(row, side):
    assert _balance_side(row) == side


# ───────────────────────── Reviewed candidates that are money ─────────────────────────


def _period(balance):
    return [{"account": "1000 Cash", "type": "asset", "debit": balance, "credit": 0}]


def _movement(prior, current, materiality=0.0):
    return compare_trial_balances(prior, current, materiality_threshold=materiality).all_movements[0]


def test_a_movement_of_exactly_the_threshold_is_significant():
    # 70,100.87 - 60,100.87 is 9,999.999999999993 in binary
    movement = _movement(_period(60100.87), _period(70100.87), 10000)
    assert movement.change_amount == 10000.0
    assert movement.significance == SignificanceTier.MATERIAL


def test_a_budget_variance_of_exactly_the_threshold_is_material():
    current = _period(70100.87)
    result = compare_three_periods(current, current, _period(60100.87), materiality_threshold=10000).to_dict()
    assert result["all_movements"][0]["budget_variance"]["variance_significance"] == "material"


def test_a_cent_on_a_large_balance_is_a_movement():
    prior, current = "900000000000000.00", "900000000000000.01"
    movement = _movement(_period(prior), _period(current))
    assert (movement.movement_type.value, movement.change_amount) == ("increase", 0.01)


def test_the_de_minimis_floor_is_exact():
    assert resolve_de_minimis(4655.80) == (232.79, "five_percent_of_materiality")  # 232.79000000000002 in binary
    # 232.79 is not below the floor, so a new account of that amount stays significant
    new = _movement([], _period(232.79), 4655.80)
    assert new.significance == SignificanceTier.SIGNIFICANT


def test_the_interquartile_range_is_printed_to_the_cent():
    text = _describe_distribution(
        {
            "account_count": 4,
            "mean_abs_balance": 1.0,
            "median_abs_balance": 1.0,
            "std_dev_abs_balance": 1.0,
            "max_abs_balance": 1.0,
            "p25": 7179412317397.77,
            "p75": 319541132366050.6,
        }
    )
    assert "interquartile range $312,361,720,048,652.83." in text  # was ...652.88


def test_the_unclosed_earnings_note_is_printed_to_the_cent():
    statements = SimpleNamespace(
        balance_sheet=[],
        total_assets=Decimal("900000000000000.07"),
        total_liabilities=Decimal("300000000000000.00"),
        total_equity=Decimal("100000000000000.00"),
        total_revenue=Decimal("600000000000000.00"),
        gross_profit=None,
        operating_income=None,
        net_income=Decimal("500000000000000.07"),
        depreciation_amount=Decimal("0"),
        interest_expense=Decimal("0"),
        has_prior_period=False,
    )
    story: list = []
    render_ratios(story, create_classical_styles(), statements)
    text = " ".join(getattr(f, "text", "") for f in story)
    assert "Equity includes $500,000,000,000,000.07 of unclosed" in text
    assert "0.50x" in text
