"""How an uploaded file is read: its dates, amounts, headers, Dr/Cr marks and sheet, and what the result says about it."""

import io
import zipfile

import openpyxl
import pytest
from fastapi import HTTPException

from audit.streaming_auditor import StreamingAuditor
from bank_reconciliation import reconcile_bank_statement
from security_utils import process_tb_chunked
from services.audit.revenue_testing.analysis import run_revenue_testing
from shared.file_notes import file_notes
from shared.file_reading import mark_date_order, net_two_columns, reading_notes
from shared.parsing_helpers import DateOrder, date_order, is_unreadable_amount, parse_amount, parse_date
from shared.upload_pipeline import parse_uploaded_file


def _csv(text: str, name: str = "file.csv", tool: str | None = None) -> tuple[list[str], list[dict]]:
    return parse_uploaded_file(text.encode("utf-8"), name, tool=tool)


def _workbook(sheets: dict[str, list[list]], active: str | None = None) -> bytes:
    book = openpyxl.Workbook()
    book.remove(book.active)
    for title, rows in sheets.items():
        sheet = book.create_sheet(title)
        for row in rows:
            sheet.append(row)
    if active:
        book.active = book.sheetnames.index(active)
    out = io.BytesIO()
    book.save(out)
    return out.getvalue()


def _trial_balance(content: bytes, name: str = "tb.csv") -> StreamingAuditor:
    auditor = StreamingAuditor(materiality_threshold=0)
    for chunk, rows in process_tb_chunked(content, name, 1000):
        auditor.process_chunk(chunk, rows)
    auditor.finish_ingestion()
    return auditor


def _totals(auditor: StreamingAuditor) -> tuple[float, float]:
    result = auditor.get_balance_result()
    return float(result["total_debits"]), float(result["total_credits"])


class TestDateOrder:
    @pytest.mark.parametrize(
        ("header", "values", "expected"),
        [
            # 25 cannot be a month, so the column is day first and 03/04 is 3 April.
            ("Date", ["03/04/2026", "25/04/2026"], DateOrder.DAY_FIRST),
            ("Date", ["03-04-2026", "25-04-2026"], DateOrder.DAY_FIRST),
            ("Date", ["03/04/2026 09:30", "25/04/2026 17:05"], DateOrder.DAY_FIRST),
            ("Date", ["03/04/2026", "04/25/2026"], DateOrder.MONTH_FIRST),
            ("Date", ["03/04/2026", "05/06/2026"], DateOrder.UNSETTLED),
            ("Date (DD/MM/YYYY)", ["03/04/2026"], DateOrder.DAY_FIRST),
            ("Date dd-mm-yyyy", ["03-04-2026"], DateOrder.DAY_FIRST),
            ("Date (MM/DD/YYYY)", ["03/04/2026"], DateOrder.MONTH_FIRST),
            ("Date", ["25/04/2026", "04/25/2026"], DateOrder.MONTH_FIRST_MIXED),
            # The same day either way, and an ISO date, settle nothing and need no notice.
            ("Date", ["04/04/2026", "2026-04-03"], DateOrder.NOT_NUMERIC),
        ],
    )
    def test_the_column_decides(self, header, values, expected):
        assert date_order(header, values) is expected

    def test_a_day_first_column_is_read_day_first(self):
        rows = [{"Date": "03/04/2026"}, {"Date": "25/04/2026"}]
        notes = mark_date_order(rows, ["Date"])
        assert [parse_date(r["Date"]).isoformat() for r in rows] == ["2026-04-03", "2026-04-25"]
        assert notes == ["Dates in “Date” were read as day/month/year."]
        # The same text from another file, with no such column, stays month first.
        assert parse_date("03/04/2026").isoformat() == "2026-03-04"

    def test_an_unsettled_column_is_read_month_first_and_says_so(self):
        rows = [{"Date": "03/04/2026"}]
        notes = mark_date_order(rows, ["Date"])
        assert parse_date(rows[0]["Date"]).isoformat() == "2026-03-04"
        assert len(notes) == 1 and "were read as month/day/year" in notes[0]


# One file per testing tool, with day-first dates in the column the tool dates its rows by.
_DATED_FILES = {
    "ap_testing": "Vendor Name,Invoice Number,Invoice Date,Payment Date,Amount\nA,1,{a},{a},100\nB,2,{b},{b},200\n",
    "journal_entry_testing": "Entry ID,Date,Account,Debit,Credit\n1,{a},Cash,100,0\n2,{b},Sales,0,100\n",
    "payroll_testing": "Employee ID,Employee Name,Pay Date,Gross Pay\n1,Ann,{a},100\n2,Bo,{b},200\n",
    "revenue_testing": "Date,Account,Amount,Description\n{a},Sales,100,x\n{b},Sales,200,y\n",
    "fixed_asset_testing": "Asset ID,Description,Cost,Acquisition Date\n1,Van,100,{a}\n2,Desk,200,{b}\n",
    "inventory_testing": "Item ID,Description,Quantity,Unit Cost,Last Movement Date\n1,Nut,5,2,{a}\n2,Bolt,6,3,{b}\n",
}


