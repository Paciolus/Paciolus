"""Sprint 996: AP fuzzy duplicates and JE unusual account combinations without
the pair blow-ups, and with results identical to the old all-pairs code.

The reference functions below are the pre-Sprint-996 implementations, kept
verbatim in logic, so every randomized case compares field for field and in
order against what the old code produced.
"""

import random
import tracemalloc
from datetime import date, timedelta
from decimal import Decimal

import pytest

from services.audit.ap_testing import analysis as ap
from services.audit.ap_testing.analysis import (
    APPayment,
    APTestingConfig,
    FlaggedPayment,
    Severity,
    _recurring_rows,
)
from services.audit.ap_testing.analysis import test_fuzzy_duplicate_payments as run_fuzzy
from services.audit.je_testing.analysis import (
    JETestingConfig,
    JournalEntry,
)
from services.audit.je_testing.analysis import test_unusual_account_combinations as run_combos
from shared.monetary import quantize_monetary
from shared.parsing_helpers import parse_date

D0 = date(2026, 1, 1)


def _d(n: int) -> str:
    return (D0 + timedelta(days=n)).isoformat()


# ---------------------------------------------------------------------------
# Reference (pre-Sprint-996) implementations
# ---------------------------------------------------------------------------


def _ref_recurring_rows(group: list[APPayment], tolerance: Decimal) -> set[int]:
    by_amount: dict[Decimal, list[APPayment]] = {}
    for p in group:
        anchor = next((k for k in by_amount if abs(k - p.amount) <= tolerance), p.amount)
        by_amount.setdefault(anchor, []).append(p)
    rows: set[int] = set()
    for series in by_amount.values():
        dated = sorted(((d, p) for p in series if (d := parse_date(p.payment_date)) is not None), key=lambda dp: dp[0])
        if len(dated) < 3:
            continue
        gaps = [(dated[k][0] - dated[k - 1][0]).days for k in range(1, len(dated))]
        if all(g >= 25 for g in gaps):
            rows.update(p.row_number for _, p in dated)
    return rows


def _ref_fuzzy(payments: list[APPayment], config: APTestingConfig) -> list[tuple]:
    flagged = []
    vendor_groups: dict[str, list[APPayment]] = {}
    for p in payments:
        key = p.vendor_name.lower().strip()
        if key:
            vendor_groups.setdefault(key, []).append(p)
    tolerance = Decimal(str(config.duplicate_tolerance))
    for vendor, group in vendor_groups.items():
        if len(group) < 2:
            continue
        recurring = _ref_recurring_rows(group, tolerance)
        for i in range(len(group)):
            for j in range(i + 1, len(group)):
                a, b = group[i], group[j]
                if abs(a.amount - b.amount) > tolerance:
                    continue
                if a.row_number in recurring and b.row_number in recurring:
                    continue
                date_a = parse_date(a.payment_date)
                date_b = parse_date(b.payment_date)
                if not date_a or not date_b or date_a == date_b:
                    continue
                days_apart = abs((date_a - date_b).days)
                if days_apart > config.duplicate_days_window:
                    continue
                severity = Severity.HIGH if abs(a.amount) > 10000 else Severity.MEDIUM
                for p in (a, b):
                    flagged.append(
                        (
                            id(p),
                            p.row_number,
                            severity,
                            f"Near-duplicate: vendor={p.vendor_name}, "
                            f"amount=${quantize_monetary(abs(p.amount)):,.2f}, {days_apart} days apart",
                            {
                                "vendor": vendor,
                                "amount": quantize_monetary(p.amount),
                                "days_apart": days_apart,
                                "matched_row": b.row_number if p is a else a.row_number,
                            },
                        )
                    )
    seen: set[int] = set()
    out = []
    for f in flagged:
        if f[1] not in seen:
            seen.add(f[1])
            out.append(f)
    return out


def _as_tuples(result) -> list[tuple]:
    return [(id(f.entry), f.entry.row_number, f.severity, f.issue, f.details) for f in result.flagged_entries]


