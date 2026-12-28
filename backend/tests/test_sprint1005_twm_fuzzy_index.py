"""Sprint 1005 (pre-launch order 15, item 15A): the three-way match fuzzy
fallback is indexed and returns exactly what the full scan returned.

``tests/reference_impls/three_way_fuzzy_before_order15.py`` holds the old fuzzy
phase verbatim. Every test here runs it and the engine on the same input and
requires the serialized results to be identical: every match, its invoice and
receipt, confidence, match type, variances, the unmatched lists, the summary,
and the order of all of them.

The candidate index (``shared.fuzzy_match.SimilarityCandidateIndex``) is also
checked directly against difflib: every string it leaves out must fail one of
``similarity_at_least``'s two guards in both argument orders, and the bound it
reports must be at least ``SequenceMatcher.ratio()`` in both orders.
"""

from __future__ import annotations

import json
import random
from decimal import Decimal
from difflib import SequenceMatcher

import pytest

from shared.fuzzy_match import SimilarityCandidateIndex
from tests.reference_impls.three_way_fuzzy_before_order15 import run_three_way_match_reference
from three_way_match_engine import Invoice, PurchaseOrder, Receipt, ThreeWayMatchConfig, run_three_way_match

# ---------------------------------------------------------------------------
# Generators (seeded)
# ---------------------------------------------------------------------------

VENDORS = [
    "Acme Supply Co",
    "ACME Supply Co.",
    "Acme Suply Co",
    "Supply Co Acme",
    "  Acme Supply Co ",
    "Global Parts Inc",
    "Global Part Inc",
    "Northwind Traders",
    "Northwind Trader",
    "Contoso Ltd",
    "",
    "   ",
    "Ünïcode Vendor GmbH",
]
AMOUNTS = ["100.00", "100.01", "100.005", "250.00", "99.99", "1000.00", "0.00", "-50.00", "1250.50"]
DATES = ["2026-01-15", "2026-01-16", "2026-02-15", "2026-03-31", "01/15/2026", "not a date", None, ""]
QUANTITIES = [0, 1, 2, 2.5, 10, 10.0, 11, -1]


def _vendor(rng: random.Random) -> str:
    if rng.random() < 0.15:
        base = rng.choice(VENDORS)
        if base.strip():
            i = rng.randrange(len(base))
            return base[:i] + rng.choice("abcxyz ") + base[i + 1 :]
    return rng.choice(VENDORS)


def _amount(rng: random.Random) -> Decimal:
    if rng.random() < 0.6:
        return Decimal(rng.choice(AMOUNTS))
    return Decimal(rng.randint(-1000, 200000)) / 100


def _row(rng: random.Random, k: int) -> int:
    # Mostly unique row numbers, sometimes a repeat (the engine keys consumption by row number).
    return rng.randint(2, k + 2) if rng.random() < 0.05 else k + 2


def random_documents(rng: random.Random, n_po: int, n_inv: int, n_rec: int):
    pos = [
        PurchaseOrder(
            po_number=rng.choice([None, "", f"PO-{rng.randint(1, 5)}", f"PO-{k}"]),
            vendor=_vendor(rng),
            quantity=rng.choice(QUANTITIES),
            total_amount=_amount(rng),
            unit_price=Decimal("1"),
            order_date=rng.choice(DATES),
            row_number=_row(rng, k),
        )
        for k in range(n_po)
    ]
    invs = [
        Invoice(
            invoice_number=f"INV-{k}",
            po_reference=rng.choice([None, "", f"PO-{rng.randint(1, 5)}", "X"]),
            vendor=_vendor(rng),
            quantity=rng.choice(QUANTITIES),
            total_amount=_amount(rng),
            unit_price=Decimal("1"),
            invoice_date=rng.choice(DATES),
            row_number=_row(rng, k),
        )
        for k in range(n_inv)
    ]
    recs = [
        Receipt(
            receipt_number=f"R-{k}",
            po_reference=rng.choice([None, "", f"PO-{rng.randint(1, 5)}"]),
            vendor=_vendor(rng),
            quantity_received=rng.choice(QUANTITIES),
            receipt_date=rng.choice(DATES),
            row_number=_row(rng, k),
        )
        for k in range(n_rec)
    ]
    return pos, invs, recs