def _run_tool(tool: str, columns: list[str], rows: list[dict]):
    from services.audit.ap_testing.analysis import run_ap_testing
    from services.audit.fixed_asset_testing.analysis import run_fixed_asset_testing
    from services.audit.inventory_testing.analysis import run_inventory_testing
    from services.audit.je_testing.analysis import run_je_testing
    from services.audit.payroll_testing.analysis import run_payroll_testing

    run = {
        "ap_testing": run_ap_testing,
        "journal_entry_testing": run_je_testing,
        "payroll_testing": run_payroll_testing,
        "revenue_testing": run_revenue_testing,
        "fixed_asset_testing": run_fixed_asset_testing,
        "inventory_testing": run_inventory_testing,
    }[tool]
    return run(columns, rows) if tool == "payroll_testing" else run(rows, columns)


class TestEveryToolSaysHowItReadTheFile:
    @pytest.mark.parametrize("tool", sorted(_DATED_FILES))
    def test_day_first_dates(self, tool):
        columns, rows = _csv(_DATED_FILES[tool].format(a="03/04/2026", b="25/04/2026"), tool=tool)
        first = rows[0]  # an engine may empty the list when it is done
        result = _run_tool(tool, columns, rows)
        assert any("day/month/year" in issue for issue in result.data_quality.detected_issues)
        dated = [v for v in first.values() if v == "03/04/2026"]
        assert dated and all(parse_date(v).isoformat() == "2026-04-03" for v in dated)

    @pytest.mark.parametrize("tool", sorted(_DATED_FILES))
    def test_unreadable_amounts_are_counted(self, tool):
        text = _DATED_FILES[tool].format(a="2026-04-03", b="2026-04-25")
        # The second row's amount in the European form: "1.234,56".
        text = text.replace(",200", ',"1.234,56"').replace("0,100\n", '0,"1.234,56"\n').replace("6,3,", '6,"1.234,56",')
        columns, rows = _csv(text, tool=tool)
        issues = _run_tool(tool, columns, rows).data_quality.detected_issues
        assert any(i.startswith("1 value in") and "“1.234,56”" in i and "counts as zero" in i for i in issues), issues

    def test_a_receivables_run_names_the_file(self):
        from services.audit.ar_aging.analysis import ARAgingConfig, run_ar_aging

        tb_columns, tb_rows = _csv("Account Name,Debit,Credit\nAccounts Receivable,300,0\n")
        sl_columns, sl_rows = _csv(
            "Customer Name,Invoice Number,Due Date,Amount\nA,1,03/04/2026,100\nB,2,25/04/2026,200\nC,3,25/04/2026,n.b.\n"
        )
        result = run_ar_aging(tb_rows, tb_columns, sl_rows, sl_columns, config=ARAgingConfig(as_of_date="2026-05-03"))
        issues = result.data_quality.detected_issues
        assert "Sub-ledger: Dates in “Due Date” were read as day/month/year." in issues
        assert any(i.startswith("Sub-ledger: 1 value in “Amount”") for i in issues)
        # Due 3 April and 25 April, aged at 3 May: 30 and 8 days, so the whole 300 is in 0-30.
        # Read as 4 March the first would be 60 days.
        assert float(next(b["amount"] for b in result.aging_schedule if b["bucket"] == "Current (0-30)")) == 300

    def test_a_1099_payment_date_that_cannot_be_read_is_reported(self):
        from form_1099_engine import Form1099Config, VendorPayment, VendorRecord, prepare_1099s

        # Paid in 2025, paid in 2024, and not a date: the last is counted in 2025, and said to be.
        payments = [
            VendorPayment(vendor_id="V1", amount=700, payment_date=when)
            for when in ("25/12/2025", "25/12/2024", "sometime")
        ]
        result = prepare_1099s(
            Form1099Config(tax_year=2025, vendors=[VendorRecord("V1", "Ann", tin="123456789")], payments=payments)
        )
        assert float(result.candidates[0].total_reportable) == 1400
        assert any(n.startswith("1 payment date could not be read") for n in result.notices)