def _ref_unusual_combos(entries: list[JournalEntry], config: JETestingConfig) -> list[tuple]:
    id_groups: dict[str, list[JournalEntry]] = {}
    for e in entries:
        if e.entry_id:
            id_groups.setdefault(e.entry_id.strip(), []).append(e)
    if len(id_groups) < config.unusual_combo_min_total_entries:
        return []
    pair_counts: dict[tuple[str, str], int] = {}
    pair_entries: dict[tuple[str, str], list[JournalEntry]] = {}
    for group in id_groups.values():
        debit_accounts = sorted(set(e.account.lower() for e in group if e.debit > 0 and e.account))
        credit_accounts = sorted(set(e.account.lower() for e in group if e.credit > 0 and e.account))
        for da in debit_accounts:
            for ca in credit_accounts:
                pair = (da, ca)
                pair_counts[pair] = pair_counts.get(pair, 0) + 1
                pair_entries.setdefault(pair, []).extend(group)
    out = []
    flagged_rows: set[int] = set()
    large = len(id_groups) >= 100
    for pair, count in pair_counts.items():
        if count <= config.unusual_combo_max_frequency:
            for e in pair_entries[pair]:
                if e.row_number in flagged_rows:
                    continue
                flagged_rows.add(e.row_number)
                sev = Severity.HIGH if e.abs_amount > 10000 and large else Severity.MEDIUM
                out.append((id(e), sev, pair, count))
    return out


def _je_tuples(result) -> list[tuple]:
    return [
        (
            id(f.entry),
            f.severity,
            (f.details["debit_account"], f.details["credit_account"]),
            f.details["pair_frequency"],
        )
        for f in result.flagged_entries
    ]


# ---------------------------------------------------------------------------
# AP-T6 fuzzy duplicates
# ---------------------------------------------------------------------------


def _random_payments(r: random.Random, n: int) -> list[APPayment]:
    vendors = ["Acme", "acme ", "Bolt", "Crane", ""]
    base = [Decimal(x) for x in ("100.00", "100.01", "99.99", "10000.00", "10000.01", "-50.00", "0.004", "250.50")]
    out = []
    for i in range(n):
        if r.random() < 0.6:
            amt = r.choice(base) + Decimal(r.choice(["0", "0", "0.005", "-0.01", "0.02", "1"]))
        else:
            amt = Decimal(r.randrange(-500, 2_000_000)) / 100
        roll = r.random()
        pay = _d(r.randrange(120)) if roll > 0.05 else ("garbage" if roll > 0.02 else None)
        row = i + 2 if r.random() > 0.05 else r.randrange(2, n + 2)  # some duplicate row numbers
        out.append(APPayment(vendor_name=r.choice(vendors), amount=amt, payment_date=pay, row_number=row))
    for _ in range(r.randrange(3)):  # a monthly series and an irregular one
        v, amt, day = r.choice(vendors[:4]), r.choice(base), r.randrange(20)
        for _k in range(r.randrange(3, 7)):
            day += r.choice([30, 31]) if r.random() < 0.8 else r.choice([5, 12])
            out.append(APPayment(vendor_name=v, amount=amt, payment_date=_d(day), row_number=len(out) + 2))
    r.shuffle(out)
    return out


@pytest.mark.parametrize("seed", range(120))
def test_fuzzy_matches_all_pairs_reference(seed):
    r = random.Random(seed)
    payments = _random_payments(r, r.randrange(2, 90))
    config = APTestingConfig(
        duplicate_tolerance=r.choice([0.01, 0.0, 1.0, 0.005, 250.0, -0.01, 0.0000001]),
        duplicate_days_window=r.choice([30, 7, 90, 0, 1, -3]),
    )
    assert _as_tuples(run_fuzzy(payments, config)) == _ref_fuzzy(payments, config)


@pytest.mark.parametrize("seed", range(60))
@pytest.mark.parametrize("tol", ["0.01", "0", "1", "-0.01", "250"])
def test_recurring_rows_match_linear_anchor_scan(seed, tol):
    r = random.Random(seed)
    group = _random_payments(r, r.randrange(1, 60))
    assert _recurring_rows(group, Decimal(tol)) == _ref_recurring_rows(group, Decimal(tol))


