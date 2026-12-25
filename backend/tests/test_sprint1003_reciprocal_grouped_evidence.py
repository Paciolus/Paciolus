"""Sprint 1003 (pre-launch prompt 9, item 9A): JE reciprocal entries report
each flagged row once, with its partners through a pair group listed once.

The brute-force enumeration below is independent of the engine: it compares
every two lines directly and says which unordered row pairs qualify under the
T14 rule (a debit line and a credit line of the same half-up cent amount at or
above the minimum, different rows, not the two sides of one entry ID, both
dated, at most ``reciprocal_days_window`` days apart). Each test checks that
the engine's grouped output rebuilds exactly that pair set, and that every
count, severity, category, top finding and the composite score are the ones
the pair-per-flag code produced (``_expected_from_pairs`` recomputes them from
the brute-force pairs with the old flag arithmetic).
"""

from __future__ import annotations

import random
from collections import Counter
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal
from typing import Optional

import pytest

from services.audit.je_testing.analysis import (
    JETestingConfig,
    JournalEntry,
    Severity,
    calculate_composite_score,
    run_test_battery,
)
from services.audit.je_testing.analysis import (
    test_reciprocal_entries as run_reciprocal,
)
from shared.parsing_helpers import parse_date

# ---------------------------------------------------------------------------
# Fixtures (deterministic)
# ---------------------------------------------------------------------------


def balanced_entries(n_entries: int, amount: str = "1250.50", day: str = "2025-03-14") -> list[JournalEntry]:
    """``n_entries`` balanced two-line entries of one amount on one date."""
    out: list[JournalEntry] = []
    row = 1
    for i in range(n_entries):
        eid = f"JE{i + 1:05d}"
        out.append(
            JournalEntry(
                entry_id=eid, posting_date=day, account="Cash", debit=Decimal(amount), row_number=row, posted_by="u1"
            )
        )
        out.append(
            JournalEntry(
                entry_id=eid,
                posting_date=day,
                account="Revenue",
                credit=Decimal(amount),
                row_number=row + 1,
                posted_by="u1",
            )
        )
        row += 2
    return out


def mixed_entries() -> list[JournalEntry]:
    """Several amounts and dates, one-cent neighbours, window edges (7 and 8
    days), half-cent amounts, undated and below-minimum lines, two-sided
    lines, blank and shared entry IDs."""
    specs: list[tuple] = [
        # (entry_id, date, account, debit, credit)
        ("A1", "2025-01-10", "Cash", "5000.00", "0"),
        ("A2", "2025-01-12", "Revenue", "0", "5000.00"),
        ("A3", "2025-01-17", "Cash", "0", "5000.00"),  # 7 days from A1: inside
        ("A4", "2025-01-18", "Cash", "0", "5000.00"),  # 8 days from A1: outside
        ("A5", "2025-01-10", "Cash", "0", "5000.01"),  # one cent apart: no pair
        ("A6", "2025-01-11", "AP", "5000.01", "0"),
        ("B1", "2025-02-28", "Expense", "1250.005", "0"),  # half-up → 1250.01
        ("B2", "2025-03-01", "Accrued", "0", "1250.01"),  # accrual reversal day 1
        ("B3", "2025-03-03", "Expense", "0", "1250.01"),  # cross month
        ("B4", "2025-02-27", "Expense", "1250.00", "0"),
        ("C1", "2025-06-05", "Cash", "2000.00", "0"),
        ("C1", "2025-06-05", "Revenue", "0", "2000.00"),  # own sides: no pair
        ("C2", "2025-06-06", "Cash", "2000.00", "0"),
        ("C3", "2025-06-06", "Revenue", "0", "2000.00"),
        ("", "2025-06-07", "Cash", "2000.00", "0"),  # blank entry ID
        ("", "2025-06-07", "Revenue", "0", "2000.00"),  # blank: pairs with the line above
        ("D1", None, "Cash", "3000.00", "0"),  # undated
        ("D2", "2025-07-01", "Cash", "0", "3000.00"),
        ("D3", "2025-07-02", "Cash", "3000.00", "3000.00"),  # two-sided line
        ("D4", "2025-07-03", "Bank", "0", "3000.00"),
        ("D5", "2025-07-03", "Bank", "3000.00", "0"),
        ("E1", "2025-08-01", "Cash", "999.99", "0"),  # below minimum
        ("E2", "2025-08-01", "Revenue", "0", "999.99"),
        ("F1", "2025-12-31", "Accrued", "7500.00", "0"),
        ("F2", "2026-01-01", "Expense", "0", "7500.00"),  # accrual reversal across year
        ("F3", "2025-12-26", "Accrued", "0", "7500.00"),  # same period, same account
        ("F4", "2026-01-02", "Accrued", "0", "7500.00"),  # cross month, same account
    ]
    out = []
    for i, (eid, d, acct, dr, cr) in enumerate(specs, start=1):
        out.append(
            JournalEntry(
                entry_id=eid or None,
                posting_date=d,
                account=acct,
                debit=Decimal(dr),
                credit=Decimal(cr),
                row_number=i,
                posted_by=("ann" if i % 3 else "bob"),
            )
        )
    return out


