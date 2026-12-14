"""Sprint 943: trial balance subtotal rows no longer add to the totals (TB evaluation c21).

Rows such as "Total Current Assets" or "Subtotal - Equity" were read as accounts and summed with
the detail. The Sprint 937 rule drops only a grand-totals row equal to the sums of every other
row, so it never caught them. A subtotal row (subtotal label, no account number) is now dropped
only when its amounts equal the sum of the detail rows from a section start (top of file, a
header/spacer row, or a subtotal already dropped) to the row just above it — gross, or net when
the subtotal shows one figure. Never on the label alone.
"""

from __future__ import annotations

import io
import json
import logging
from decimal import Decimal

import pandas as pd
import pypdf
import pytest

from audit.pipeline import audit_trial_balance_multi_sheet, audit_trial_balance_streaming
from audit.streaming_auditor import StreamingAuditor
from export.serializers.pdf import serialize_audit_pdf
from preflight_engine import run_preflight
from shared.diagnostic_response_schemas import TrialBalanceResponse
from shared.intake_utils import SubtotalDetector, detect_subtotal_rows, is_subtotal_label
from shared.schemas import AuditResultInput

# The evaluation's c01 trial balance (balanced, debits 342,000, total assets 148,000) laid out in
# sections with headers, subtotals (gross, nested, net) and a grand total.
_SECTIONED = """Account Number,Account Name,Debit,Credit
,Assets,,
1000,Cash,50000,
1100,Accounts Receivable,30000,
1200,Inventory,20000,
,Total Current Assets,100000,
1500,Equipment,60000,
1510,Accumulated Depreciation,,12000
,Total Fixed Assets,60000,12000
,Total Assets,160000,12000
,Liabilities,,
2000,Accounts Payable,,25000
2100,Accrued Liabilities,,5000
2500,Notes Payable,,40000
,Total Liabilities,,70000
3000,Common Stock,,30000
3100,Retained Earnings,,30000
,Subtotal - Equity,,60000
4000,Sales Revenue,,200000
4100,Sales Returns and Allowances,3000,
,Total Revenue,,197000
5000,Cost of Goods Sold,110000,
,Operating Expenses,,
6000,Salaries Expense,40000,
6100,Rent Expense,12000,
6200,Depreciation Expense,6000,
6300,Interest Expense,2000,
6400,Advertising Expense,9000,
,Total Operating Expenses,69000,
,Total Expenses,179000,
,Totals,342000,342000
"""

_SECTIONED_SUBTOTALS = [
    "Total Current Assets",
    "Total Fixed Assets",
    "Total Assets",
    "Total Liabilities",
    "Subtotal - Equity",
    "Total Revenue",
    "Total Operating Expenses",
    "Total Expenses",
]

_DETAIL = """1000,Cash,50000,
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
6100,Rent Expense,12000,
6200,Depreciation Expense,6000,
6300,Interest Expense,2000,
6400,Advertising Expense,9000,
"""
_CLEAN = "Account Number,Account Name,Debit,Credit\n" + _DETAIL

# The evaluation's c21 file, verbatim.
_C21 = _CLEAN + ",Total Current Assets,100000,\n,Totals,442000,342000\n,Net Income,,18000\n"


def _api(csv: str, chunk_size: int | None = None, materiality: float = 1000.0) -> dict:
    kwargs = {"chunk_size": chunk_size} if chunk_size else {}
    logging.disable(logging.CRITICAL)
    try:
        raw = audit_trial_balance_streaming(csv.encode(), "tb.csv", materiality_threshold=materiality, **kwargs)
    finally:
        logging.disable(logging.NOTSET)
    return json.loads(TrialBalanceResponse.model_validate(raw).model_dump_json())


def _labels(api: dict) -> list[str]:
    return [row["label"] for row in api["data_quality"]["subtotal_rows"]]


def _pdf_text(api: dict) -> str:
    pdf = serialize_audit_pdf(AuditResultInput.model_validate({**api, "filename": "tb.csv"}))
    text = " ".join((p.extract_text() or "") for p in pypdf.PdfReader(io.BytesIO(pdf)).pages)
    return " ".join(text.split())


# ─── Labels ────────────────────────────────────────────────────────────────


class TestSubtotalLabels:
    @pytest.mark.parametrize(
        "label",
        [
            "Subtotal",
            "Sub-total",
            "SUB TOTAL",
            "Subtotal - Assets",
            "Sub-total: Payroll",
            "Total Current Assets",
            "Total Operating Expenses",
            "Total - Liabilities",
            "Total: Revenue",
            "total liabilities and equity:",
            "Total 1000 Checking",
        ],
    )
    def test_recognised(self, label):
        assert is_subtotal_label(label)

    @pytest.mark.parametrize(
        "label",
        [
            "Total",  # grand totals (Sprint 937 rule), not subtotals
            "Totals",
            "Grand Total",
            "Total Debits/Credits",
            "Total for the Period",
            "Totally Awesome Supplies",
            "Cash",
            "Accrued Total Compensation",
            "",
            None,
        ],
    )
    def test_not_recognised(self, label):
        assert not is_subtotal_label(label)


