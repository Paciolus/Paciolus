"""Sprint 1007 (pre-launch order 15, item 15C): the bank rec split pass reads
its candidate pool from an index and searches combinations with lossless
pruning, and returns exactly what the old pass returned.

``tests/reference_impls/bank_matching_before_order15.py`` holds the old
``match_transactions``, ``_split_match_pass`` and ``_find_split_subset``
verbatim. The tests require identical serialized output: which bank items
became splits, their pieces and piece order, ``split_search_limited`` flags,
the remaining unmatched rows, and the order of all of them. The split search
is also compared on its own, subset for subset.
"""

from __future__ import annotations

import json
import random
from decimal import Decimal

import pytest

from bank_reconciliation import (
    BankRecConfig,
    BankTransaction,
    LedgerTransaction,
    _find_split_subset,
    match_transactions,
    split_search_disclosure,
)
from tests.reference_impls.bank_matching_before_order15 import (
    _find_split_subset as reference_find_split_subset,
)
from tests.reference_impls.bank_matching_before_order15 import match_transactions_reference

DAYS = [f"2026-03-{d:02d}" for d in range(1, 11)]


def _day(rng: random.Random, undated: float = 0.15) -> str | None:
    if rng.random() < undated:
        return rng.choice([None, "", "not a date"])
    return rng.choice(DAYS)


def split_population(rng: random.Random, n_bank: int):
    """Bank items that are 2-5 ledger pieces (some real, some off by a little), plus zero and wrong-sign noise."""
    bank: list[BankTransaction] = []
    ledger: list[LedgerTransaction] = []
    for _ in range(n_bank):
        day = _day(rng)
        sign = rng.choice([1, 1, -1])
        parts = [Decimal(rng.randint(1, 30000)) / 100 for _ in range(rng.randint(2, 5))]
        drift = rng.choice([Decimal("0"), Decimal("0"), Decimal("0.01"), Decimal("0.02"), Decimal("5")])
        bank.append(BankTransaction(date=day, amount=(sum(parts) + drift) * sign, row_number=len(bank) + 2))
        for part in parts:
            piece_day = day if rng.random() < 0.6 else _day(rng)
            ledger.append(LedgerTransaction(date=piece_day, amount=part * sign, row_number=len(ledger) + 2))
    for _ in range(rng.randint(0, n_bank)):
        amount = rng.choice([Decimal("0"), Decimal(rng.randint(-50000, 50000)) / 100])
        ledger.append(LedgerTransaction(date=_day(rng), amount=amount, row_number=len(ledger) + 2))
    if rng.random() < 0.3:
        bank.append(BankTransaction(date=_day(rng), amount=Decimal("0"), row_number=len(bank) + 2))
    rng.shuffle(ledger)
    return bank, ledger


def random_config(rng: random.Random) -> BankRecConfig:
    return BankRecConfig(
        amount_tolerance=rng.choice(["0", "0.01", "0.02", "1.00"]),
        date_tolerance_days=rng.choice([-1, 0, 0, 1, 2, 5, 10**10]),
        split_match_max_candidates=rng.choice([2, 3, 4, 6, 20]),
    )


def serialized(matches) -> str:
    return json.dumps([m.to_dict() for m in matches], default=str)


def assert_same_as_reference(bank, ledger, config=None) -> None:
    expected = match_transactions_reference(bank, ledger, config)
    actual = match_transactions(bank, ledger, config)
    assert serialized(actual) == serialized(expected)
    cfg = config or BankRecConfig()
    assert split_search_disclosure(actual, cfg) == split_search_disclosure(expected, cfg)


@pytest.mark.parametrize("seed", range(150))
def test_random_split_populations_match_reference(seed: int) -> None:
    rng = random.Random(seed)
    bank, ledger = split_population(rng, rng.randint(1, 25))
    assert_same_as_reference(bank, ledger, random_config(rng))


@pytest.mark.parametrize("seed", range(6))
def test_larger_split_populations_match_reference(seed: int) -> None:
    rng = random.Random(500 + seed)
    bank, ledger = split_population(rng, 150)
    assert_same_as_reference(bank, ledger, random_config(rng))


def test_all_rejected_matches_reference() -> None:
    """The review's case: every ledger amount is too large to be a piece of any bank amount."""
    rng = random.Random(9)
    bank = [
        BankTransaction(date="2026-03-31", amount=Decimal(rng.randint(1000, 9999)) / 100, row_number=k + 2)
        for k in range(300)
    ]
    ledger = [
        LedgerTransaction(date="2026-03-31", amount=Decimal(rng.randint(100000, 999999)) / 100, row_number=k + 2)
        for k in range(300)
    ]
    assert_same_as_reference(bank, ledger)
    assert not any(m.match_type.value == "split" for m in match_transactions(bank, ledger))


def test_cap_ranking_and_undated_items_match_reference() -> None:
    """More eligible pieces than the cap: nearest date first, undated last, larger pieces, then ledger order."""
    bank = [
        BankTransaction(date="2026-03-05", amount=Decimal("100.00"), row_number=2),
        BankTransaction(date=None, amount=Decimal("100.00"), row_number=3),
    ]
    ledger = [
        LedgerTransaction(date=day, amount=Decimal(amount), row_number=k + 2)
        for k, (day, amount) in enumerate(
            [
                ("2026-03-01", "70.00"),
                (None, "30.00"),
                ("2026-03-04", "10.00"),
                ("2026-03-06", "10.00"),
                ("2026-03-05", "45.00"),
                ("2026-03-09", "55.00"),
                ("", "60.00"),
                ("2026-03-05", "45.00"),
            ]
        )
    ]
    for cap in (2, 3, 4, 5, 8):
        for days in (0, 1, 4, 10):
            assert_same_as_reference(
                bank, ledger, BankRecConfig(split_match_max_candidates=cap, date_tolerance_days=days)
            )


def _random_candidates(rng: random.Random, n: int, sign: int, digits: int) -> list[tuple[int, LedgerTransaction]]:
    out = []
    for k in range(n):
        if digits == 2:
            amount = Decimal(rng.randint(1, 20000)) / 100
        else:  # many digits: sums no longer exact at 28 digits, so the exhaustive loop runs
            amount = Decimal(rng.randint(1, 10**digits)) / Decimal(10 ** (digits - 3))
        out.append((k, LedgerTransaction(amount=amount * sign, row_number=k + 2)))
    if rng.random() < 0.1 and out:
        k = rng.randrange(len(out))
        out[k] = (k, LedgerTransaction(amount=-out[k][1].amount, row_number=k + 2))  # mixed signs
    return out


@pytest.mark.parametrize("seed", range(300))
def test_split_search_returns_the_same_subset(seed: int) -> None:
    rng = random.Random(seed)
    sign = rng.choice([1, -1])
    candidates = _random_candidates(rng, rng.randint(0, 20), sign, rng.choice([2, 2, 2, 30]))
    if candidates and rng.random() < 0.7:
        picked = rng.sample(candidates, min(len(candidates), rng.randint(2, 4)))
        target = sum((c[1].amount for c in picked), Decimal("0")) + Decimal(rng.choice(["0", "0.01", "-0.01", "3"]))
    else:
        target = Decimal(rng.randint(1, 100000)) / 100 * sign
    tolerance = Decimal(rng.choice(["0", "0.01", "0.02"]))
    max_size = rng.choice([1, 2, 3, 4, 5])
    expected = reference_find_split_subset(target, candidates, tolerance, max_size)
    actual = _find_split_subset(target, candidates, tolerance, max_size)
    assert actual == expected