def test_recurring_anchor_is_first_within_tolerance_in_insertion_order():
    # 100.00 creates an anchor; 100.02 is outside it and creates its own; 100.01
    # is within both and joins the first (100.00), so neither series has 3.
    group = [
        APPayment(vendor_name="V", amount=Decimal("100.00"), payment_date=_d(0), row_number=2),
        APPayment(vendor_name="V", amount=Decimal("100.02"), payment_date=_d(30), row_number=3),
        APPayment(vendor_name="V", amount=Decimal("100.01"), payment_date=_d(60), row_number=4),
        APPayment(vendor_name="V", amount=Decimal("100.02"), payment_date=_d(90), row_number=5),
    ]
    assert _recurring_rows(group, Decimal("0.01")) == _ref_recurring_rows(group, Decimal("0.01")) == set()
    group.append(APPayment(vendor_name="V", amount=Decimal("100.00"), payment_date=_d(120), row_number=6))
    assert _recurring_rows(group, Decimal("0.01")) == {2, 4, 6}


def test_tolerance_edges_inside_and_outside():
    pays = [
        APPayment(vendor_name="V", amount=Decimal("1000.00"), payment_date=_d(0), row_number=2),
        APPayment(vendor_name="V", amount=Decimal("1000.01"), payment_date=_d(3), row_number=3),  # inside
        APPayment(vendor_name="W", amount=Decimal("1000.00"), payment_date=_d(0), row_number=4),
        APPayment(vendor_name="W", amount=Decimal("1000.011"), payment_date=_d(3), row_number=5),  # outside
        APPayment(vendor_name="X", amount=Decimal("-0.004"), payment_date=_d(0), row_number=6),
        APPayment(vendor_name="X", amount=Decimal("0.006"), payment_date=_d(3), row_number=7),  # inside, across zero
    ]
    result = run_fuzzy(pays, APTestingConfig())
    assert [f.entry.row_number for f in result.flagged_entries] == [2, 3, 6, 7]
    assert [f.details["matched_row"] for f in result.flagged_entries] == [3, 2, 7, 6]


def test_huge_quotient_falls_back_to_one_bucket():
    # amount // tolerance overflows the Decimal context; matching still works.
    pays = [
        APPayment(vendor_name="V", amount=Decimal("999999999999999.99"), payment_date=_d(0), row_number=2),
        APPayment(vendor_name="V", amount=Decimal("999999999999999.99"), payment_date=_d(2), row_number=3),
        APPayment(vendor_name="V", amount=Decimal("5.00"), payment_date=_d(2), row_number=4),
    ]
    config = APTestingConfig(duplicate_tolerance=1e-20)
    assert _as_tuples(run_fuzzy(pays, config)) == _ref_fuzzy(pays, config)
    assert [f.entry.row_number for f in run_fuzzy(pays, config).flagged_entries] == [2, 3]


def test_1500_equal_payments_build_one_flag_per_payment(monkeypatch):
    built = 0
    real = FlaggedPayment

    def counting(*args, **kwargs):
        nonlocal built
        built += 1
        return real(*args, **kwargs)

    monkeypatch.setattr(ap, "FlaggedPayment", counting)
    pays = [
        APPayment(vendor_name="Acme", amount=Decimal("500.00"), payment_date=_d(i % 2), row_number=i + 2)
        for i in range(1500)
    ]
    result = run_fuzzy(pays, APTestingConfig())
    assert result.entries_flagged == 1500
    assert built == 1500  # the all-pairs loop built ~1.1 million
    # Row 2 (date 0) pairs with row 3 (date 1); every date-1 row pairs with row 2;
    # every other date-0 row pairs with row 3.
    matched = {f.entry.row_number: f.details["matched_row"] for f in result.flagged_entries}
    assert matched[2] == 3 and matched[3] == 2 and matched[5] == 2 and matched[4] == 3