# ─── The detector ──────────────────────────────────────────────────────────


class TestSubtotalDetector:
    def test_gross_match_from_the_top(self):
        d = SubtotalDetector()
        d.add_detail(Decimal("100"), Decimal("0"))
        d.add_detail(Decimal("50"), Decimal("0"))
        assert d.is_subtotal(Decimal("150"), Decimal("0"))

    def test_net_match_for_a_one_column_figure(self):
        d = SubtotalDetector()
        d.add_detail(Decimal("60000"), Decimal("0"))
        d.add_detail(Decimal("0"), Decimal("12000"))
        assert d.is_subtotal(Decimal("48000"), Decimal("0"))

    def test_a_two_column_figure_must_match_gross(self):
        d = SubtotalDetector()
        d.add_detail(Decimal("60000"), Decimal("0"))
        d.add_detail(Decimal("0"), Decimal("12000"))
        # Same net (48,000) but shown in both columns: it does not restate the detail.
        assert not d.is_subtotal(Decimal("50000"), Decimal("2000"))

    def test_within_tolerance(self):
        d = SubtotalDetector()
        d.add_detail(Decimal("100.004"), Decimal("0"))
        assert d.is_subtotal(Decimal("100.00"), Decimal("0"))
        d.add_detail(Decimal("10"), Decimal("0"))
        assert not d.is_subtotal(Decimal("10.02"), Decimal("0"))


# ─── Single-sheet analysis ─────────────────────────────────────────────────


class TestSectionedTrialBalance:
    @pytest.fixture(scope="class")
    @classmethod
    def api(cls) -> dict:
        return _api(_SECTIONED)

    def test_totals_and_balance_are_right(self, api):
        assert api["total_debits"] == 342000.0
        assert api["total_credits"] == 342000.0
        assert api["balanced"] is True

    def test_category_totals_are_right(self, api):
        clean = _api(_CLEAN)
        assert api["analytics"]["category_totals"] == clean["analytics"]["category_totals"]
        assert float(api["analytics"]["category_totals"]["total_assets"]) == 148000.0

    def test_same_accounts_as_the_clean_file(self, api):
        clean = _api(_CLEAN)
        with_amounts = {
            a["account"]: (a["debit"], a["credit"]) for a in api["all_accounts"] if a["debit"] or a["credit"]
        }
        assert with_amounts == {a["account"]: (a["debit"], a["credit"]) for a in clean["all_accounts"]}

    def test_every_subtotal_is_named_with_its_amount(self, api):
        dq = api["data_quality"]
        assert dq["subtotal_rows_excluded"] == 8
        assert _labels(api) == _SECTIONED_SUBTOTALS
        assert dq["subtotal_rows"][1] == {"label": "Total Fixed Assets", "debit": "60000.00", "credit": "12000.00"}
        assert dq["subtotal_rows"][5] == {"label": "Total Revenue", "debit": "0.00", "credit": "197000.00"}

    def test_grand_total_still_dropped_by_the_sprint_937_rule(self, api):
        assert api["data_quality"]["totals_rows_excluded"] == 1

    def test_the_pdf_names_the_rows(self, api):
        text = _pdf_text(api)
        assert (
            "8 subtotal rows were left out of the totals because each restates the sum of the detail rows "
            'above it: "Total Current Assets" $100,000.00 debit; "Total Fixed Assets" $60,000.00 debit, '
            "$12,000.00 credit;"
        ) in text
        assert '"Total Revenue" $197,000.00 credit' in text
        # Rows accepted = 30 read - 1 totals row - 8 subtotals (the 3 header rows stay).
        assert "Rows Accepted 21" in text
        assert "Rows Rejected / Skipped 9" in text


class TestSubtotalAndGrandTotalOnly:
    def test_section_subtotals_without_headers(self):
        csv = (
            "Account Number,Account Name,Debit,Credit\n"
            "1000,Cash,50000,\n1100,Accounts Receivable,30000,\n,Total Current Assets,80000,\n"
            "2000,Accounts Payable,,20000\n,Total Liabilities,,20000\n"
            "3000,Common Stock,,60000\n,Total Equity,,60000\n"
            ",Total,80000,80000\n"
        )
        api = _api(csv)
        assert api["total_debits"] == 80000.0 and api["total_credits"] == 80000.0 and api["balanced"] is True
        assert _labels(api) == ["Total Current Assets", "Total Liabilities", "Total Equity"]
        assert api["data_quality"]["totals_rows_excluded"] == 1