def category_entries() -> list[JournalEntry]:
    """One pair in each reversal category, same-account and cross-account."""
    specs = [
        # same_period cross / same
        ("P1", "2025-04-02", "Cash", "4000", "0"),
        ("P2", "2025-04-05", "Revenue", "0", "4000"),
        ("P3", "2025-05-02", "Cash", "4100", "0"),
        ("P4", "2025-05-05", "Cash", "0", "4100"),
        # accrual_reversal cross / same
        ("Q1", "2025-04-30", "Accrued", "4200", "0"),
        ("Q2", "2025-05-01", "Expense", "0", "4200"),
        ("Q3", "2025-06-30", "Accrued", "4300", "0"),
        ("Q4", "2025-07-01", "Accrued", "0", "4300"),
        # cross_month cross / same
        ("R1", "2025-07-29", "Cash", "4400", "0"),
        ("R2", "2025-08-02", "Revenue", "0", "4400"),
        ("R3", "2025-08-29", "Cash", "4500", "0"),
        ("R4", "2025-09-02", "Cash", "0", "4500"),
    ]
    return [
        JournalEntry(entry_id=e, posting_date=d, account=a, debit=Decimal(dr), credit=Decimal(cr), row_number=i)
        for i, (e, d, a, dr, cr) in enumerate(specs, start=1)
    ]


def ordinary_ledger(n_rows: int = 1000, seed: int = 1003) -> list[JournalEntry]:
    """An ordinary ledger: balanced two-line entries of varied amounts and dates."""
    rng = random.Random(seed)
    accounts = ["Cash", "Revenue", "AP", "AR", "Expense", "Payroll", "Inventory", "Accrued"]
    common_amounts = ["1500.00", "2500.00", "1200.00", "3750.25", "10000.00"]
    out = []
    row = 1
    start = date(2025, 1, 1)
    eid = 0
    while row <= n_rows:
        eid += 1
        d = (start + timedelta(days=rng.randint(0, 364))).isoformat()
        if rng.random() < 0.15:
            amt = Decimal(rng.choice(common_amounts))
        else:
            amt = Decimal(rng.randint(10_000, 5_000_000)) / 100
        da, ca = rng.sample(accounts, 2)
        user = rng.choice(["ann", "bob", "cy"])
        out.append(
            JournalEntry(entry_id=f"G{eid}", posting_date=d, account=da, debit=amt, row_number=row, posted_by=user)
        )
        out.append(
            JournalEntry(entry_id=f"G{eid}", posting_date=d, account=ca, credit=amt, row_number=row + 1, posted_by=user)
        )
        row += 2
    return out


def random_entries(seed: int, n: int = 120) -> list[JournalEntry]:
    """Small dense random populations for exhaustive comparison."""
    rng = random.Random(seed)
    amounts = ["1000.00", "1000.01", "1500.00", "1500.005", "2000.00", "999.99"]
    accounts = ["Cash", "Revenue", "Expense"]
    out = []
    for i in range(1, n + 1):
        side = rng.random()
        amt = Decimal(rng.choice(amounts))
        dr = amt if side < 0.45 or side > 0.95 else Decimal("0")
        cr = amt if side >= 0.45 else Decimal("0")
        d: Optional[str] = (date(2025, 1, 25) + timedelta(days=rng.randint(0, 14))).isoformat()
        if rng.random() < 0.05:
            d = None
        eid = rng.choice([None, "", f"E{rng.randint(1, n // 3)}"])
        out.append(
            JournalEntry(
                entry_id=eid,
                posting_date=d,
                account=rng.choice(accounts),
                debit=dr,
                credit=cr,
                row_number=i,
                posted_by=rng.choice(["ann", "bob", None]),
            )
        )
    return out