class TestDebitAndCreditColumns:
    """A cheque of 100 and a deposit of 250, in every layout a bank or a ledger exports them."""

    BANK = {
        "debit_credit": "Date,Description,Debit,Credit,Balance\n2026-01-05,Cheque,100,,900\n2026-01-06,Deposit,,250,1150\n",
        "withdrawals_deposits": "Date,Description,Withdrawals,Deposits\n2026-01-05,Cheque,100,\n2026-01-06,Deposit,,250\n",
        "written_negative": "Date,Description,Withdrawals,Deposits\n2026-01-05,Cheque,-100,\n2026-01-06,Deposit,,250\n",
        "paid_out_paid_in": "Date,Details,Paid out,Paid in\n2026-01-05,Cheque,100,\n2026-01-06,Deposit,,250\n",
        "mark": "Date,Description,Amount,Dr/Cr\n2026-01-05,Cheque,100,DR\n2026-01-06,Deposit,250,CR\n",
        "mark_and_balance": (
            "Date,Description,Type,Amount,Balance\n2026-01-05,Cheque,DR,100,900\n2026-01-06,Deposit,CR,250,1150\n"
        ),
        "signed": "Date,Description,Amount\n2026-01-05,Cheque,-100\n2026-01-06,Deposit,250\n",
    }
    LEDGER = {
        # In a cash ledger a debit is money in.
        "debit_credit": "Date,Description,Debit,Credit\n2026-01-05,Cheque,,100\n2026-01-06,Deposit,250,\n",
        "receipts_payments": "Date,Description,Receipts,Payments\n2026-01-05,Cheque,,100\n2026-01-06,Deposit,250,\n",
        "signed": "Date,Description,Amount\n2026-01-05,Cheque,-100\n2026-01-06,Deposit,250\n",
    }

    @pytest.mark.parametrize("bank", sorted(BANK))
    @pytest.mark.parametrize("ledger", sorted(LEDGER))
    def test_both_sides_agree(self, bank, ledger):
        bank_columns, bank_rows = _csv(self.BANK[bank], tool="bank_reconciliation")
        ledger_columns, ledger_rows = _csv(self.LEDGER[ledger], tool="bank_reconciliation")
        result = reconcile_bank_statement(bank_rows, ledger_rows, bank_columns, ledger_columns)
        assert result.summary.matched_count == 2
        # -100 + 250 = 150 on both sides.
        assert float(result.summary.total_bank) == float(result.summary.total_ledger) == 150

    def test_the_convention_is_stated(self):
        columns, rows = _csv(self.BANK["debit_credit"], tool="bank_reconciliation")
        ledger_columns, ledger_rows = _csv(self.LEDGER["debit_credit"], tool="bank_reconciliation")
        result = reconcile_bank_statement(rows, ledger_rows, columns, ledger_columns)
        assert result.bank_column_detection.amount_column == "Credit less Debit"
        assert result.ledger_column_detection.amount_column == "Debit less Credit"
        assert not result.bank_column_detection.requires_mapping
        notes = file_notes(result.to_dict())
        assert (
            "Bank statement: The amount of each row is “Credit” less “Debit”, so money into the account is positive "
            "and money out is negative." in notes
        )

    def test_a_column_the_user_maps_is_used(self):
        columns, rows = _csv(self.BANK["debit_credit"], tool="bank_reconciliation")
        result = reconcile_bank_statement(rows, rows, columns, columns, bank_mapping={"amount_column": "Credit"})
        assert float(result.summary.total_bank) == 250

    def test_unreadable_cells_of_the_pair_are_counted(self):
        rows = [{"Debit": "1.234,56", "Credit": ""}, {"Debit": "", "Credit": "50"}]
        net = net_two_columns(rows, ["Debit", "Credit"], debit_is_positive=False, result="x")
        assert net is not None and any(n.startswith("1 value in “Debit”") for n in net.notes)

    def test_revenue_is_credit_less_debit(self):
        columns, rows = _csv(
            "Date,Account,Description,Debit,Credit\n2026-01-05,Sales,Invoice,,1000\n2026-01-06,Sales,Refund,200,\n",
            tool="revenue_testing",
        )
        result = run_revenue_testing(rows, columns)
        # 1,000 of revenue less a 200 refund.
        assert [float(r["Credit less Debit"]) for r in rows] == [1000, -200]
        assert result.column_detection.amount_column == "Credit less Debit"
        assert any("“Credit” less “Debit”" in n for n in result.column_detection.detection_notes)

    @staticmethod
    def _net(pairs, columns=("Debit", "Credit"), *, debit_is_positive):
        rows = [dict(zip(columns, pair)) for pair in pairs]
        net = net_two_columns(rows, list(columns), debit_is_positive=debit_is_positive, result="x")
        assert net is not None
        return [float(row[net.column]) for row in rows], [n for n in net.notes if "reversal" in n]

    def test_credits_all_written_negative_are_credits(self):
        """A ledger: 500.00 in, and -120.00 in Credit is 120.00 out. Revenue is the reverse: -500, +120."""
        pairs = [("500", ""), ("0", "-120")]
        amounts, notes = self._net(pairs, debit_is_positive=True)
        assert amounts == [500, -120]
        assert notes == [
            "Every amount in “Credit” is zero or negative and no debit is negative, so each negative amount there "
            "is read as a credit, not as a reversal: -500.00 is a credit of 500.00."
        ]
        assert self._net(pairs, debit_is_positive=False) == ([-500, 120], notes)

    @pytest.mark.parametrize(
        ("pairs", "amounts"),
        [
            # Reversals only: 80 taken back from a debit, 80 taken back from a credit.
            ([("-80", ""), ("", "-80")], [-80, 80]),
            # One positive credit, so the -80 beside it takes 80 of a credit back.
            ([("", "500"), ("", "-80")], [-500, 80]),
        ],
    )
    def test_other_negatives_stay_reversals(self, pairs, amounts):
        assert self._net(pairs, debit_is_positive=True) == (amounts, [])

    def test_withdrawals_written_negative_are_money_out_and_the_result_says_so(self):
        amounts, notes = self._net([("-100", ""), ("", "250")], ("Withdrawals", "Deposits"), debit_is_positive=False)
        assert amounts == [-100, 250]
        assert len(notes) == 1 and "“Withdrawals”" in notes[0] and "read as money out" in notes[0]

    def test_debits_all_written_negative_are_reversals_and_the_result_says_so(self):
        """Revenue, credit less debit: 0 - (-60) = 60, and 100 - 0 = 100."""
        amounts, notes = self._net([("-60", ""), ("", "100")], debit_is_positive=False)
        assert amounts == [60, 100]
        assert len(notes) == 1 and "“Debit”" in notes[0] and "read as a reversal of a debit" in notes[0]

    @pytest.mark.parametrize("header", ["Debit", "Withdrawals", "Paid out"])
    def test_a_money_out_column_written_negative_matches_the_ledger(self, header):
        """Bank: -60.00 out and 100.00 in is 100 - 60 = 40. Ledger: 100.00 debit less 60.00 credit is 40."""
        other = {"Debit": "Credit", "Withdrawals": "Deposits", "Paid out": "Paid in"}[header]
        columns, rows = _csv(
            f"Date,Description,{header},{other}\n2026-01-05,Cheque,-60.00,\n2026-01-06,Deposit,0,100.00\n",
            tool="bank_reconciliation",
        )
        ledger_columns, ledger_rows = _csv(
            "Date,Description,Debit,Credit\n2026-01-05,Cheque,,60.00\n2026-01-06,Deposit,100.00,\n",
            tool="bank_reconciliation",
        )
        result = reconcile_bank_statement(rows, ledger_rows, columns, ledger_columns)
        assert float(result.summary.total_bank) == float(result.summary.total_ledger) == 40
        assert result.summary.matched_count == 2
        assert (
            f"Bank statement: Every amount in “{header}” is zero or negative and no amount in “{other}” is negative, "
            "so each negative amount there is read as money out, not as a reversal: -500.00 is 500.00 paid out."
        ) in file_notes(result.to_dict())

    @pytest.mark.parametrize(
        ("lines", "total"),
        [
            # 60 out, then 20 of a withdrawal taken back: 100 - 60 + 20 = 60.
            ("2026-01-05,Cheque,60,\n2026-01-06,Returned,-20,\n2026-01-07,Deposit,,100\n", 60),
            # A negative credit beside it, so signs mark reversals: 60 back in, 100 back out.
            ("2026-01-05,Returned,-60,\n2026-01-07,Reversed,,-100\n", -40),
        ],
    )
    def test_other_negative_bank_debits_stay_reversals(self, lines, total):
        columns, rows = _csv(f"Date,Description,Debit,Credit\n{lines}", tool="bank_reconciliation")
        result = reconcile_bank_statement(rows, [], columns, ["Date", "Amount"])
        assert float(result.summary.total_bank) == total
        assert not any("read as money out" in n for n in file_notes(result.to_dict()))

    def test_the_ledger_side_keeps_the_shared_rule(self):
        """Debit -60 in a cash ledger is a receipt taken back: -60 + (0 - 0) = -60, with a note."""
        columns, rows = _csv("Date,Description,Debit,Credit\n2026-01-05,Reversal,-60,\n", tool="bank_reconciliation")
        result = reconcile_bank_statement([], rows, ["Date", "Amount"], columns)
        assert float(result.summary.total_ledger) == -60
        assert any("read as a reversal of a debit" in n for n in file_notes(result.to_dict()))

    def test_one_amount_column_is_left_alone(self):
        assert net_two_columns([], ["Amount", "Debit", "Credit"], debit_is_positive=True, result="x") is None


