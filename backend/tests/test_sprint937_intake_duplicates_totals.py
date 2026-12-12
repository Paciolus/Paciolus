"""Sprint 937: TB intake — duplicate account numbers and labelled totals rows.

``reports/tb-evaluation-2026-12-11.md``:
- P2-12 three accounts numbered 1000 (Cash - Operating 30,000, Petty Cash Fund 20,000, Rent Expense
        12,000) became one "1000 Rent Expense" expense of 62,000; total assets fell to 98,000 and the
        PDF said "Duplicate Account Codes Not checked".
- P2-13 a "Total Debits/Credits" row was read as an account: debits and credits $684,000 on a
        $342,000 TB, still "BALANCED", coverage halved.
"""

from __future__ import annotations

import io
import json
import logging

import pypdf
import pytest

from audit.pipeline import audit_trial_balance_streaming
from export.serializers.pdf import serialize_audit_pdf
from shared.diagnostic_response_schemas import TrialBalanceResponse
from shared.intake_utils import is_total_label
from shared.schemas import AuditResultInput

_C24 = """Account Number,Account Name,Debit,Credit
1000,Cash - Operating,30000,
1000,Petty Cash Fund,20000,
1100,Accounts Receivable,30000,
1200,Inventory,20000,
1500,Equipment,60000,
1510,Accumulated Depreciation,,12000
2000,Accounts Payable,,25000
2100,Accrued Liabilities,,5000
2500,Notes Payable,,40000
3000,Common Stock,,30000
3100,Retained Earnings,,30000
4000,Sales Revenue,,200000
4100,Sales Returns and Allowances,3000,
5000,Cost of Goods Sold,110000,
6000,Salaries Expense,40000,
6200,Depreciation Expense,6000,
6300,Interest Expense,2000,
6400,Advertising Expense,9000,
1000,Rent Expense,12000,
"""


def _api(csv: str, materiality: float = 1000.0) -> dict:
    logging.disable(logging.CRITICAL)
    try:
        raw = audit_trial_balance_streaming(csv.encode(), "tb.csv", materiality_threshold=materiality)
    finally:
        logging.disable(logging.NOTSET)
    return json.loads(TrialBalanceResponse.model_validate(raw).model_dump_json())


class TestDuplicateAccountNumbers:
    @pytest.fixture(scope="class")
    def api(self) -> dict:
        return _api(_C24)

    def test_each_name_is_its_own_account(self, api):
        accounts = {a["account"]: a for a in api["all_accounts"] if a["account"].startswith("1000")}
        assert len(accounts) == 3
        assert accounts["1000 — Cash - Operating"]["debit"] == 30000.0
        assert accounts["1000 (2) — Petty Cash Fund"]["debit"] == 20000.0
        rent = accounts["1000 (3) — Rent Expense"]
        assert rent["debit"] == 12000.0
        assert rent["type"] == "expense"

    def test_totals_are_right(self, api):
        totals = api["analytics"]["category_totals"]
        assert float(totals["total_assets"]) == 148000.0  # was 98,000
        assert float(totals["total_expenses"]) == 179000.0  # was 229,000

    def test_reported_in_data_quality(self, api):
        assert api["data_quality"]["duplicate_accounts"] == 1
        assert api["data_quality"]["duplicate_account_codes"] == {"1000": 3}

    def test_the_pdf_names_the_number(self, api):
        pdf = serialize_audit_pdf(AuditResultInput.model_validate({**api, "filename": "tb.csv"}))
        text = " ".join((p.extract_text() or "") for p in pypdf.PdfReader(io.BytesIO(pdf)).pages)
        assert "Duplicate Account Codes Yes: 1000 (3 names)" in " ".join(text.split())
        assert "Not checked" not in text.split("Duplicate Account Codes")[1][:40]

    def test_the_same_name_still_aggregates(self):
        csv = (
            "Account Number,Account Name,Debit,Credit\n1000,Cash,30000,\n1000,cash ,20000,\n3000,Common Stock,,50000\n"
        )
        api = _api(csv)
        cash = [a for a in api["all_accounts"] if a["account"].startswith("1000")]
        assert len(cash) == 1 and cash[0]["debit"] == 50000.0
        assert api["data_quality"]["duplicate_accounts"] == 0

    def test_without_a_name_column_nothing_is_claimed(self):
        api = _api("Account,Debit,Credit\nCash,30000,\nCommon Stock,,30000\n")
        assert "duplicate_accounts" not in api["data_quality"]


class TestTotalsLabels:
    @pytest.mark.parametrize(
        "label",
        [
            "Total",
            "Totals",
            "Grand Total:",
            "Total Debits/Credits",
            "Total Debits and Credits",
            "Total Debits & Credits",
            "Total Debits",
            "TOTAL CREDITS",
            "Net Total",
            "Report Total",
            "Total for the Period",
        ],
    )
    def test_recognised(self, label):
        assert is_total_label(label)

    @pytest.mark.parametrize("label", ["Total Assets", "Total Revenue", "Subtotal", "Totals Inc", "Net Income"])
    def test_account_like_labels_are_not(self, label):
        assert not is_total_label(label)

    def test_a_total_debits_credits_row_is_not_counted(self):
        csv = _C24 + ",Total Debits/Credits,342000,342000\n"
        api = _api(csv)
        assert api["total_debits"] == 342000.0  # was 684,000
        assert api["data_quality"]["totals_rows_excluded"] == 1
        assert api["data_quality"]["totals_row_labels"] == ["Total Debits/Credits"]


class TestGeneratedKeysNeverCollide:
    def test_a_source_code_that_looks_like_a_generated_key_stays_separate(self):
        # Codex #429: "1000 (2)" in the file must not absorb the second name under 1000.
        csv = (
            "Account Number,Account Name,Debit,Credit\n1000,Cash,10000,\n1000,Accounts Receivable,20000,\n"
            "1000 (2),Rent Expense,3000,\n3000,Common Stock,,33000\n"
        )
        accounts = {a["account"]: a["debit"] for a in _api(csv)["all_accounts"]}
        assert accounts["1000 — Cash"] == 10000.0
        assert accounts["1000 (2) — Accounts Receivable"] == 20000.0
        rent = [v for k, v in accounts.items() if "Rent Expense" in k]
        assert rent == [3000.0]

    def test_the_source_code_first_then_the_duplicate(self):
        csv = (
            "Account Number,Account Name,Debit,Credit\n1000 (2),Rent Expense,3000,\n1000,Cash,10000,\n"
            "1000,Accounts Receivable,20000,\n3000,Common Stock,,33000\n"
        )
        accounts = {a["account"]: a["debit"] for a in _api(csv)["all_accounts"]}
        assert accounts["1000 (2) — Rent Expense"] == 3000.0
        receivable = [v for k, v in accounts.items() if "Accounts Receivable" in k]
        assert receivable == [20000.0]

    def test_a_row_without_a_name_joins_the_numbers_first_account(self):
        csv = (
            "Account Number,Account Name,Debit,Credit\n1000,Cash,10000,\n1000,,500,\n1000,Petty Cash,200,\n"
            "3000,Common Stock,,10700\n"
        )
        accounts = {a["account"]: a["debit"] for a in _api(csv)["all_accounts"]}
        assert accounts["1000 — Cash"] == 10500.0