# ---------------------------------------------------------------------------
# Independent brute force (no engine code)
# ---------------------------------------------------------------------------


def _cents(v: Decimal) -> Decimal:
    return Decimal(v).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def _category(a: date, b: date, cross: bool) -> tuple[str, str, float]:
    early, late = sorted((a, b))
    if (early.year, early.month) == (late.year, late.month):
        return ("same_period", "high" if cross else "medium", 0.9 if cross else 0.7)
    nxt = date(early.year + (early.month == 12), early.month % 12 + 1, 1)
    if late == nxt:
        return ("accrual_reversal", "medium" if cross else "low", 0.55 if cross else 0.35)
    return ("cross_month", "high" if cross else "medium", 0.8 if cross else 0.6)


def brute_force_pairs(entries: list[JournalEntry], config: JETestingConfig) -> dict[tuple[int, int], dict]:
    """Every qualifying unordered row pair, compared line by line.

    Value: the pair's category, severity, confidence and cross-account flag.
    """
    pairs: dict[tuple[int, int], dict] = {}
    if not config.reciprocal_enabled:
        return pairs
    n = len(entries)
    for i in range(n):
        a = entries[i]
        for j in range(i + 1, n):
            b = entries[j]
            if a.row_number == b.row_number:
                continue
            amt_a, amt_b = _cents(max(a.debit, a.credit)), _cents(max(b.debit, b.credit))
            if amt_a != amt_b or float(amt_a) < config.reciprocal_min_amount:
                continue
            if not ((a.debit > 0 and b.credit > 0) or (a.credit > 0 and b.debit > 0)):
                continue
            if a.entry_id and a.entry_id == b.entry_id:
                continue
            da = parse_date(a.posting_date or a.entry_date)
            db = parse_date(b.posting_date or b.entry_date)
            if not da or not db or abs((da - db).days) > config.reciprocal_days_window:
                continue
            cross = a.account != b.account
            cat, sev, conf = _category(da, db, cross)
            key = (min(a.row_number, b.row_number), max(a.row_number, b.row_number))
            pairs[key] = {"category": cat, "severity": sev, "confidence": conf, "cross_account": cross}
    return pairs


def rebuild_pairs_from_output(result) -> set[tuple[int, int]]:
    """Rebuild the pair set from the grouped output alone (groups + rule)."""
    out: set[tuple[int, int]] = set()
    window = None
    for g in result.pair_groups or []:
        window = g["window_days"]
        members = g["members"]
        for i, a in enumerate(members):
            for b in members[i + 1 :]:
                a_d = a["side"] in ("debit", "both")
                a_c = a["side"] in ("credit", "both")
                b_d = b["side"] in ("debit", "both")
                b_c = b["side"] in ("credit", "both")
                if not ((a_d and b_c) or (a_c and b_d)):
                    continue
                if a["entry_id"] and a["entry_id"] == b["entry_id"]:
                    continue
                if abs((date.fromisoformat(a["date"]) - date.fromisoformat(b["date"])).days) > window:
                    continue
                out.add((min(a["row_number"], b["row_number"]), max(a["row_number"], b["row_number"])))
    return out


def per_row_classes(pairs: dict[tuple[int, int], dict]) -> dict[int, Counter]:
    """For each row, the multiset of (category, cross_account, severity, confidence) of its pairs."""
    rows: dict[int, Counter] = {}
    for (r1, r2), p in pairs.items():
        cls = (p["category"], p["cross_account"], p["severity"], p["confidence"])
        rows.setdefault(r1, Counter())[cls] += 1
        rows.setdefault(r2, Counter())[cls] += 1
    return rows


def engine_row_classes(result) -> dict[int, Counter]:
    rows: dict[int, Counter] = {}
    for fe in result.flagged_entries:
        c = Counter()
        for b in fe.details["pairs_by_category"]:
            c[(b["reversal_category"], b["cross_account"], b["severity"], b["confidence"])] += b["pairs"]
        assert fe.entry.row_number not in rows, "a row is reported twice"
        rows[fe.entry.row_number] = c
    return rows


CONFIGS = [
    JETestingConfig(),
    JETestingConfig(reciprocal_days_window=0),
    JETestingConfig(reciprocal_days_window=30),
    JETestingConfig(reciprocal_days_window=-1),
    JETestingConfig(reciprocal_min_amount=0.0),
    JETestingConfig(reciprocal_min_amount=2500.0),
]