def random_config(rng: random.Random) -> ThreeWayMatchConfig:
    return ThreeWayMatchConfig(
        amount_tolerance=rng.choice([0.0, 0.01, 1.0, 50.0]),
        quantity_tolerance=rng.choice([0.0, 0.5, 1.0]),
        date_window_days=rng.choice([0, 1, 7, 30, 365]),
        fuzzy_vendor_threshold=rng.choice([0.0, 0.5, 0.6, 0.85, 0.9, 1.0, 1.01]),
        fuzzy_composite_threshold=rng.choice([0.0, 0.3, 0.5, 0.7, 0.9, 1.0]),
    )


def serialized(result) -> str:
    # Sprint 1097: the reference builds no methodology record (and a record states its run time).
    return json.dumps({k: v for k, v in result.to_dict().items() if k != "methodology"}, default=str)


def assert_same_as_reference(pos, invs, recs, config=None) -> None:
    expected = serialized(run_three_way_match_reference(pos, invs, recs, config))
    actual = serialized(run_three_way_match(pos, invs, recs, config))
    assert actual == expected


# ---------------------------------------------------------------------------
# Engine against the verbatim old fuzzy phase
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("seed", range(150))
def test_random_populations_match_reference(seed: int) -> None:
    rng = random.Random(seed)
    pos, invs, recs = random_documents(rng, rng.randint(0, 40), rng.randint(0, 40), rng.randint(0, 40))
    assert_same_as_reference(pos, invs, recs, random_config(rng))


@pytest.mark.parametrize("seed", range(20))
def test_default_config_larger_populations_match_reference(seed: int) -> None:
    rng = random.Random(10_000 + seed)
    pos, invs, recs = random_documents(rng, 150, 150, 150)
    assert_same_as_reference(pos, invs, recs)


def _paired(rng: random.Random, n: int, vendor: str | None = None):
    """POs with near-copy invoices and receipts in shuffled order (real fuzzy matches, many ties)."""
    pos, _, _ = random_documents(rng, n, 0, 0)
    for po in pos:
        po.po_number = None
        if vendor is not None:
            po.vendor = vendor
    invs, recs = [], []
    for k, p in enumerate(rng.sample(range(n), n)):
        po = pos[p]
        amount = po.total_amount if rng.random() < 0.6 else po.total_amount + Decimal(rng.randint(-500, 500)) / 100
        invs.append(
            Invoice(
                invoice_number=f"INV-{k}",
                vendor=po.vendor,
                quantity=po.quantity,
                total_amount=amount,
                invoice_date=po.order_date,
                row_number=k + 2,
            )
        )
    for k, p in enumerate(rng.sample(range(n), n)):
        po = pos[p]
        recs.append(Receipt(receipt_number=f"R-{k}", vendor=po.vendor, quantity_received=po.quantity, row_number=k + 2))
    return pos, invs, recs


@pytest.mark.parametrize("vendor", [None, "Acme Supply Co"])
def test_paired_documents_match_reference(vendor: str | None) -> None:
    rng = random.Random(7)
    pos, invs, recs = _paired(rng, 300, vendor)
    assert_same_as_reference(pos, invs, recs)
    assert_same_as_reference(
        pos, invs, recs, ThreeWayMatchConfig(fuzzy_vendor_threshold=0.6, fuzzy_composite_threshold=0.5)
    )