class TestTrialBalance:
    ROWS = "Account Number,Account Name,Debit,Credit"

    def test_an_empty_last_field_does_not_move_the_columns(self):
        content = f"{self.ROWS}\n1000,Cash,500,0,\n2000,Loan,0,500,\n".encode()
        auditor = _trial_balance(content)
        assert _totals(auditor) == (500, 500)
        assert set(auditor.account_balances) == {"1000", "2000"}

    def test_the_values_beside_an_empty_last_field_are_unchanged(self):
        text = 'Account,Name,Debit,Credit\n0100,"Smith, ""J"" & Co",100.00,,\n=A1,-Other,,100.00,\n'
        _, rows = _csv(text, tool="trial_balance")
        assert [(r["Account"], r["Name"]) for r in rows] == [("0100", 'Smith, "J" & Co'), ("=A1", "-Other")]
        assert [parse_amount(r["Credit"]) for r in rows] == [0, 100]

    def test_a_filled_extra_field_is_refused_with_its_line(self):
        with pytest.raises(HTTPException) as refused:
            _trial_balance(f"{self.ROWS}\n1000,Cash,500,0\n2000,Loan,0,500,99\n".encode())
        assert refused.value.status_code == 400 and "3" in str(refused.value.detail)

    @pytest.mark.parametrize("credits", ["500", "-500"])
    def test_a_dr_cr_column_gives_the_side(self, credits):
        text = f"Account,Balance,Dr/Cr\nCash,700,Dr\nLoan,{credits},Cr\nSales,{credits[:-3]}200,Cr\nTotal,700,\n"
        auditor = _trial_balance(text.encode())
        assert _totals(auditor) == (700, 700)
        assert any("Dr/Cr marks in “Dr/Cr”" in n for n in auditor.reading_notes)
        assert not any("could not be read" in n for n in auditor.reading_notes)

    def test_a_balance_against_its_mark_keeps_its_sign(self):
        # Credits are written both ways, so the minus on "Refunds" is a debit balance of 50.
        auditor = _trial_balance(b"Account,Balance,Dr/Cr\nCash,450,Dr\nSales,500,Cr\nRefunds,-50,Cr\n")
        assert _totals(auditor) == (500, 500)

    def test_a_missing_mark_is_reported_and_no_side_is_guessed(self):
        auditor = _trial_balance(b"Account,Balance,Dr/Cr\nCash,500,Dr\nSales,500,Cr\nFees,25,\n")
        assert _totals(auditor) == (500, 500)
        assert any("“25 (no Dr/Cr)”" in n for n in auditor.reading_notes)

    def test_marks_that_are_not_dr_or_cr_are_refused(self):
        with pytest.raises(HTTPException, match="should say Dr or Cr"):
            _trial_balance(b"Account,Balance,Dr/Cr\nCash,500,x\nSales,500,y\n")

    def test_unreadable_amounts_are_counted(self):
        auditor = _trial_balance(f'{self.ROWS}\n1000,Cash,"1.234,56",\n2000,Loan,,500 CR\n3000,Fees,-,n/a\n'.encode())
        notes = auditor.reading_notes
        assert len(notes) == 2
        assert notes[0].startswith("1 value in “Debit”") and "“1.234,56”" in notes[0]
        assert notes[1].startswith("1 value in “Credit”") and "“500 CR”" in notes[1]

    NEGATIVE_CREDITS = "Account,Debit,Credit\nCash,1000,\nRent,500,0\nLoan,,-900\nSales,0,(600)\n"
    NEGATIVE_CREDITS_NOTE = (
        "Every amount in “Credit” is zero or negative and no debit is negative, so each negative amount there is "
        "read as a credit, not as a reversal: -500.00 is a credit of 500.00."
    )

    @pytest.mark.parametrize("name", ["tb.csv", "tb.tsv", "tb.xlsx"])
    def test_credits_all_written_negative_are_credits(self, name):
        """Debits 1,000 + 500 = 1,500; credits -900 and -600 are 1,500. In balance, with one note."""
        lines = [line.split(",") for line in self.NEGATIVE_CREDITS.splitlines()]
        if name.endswith("xlsx"):
            content = _workbook({"TB": [[float(c) if c.lstrip("-").isdigit() else c for c in r] for r in lines]})
        else:
            content = "\n".join(("\t" if "tsv" in name else ",").join(r) for r in lines).encode()
        auditor = _trial_balance(content, name)
        assert _totals(auditor) == (1500, 1500)
        assert auditor.reading_notes == [self.NEGATIVE_CREDITS_NOTE]

    @pytest.mark.parametrize(
        ("lines", "totals"),
        [
            ("Cash,500,\nLoan,,600\nRefund,,-100\n", (500, 500)),  # 600 - 100 = 500
            ("Cash,-80,\nLoan,,-80\n", (-80, -80)),  # reversals only
        ],
    )
    def test_other_negatives_stay_reversals(self, lines, totals):
        auditor = _trial_balance(f"Account,Debit,Credit\n{lines}".encode())
        assert _totals(auditor) == totals and auditor.reading_notes == []

    def test_the_rule_reads_the_columns_the_user_mapped(self):
        from audit.pipeline import audit_trial_balance_streaming

        content = self.NEGATIVE_CREDITS.replace("Debit,Credit", "Col B,Col C").encode()
        mapping = {"account_column": "Account", "debit_column": "Col B", "credit_column": "Col C"}
        result = audit_trial_balance_streaming(content, "tb.csv", 0, column_mapping=mapping)
        assert result["balanced"] is True and float(result["total_credits"]) == 1500
        assert result["data_quality"]["reading_notes"] == [self.NEGATIVE_CREDITS_NOTE.replace("Credit”", "Col C”")]

    @pytest.mark.parametrize("kwargs", [{"tool": "trial_balance"}, {"tool": "ar_aging", "dr_cr_marks": True}])
    def test_the_other_trial_balance_readers_apply_the_rule(self, kwargs):
        _, rows = parse_uploaded_file(self.NEGATIVE_CREDITS.encode(), "tb.csv", **kwargs)
        assert [parse_amount(row["Credit"]) for row in rows] == [0, 0, 900, 600]
        assert reading_notes(rows) == [self.NEGATIVE_CREDITS_NOTE]

    def test_the_result_and_the_exports_carry_the_notes(self):
        from audit_engine import audit_trial_balance_streaming
        from excel_generator import generate_workpaper
        from export.serializers.csv import serialize_trial_balance_csv
        from shared.schemas import AuditResultInput

        content = f'{self.ROWS}\n1000,Cash,500,\n2000,Loan,,"1.234,56"\n'.encode()
        result = audit_trial_balance_streaming(content, "tb.csv", materiality_threshold=0)
        (note,) = result["data_quality"]["reading_notes"]
        assert "“1.234,56”" in note
        payload = AuditResultInput.model_validate({**result, "filename": "tb"})
        assert "1.234,56" in serialize_trial_balance_csv(payload).decode("utf-8-sig")
        book = openpyxl.load_workbook(io.BytesIO(generate_workpaper(payload.model_dump(), "tb")))
        assert note in [cell.value for (cell,) in book["Summary"].iter_rows(max_col=1)]


