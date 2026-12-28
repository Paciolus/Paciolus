"""Sprint 974 — trial balance size cap and classification memo.

O-2 (2026-12-16): a 240k-row TB took ~9 minutes and ~2 GB per process. The
classifier was asked about each account ~8 times per run (80% of the time); it
now memoises. A TB past its row limit (shared/row_limits.py, pre-launch order 20) is refused
during ingestion.
"""

from __future__ import annotations

import pytest
from fastapi import HTTPException

import shared.row_limits as rl
import shared.upload_pipeline as up
from account_classifier import create_classifier
from audit.pipeline import audit_trial_balance_streaming
from classification_rules import AccountCategory


def _tb_csv(rows: int) -> bytes:
    lines = ["Account Number,Account Name,Debit,Credit"]
    for i in range(rows - 1):
        lines.append(f"{10000 + i},Cash {i:05d},100.00,0.00")
    lines.append(f"{10000 + rows},Suspense Offset,0.00,{100 * (rows - 1)}.00")
    return ("\n".join(lines) + "\n").encode()


class TestClassifierMemo:
    NAMES = [
        "1000 Cash",
        "Accounts Receivable",
        "Sales Revenue",
        "Rent Expense",
        "Customer Deposits",
        "Vehicle Expense",
    ]

    @pytest.mark.parametrize("name", NAMES)
    @pytest.mark.parametrize("balance", [0.0, 500.0, -500.0])
    def test_memoised_answer_equals_a_fresh_classifier(self, name, balance):
        warm = create_classifier()
        warm.classify(name, balance)  # fill the memo
        assert warm.classify(name, balance) == create_classifier().classify(name, balance)

    def test_a_caller_cannot_alter_the_memo(self):
        c = create_classifier()
        first = c.classify("Sales Revenue", -10.0)
        first.matched_keywords.append("TAMPERED")
        first.suggestions.append(None)  # type: ignore[arg-type]
        second = c.classify("Sales Revenue", -10.0)
        assert "TAMPERED" not in second.matched_keywords
        assert None not in second.suggestions

    def test_balance_is_part_of_the_key(self):
        c = create_classifier()
        assert c.classify("Rent Expense", -100.0).is_abnormal is True
        assert c.classify("Rent Expense", 100.0).is_abnormal is False

    def test_an_override_added_later_is_honoured(self):
        c = create_classifier()
        assert c.classify("Mystery Account 42", 10.0).category != AccountCategory.LIABILITY
        c.add_override("Mystery Account 42", AccountCategory.LIABILITY)
        assert c.classify("Mystery Account 42", 10.0).category == AccountCategory.LIABILITY
        c.clear_overrides()
        assert c.classify("Mystery Account 42", 10.0).category != AccountCategory.LIABILITY

    def test_each_account_is_classified_once_per_run(self, monkeypatch):
        calls: list[str] = []
        from account_classifier import AccountClassifier

        original = AccountClassifier._classify_uncached

        def counting(self, name, balance):
            calls.append(name)
            return original(self, name, balance)

        monkeypatch.setattr(AccountClassifier, "_classify_uncached", counting)
        audit_trial_balance_streaming(file_bytes=_tb_csv(200), filename="tb.csv", materiality_threshold=100.0)
        # Several rules ask; each (name, balance) is computed once.
        assert len(calls) == len(set(calls))


class TestTrialBalanceRowCap:
    def test_the_limit_is_the_approved_one(self):
        # Pre-launch order 20: 50,000 rows across the selected sheets (owner, 2026-12-24).
        assert rl.max_rows_for(rl.TRIAL_BALANCE) == 50_000

    def test_at_the_cap_passes(self):
        up.enforce_tb_row_cap(rl.max_rows_for(rl.TRIAL_BALANCE))

    def test_past_the_cap_is_a_400_naming_the_limit(self):
        with pytest.raises(HTTPException) as exc:
            up.enforce_tb_row_cap(rl.max_rows_for(rl.TRIAL_BALANCE) + 1)
        assert exc.value.status_code == 400
        assert "50,000 rows" in exc.value.detail
        assert "Journal Entry Testing" in exc.value.detail

    def test_the_streaming_audit_refuses_an_oversized_tb(self, monkeypatch):
        monkeypatch.setitem(rl.MAX_ROWS_BY_TOOL, rl.TRIAL_BALANCE, 50)
        with pytest.raises(HTTPException) as exc:
            audit_trial_balance_streaming(file_bytes=_tb_csv(200), filename="tb.csv", materiality_threshold=100.0)
        assert exc.value.status_code == 400

    def test_a_tb_inside_the_cap_runs(self, monkeypatch):
        monkeypatch.setitem(rl.MAX_ROWS_BY_TOOL, rl.TRIAL_BALANCE, 500)
        result = audit_trial_balance_streaming(file_bytes=_tb_csv(200), filename="tb.csv", materiality_threshold=100.0)
        assert result.get("analysis_failed") is not True