def test_tied_scores_pick_the_earliest_document() -> None:
    """Identical candidates: the old scan kept the first in input order."""
    pos = [PurchaseOrder(vendor="Acme", total_amount=Decimal("100"), quantity=1, row_number=2)]
    invs = [
        Invoice(invoice_number=f"I{k}", vendor="Acme", total_amount=Decimal("100"), row_number=k + 2) for k in range(5)
    ]
    recs = [Receipt(receipt_number=f"R{k}", vendor="acme ", quantity_received=1, row_number=k + 2) for k in range(5)]
    result = run_three_way_match(pos, invs, recs)
    assert result.full_matches[0].invoice.invoice_number == "I0"
    assert result.full_matches[0].receipt.receipt_number == "R0"
    assert_same_as_reference(pos, invs, recs)


def test_non_finite_quantities_match_reference() -> None:
    """A NaN or infinite quantity cannot be ordered; that group is scanned in full."""
    rng = random.Random(3)
    pos, invs, recs = random_documents(rng, 30, 30, 30)
    recs[3].quantity_received = float("nan")
    recs[7].quantity_received = float("inf")
    pos[0].quantity = float("nan")
    assert_same_as_reference(pos, invs, recs)


def test_fuzzy_disabled_is_unchanged() -> None:
    rng = random.Random(4)
    pos, invs, recs = random_documents(rng, 30, 30, 30)
    assert_same_as_reference(pos, invs, recs, ThreeWayMatchConfig(enable_fuzzy_matching=False))


# ---------------------------------------------------------------------------
# The candidate index against difflib
# ---------------------------------------------------------------------------


def _passes_guards(a: str, b: str, threshold: float) -> bool:
    matcher = SequenceMatcher(None, a, b)
    return not (matcher.real_quick_ratio() < threshold or matcher.quick_ratio() < threshold)


ALPHABETS = ["ab", "abc", "abcde ", "abcdefghijklmnop", "aaaab", "".join(chr(0x4E00 + k) for k in range(300))]
THRESHOLDS = [0.0, -1.0, 0.3, 0.5, 2 / 3, 0.75, 0.8, 0.8000000000000002, 0.85, 0.9, 0.95, 1.0, 1.1]


@pytest.mark.parametrize("seed", range(60))
def test_index_keeps_every_string_that_passes_the_guards(seed: int) -> None:
    rng = random.Random(seed)
    alphabet = rng.choice(ALPHABETS)
    max_len = rng.choice([5, 12, 30])
    strings = ["".join(rng.choice(alphabet) for _ in range(rng.randint(0, max_len))) for _ in range(rng.randint(1, 40))]
    threshold = rng.choice(THRESHOLDS)
    index = SimilarityCandidateIndex(strings, threshold)
    queries = strings + ["".join(rng.choice(alphabet + "xyz") for _ in range(rng.randint(0, 30))) for _ in range(8)]
    for query in queries:
        with_bounds = index.candidates_with_bounds(query)
        kept = {i for i, _ in with_bounds}
        assert index.candidates(query) == sorted(kept)
        for i, s in enumerate(strings):
            if _passes_guards(query, s, threshold) or _passes_guards(s, query, threshold):
                assert i in kept, (query, s, threshold)
        for i, bound in with_bounds:
            s = strings[i]
            assert SequenceMatcher(None, query, s).ratio() <= bound
            assert SequenceMatcher(None, s, query).ratio() <= bound


def test_index_on_a_large_alphabet_uses_an_upper_bound() -> None:
    """More than 160 distinct characters share one count column; nothing that passes is lost."""
    rng = random.Random(11)
    alphabet = [chr(0x4E00 + k) for k in range(400)]
    strings = ["".join(rng.choice(alphabet) for _ in range(rng.randint(1, 20))) for _ in range(200)]
    strings += [s[:-1] + rng.choice(alphabet) for s in strings[:50]]
    index = SimilarityCandidateIndex(strings, 0.8)
    for query in strings[:80]:
        kept = set(index.candidates(query))
        for i, s in enumerate(strings):
            if _passes_guards(query, s, 0.8) or _passes_guards(s, query, 0.8):
                assert i in kept
