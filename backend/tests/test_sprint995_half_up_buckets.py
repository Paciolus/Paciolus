"""Sprint 995 — matching buckets round half-up to the cent.

Pre-launch prompt 4, item 4A (review PERF A-09 / CHG-07). Python's built-in
``round`` rounds a Decimal half-to-even, so 1250.005 went into the 1250.00
bucket while the standing rule (``shared.monetary.quantize_monetary``) puts it
at 1250.01. Every case below sits exactly on a half cent, positive and
negative; each failed before the fix.
"""

from decimal import Decimal

from bank_reconciliation import BankRecConfig, BankTransaction, LedgerTransaction, MatchType, match_transactions
from services.audit.ap_testing.analysis import APPayment, APTestingConfig
from services.audit.ap_testing.analysis import test_fuzzy_duplicate_payments as fuzzy_duplicates
from services.audit.je_testing.analysis import JETestingConfig, JournalEntry
from services.audit.je_testing.analysis import test_reciprocal_entries as reciprocal_entries

# ─── JE T14 reciprocal entries ──────────────────────────────────────────────


def _je(entry_id: str, row: int, *, debit: str = "0", credit: str = "0", day: str = "2025-03-10") -> JournalEntry:
    return JournalEntry(
        entry_id=entry_id,
        entry_date=day,
        account=f"10{row}0",
        debit=Decimal(debit),
        credit=Decimal(credit),
        row_number=row,
    )


class TestReciprocalBucketsHalfUp:
    def test_debit_on_half_cent_pairs_with_credit_one_cent_up(self):
        """The review's case: 1250.005 must share the 1250.01 bucket."""
        entries = [_je("A", 1, debit="1250.005"), _je("B", 2, credit="1250.01", day="2025-03-12")]
        result = reciprocal_entries(entries, JETestingConfig())
        assert result.entries_flagged == 2
        assert {f.details["matched_amount"] for f in result.flagged_entries} == {Decimal("1250.01")}
        assert "$1,250.01" in result.flagged_entries[0].issue

    def test_credit_on_half_cent_pairs_with_debit_one_cent_up(self):
        """.025 is the tie half-even sends down (to .02); half-up sends it to .03."""
        entries = [_je("A", 1, debit="2400.03"), _je("B", 2, credit="2400.025", day="2025-03-12")]
        result = reciprocal_entries(entries, JETestingConfig())
        assert result.entries_flagged == 2
        assert {f.details["matched_amount"] for f in result.flagged_entries} == {Decimal("2400.03")}

    def test_half_cent_does_not_pair_with_the_cent_below(self):
        """1250.005 rounds up, so it no longer pairs with 1250.00."""
        entries = [_je("A", 1, debit="1250.005"), _je("B", 2, credit="1250.00", day="2025-03-12")]
        assert reciprocal_entries(entries, JETestingConfig()).entries_flagged == 0

    def test_negative_entered_lines_stay_outside_the_buckets(self):
        """The bucket key is abs_amount = max(debit, credit). A line entered as a
        negative debit has abs_amount 0, so it is below the minimum and never
        bucketed, before and after this change."""
        entries = [_je("A", 1, debit="-1250.005"), _je("B", 2, credit="1250.01", day="2025-03-12")]
        assert reciprocal_entries(entries, JETestingConfig()).entries_flagged == 0


# ─── AP T6 fuzzy duplicate payments ─────────────────────────────────────────


def _pay(row: int, amount: str, day: str) -> APPayment:
    return APPayment(
        vendor_name="Acme Supply", amount=Decimal(amount), payment_date=day, invoice_number=f"I{row}", row_number=row
    )


class TestFuzzyDuplicateAmountHalfUp:
    """AP-T6 matches on tolerance against the exact amounts (no bucket); the
    amount it reports in each flag was rounded half-to-even."""

    def test_positive_half_cent_reported_half_up(self):
        result = fuzzy_duplicates(
            [_pay(1, "1250.005", "2025-03-01"), _pay(2, "1250.005", "2025-03-06")], APTestingConfig()
        )
        assert result.entries_flagged == 2
        assert {f.details["amount"] for f in result.flagged_entries} == {Decimal("1250.01")}
        assert all("amount=$1,250.01" in f.issue for f in result.flagged_entries)

    def test_negative_half_cent_reported_half_up(self):
        result = fuzzy_duplicates(
            [_pay(1, "-1250.005", "2025-03-01"), _pay(2, "-1250.005", "2025-03-06")], APTestingConfig()
        )
        assert result.entries_flagged == 2
        assert {f.details["amount"] for f in result.flagged_entries} == {Decimal("-1250.01")}
        assert all("amount=$1,250.01" in f.issue for f in result.flagged_entries)


# ─── Bank reconciliation matching ───────────────────────────────────────────


def _match(bank_amount: str, ledger_amount: str, tolerance: str = "0.01") -> list:
    bank = [BankTransaction(date="2025-03-10", description="b", amount=Decimal(bank_amount), row_number=1)]
    ledger = [LedgerTransaction(date="2025-03-10", description="l", amount=Decimal(ledger_amount), row_number=1)]
    return match_transactions(bank, ledger, BankRecConfig(amount_tolerance=Decimal(tolerance)))


class TestBankRecBucketsHalfUp:
    """Half-to-even sent 1250.005 to cent 125000 and 1250.015 to 125002, two
    cents apart, so a one-cent tolerance never looked in the right bucket and a
    pair exactly one cent apart went unmatched."""

    def test_positive_half_cents_one_cent_apart_match(self):
        matches = _match("1250.005", "1250.015")
        assert [m.match_type for m in matches] == [MatchType.MATCHED]

    def test_negative_half_cents_one_cent_apart_match(self):
        matches = _match("-1250.005", "-1250.015")
        assert [m.match_type for m in matches] == [MatchType.MATCHED]

    def test_tolerance_check_still_decides(self):
        """The bucket only finds candidates; the exact Decimal check still rules."""
        matches = _match("1250.005", "1250.025")
        assert sorted(m.match_type.value for m in matches) == ["bank_only", "ledger_only"]