class TestHeadersAndCells:
    def test_repeated_headers_are_numbered_alike_in_csv_and_xlsx(self):
        rows = [["Name", "Amount", "Amount", None], ["A", 1, 2, 3]]
        csv_columns, csv_rows = _csv("Name,Amount,Amount,\nA,1,2,3\n")
        xlsx_columns, xlsx_rows = parse_uploaded_file(_workbook({"S": rows}), "f.xlsx")
        assert csv_columns == xlsx_columns == ["Name", "Amount", "Amount.1", "Unnamed: 3"]
        assert [csv_rows[0][c] for c in csv_columns] == [xlsx_rows[0][c] for c in xlsx_columns] == ["A", 1, 2, 3]
        assert any("“Amount”" in n for n in reading_notes(csv_rows))
        assert reading_notes(csv_rows) == reading_notes(xlsx_rows)

    def test_leading_zeros_are_kept(self):
        _, rows = _csv("Customer ID,Zip,Amount\n00123,02134,10.50\n00124,10001,20\n")
        assert [r["Customer ID"] for r in rows] == ["00123", "00124"]
        assert [r["Zip"] for r in rows] == ["02134", "10001"]
        assert [float(r["Amount"]) for r in rows] == [10.5, 20.0]

    def test_na_is_a_name_and_a_blank_amount(self):
        _, rows = _csv("Vendor Name,Region,Amount\nAcme,NA,5\nBolt,EU,NA\n")
        assert [r["Region"] for r in rows] == ["NA", "EU"]
        assert not is_unreadable_amount(rows[1]["Amount"])

    def test_windows_1252_text(self):
        _, rows = parse_uploaded_file("Name,Amount\nO’Brien – €5 fee,5\n".encode("cp1252"), "f.csv")
        assert rows[0]["Name"] == "O’Brien – €5 fee"


