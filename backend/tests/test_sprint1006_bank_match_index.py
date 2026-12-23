"""Sprint 1006 (pre-launch order 15, item 15B): bank reconciliation's
one-to-one pass finds each bank row's ledger entry through an index and
consumes exactly the entry the old copy-and-sort scan consumed.

``tests/reference_impls/bank_matching_before_order15.py`` holds the old
``match_transactions`` (with its own copy of the old split pass) verbatim.
Every test runs it and the engine on the same input and requires identical
serialized output: every match, which ledger entry each bank row took, the
unmatched rows, the split matches and the order of all of them.
"""

from __future__ import annotations

import json
import random
from decimal import Decimal

import pytest

from bank_reconciliation import BankRecConfig, BankTransaction, LedgerTransaction, match_transactions
from tests.reference_impls.bank_matching_before_order15 import match_transactions_reference

AMOUNTS = [
    "34.12",
    "34.13",
    "34.11",
    "34.125",
    "34.115",
    "34.1249",
    "34.1351",
    "-34.12",
    "-34.13",
    "0",
    "0.004",
    "-0.004",
    "0.005",
    "-0.005",
    "100.00",
    "99.99",
    "1250.50",
    "-1250.50",
]
DATES = ["2026-03-01", "2026-03-02", "2026-03-03", "2026-03-31", "03/02/2026", None, "", "not a date"]


def _amount(rng: random.Random) -> Decimal:
    if rng.random() < 0.75:
        return Decimal(rng.choice(AMOUNTS))
    return Decimal(rng.randint(-20000, 20000)) / 100


def random_rows(rng: random.Random, n_bank: int, n_ledger: int):
    bank = [
        BankTransaction(date=rng.choice(DATES), description=f"b{k}", amount=_amount(rng), row_number=k + 2)
        for k in range(n_bank)
    ]
    ledger = [
        LedgerTransaction(date=rng.choice(DATES), description=f"l{k}", amount=_amount(rng), row_number=k + 2)
        for k in range(n_ledger)
    ]
    return bank, ledger


def random_config(rng: random.Random) -> BankRecConfig:
    return BankRecConfig(
        amount_tolerance=rng.choice(["0", "0.001", "0.005", "0.01", "0.015", "0.05", "1.00"]),
        date_tolerance_days=rng.choice([-1, 0, 0, 1, 3, 30, 10**10]),
    )


def serialized(matches) -> str:
    return json.dumps([m.to_dict() for m in matches], default=str)


def assert_same_as_reference(bank, ledger, config=None) -> None:
    expected = serialized(match_transactions_reference(bank, ledger, config))
    actual = serialized(match_transactions(bank, ledger, config))
    assert actual == expected


@pytest.mark.parametrize("seed", range(200))
def test_random_rows_match_reference(seed: int) -> None:
    rng = random.Random(seed)
    bank, ledger = random_rows(rng, rng.randint(0, 50), rng.randint(0, 50))
    assert_same_as_reference(bank, ledger, random_config(rng))


@pytest.mark.parametrize("seed", range(10))
def test_larger_random_rows_match_reference(seed: int) -> None:
    rng = random.Random(1_000 + seed)
    bank, ledger = random_rows(rng, 400, 400)
    assert_same_as_reference(bank, ledger, random_config(rng))


def _identical(n: int, amount: str = "34.12", day: str | None = "2026-03-31"):
    bank = [BankTransaction(date=day, amount=Decimal(amount), row_number=k + 2) for k in range(n)]
    ledger = [LedgerTransaction(date=day, amount=Decimal(amount), row_number=k + 2) for k in range(n)]
    return bank, ledger


def test_identical_amounts_on_one_date_match_reference() -> None:
    """The review's case: one amount, one date, every row the same."""
    bank, ledger = _identical(1000)
    assert_same_as_reference(bank, ledger)
    matches = match_transactions(bank, ledger)
    # Each bank row takes the earliest open ledger row, as the old scan did.
    pairs = [(m.bank_txn.row_number, m.ledger_txn.row_number) for m in matches]
    assert pairs == [(k + 2, k + 2) for k in range(1000)]


def test_missing_dates_match_reference() -> None:
    rng = random.Random(5)
    bank, ledger = _identical(600)
    for txn in bank + ledger:
        if rng.random() < 0.4:
            txn.date = rng.choice([None, "", "garbage"])
        elif rng.random() < 0.3:
            txn.date = "2026-03-30"
    for days in (-1, 0, 1, 3):
        assert_same_as_reference(bank, ledger, BankRecConfig(date_tolerance_days=days))


def test_one_cent_differences_match_reference() -> None:
    rng = random.Random(6)
    amounts = ["34.12", "34.13", "34.11", "34.125", "34.115", "34.1249", "34.1351", "34.10", "34.14"]
    bank = [
        BankTransaction(date=rng.choice(["2026-03-31", None]), amount=Decimal(rng.choice(amounts)), row_number=k + 2)
        for k in range(500)
    ]
    ledger = [
        LedgerTransaction(date=rng.choice(["2026-03-31", None]), amount=Decimal(rng.choice(amounts)), row_number=k + 2)
        for k in range(500)
    ]
    for tolerance in ("0", "0.005", "0.01", "0.02"):
        assert_same_as_reference(bank, ledger, BankRecConfig(amount_tolerance=tolerance))


def test_larger_amount_wins_and_ties_keep_ledger_order() -> None:
    """Candidate order: larger abs(amount) first, then cent key, then ledger order."""
    bank = [BankTransaction(date="2026-03-31", amount=Decimal("34.12"), row_number=2)]
    ledger = [
        LedgerTransaction(date="2026-03-31", amount=Decimal("34.11"), row_number=2),
        LedgerTransaction(date="2026-03-31", amount=Decimal("34.13"), row_number=3),
        LedgerTransaction(date="2026-03-31", amount=Decimal("34.13"), row_number=4),
    ]
    matches = match_transactions(bank, ledger, BankRecConfig(amount_tolerance="0.01"))
    assert matches[0].ledger_txn.row_number == 3
    assert_same_as_reference(bank, ledger, BankRecConfig(amount_tolerance="0.01"))