def test_monthly_rent_series_and_an_extra_payment():
    pays = [
        APPayment(
            vendor_name="Landlord",
            amount=Decimal("12500.00"),
            payment_date=date(2026, m, 1).isoformat(),
            row_number=m + 1,
        )
        for m in range(1, 13)
    ]
    assert run_fuzzy(pays, APTestingConfig()).entries_flagged == 0  # recurring exclusion
    # An extra mid-month payment breaks the "every gap >= 25 days" rule, so the
    # whole series loses the exclusion (unchanged behaviour, pinned here).
    pays.append(APPayment(vendor_name="Landlord", amount=Decimal("12500.00"), payment_date="2026-03-15", row_number=20))
    result = run_fuzzy(pays, APTestingConfig())
    assert _as_tuples(result) == _ref_fuzzy(pays, APTestingConfig())
    assert result.entries_flagged == 11  # months 31 days apart fall outside the 30-day window
    assert all(f.severity == Severity.HIGH for f in result.flagged_entries)


# ---------------------------------------------------------------------------
# JE T18 unusual account combinations
# ---------------------------------------------------------------------------


def _ordinary_journals(r: random.Random, n_ids: int) -> list[JournalEntry]:
    accounts = [f"{1000 + 10 * i} Account {i}" for i in range(14)]
    out = []
    for j in range(n_ids):
        k = r.randrange(2, 5)
        chosen = r.sample(accounts, k)
        amt = Decimal(r.randrange(100, 3_000_000)) / 100
        for idx, a in enumerate(chosen):
            if r.random() < 0.1:
                a = a.upper()
            dr, cr = (amt, Decimal(0)) if idx == 0 else (Decimal(0), amt)
            out.append(
                JournalEntry(
                    entry_id=f"JE{j}" + (" " if r.random() < 0.05 else ""),
                    account=a,
                    debit=dr,
                    credit=cr,
                    row_number=len(out) + 2,
                )
            )
    return out


def _compound(g: int, start_row: int) -> list[JournalEntry]:
    return [
        JournalEntry(
            entry_id="COMP",
            account=f"{6 if i % 2 == 0 else 2}{i:04d} Line {i}",
            debit=Decimal("20000") if i % 2 == 0 else Decimal(0),
            credit=Decimal(0) if i % 2 == 0 else Decimal("20000"),
            row_number=start_row + i,
        )
        for i in range(g)
    ]


@pytest.mark.parametrize("seed", range(15))
def test_unusual_combos_match_reference(seed):
    r = random.Random(seed)
    entries = _ordinary_journals(r, r.choice([299, 300, 450]))
    entries += _compound(r.choice([0, 7, 40]), len(entries) + 2)
    for _ in range(r.randrange(4)):  # duplicate row numbers and blank accounts
        e = r.choice(entries)
        entries.append(
            JournalEntry(
                entry_id=e.entry_id, account=r.choice(["", "9999 Odd"]), credit=Decimal("5"), row_number=e.row_number
            )
        )
    config = JETestingConfig(unusual_combo_max_frequency=r.choice([0, 1, 2, 5]))
    assert _je_tuples(run_combos(entries, config)) == _ref_unusual_combos(entries, config)


@pytest.mark.parametrize("g", [100, 500])
def test_compound_journal_matches_reference(g):
    entries = _ordinary_journals(random.Random(g), 300)
    entries += _compound(g, len(entries) + 2)
    assert _je_tuples(run_combos(entries, JETestingConfig())) == _ref_unusual_combos(entries, JETestingConfig())


def test_1000_line_compound_journal_memory_is_bounded():
    entries = _ordinary_journals(random.Random(3), 300)
    entries += _compound(1000, len(entries) + 2)
    tracemalloc.start()
    try:
        result = run_combos(entries, JETestingConfig())
        peak = tracemalloc.get_traced_memory()[1]
    finally:
        tracemalloc.stop()
    # Old code: ~250 million line references (~1.9 GiB). Now one journal ID per
    # pair: 250,000 pairs, measured ~55 MiB.
    assert peak < 150 * 2**20
    assert {f.entry.row_number for f in result.flagged_entries} >= {e.row_number for e in entries[-1000:]}
