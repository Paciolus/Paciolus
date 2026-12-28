"""Sprint 1004 (pre-launch prompt 9, item 9B): bank rec same-day transfer pairs
report each flagged transaction once, with its partners through a pair group.

The brute-force enumeration below is independent of the engine: it compares
every debit with every credit of the run (both sources) and keeps the pairs on
the same date whose sides are each at or above the threshold and whose amounts
agree within the tolerance. Each test checks the grouped output rebuilds that
pair set exactly, and that the test's count, the score and the severity counts
are the ones the one-flag-per-pair code produced (``flagged_count`` is still the
number of pairs).
"""

from __future__ import annotations

import random
from decimal import Decimal
from typing import Optional

import pytest

from bank_reconciliation import (
    DEFAULT_INTERBANK_PAIR_TOLERANCE,
    DEFAULT_INTERBANK_TRANSFER_THRESHOLD,
    BankTransaction,
    LedgerTransaction,
    MatchType,
    ReconciliationMatch,
    ReconciliationSummary,
    compute_bank_rec_diagnostic_score,
    run_reconciliation_tests,
)
from bank_reconciliation import _test_interbank_transfers as run_transfers

# ---------------------------------------------------------------------------
# Fixtures (deterministic)
# ---------------------------------------------------------------------------


def alternating_rows(n: int, amount: str = "15000.13", day: str = "2026-03-31") -> list[dict]:
    """The review's file: ``n`` rows alternating plus and minus one amount on one date."""
    return [
        {"Date": day, "Description": f"Transfer {i + 1}", "Amount": (amount if i % 2 else f"-{amount}")}
        for i in range(n)
    ]


def unmatched(bank: list[tuple], ledger: list[tuple] = ()) -> list[ReconciliationMatch]:
    """Matches from (date, amount) tuples: bank-only and ledger-only items, rows numbered per source."""
    out = []
    for i, (d, a) in enumerate(bank, start=1):
        out.append(
            ReconciliationMatch(
                bank_txn=BankTransaction(date=d, description=f"B{i}", amount=Decimal(a), row_number=i),
                match_type=MatchType.BANK_ONLY,
            )
        )
    for i, (d, a) in enumerate(ledger, start=1):
        out.append(
            ReconciliationMatch(
                ledger_txn=LedgerTransaction(date=d, description=f"L{i}", amount=Decimal(a), row_number=i),
                match_type=MatchType.LEDGER_ONLY,
            )
        )
    return out


def matched_pairs(n: int, amount: str = "15000.13", day: str = "2026-03-31") -> list[ReconciliationMatch]:
    """``n`` matched bank/ledger pairs alternating out and in: both sources count."""
    out = []
    for i in range(n):
        a = Decimal(amount) * (1 if i % 2 else -1)
        out.append(
            ReconciliationMatch(
                bank_txn=BankTransaction(date=day, description=f"B{i + 1}", amount=a, row_number=i + 1),
                ledger_txn=LedgerTransaction(date=day, description=f"L{i + 1}", amount=a, row_number=i + 1),
                match_type=MatchType.MATCHED,
            )
        )
    return out


def edge_matches() -> list[ReconciliationMatch]:
    """Amounts on each side of $10,000 and of the $1.00 tolerance, two dates."""
    d1, d2 = "2026-03-30", "2026-03-31"
    bank = [
        (d1, "-10000.00"),  # at the threshold
        (d1, "10001.00"),  # $1.00 apart: in
        (d1, "10001.01"),  # $1.01 apart: out (pairs with 10000.01 below)
        (d1, "-9999.99"),  # below threshold
        (d1, "9999.99"),
        (d1, "-10000.01"),
        (d2, "10000.00"),  # other date: no pair with d1 debits
        (d2, "-25000.00"),
        (d2, "24999.00"),  # exactly $1.00
        (d2, "25001.01"),  # $1.01: out
    ]
    ledger = [
        (d1, "-10000.50"),  # pairs with 10001.00 and 10001.01? 0.50 / 0.51 → both in
        (d1, "10000.00"),
        (d2, "-24999.50"),
        (d2, None),
    ]
    return unmatched(bank, [x for x in ledger if x[1] is not None])


def random_matches(seed: int, n: int = 160) -> list[ReconciliationMatch]:
    rng = random.Random(seed)
    amounts = ["10000.00", "10000.50", "10001.00", "10001.01", "9999.99", "12000.00", "12000.99", "50000"]
    days = ["2026-01-05", "2026-01-06", "2026-01-07"]
    bank, ledger = [], []
    for _ in range(n):
        a = rng.choice(amounts)
        signed = a if rng.random() < 0.5 else f"-{a}"
        (bank if rng.random() < 0.5 else ledger).append((rng.choice(days), signed))
    return unmatched(bank, ledger)