class TestWhichSheet:
    SHEETS = {
        "Notes": [["Read me"], ["hello"]],
        "TB": [["Account", "Debit", "Credit"], ["Cash", 500, 0], ["Loan", 0, 500]],
    }

    def test_every_reader_takes_the_sheet_the_workbook_opens_on(self):
        content = _workbook(self.SHEETS, active="TB")
        _, rows = parse_uploaded_file(content, "f.xlsx")
        auditor = _trial_balance(content, "f.xlsx")
        expected = "The workbook has 2 sheets. Only the sheet “TB”, the one it opens on, was read."
        assert [r["Account"] for r in rows] == ["Cash", "Loan"]
        assert _totals(auditor) == (500, 500)
        assert reading_notes(rows) == auditor.reading_notes == [expected]

    def test_one_sheet_needs_no_note(self):
        _, rows = parse_uploaded_file(_workbook({"TB": self.SHEETS["TB"]}), "f.xlsx")
        assert reading_notes(rows) == []


def _wide_workbook() -> bytes:
    """A small file whose rows each name a cell in the last column a sheet can have (XFD, the 16,384th)."""
    source = _workbook({"S": [["Account", "Debit", "Credit"]]})
    out = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(source)) as old, zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as new:
        for item in old.namelist():
            data = old.read(item)
            if item == "xl/worksheets/sheet1.xml":
                rows = "".join(
                    f'<row r="{n}"><c r="A{n}"><v>1</v></c><c r="XFD{n}"><v>1</v></c></row>' for n in range(1, 51)
                )
                data = (
                    '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
                    f"<sheetData>{rows}</sheetData></worksheet>"
                ).encode()
            new.writestr(item, data)
    return out.getvalue()


class TestSheetSize:
    @pytest.mark.parametrize("read", ["ledger", "trial_balance"])
    def test_a_wide_sheet_is_refused_at_its_first_row(self, read):
        content = _wide_workbook()
        with pytest.raises(HTTPException, match="16,384 columns"):
            if read == "ledger":
                parse_uploaded_file(content, "f.xlsx")
            else:
                list(process_tb_chunked(content, "f.xlsx", 1000))

    def test_the_cells_are_counted_while_reading(self, monkeypatch):
        import shared.xlsx_reader as reader

        monkeypatch.setattr(reader, "MAX_CELL_COUNT", 10)
        # 4 rows of 3 = 12 cells.
        content = _workbook({"S": [["A", "B", "C"], [1, 2, 3], [1, 2, 3], [1, 2, 3]]})
        with pytest.raises(HTTPException, match="cells"):
            parse_uploaded_file(content, "f.xlsx")

    def test_a_repeated_ods_cell_counts_for_every_column_it_fills(self):
        from odf.opendocument import OpenDocumentSpreadsheet
        from odf.table import Table, TableCell, TableRow
        from odf.text import P

        from shared.ods_parser import parse_ods

        document = OpenDocumentSpreadsheet()
        table, row = Table(name="S"), TableRow()
        cell = TableCell(numbercolumnsrepeated=5000, valuetype="string")
        cell.addElement(P(text="x"))
        row.addElement(cell)
        table.addElement(row)
        document.spreadsheet.addElement(table)
        out = io.BytesIO()
        document.write(out)
        with pytest.raises(HTTPException, match="5,000 columns"):
            parse_ods(out.getvalue(), "f.ods")

    def test_a_spanning_word_cell_is_refused_before_it_is_expanded(self):
        import docx
        from docx.oxml.ns import qn

        from shared.docx_parser import parse_docx

        document = docx.Document()
        table = document.add_table(rows=2, cols=2)
        span = table.rows[0].cells[0]._tc.get_or_add_tcPr().get_or_add_gridSpan()
        span.set(qn("w:val"), "500000")
        out = io.BytesIO()
        document.save(out)
        with pytest.raises(HTTPException) as refused:
            parse_docx(out.getvalue(), "f.docx")
        assert refused.value.status_code == 400