def _assert_matches_brute_force(entries: list[JournalEntry], config: JETestingConfig) -> None:
    result = run_reciprocal(entries, config)
    pairs = brute_force_pairs(entries, config)
    expected_rows = per_row_classes(pairs)

    assert rebuild_pairs_from_output(result) == set(pairs)
    assert engine_row_classes(result) == expected_rows
    assert result.entries_flagged == len(expected_rows)
    assert result.flag_rate == len(expected_rows) / max(len(entries), 1)
    for fe in result.flagged_entries:
        sevs = expected_rows[fe.entry.row_number]
        assert fe.details["partner_count"] == sum(sevs.values())
        by_sev = Counter()
        for (_cat, _cross, sev, _conf), n in sevs.items():
            by_sev[sev] += n
        assert fe.details["pair_flags_by_severity"] == {s: by_sev.get(s, 0) for s in ("high", "medium", "low")}
        top = max(sevs, key=lambda k: ({"high": 3, "medium": 2, "low": 1}[k[2]], k[3]))
        assert fe.severity.value == top[2]
        assert fe.confidence == top[3]
    # One group per amount; no group lists a row twice; every member is flagged.
    flagged_rows = {fe.entry.row_number for fe in result.flagged_entries}
    member_rows = [m["row_number"] for g in result.pair_groups or [] for m in g["members"]]
    assert len(member_rows) == len(set(member_rows))
    assert set(member_rows) == flagged_rows
    assert sum(g["pair_count"] for g in result.pair_groups or []) == len(pairs)


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("config", CONFIGS, ids=lambda c: f"w{c.reciprocal_days_window}-min{c.reciprocal_min_amount}")
@pytest.mark.parametrize(
    "fixture",
    [
        lambda: balanced_entries(40),
        mixed_entries,
        category_entries,
        lambda: ordinary_ledger(1000),
    ],
    ids=["balanced40", "mixed", "categories", "ordinary1000"],
)
def test_grouped_output_rebuilds_brute_force_pairs(fixture, config):
    _assert_matches_brute_force(fixture(), config)


@pytest.mark.parametrize("seed", range(40))
def test_random_populations_match_brute_force(seed):
    entries = random_entries(seed)
    for config in (JETestingConfig(), JETestingConfig(reciprocal_days_window=3)):
        _assert_matches_brute_force(entries, config)


def test_680_line_file_one_flag_per_row():
    """The review's file: 340 entries of $1,250.50 on one date built 230,520 flags."""
    entries = balanced_entries(340)
    result = run_reciprocal(entries, JETestingConfig())
    assert len(result.flagged_entries) == 680
    assert result.entries_flagged == 680
    assert all(fe.details["partner_count"] == 339 for fe in result.flagged_entries)
    assert len(result.pair_groups) == 1
    assert result.pair_groups[0]["pair_count"] == 340 * 339
    # The pair-flag arithmetic the score reads: two flags per pair.
    assert sum(sum(fe.details["pair_flags_by_severity"].values()) for fe in result.flagged_entries) == 230_520


def test_two_sided_line_pairs_once():
    """A line with both a debit and a credit pairs with another two-sided line once, not twice."""
    entries = [
        JournalEntry(entry_id="X", posting_date="2025-01-02", account="A", debit=5000, credit=5000, row_number=1),
        JournalEntry(entry_id="Y", posting_date="2025-01-03", account="B", debit=5000, credit=5000, row_number=2),
    ]
    result = run_reciprocal(entries, JETestingConfig())
    assert [fe.details["partner_count"] for fe in result.flagged_entries] == [1, 1]
    assert result.pair_groups[0]["members"][0]["side"] == "both"
    assert rebuild_pairs_from_output(result) == {(1, 2)}


def test_details_keep_row_level_fields():
    entries = category_entries()
    result = run_reciprocal(entries, JETestingConfig())
    first = result.flagged_entries[0]
    assert first.details["matched_amount"] == Decimal("4000.00")
    assert first.details["days_apart"] == 3
    assert first.details["cross_account"] is True
    assert first.details["reversal_category"] == "same_period"
    assert first.details["pair_group"] == result.pair_groups[0]["group_id"]
    assert first.severity == Severity.HIGH