class TestNetFigureSubtotal:
    def test_net_subtotal_of_a_section_with_both_columns(self):
        csv = (
            "Account Number,Account Name,Debit,Credit\n"
            ",Fixed Assets,,\n1500,Equipment,60000,\n1510,Accumulated Depreciation,,12000\n"
            ",Total Fixed Assets,48000,\n"
            ",Equity,,\n3000,Common Stock,,30000\n3100,Retained Earnings,,25000\n3200,Dividends,7000,\n"
            ",Total Equity,,48000\n"
        )
        api = _api(csv)
        assert api["total_debits"] == 67000.0 and api["total_credits"] == 67000.0 and api["balanced"] is True
        assert _labels(api) == ["Total Fixed Assets", "Total Equity"]


class TestRealAccountsKeepTheirBalance:
    def test_a_total_named_account_not_equal_to_the_rows_above(self):
        csv = "Account,Debit,Credit\nCash,50000,\nTotal Rewards Payable,,5000\nCommon Stock,,45000\n"
        api = _api(csv)
        assert api["data_quality"]["subtotal_rows_excluded"] == 0
        assert api["total_credits"] == 50000.0 and api["balanced"] is True
        assert any(a["account"] == "Total Rewards Payable" and a["credit"] == 5000.0 for a in api["all_accounts"])

    def test_coincidence_guard_run_must_start_at_a_section_start(self):
        # "Total Return Swap Receivable" equals the single row just above it (5,000), but that run
        # does not begin at a section start (Cash precedes it with no header or subtotal between),
        # so it is a real account and keeps its balance.
        csv = (
            "Account Number,Account Name,Debit,Credit\n"
            "1000,Cash,20000,\n1100,Accounts Receivable,5000,\n,Total Return Swap Receivable,5000,\n"
            "3000,Common Stock,,30000\n"
        )
        api = _api(csv)
        assert api["data_quality"]["subtotal_rows_excluded"] == 0
        assert api["total_debits"] == 30000.0 and api["balanced"] is True

    def test_a_subtotal_label_with_an_account_number_is_an_account(self):
        csv = "Account Number,Account Name,Debit,Credit\n1000,Cash,20000,\n1999,Total Cash,20000,\n3000,Equity,,40000\n"
        api = _api(csv)
        assert api["data_quality"]["subtotal_rows_excluded"] == 0
        assert api["total_debits"] == 40000.0 and api["balanced"] is True

    # Codex #439: an account-number header the identifier list does not know by name.
    _GL_CODE = (
        "GL_Code,Account Name,Debit,Credit\n1000,Cash,100,\n1050,Total Return Swap Receivable,100,\n3000,Equity,,200\n"
    )

    def test_a_numbered_account_under_a_gl_code_header_keeps_its_balance(self):
        api = _api(self._GL_CODE)
        assert api["column_detection"]["account_column"] == "GL_Code"
        assert api["data_quality"]["subtotal_rows_excluded"] == 0
        assert api["total_debits"] == 200.0 and api["balanced"] is True

    def test_preflight_keeps_it_too(self):
        df = pd.read_csv(io.StringIO(self._GL_CODE), dtype=str)
        rows, cols = df.to_dict("records"), list(df.columns)
        assert detect_subtotal_rows(rows, cols, "Debit", "Credit", "GL_Code", account_cols=("GL_Code",)) == []
        report = run_preflight(cols, rows, "tb.csv", rows_submitted=3).to_dict()
        assert report["intake"]["rows_excluded"] == 0


class TestEvaluationC21:
    def test_c21_as_written_is_left_alone(self):
        # c21 puts "Total Current Assets" (100,000) after every account, not after the current
        # assets, so it restates no run of rows directly above it and is not dropped; its
        # "Totals" row (442,000 / 342,000) equals no column sums either. Unchanged, by design:
        # a row is never dropped on its label alone.
        api = _api(_C21)
        assert api["data_quality"]["subtotal_rows_excluded"] == 0
        # The evaluation recorded 884,000 / 702,000 for this file; it is unchanged.
        assert api["total_debits"] == 884000.0 and api["total_credits"] == 702000.0

    def test_c21_with_the_subtotal_under_its_section(self):
        lines = _CLEAN.splitlines()
        csv = "\n".join(lines[:4] + [",Total Current Assets,100000,"] + lines[4:]) + "\n,Totals,342000,342000\n"
        api = _api(csv)
        assert api["total_debits"] == 342000.0 and api["total_credits"] == 342000.0 and api["balanced"] is True
        assert _labels(api) == ["Total Current Assets"]
        assert float(api["analytics"]["category_totals"]["total_assets"]) == 148000.0
        assert api["data_quality"]["totals_rows_excluded"] == 1