# ---------------------------------------------------------------------------
# Independent brute force (no engine code)
# ---------------------------------------------------------------------------


def _txns(matches: list[ReconciliationMatch]) -> list[tuple[str, int, Optional[str], Decimal]]:
    out = []
    for m in matches:
        if m.bank_txn is not None:
            out.append(("bank", m.bank_txn.row_number, m.bank_txn.date, Decimal(m.bank_txn.amount)))
        if m.ledger_txn is not None:
            out.append(("ledger", m.ledger_txn.row_number, m.ledger_txn.date, Decimal(m.ledger_txn.amount)))
    return out


def brute_force_pairs(
    matches: list[ReconciliationMatch],
    threshold: Decimal = DEFAULT_INTERBANK_TRANSFER_THRESHOLD,
    tolerance: Decimal = DEFAULT_INTERBANK_PAIR_TOLERANCE,
) -> list[tuple[tuple[str, int], tuple[str, int]]]:
    """Every (debit, credit) pair, identified by (source, row number)."""
    txns = _txns(matches)
    pairs = []
    for s1, r1, d1, a1 in txns:
        if not d1 or a1 >= 0 or -a1 < threshold:
            continue
        for s2, r2, d2, a2 in txns:
            if d2 != d1 or a2 <= 0 or a2 < threshold:
                continue
            if abs(-a1 - a2) <= tolerance:
                pairs.append(((s1, r1), (s2, r2)))
    return pairs


def rebuild_pairs(result) -> list[tuple[tuple[str, int], tuple[str, int]]]:
    """Rebuild the pair set from the groups alone, with each group's rule."""
    out = []
    for g in result.pair_groups or []:
        tol = Decimal(str(g["tolerance"]))
        debits = [m for m in g["members"] if m["side"] == "debit"]
        credits = [m for m in g["members"] if m["side"] == "credit"]
        for d in debits:
            for c in credits:
                if abs(Decimal(str(d["amount"])) - Decimal(str(c["amount"]))) <= tol:
                    out.append(((d["source"], d["row_number"]), (c["source"], c["row_number"])))
    return out


def _assert_matches(
    matches, threshold=DEFAULT_INTERBANK_TRANSFER_THRESHOLD, tolerance=DEFAULT_INTERBANK_PAIR_TOLERANCE
):
    result = run_transfers(matches, threshold, tolerance)
    pairs = brute_force_pairs(matches, threshold, tolerance)
    assert sorted(rebuild_pairs(result)) == sorted(pairs)
    assert result.flagged_count == len(pairs)
    assert result.severity == ("high" if pairs else "low")
    # Each flagged transaction once, with its partner count.
    partners: dict[tuple[str, int], int] = {}
    for d, c in pairs:
        partners[d] = partners.get(d, 0) + 1
        partners[c] = partners.get(c, 0) + 1
    got = {(i.details["source"], i.details["row_number"]): i.details["partner_count"] for i in result.flagged_items}
    assert len(got) == len(result.flagged_items)
    assert got == partners
    assert result.pair_flags_by_severity == {"high": len(pairs), "medium": 0, "low": 0}
    return result


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


def test_review_fixture_300_rows_each_source():
    """300 bank + 300 ledger rows alternating +/- $15,000.13 on one date: 90,000 pairs."""
    result = _assert_matches(matched_pairs(300))
    assert result.flagged_count == 90_000
    assert len(result.flagged_items) == 600
    assert len(result.pair_groups) == 1
    assert result.pair_groups[0]["pair_count"] == 90_000


def test_edges_of_threshold_and_tolerance():
    _assert_matches(edge_matches())


@pytest.mark.parametrize(
    "threshold,tolerance",
    [
        (Decimal("10000"), Decimal("1.00")),
        (Decimal("10000"), Decimal("0")),
        (Decimal("10000"), Decimal("0.50")),
        (Decimal("12000"), Decimal("1.00")),
        (Decimal("0"), Decimal("2.50")),
        (Decimal("10000"), Decimal("-1")),
    ],
)
@pytest.mark.parametrize("seed", range(12))
def test_random_runs_match_brute_force(seed, threshold, tolerance):
    _assert_matches(random_matches(seed), threshold, tolerance)


def test_groups_split_where_amounts_cannot_pair():
    """Amounts more than the tolerance apart on one date fall in separate groups."""
    d = "2026-02-02"
    result = _assert_matches(unmatched([(d, "-10000"), (d, "10000.40"), (d, "-20000"), (d, "20000.90")]))
    assert [g["pair_count"] for g in result.pair_groups] == [1, 1]
    assert all(g["date"] == d for g in result.pair_groups)