class TestSampling:
    def test_unreadable_population_amounts_are_reported(self):
        from sampling_engine import SamplingConfig, design_sample

        lines = "\n".join(f"{n},100" for n in range(1, 41))
        content = f'Item ID,Amount\n{lines}\n41,"1.234,56"\n'.encode()
        config = SamplingConfig(method="random", tolerable_misstatement=500, sample_size_override=5)
        result = design_sample(content, "p.csv", config)
        # 40 readable items of 100.
        assert result.population_size == 40 and result.population_value == 4000
        assert any(n.startswith("1 value in “Amount”") for n in result.reading_notes)


class TestExportsPrintTheNotes:
    NOTE = "Dates in “Date” were read as day/month/year."

    def test_memo_and_csv(self):
        from shared.file_notes import build_file_notes, write_file_notes_csv
        from shared.filenames import safe_csv_writer
        from shared.memo_base import create_memo_styles

        result = {"data_quality": {"detected_issues": [self.NOTE, self.NOTE, "a <b> & c"]}}
        story: list = []
        build_file_notes(story, create_memo_styles(), result)
        text = " ".join(p.getPlainText() for p in story)
        assert text.count(self.NOTE) == 1 and "a <b> & c" in text
        out = io.StringIO()
        write_file_notes_csv(safe_csv_writer(out), result)
        assert "NOTES ON THE FILE" in out.getvalue() and self.NOTE in out.getvalue()

    def test_nothing_is_printed_without_notes(self):
        from shared.file_notes import build_file_notes

        story: list = []
        build_file_notes(story, {}, {"data_quality": {"detected_issues": []}})
        assert story == []


async def _post(path: str, *, files: dict[str, tuple[str, bytes]] | None = None, data=None, body=None, status=200):
    import httpx

    from main import app

    uploads = {k: (name, content, "application/octet-stream") for k, (name, content) in (files or {}).items()}
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        response = await client.post(path, files=uploads or None, data=data, json=body)
    assert response.status_code == status, response.text
    return response


def _csv_rows(text: str, containing: str) -> list[str]:
    import csv

    return [cell for row in csv.reader(io.StringIO(text)) for cell in row if containing in cell]


def _pdf_text(content: bytes) -> str:
    from pypdf import PdfReader

    return " ".join(" ".join(p.extract_text() for p in PdfReader(io.BytesIO(content)).pages).split())