def test_composite_score_counts_pair_flags():
    """The aggregator counts a row's pair flags (severity counts, multi-flag
    multiplier) exactly as when each pair carried its own flags."""
    entries = mixed_entries() + balanced_entries(5, amount="8800.00", day="2025-09-09")
    for i, e in enumerate(entries, start=1):
        e.row_number = i
    config = JETestingConfig()
    results, _ = run_test_battery(entries, config)
    composite = calculate_composite_score(results, len(entries))
    recip = next(r for r in results if r.test_key == "reciprocal_entries")
    pair_flag_total = sum(sum(fe.details["pair_flags_by_severity"].values()) for fe in recip.flagged_entries)
    non_recip = sum(len(r.flagged_entries) for r in results if r.test_key != "reciprocal_entries")
    assert sum(composite.flags_by_severity.values()) == pair_flag_total + non_recip
    assert pair_flag_total == 2 * len(brute_force_pairs(entries, config))


# ---------------------------------------------------------------------------
# Exports: CSV and memo carry the groups and complete on the review's file
# ---------------------------------------------------------------------------


def _wire_payload(entries: list[JournalEntry]) -> dict:
    """The analysis as the frontend posts it back (Decimal as JSON numbers)."""
    import json

    results, _ = run_test_battery(entries, JETestingConfig())
    composite = calculate_composite_score(results, len(entries))
    body = {
        "composite_score": composite.to_dict(),
        "test_results": [r.to_dict() for r in results],
        "data_quality": {"completeness_score": 100.0, "field_fill_rates": {}, "detected_issues": [], "total_rows": 0},
        "filename": "je_1003",
    }
    return json.loads(json.dumps(body, default=lambda o: float(o) if isinstance(o, Decimal) else str(o)))


@pytest.mark.usefixtures("bypass_csrf")
class TestReciprocalExports:
    @pytest.mark.asyncio
    async def test_csv_lists_each_row_once_and_every_group(self, override_auth_verified):
        import csv
        import io

        import httpx

        from main import app

        entries = balanced_entries(340)
        payload = _wire_payload(entries)
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
            response = await client.post("/export/csv/je-testing", json=payload)
        assert response.status_code == 200
        rows = list(csv.reader(io.StringIO(response.content.decode("utf-8-sig"))))
        header = rows[0]
        assert header[-3:] == ["Row", "Partners", "Pair Group"]
        recip = [r for r in rows[1:] if len(r) > 1 and r[1] == "reciprocal_entries"]
        assert len(recip) == 680
        assert {r[-2] for r in recip} == {"339"}
        start = rows.index(["RECIPROCAL PAIR GROUPS"])
        assert rows[start + 3][0] == "R1" and rows[start + 3][-1] == str(340 * 339)
        members_at = rows.index(["RECIPROCAL PAIR GROUP ROWS"])
        member_rows = []
        for r in rows[members_at + 2 :]:
            if not r:
                break
            member_rows.append(r)
        assert len(member_rows) == 680
        flags_row = next(r for r in rows if r and r[0].startswith("Flags Raised"))
        assert "reciprocal" in flags_row[0]
        assert flags_row[1] == str(sum(payload["composite_score"]["flags_by_severity"].values()))

    @pytest.mark.asyncio
    async def test_memo_completes_with_group_table(self, override_auth_verified):
        import httpx

        from main import app

        payload = _wire_payload(balanced_entries(340))
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
            response = await client.post("/export/je-testing-memo", json=payload)
        assert response.status_code == 200
        assert response.content[:4] == b"%PDF"


def test_memo_reciprocal_section_text():
    """The memo's reciprocal table: partners and group per row, the group table, and the rule."""
    from io import BytesIO

    from pypdf import PdfReader

    from je_testing_memo_generator import generate_je_testing_memo

    payload = _wire_payload(category_entries() + balanced_entries(3, amount="9100.00", day="2025-10-10"))
    pdf = generate_je_testing_memo(payload)
    text = " ".join(p.extract_text() for p in PdfReader(BytesIO(pdf)).pages)
    flat = " ".join(text.split())
    assert "Reciprocal pair groups" in flat
    assert "Partners" in flat and "Most severe pair" in flat
    assert "are at most 7 days apart" in flat


def test_compress_rows():
    from je_testing_memo_generator import compress_rows

    assert compress_rows([5, 1, 2, 3, 9]) == "1-3, 5, 9"
    long = compress_rows(list(range(1, 2000, 2)))
    assert long.endswith("(1,000 rows; the CSV export lists every row)")