def test_score_and_severity_counts_unchanged():
    """The score reads whether the test flagged anything; the severity counts read pairs."""
    matches = matched_pairs(40) + edge_matches()
    tests = run_reconciliation_tests(matches)
    summary = ReconciliationSummary(matched_count=40, bank_only_count=14, ledger_only_count=3)
    composite = compute_bank_rec_diagnostic_score(tests, summary)
    pairs = len(brute_force_pairs(matches))
    transfer = next(t for t in tests if t.test_key == "interbank_transfers")
    assert transfer.flagged_count == pairs
    others_high = sum(1 for t in tests if t is not transfer for i in t.flagged_items if i.severity == "high")
    assert composite["flags_by_severity"]["high"] == pairs + others_high
    assert composite["total_flagged"] == sum(t.flagged_count for t in tests)
    assert f"Interbank Transfers: {pairs:,} items flagged" in composite["top_findings"]


def test_items_are_rows_not_pairs_at_scale():
    """10,000 alternating transfers on one date: 25,000,000 pairs, 10,000 items."""
    n = 10_000
    matches = unmatched([("2026-03-31", "15000.13" if i % 2 else "-15000.13") for i in range(n)])
    result = run_transfers(matches)
    assert result.flagged_count == (n // 2) * (n // 2)
    assert len(result.flagged_items) == n
    assert {i.details["partner_count"] for i in result.flagged_items} == {n // 2}


# ---------------------------------------------------------------------------
# Through the API: analysis, CSV and memo on the review's 300-row files
# ---------------------------------------------------------------------------


def _file(n: int) -> bytes:
    lines = ["Date,Description,Amount"] + [f"{r['Date']},{r['Description']},{r['Amount']}" for r in alternating_rows(n)]
    return ("\n".join(lines) + "\n").encode()


async def _post(path: str, **kwargs):
    import httpx

    from main import app

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        return await client.post(path, **kwargs)


@pytest.mark.asyncio
@pytest.mark.usefixtures("bypass_csrf", "override_auth_verified")
class TestTransferExports:
    async def _screen(self) -> dict:
        response = await _post(
            "/audit/bank-reconciliation",
            files={
                "bank_file": ("bank.csv", _file(300), "text/csv"),
                "ledger_file": ("ledger.csv", _file(300), "text/csv"),
            },
        )
        assert response.status_code == 200, response.text
        assert len(response.content) < 2_000_000  # 21 MB before: 90,000 pair flags
        return response.json()

    async def test_analysis_carries_groups_and_the_pair_count(self):
        screen = await self._screen()
        transfer = next(t for t in screen["rec_tests"] if t["test_key"] == "interbank_transfers")
        assert transfer["flagged_count"] == 90_000
        assert len(transfer["flagged_items"]) == 600
        assert transfer["pair_groups"][0]["pair_count"] == 90_000
        assert screen["composite_score"]["flags_by_severity"]["high"] >= 90_000

    async def test_csv_lists_groups_and_each_transaction_once(self):
        import csv
        import io

        screen = await self._screen()
        body = {**screen, "matches": screen["summary"]["matches"], "filename": "bank"}
        response = await _post("/export/csv/bank-rec", json=body)
        assert response.status_code == 200
        rows = list(csv.reader(io.StringIO(response.content.decode("utf-8-sig"))))
        start = rows.index(["INTERBANK TRANSFERS: PAIR GROUPS"])
        assert rows[start + 3][0] == "T1" and rows[start + 3][-2:] == ["600", "90000"]
        txn_at = rows.index(["INTERBANK TRANSFERS: PAIR GROUP TRANSACTIONS"])
        txns = []
        for r in rows[txn_at + 2 :]:
            if not r:
                break
            txns.append(r)
        assert len(txns) == 600
        assert {r[5] for r in txns} == {"300"}
        assert len({(r[1], r[2]) for r in txns}) == 600

    async def test_memo_completes_with_group_table(self):
        from io import BytesIO

        from pypdf import PdfReader

        screen = await self._screen()
        body = {k: v for k, v in screen.items() if k != "summary"}
        body["summary"] = {k: v for k, v in screen["summary"].items() if k != "matches"}
        body["filename"] = "bank"
        response = await _post("/export/bank-rec-memo", json=body)
        assert response.status_code == 200
        text = " ".join(" ".join((p.extract_text() or "") for p in PdfReader(BytesIO(response.content)).pages).split())
        assert "The 90,000 pairs are among 600 transactions in 1 group." in text
        assert "Debits (source rows)" in text
        assert "bank 1-299" not in text  # alternating rows are listed one by one, cut with a count
        assert "the CSV export lists every row" in text