@pytest.mark.usefixtures("bypass_csrf", "override_auth_verified")
class TestTheNotesReachTheUser:
    """From the upload to the response, and from the response to the files made from it."""

    UNREADABLE = "could not be read as a number"
    # 25 April settles the order; "1.234,56" is a European amount, which is not read.
    TB = b'Account,Debit,Credit\nCash,100.00,\nLoan,,100.00\nOther,"1.234,56",\n'

    @pytest.mark.asyncio
    async def test_bank_reconciliation(self):
        """A 60.00 cheque is a bank Debit and a ledger Credit; a 100.00 receipt is the reverse.

        Both files net to 100.00 - 60.00 = 40.00.
        """
        bank = b"Date,Description,Debit,Credit\n25/04/2026,Cheque,60.00,\n26/04/2026,Receipt,,100.00\n"
        ledger = b"Date,Description,Debit,Credit\n25/04/2026,Cheque,,60.00\n26/04/2026,Receipt,100.00,\n"
        result = (
            await _post(
                "/audit/bank-reconciliation",
                files={"bank_file": ("bank.csv", bank), "ledger_file": ("ledger.csv", ledger)},
            )
        ).json()
        assert result["summary"]["total_bank"] == result["summary"]["total_ledger"] == 40.0
        assert result["summary"]["matched_count"] == 2
        order = "Dates in “Date” were read as day/month/year."
        assert order in result["bank_column_detection"]["detection_notes"]
        assert order in result["ledger_column_detection"]["detection_notes"]

        # The page sends the match list beside the summary, and only to the CSV.
        matches = result["summary"].pop("matches")
        body = {**result, "filename": "bank"}
        memo = _pdf_text((await _post("/export/bank-rec-memo", body=body)).content)
        assert f"Bank statement: {order}" in memo and f"Ledger: {order}" in memo
        assert (
            f"Bank statement: {order}" in (await _post("/export/csv/bank-rec", body={**body, "matches": matches})).text
        )

    @pytest.mark.asyncio
    async def test_three_way_match(self):
        po = b"PO Number,Vendor,Quantity,Unit Price,Total Amount,Order Date\nP1,Acme,1,10.00,10.00,25/04/2026\n"
        invoice = (
            b"Invoice Number,PO Number,Vendor,Quantity,Unit Price,Total Amount,Invoice Date\n"
            b'I1,P1,Acme,1,10.00,"1.234,56",04/25/2026\n'
        )
        receipt = b"Receipt Number,PO Number,Vendor,Quantity Received,Receipt Date\nR1,P1,Acme,1,25/04/2026\n"
        result = (
            await _post(
                "/audit/three-way-match",
                files={
                    "po_file": ("po.csv", po),
                    "invoice_file": ("inv.csv", invoice),
                    "receipt_file": ("rec.csv", receipt),
                },
            )
        ).json()
        issues = result["data_quality"]["detected_issues"]
        assert "Purchase orders: Dates in “Order Date” were read as day/month/year." in issues
        assert any(i.startswith("Invoices: ") and self.UNREADABLE in i for i in issues)

    @pytest.mark.asyncio
    async def test_a_population_too_small_to_sample(self):
        """Six rows: 100, 200, 300, 400, a zero and one unreadable amount leave 4 items; 5 are needed."""
        population = b'Item,Amount\nA,100\nB,200\nC,300\nD,400\nE,0\nF,"1.234,56"\n'
        response = await _post(
            "/audit/sampling/design",
            files={"file": ("population.csv", population)},
            data={"method": "mus", "tolerable_misstatement": "100"},
            status=422,
        )
        message = response.json()["message"]
        assert "4 non-zero items found (minimum required: 5, total rows before filtering: 6)" in message
        assert self.UNREADABLE in message

    @pytest.mark.asyncio
    async def test_preflight(self):
        rows = [["Account", "Debit", "Credit"], ["Cash", 100, None], ["Loan", None, 100], ["Other", "1.234,56", None]]
        book = _workbook({"Cover": [["About"]], "TB": rows}, active="TB")
        report = (await _post("/audit/preflight", files={"file": ("tb.xlsx", book)})).json()
        assert report["reading_notes"] == [
            "The workbook has 2 sheets. Only the sheet “TB”, the one it opens on, was read."
        ]
        # Unreadable amounts are one of the check's own issues, so they are not repeated as a note.
        (issue,) = [i for i in report["issues"] if i["category"] == "unreadable_amounts"]
        assert issue["affected_count"] == 1

    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        ("check", "memo", "csv"),
        [
            ("population-profile", "population-profile-memo", "population-profile"),
            ("expense-category-analytics", "expense-category-memo", "expense-category-analytics"),
            ("accrual-completeness", "accrual-completeness-memo", "accrual-completeness"),
        ],
    )
    async def test_the_single_trial_balance_checks_and_their_exports(self, check, memo, csv):
        result = (await _post(f"/audit/{check}", files={"file": ("tb.csv", self.TB)})).json()
        (note,) = result["reading_notes"]
        assert note.startswith("1 value in “Debit”") and self.UNREADABLE in note
        assert note in _pdf_text((await _post(f"/export/{memo}", body=result)).content)
        assert note in next(iter(_csv_rows((await _post(f"/export/csv/{csv}", body=result)).text, note)), "")

    @pytest.mark.asyncio
    async def test_flux_names_the_period(self):
        good = b"Account,Debit,Credit\nCash,100.00,\nLoan,,100.00\n"
        result = (
            await _post(
                "/audit/flux",
                files={"current_file": ("cur.csv", self.TB), "prior_file": ("prior.csv", good)},
            )
        ).json()
        notes = result["flux"]["reading_notes"]
        assert len(notes) == 1 and self.UNREADABLE in notes[0]
        assert notes[0].lower().startswith("current")

    @pytest.mark.asyncio
    async def test_trial_balance_with_several_sheets(self):
        import json

        book = _workbook(
            {
                "East": [["Account", "Debit", "Credit"], ["Cash", 100, None], ["Loan", None, 100]],
                "West": [["Account", "Debit", "Credit"], ["Cash", "1.234,56", None], ["Loan", None, 50]],
            }
        )
        result = (
            await _post(
                "/audit/trial-balance",
                files={"file": ("tb.xlsx", book)},
                data={"selected_sheets": json.dumps(["East", "West"])},
            )
        ).json()
        notes = result["data_quality"]["reading_notes"]
        assert len(notes) == 1 and notes[0].startswith("Sheet “West”: ") and self.UNREADABLE in notes[0]


class TestRateTable:
    ROWS = [["effective_date", "from_currency", "to_currency", "rate"], ["2026-01-31", "EUR", "USD", 1.05]]

    def test_an_empty_last_field_does_not_move_the_columns(self):
        from routes.currency import _read_rate_rows

        content = b"effective_date,from_currency,to_currency,rate\n2026-01-31,EUR,USD,1.05,\n"
        (row,) = _read_rate_rows(content, "rates.csv")
        assert (row["from_currency"], row["to_currency"], float(row["rate"])) == ("EUR", "USD", 1.05)

    def test_the_sheet_the_workbook_opens_on_is_read(self):
        from routes.currency import _read_rate_rows

        content = _workbook({"Notes": [["About"], ["x"]], "Rates": self.ROWS}, active="Rates")
        (row,) = _read_rate_rows(content, "rates.xlsx")
        assert row["from_currency"] == "EUR"