class TestNoSubtotalRowsNoChange:
    def test_clean_file(self):
        api = _api(_CLEAN)
        assert api["data_quality"]["subtotal_rows_excluded"] == 0
        assert api["data_quality"]["subtotal_rows"] == []
        assert api["total_debits"] == 342000.0 and api["balanced"] is True

    def test_the_pdf_says_nothing_about_subtotals(self):
        assert "subtotal" not in _pdf_text(_api(_CLEAN)).lower()


# ─── Chunk boundaries ──────────────────────────────────────────────────────


class TestChunkBoundaries:
    @pytest.mark.parametrize("chunk_size", [1, 2, 3, 4, 7])
    def test_same_result_whatever_the_chunk_size(self, chunk_size, monkeypatch):
        calls = []
        original = StreamingAuditor.process_chunk

        def spy(self, chunk, rows_so_far):
            calls.append(len(chunk))
            return original(self, chunk, rows_so_far)

        monkeypatch.setattr(StreamingAuditor, "process_chunk", spy)
        api = _api(_SECTIONED, chunk_size=chunk_size)
        assert max(calls) <= chunk_size and len(calls) > 1
        assert api["total_debits"] == 342000.0 and api["total_credits"] == 342000.0 and api["balanced"] is True
        assert _labels(api) == _SECTIONED_SUBTOTALS
        assert api["data_quality"]["totals_rows_excluded"] == 1


# ─── Multi-sheet ───────────────────────────────────────────────────────────


def test_multi_sheet_drops_each_sheets_subtotals():
    sheet_a = pd.DataFrame(
        {
            "Account Name": ["Cash", "Accounts Receivable", "Total Current Assets", "Common Stock", "Total Equity"],
            "Debit": [10000.0, 25000.0, 35000.0, 0, 0],
            "Credit": [0, 0, 0, 35000.0, 35000.0],
        }
    )
    sheet_b = pd.DataFrame(
        {
            "Account Name": ["Cash", "Subtotal - Assets", "Accounts Payable", "Retained Earnings", "Total"],
            "Debit": [5000.0, 5000.0, 0, 0, 5000.0],
            "Credit": [0, 0, 2000.0, 3000.0, 5000.0],
        }
    )
    output = io.BytesIO()
    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        sheet_a.to_excel(writer, sheet_name="A", index=False)
        sheet_b.to_excel(writer, sheet_name="B", index=False)
    logging.disable(logging.CRITICAL)
    try:
        raw = audit_trial_balance_multi_sheet(
            file_bytes=output.getvalue(), filename="m.xlsx", selected_sheets=["A", "B"], materiality_threshold=0
        )
    finally:
        logging.disable(logging.NOTSET)
    api = json.loads(TrialBalanceResponse.model_validate(raw).model_dump_json())
    assert api["total_debits"] == 40000.0 and api["total_credits"] == 40000.0 and api["balanced"] is True
    dq = api["data_quality"]
    assert dq["subtotal_rows_excluded"] == 3
    assert [(r["sheet"], r["label"]) for r in dq["subtotal_rows"]] == [
        ("A", "Total Current Assets"),
        ("A", "Total Equity"),
        ("B", "Subtotal - Assets"),
    ]
    assert dq["totals_rows_excluded"] == 1
    assert '"Subtotal - Assets" (sheet "B") $5,000.00 debit' in _pdf_text(api)


# ─── Preflight applies the same rule ───────────────────────────────────────


class TestPreflight:
    @staticmethod
    def _rows(csv: str) -> tuple[list[dict], list[str]]:
        df = pd.read_csv(io.StringIO(csv), dtype=str)
        return df.to_dict("records"), list(df.columns)

    def test_detect_subtotal_rows_matches_the_analysis(self):
        rows, cols = self._rows(_SECTIONED)
        found = detect_subtotal_rows(rows, cols, "Debit", "Credit", "Account Number")
        assert [rows[i]["Account Name"] for i in found] == _SECTIONED_SUBTOTALS

    def test_preflight_excludes_and_notes_them(self):
        rows, cols = self._rows(_SECTIONED)
        report = run_preflight(cols, rows, "tb.csv", rows_submitted=31).to_dict()
        intake = report["intake"]
        assert intake["rows_excluded"] == 9  # 8 subtotals + the totals row
        notes = " ".join(intake["notes"])
        assert 'Row 6 ("Total Current Assets") restates the sum of the detail rows above it' in notes
        assert "Row 31 appears to be a summary totals row" in notes
