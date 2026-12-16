"""Sprint 969 (A-01): the bank-rec memo's ending-balance bridge.

A hand-worked example, checkable on paper. The engine's sign convention is the
same on both sides: receipts positive, payments negative.

    Bank statement ending balance ......................  10,000.00
    Ledger-only (in the books, not yet at the bank):
        deposit in transit, 30 Mar ..................... +1,200.00
        check #101 ..................................... -  800.00
        check #102 ..................................... -  350.00
    Bank-only (at the bank, not yet in the books):
        interest credited .............................. +   25.00
        service charge ................................. -   15.00
    One matched receipt of 5,000.00 on both sides.

    Adjusted bank = 10,000.00 + 1,200.00 - 800.00 - 350.00 = 10,050.00
    Adjusted book = GL + 25.00 - 15.00
      GL 10,040.00 -> adjusted book 10,050.00 -> reconciles
      GL 10,000.00 -> adjusted book 10,010.00 -> residual 40.00

The method the memo used before Sprint 969 (bank - |bank-only| + |ledger-only|,
book side unadjusted) gives 10,000 - 40 + 2,350 = 12,310.00 against 10,040.00
and calls a reconciled account "do not reconcile".
"""

from decimal import Decimal
from io import BytesIO

from pypdf import PdfReader

from bank_reconciliation import BankTransaction, LedgerTransaction, calculate_summary, match_transactions
from bank_reconciliation_memo_generator import compute_ending_balance_bridge, generate_bank_rec_memo


def _bank(row: int, amount: str, desc: str, date: str = "2026-03-31") -> BankTransaction:
    return BankTransaction(row_number=row, date=date, description=desc, amount=Decimal(amount))


def _ledger(row: int, amount: str, desc: str, date: str = "2026-03-30") -> LedgerTransaction:
    return LedgerTransaction(row_number=row, date=date, description=desc, amount=Decimal(amount))


def _engine_summary() -> dict:
    """Run the real matcher so the memo sees exactly what the engine emits."""
    bank = [
        _bank(1, "5000.00", "Customer receipt", "2026-03-10"),
        _bank(2, "25.00", "Interest credited"),
        _bank(3, "-15.00", "Service charge"),
    ]
    ledger = [
        _ledger(1, "5000.00", "Customer receipt", "2026-03-10"),
        _ledger(2, "1200.00", "Deposit 30 Mar"),
        _ledger(3, "-800.00", "Check #101", "2026-03-12"),
        _ledger(4, "-350.00", "Check #102", "2026-03-20"),
    ]
    summary = calculate_summary(match_transactions(bank, ledger)).to_dict()
    assert (summary["matched_count"], summary["bank_only_count"], summary["ledger_only_count"]) == (1, 2, 3)
    return summary


def _memo_result(summary: dict, bank_ending: float | None, gl_ending: float | None) -> dict:
    return {
        "summary": summary,
        "bank_column_detection": {"overall_confidence": 0.95},
        "ledger_column_detection": {"overall_confidence": 0.95},
        "ending_balance_reconciliation": {"bank_ending_balance": bank_ending, "gl_ending_balance": gl_ending},
    }


def _pdf_text(pdf: bytes) -> str:
    return " ".join(" ".join((p.extract_text() or "") for p in PdfReader(BytesIO(pdf)).pages).split())


class TestBridgeArithmetic:
    def test_reconciled_example(self):
        bridge = compute_ending_balance_bridge(
            _engine_summary(), {"bank_ending_balance": 10_000.00, "gl_ending_balance": 10_040.00}
        )
        assert bridge is not None
        assert bridge["deposits_in_transit"] == Decimal("1200.00")
        assert bridge["outstanding_checks"] == Decimal("-1150.00")
        assert bridge["bank_credits_not_in_books"] == Decimal("25.00")
        assert bridge["bank_charges_not_in_books"] == Decimal("-15.00")
        assert bridge["adjusted_bank_balance"] == Decimal("10050.00")
        assert bridge["adjusted_book_balance"] == Decimal("10050.00")
        assert bridge["residual"] == Decimal("0")
        assert bridge["reconciled"] is True

    def test_unreconciled_example(self):
        bridge = compute_ending_balance_bridge(
            _engine_summary(), {"bank_ending_balance": 10_000.00, "gl_ending_balance": 10_000.00}
        )
        assert bridge is not None
        assert bridge["adjusted_book_balance"] == Decimal("10010.00")
        assert bridge["residual"] == Decimal("40.00")
        assert bridge["reconciled"] is False

    def test_old_unsigned_method_would_have_got_it_wrong(self):
        """Guard the reason for the fix: the unsigned aggregates cannot bridge."""
        s = _engine_summary()
        old_adjusted_bank = 10_000.00 - s["bank_only_amount"] + s["ledger_only_amount"]
        assert old_adjusted_bank == 12_310.00  # != 10,040.00: the old memo said "do not reconcile"

    def test_explicit_signed_totals_without_matches(self):
        summary = {
            "deposits_in_transit": 1200.00,
            "outstanding_checks": -1150.00,
            "bank_credits_not_in_books": 25.00,
            "bank_charges_not_in_books": -15.00,
        }
        bridge = compute_ending_balance_bridge(summary, {"bank_ending_balance": 10_000, "gl_ending_balance": 10_040})
        assert bridge is not None and bridge["reconciled"] is True

    def test_unsigned_totals_only_gives_no_bridge(self):
        summary = {"bank_only_amount": 40.00, "ledger_only_amount": 2350.00, "matches": []}
        assert compute_ending_balance_bridge(summary, {"bank_ending_balance": 1, "gl_ending_balance": 1}) is None

    def test_missing_balance_gives_no_bridge(self):
        summary = _engine_summary()
        assert compute_ending_balance_bridge(summary, {"bank_ending_balance": None, "gl_ending_balance": 1}) is None
        assert compute_ending_balance_bridge(summary, {"bank_ending_balance": 1, "gl_ending_balance": None}) is None


class TestBridgeInMemo:
    def test_reconciled_memo_text(self):
        text = _pdf_text(generate_bank_rec_memo(_memo_result(_engine_summary(), 10_000.00, 10_040.00)))
        assert "Adjusted bank balance" in text and "Adjusted book balance" in text
        assert "$10,050.00" in text
        assert "($1,150.00)" in text  # outstanding checks, shown as a deduction
        assert "Reconciled — adjusted bank balance agrees to adjusted book balance" in text
        assert "Outstanding Deposits (in transit)" not in text

    def test_unreconciled_memo_text(self):
        text = _pdf_text(generate_bank_rec_memo(_memo_result(_engine_summary(), 10_000.00, 10_000.00)))
        assert "do not reconcile" in text
        assert "residual difference of $40.00" in text
        assert "Reconciled —" not in text

    def test_no_verdict_without_signed_items(self):
        summary = _engine_summary()
        summary.pop("matches")  # the live memo export sends totals only
        text = _pdf_text(generate_bank_rec_memo(_memo_result(summary, 10_000.00, 10_040.00)))
        assert "No reconciliation verdict is given" in text
        assert "Reconciled —" not in text and "do not reconcile" not in text
