"""
Worked examples for the financial statement builder.

Every expected figure here is fixed by hand from the example's own
bookkeeping, never computed from the builder's output. The frontend suite
``frontend/src/__tests__/statementWorkedExamples.test.ts`` runs the same
examples against ``useStatementBuilder`` so the two builders cannot drift.

Most trial balances uploaded to Paciolus are pre-closing: revenue and
expense accounts still hold the period's activity. A balanced pre-closing
trial balance must produce a balanced balance sheet, with the period's
result shown in equity on its own line.
"""

import re
from decimal import Decimal
from io import BytesIO

import pytest

from financial_statement_builder import UNCLOSED_EARNINGS_LABEL, FinancialStatementBuilder

# Exact statement wording under review — the frontend suite asserts the same string.
EARNINGS_LABEL = "Current-Period Earnings (Not Yet Closed)"


def test_label_is_the_reviewed_wording():
    assert UNCLOSED_EARNINGS_LABEL == EARNINGS_LABEL


def make_grouping(rows: list[tuple[str, str, float, float]]) -> dict:
    """Build a serialized lead sheet grouping from (letter, account, debit, credit) rows.

    Same shape ``lead_sheet_mapping.lead_sheet_grouping_to_dict`` produces:
    accounts carry ``account``/``debit``/``credit``; the summary's
    ``net_balance`` is total debit less total credit.
    """
    by_letter: dict[str, dict] = {}
    for letter, account, debit, credit in rows:
        summary = by_letter.setdefault(
            letter,
            {
                "lead_sheet": letter,
                "name": letter,
                "category": "",
                "total_debit": 0.0,
                "total_credit": 0.0,
                "net_balance": 0.0,
                "account_count": 0,
                "accounts": [],
            },
        )
        summary["total_debit"] += debit
        summary["total_credit"] += credit
        summary["net_balance"] = summary["total_debit"] - summary["total_credit"]
        summary["account_count"] += 1
        summary["accounts"].append({"account": account, "debit": debit, "credit": credit})
    total_debits = sum(r[2] for r in rows)
    total_credits = sum(r[3] for r in rows)
    assert abs(total_debits - total_credits) < 0.005, "worked example must be a balanced trial balance"
    return {
        "summaries": [by_letter[k] for k in sorted(by_letter)],
        "total_debits": total_debits,
        "total_credits": total_credits,
        "unclassified_count": 0,
    }


def _line(lines, label):
    matches = [item for item in lines if item.label == label]
    assert len(matches) == 1, f"expected exactly one {label!r} line, got {[i.label for i in lines]}"
    return matches[0]


# =============================================================================
# TQ-01 — equity leaves out the period's earnings
# =============================================================================

# Cash 900 Dr; Expenses 300 Dr; Accounts payable 300 Cr; Opening equity 500 Cr; Revenue 400 Cr.
PROFIT_TB = [
    ("A", "Cash", 900.0, 0.0),
    ("N", "Operating Expenses", 300.0, 0.0),
    ("G", "Accounts Payable", 0.0, 300.0),
    ("K", "Opening Equity", 0.0, 500.0),
    ("L", "Revenue", 0.0, 400.0),
]

# Cash 700 Dr; Expenses 300 Dr; Accounts payable 300 Cr; Opening equity 500 Cr; Revenue 200 Cr.
LOSS_TB = [
    ("A", "Cash", 700.0, 0.0),
    ("N", "Operating Expenses", 300.0, 0.0),
    ("G", "Accounts Payable", 0.0, 300.0),
    ("K", "Opening Equity", 0.0, 500.0),
    ("L", "Revenue", 0.0, 200.0),
]


class TestPreClosingEquity:
    """TQ-01: a balanced pre-closing TB produces a balanced balance sheet."""

    def test_profit_is_included_in_equity_and_the_statement_balances(self):
        result = FinancialStatementBuilder(make_grouping(PROFIT_TB)).build()

        assert result.net_income == 100.0
        assert result.total_equity == 600.0
        assert result.total_liabilities + result.total_equity == 900.0
        assert result.balance_difference == 0.0
        assert result.is_balanced is True

    def test_loss_is_included_in_equity_and_the_statement_balances(self):
        result = FinancialStatementBuilder(make_grouping(LOSS_TB)).build()

        assert result.net_income == -100.0
        assert result.total_equity == 400.0
        assert result.total_liabilities + result.total_equity == 700.0
        assert result.balance_difference == 0.0
        assert result.is_balanced is True

    def test_the_period_result_is_its_own_labelled_line(self):
        result = FinancialStatementBuilder(make_grouping(PROFIT_TB)).build()
        bs = result.balance_sheet

        assert _line(bs, "Stockholders' Equity").amount == 500.0
        earnings = _line(bs, EARNINGS_LABEL)
        assert earnings.amount == 100.0
        assert earnings.lead_sheet_ref == ""  # computed, not a lead sheet
        assert earnings.indent_level == 1  # renders as a line item, not a header
        assert _line(bs, "TOTAL LIABILITIES & EQUITY").amount == 900.0

        labels = [i.label for i in bs]
        assert labels.index("Stockholders' Equity") + 1 == labels.index(EARNINGS_LABEL)
        assert labels.index(EARNINGS_LABEL) + 1 == labels.index("TOTAL LIABILITIES & EQUITY")

    def test_a_loss_is_shown_as_a_negative_amount_on_the_same_line(self):
        result = FinancialStatementBuilder(make_grouping(LOSS_TB)).build()
        assert _line(result.balance_sheet, EARNINGS_LABEL).amount == -100.0
        assert _line(result.balance_sheet, "TOTAL LIABILITIES & EQUITY").amount == 700.0

    def test_closed_trial_balance_has_no_unclosed_earnings_line(self):
        closed = [
            ("A", "Cash", 900.0, 0.0),
            ("G", "Accounts Payable", 0.0, 300.0),
            ("K", "Opening Equity", 0.0, 600.0),
        ]
        result = FinancialStatementBuilder(make_grouping(closed)).build()
        assert EARNINGS_LABEL not in [i.label for i in result.balance_sheet]
        assert result.total_equity == 600.0
        assert result.is_balanced is True

    def test_serialized_result_carries_the_line_and_the_totals(self):
        d = FinancialStatementBuilder(make_grouping(PROFIT_TB)).build().to_dict()
        assert d["total_equity"] == 600.0
        assert d["is_balanced"] is True
        assert d["balance_difference"] == 0.0
        earnings = [i for i in d["balance_sheet"] if i["label"] == EARNINGS_LABEL]
        assert len(earnings) == 1 and earnings[0]["amount"] == 100.0

    def test_prior_period_equity_carries_its_own_unclosed_earnings(self):
        result = FinancialStatementBuilder(
            make_grouping(PROFIT_TB), prior_lead_sheet_grouping=make_grouping(LOSS_TB)
        ).build()
        assert result.prior_total_equity == 400.0
        assert _line(result.balance_sheet, EARNINGS_LABEL).prior_amount == -100.0
        assert _line(result.balance_sheet, "TOTAL LIABILITIES & EQUITY").prior_amount == 700.0

    def test_pdf_text_shows_the_line_and_a_balanced_statement(self):
        from pypdf import PdfReader

        from pdf_generator import generate_financial_statements_pdf

        statements = FinancialStatementBuilder(make_grouping(PROFIT_TB), entity_name="Worked Example").build()
        reader = PdfReader(BytesIO(generate_financial_statements_pdf(statements)))
        text = re.sub(r"\s+", " ", " ".join(page.extract_text() or "" for page in reader.pages))

        assert EARNINGS_LABEL in text
        assert re.search(re.escape(EARNINGS_LABEL) + r"[ .]*\$100\.00", text)
        assert re.search(r"TOTAL LIABILITIES & EQUITY[ .]*\$900\.00", text)
        assert "OUT OF BALANCE" not in text

    def test_excel_cells_show_the_line_and_a_balanced_statement(self):
        from openpyxl import load_workbook

        from excel_generator import generate_financial_statements_excel

        statements = FinancialStatementBuilder(make_grouping(PROFIT_TB)).build()
        ws = load_workbook(BytesIO(generate_financial_statements_excel(statements)))["Balance Sheet"]
        cells = {
            str(row[0].value).strip(): row[1].value
            for row in ws.iter_rows(min_col=1, max_col=2)
            if row[0].value is not None
        }

        assert cells[EARNINGS_LABEL] == 100.0
        assert cells["TOTAL LIABILITIES & EQUITY"] == 900.0
        assert "✓ BALANCED" in cells
        assert not any(str(label).startswith("⚠ OUT OF BALANCE") for label in cells)

    def test_statement_equity_equals_ratio_engine_equity(self):
        """Statement equity and the equity every equity-based ratio uses are one figure."""
        from ratio_engine import RatioEngine, extract_category_totals

        for tb, expected in ((PROFIT_TB, 600.0), (LOSS_TB, 400.0)):
            categories = {"A": "asset", "N": "expense", "G": "liability", "K": "equity", "L": "revenue"}
            balances = {account: {"debit": dr, "credit": cr} for _l, account, dr, cr in tb}
            classified = {account: categories[letter] for letter, account, _dr, _cr in tb}
            ratio_equity = RatioEngine(extract_category_totals(balances, classified)).equity

            statement_equity = FinancialStatementBuilder(make_grouping(tb)).build().total_equity

            assert ratio_equity == Decimal(str(expected))
            assert statement_equity == expected


# =============================================================================
# TQ-02 — unclosed income creates a financing cash flow that didn't happen
# =============================================================================

# Opening: cash 100, equity 100.
OPENING_100 = [
    ("A", "Cash", 100.0, 0.0),
    ("K", "Owner's Capital", 0.0, 100.0),
]
# In the period, services are sold for 50 cash. Revenue is not yet closed.
SOLD_SERVICES_FOR_50 = [
    ("A", "Cash", 150.0, 0.0),
    ("K", "Owner's Capital", 0.0, 100.0),
    ("L", "Service Revenue", 0.0, 50.0),
]


def _cash_flow(current, prior):
    return FinancialStatementBuilder(make_grouping(current), prior_lead_sheet_grouping=make_grouping(prior)).build()


class TestUnclosedIncomeCashFlow:
    """TQ-02: earnings still on L-O never moved through the equity accounts."""

    def test_cash_sale_is_operating_and_nothing_is_financing(self):
        cf = _cash_flow(SOLD_SERVICES_FOR_50, OPENING_100).cash_flow_statement

        assert cf.operating.subtotal == 50.0
        assert cf.investing.subtotal == 0.0
        assert cf.financing.subtotal == 0.0
        assert cf.financing.items == []
        assert cf.net_change == 50.0
        assert cf.beginning_cash == 100.0
        assert cf.ending_cash == 150.0
        assert cf.reconciliation_difference == 0.0
        assert cf.is_reconciled is True

    def test_prior_year_earnings_closed_into_equity_are_not_financing(self):
        # Prior year-end TB, pre-closing: equity accounts 70 + revenue 30 open.
        # Closing moved the 30 into equity, so this year's equity accounts hold 100.
        prior = [
            ("A", "Cash", 100.0, 0.0),
            ("K", "Owner's Capital", 0.0, 70.0),
            ("L", "Service Revenue", 0.0, 30.0),
        ]
        cf = _cash_flow(SOLD_SERVICES_FOR_50, prior).cash_flow_statement

        assert cf.operating.subtotal == 50.0
        assert cf.financing.subtotal == 0.0
        assert cf.net_change == 50.0
        assert cf.ending_cash == 150.0
        assert cf.is_reconciled is True

    def test_a_real_owner_distribution_is_still_financing(self):
        # Same period, plus a 20 cash distribution to the owner.
        current = [
            ("A", "Cash", 130.0, 0.0),
            ("K", "Owner's Capital", 0.0, 100.0),
            ("K", "Owner Distributions", 20.0, 0.0),
            ("L", "Service Revenue", 0.0, 50.0),
        ]
        cf = _cash_flow(current, OPENING_100).cash_flow_statement

        assert cf.operating.subtotal == 50.0
        assert cf.financing.subtotal == -20.0
        assert [(i.label, i.amount) for i in cf.financing.items] == [
            ("Equity Changes (excl. Retained Earnings)", -20.0)
        ]
        assert cf.net_change == 30.0
        assert cf.ending_cash == 130.0
        assert cf.reconciliation_difference == 0.0
        assert cf.is_reconciled is True


# =============================================================================
# TQ-03 — depreciation is shown as cash from investing
# =============================================================================

PURCHASES_LABEL = "Purchases of Property, Plant & Equipment"
NOT_SEPARABLE_LABEL = "Net Change in Property, Plant & Equipment (Purchases and Disposals Not Separable)"

# Opening: cash 100, gross fixed assets 100, accumulated depreciation 20, equity 180.
FIXED_ASSET_OPENING = [
    ("A", "Cash", 100.0, 0.0),
    ("E", "Equipment", 100.0, 0.0),
    ("E", "Accumulated Depreciation", 0.0, 20.0),
    ("K", "Owner's Capital", 0.0, 180.0),
]
# In the period, depreciation of 10 and nothing else.
DEPRECIATION_ONLY = [
    ("A", "Cash", 100.0, 0.0),
    ("E", "Equipment", 100.0, 0.0),
    ("E", "Accumulated Depreciation", 0.0, 30.0),
    ("K", "Owner's Capital", 0.0, 180.0),
    ("N", "Depreciation Expense", 10.0, 0.0),
]
# Same, plus a cash purchase of fixed assets for 20.
DEPRECIATION_AND_PURCHASE = [
    ("A", "Cash", 80.0, 0.0),
    ("E", "Equipment", 120.0, 0.0),
    ("E", "Accumulated Depreciation", 0.0, 30.0),
    ("K", "Owner's Capital", 0.0, 180.0),
    ("N", "Depreciation Expense", 10.0, 0.0),
]


class TestDepreciationIsNotInvestingCash:
    """TQ-03: investing cash comes from gross fixed assets, not net."""

    def test_depreciation_alone_moves_no_cash(self):
        cf = _cash_flow(DEPRECIATION_ONLY, FIXED_ASSET_OPENING).cash_flow_statement

        add_backs = [i for i in cf.operating.items if i.label == "Depreciation & Amortization"]
        assert [i.amount for i in add_backs] == [10.0]
        assert cf.operating.subtotal == 0.0
        assert cf.investing.subtotal == 0.0
        assert cf.investing.items == []
        assert cf.financing.subtotal == 0.0
        assert cf.net_change == 0.0
        assert cf.ending_cash == 100.0
        assert cf.reconciliation_difference == 0.0
        assert cf.is_reconciled is True

    def test_a_cash_purchase_is_the_only_investing_flow(self):
        cf = _cash_flow(DEPRECIATION_AND_PURCHASE, FIXED_ASSET_OPENING).cash_flow_statement

        assert cf.operating.subtotal == 0.0
        assert [(i.label, i.amount) for i in cf.investing.items] == [(PURCHASES_LABEL, -20.0)]
        assert cf.investing.subtotal == -20.0
        assert cf.financing.subtotal == 0.0
        assert cf.net_change == -20.0
        assert cf.ending_cash == 80.0
        assert cf.reconciliation_difference == 0.0
        assert cf.is_reconciled is True

    def test_a_disposal_is_reported_as_a_limitation_not_a_capital_expenditure(self):
        # Equipment costing 30 with 15 accumulated depreciation is sold for 15 cash
        # (no gain or loss); depreciation of 10 is charged. Gross PPE falls 100 -> 70,
        # accumulated depreciation 20 + 10 - 15 = 15. Cash 100 + 15 = 115.
        current = [
            ("A", "Cash", 115.0, 0.0),
            ("E", "Equipment", 70.0, 0.0),
            ("E", "Accumulated Depreciation", 0.0, 15.0),
            ("K", "Owner's Capital", 0.0, 180.0),
            ("N", "Depreciation Expense", 10.0, 0.0),
        ]
        cf = _cash_flow(current, FIXED_ASSET_OPENING).cash_flow_statement

        assert [(i.label, i.amount) for i in cf.investing.items] == [(NOT_SEPARABLE_LABEL, 15.0)]
        assert PURCHASES_LABEL not in [i.label for i in cf.investing.items]
        assert any("cannot be told apart" in n for n in cf.notes)
        assert cf.operating.subtotal == 0.0
        assert cf.net_change == 15.0
        assert cf.ending_cash == 115.0
        assert cf.is_reconciled is True

    def test_no_line_is_labelled_capital_expenditures(self):
        for current in (DEPRECIATION_ONLY, DEPRECIATION_AND_PURCHASE):
            cf = _cash_flow(current, FIXED_ASSET_OPENING).cash_flow_statement
            assert not any("Capital Expenditures" in i.label for i in cf.investing.items)


# =============================================================================
# Each change is in the section ASC 230 puts it in, whatever lead sheet it is on
# =============================================================================

# Net income 200 - 40 - 20 - 90 = 50. Non-cash depreciation 40 (in cost of sales) + 20 = 60. Accounts
# payable +3, deferred tax asset -3 and deferred tax liability +6 are operating: 50 + 60 + 3 + 3 + 6 = 122.
# Short-term investments bought for 25. Credit line +20, current portion of debt +3, long-term debt -10;
# dividends of 12 declared, of which 2 more is still owed: 20 + 3 - 10 - 12 + 2 = 3. Cash 100 + 122 - 25 + 3 = 200.
SECTIONS_OPENING = [
    ("A", "Cash", 100.0, 0.0),
    ("D", "Prepaid Insurance", 5.0, 0.0),
    ("E", "Equipment", 300.0, 0.0),
    ("E", "Accumulated Depreciation", 0.0, 60.0),
    ("F", "Deferred Tax Asset", 8.0, 0.0),
    ("G", "Accounts Payable", 0.0, 9.0),
    ("H", "Line of Credit", 0.0, 10.0),
    ("H", "Dividends Payable", 0.0, 4.0),
    ("H", "Current Portion of Long-Term Debt", 0.0, 5.0),
    ("I", "Long-Term Debt", 0.0, 50.0),
    ("J", "Deferred Tax Liability", 0.0, 10.0),
    ("K", "Common Stock", 0.0, 265.0),
]
SECTIONS_CLOSING = [
    ("A", "Cash", 200.0, 0.0),
    ("D", "Prepaid Insurance", 5.0, 0.0),
    ("D", "Short-term Investments", 25.0, 0.0),
    ("E", "Equipment", 300.0, 0.0),
    ("E", "Accumulated Depreciation", 0.0, 120.0),
    ("F", "Deferred Tax Asset", 5.0, 0.0),
    ("G", "Accounts Payable", 0.0, 12.0),
    ("H", "Line of Credit", 0.0, 30.0),
    ("H", "Dividends Payable", 0.0, 6.0),
    ("H", "Current Portion of Long-Term Debt", 0.0, 8.0),
    ("I", "Long-Term Debt", 0.0, 40.0),
    ("J", "Deferred Tax Liability", 0.0, 16.0),
    ("K", "Common Stock", 0.0, 265.0),
    ("K", "Dividends Declared", 12.0, 0.0),
    ("L", "Sales", 0.0, 200.0),
    ("M", "Depreciation - Factory", 40.0, 0.0),
    ("N", "Depreciation - Office", 20.0, 0.0),
    ("N", "Salaries", 90.0, 0.0),
]


def test_borrowings_taxes_and_investments_are_in_their_own_cash_flow_sections():
    statements = _cash_flow(SECTIONS_CLOSING, SECTIONS_OPENING)
    cf = statements.cash_flow_statement

    assert statements.is_balanced
    assert [(i.label, i.amount) for i in cf.operating.items] == [
        ("Net Income", 50),
        ("Depreciation & Amortization", 60),
        ("Change in Accounts Payable", 3),
        ("Change in Deferred Tax Assets", 3),
        ("Change in Other Long-Term Liabilities", 6),
    ]
    assert [(i.label, i.amount) for i in cf.investing.items] == [("Change in Short-Term Investments", -25)]
    assert [(i.label, i.amount) for i in cf.financing.items] == [
        ("Change in Long-Term Debt", -10),
        ("Change in Short-Term Debt", 23),
        ("Change in Dividends Payable", 2),
        ("Equity Changes (excl. Retained Earnings)", -12),
    ]
    assert (cf.operating.subtotal, cf.investing.subtotal, cf.financing.subtotal) == (122, -25, 3)
    assert cf.net_change == 100
    assert cf.is_reconciled is True


def test_every_interest_account_is_in_interest_expense():
    """Two loans: 10,000 + 5,000 = 15,000. Interest income is not netted, and interest payable is not expense."""
    rows = [
        ("A", "Cash", 90000.0, 0.0),
        ("G", "Interest Payable", 0.0, 1000.0),
        ("K", "Common Stock", 0.0, 27000.0),
        ("L", "Sales", 0.0, 100000.0),
        ("N", "Salaries", 25000.0, 0.0),
        ("O", "Interest Expense - Term Loan", 10000.0, 0.0),
        ("O", "Mortgage Interest", 5000.0, 0.0),
        ("O", "Interest Income", 0.0, 2000.0),
    ]
    assert FinancialStatementBuilder(make_grouping(rows)).build().interest_expense == 15000


def test_an_equity_account_only_on_the_prior_trial_balance_keeps_its_beginning_balance():
    """Prior equity: capital 100 + retained earnings 250 - dividends 20 = 330. The dividends account was closed
    into retained earnings (250 - 20 = 230) and is not on the current trial balance."""
    prior = [
        ("A", "Cash", 330.0, 0.0),
        ("K", "Common Stock", 0.0, 100.0),
        ("K", "Retained Earnings", 0.0, 250.0),
        ("K", "Dividends", 20.0, 0.0),
    ]
    current = [
        ("A", "Cash", 390.0, 0.0),
        ("K", "Common Stock", 0.0, 100.0),
        ("K", "Retained Earnings", 0.0, 230.0),
        ("L", "Sales", 0.0, 60.0),
    ]
    soce = _cash_flow(current, prior).statement_of_changes_in_equity
    assert sum(c.beginning_balance for c in soce.components) == soce.beginning_total_equity == 330
    assert sum(c.ending_balance for c in soce.components) == soce.ending_total_equity == 390
    assert soce.total_other_movement == 0


# =============================================================================
# Loans made to others, impairments and write-downs in the cash flow statement
# =============================================================================


def _section(section) -> dict[str, float]:
    return {item.label: float(item.amount) for item in section.items}


def _tied_cash_flow(current, prior):
    cf = FinancialStatementBuilder(make_grouping(current), prior_lead_sheet_grouping=make_grouping(prior)).build()
    cf = cf.cash_flow_statement
    assert cf.is_reconciled, f"does not tie to the change in cash by {cf.reconciliation_difference}"
    return cf


# In the period: 400 of revenue received, 80 of equipment bought, 50 lent to an officer, depreciation 30 and
# a goodwill impairment of 120. Cash 100 + 400 - 80 - 50 = 370. Net income 400 - 30 - 120 = 250.
BEFORE_IMPAIRMENT = [
    ("A", "Cash", 100.0, 0.0),
    ("E", "Equipment", 300.0, 0.0),
    ("E", "Accumulated Depreciation", 0.0, 60.0),
    ("F", "Goodwill", 500.0, 0.0),
    ("K", "Common Stock", 0.0, 840.0),
]
IMPAIRED_DIRECTLY = [
    ("A", "Cash", 370.0, 0.0),
    ("B", "Loan Receivable - Officer", 50.0, 0.0),
    ("E", "Equipment", 380.0, 0.0),
    ("E", "Accumulated Depreciation", 0.0, 90.0),
    ("F", "Goodwill", 380.0, 0.0),
    ("K", "Common Stock", 0.0, 840.0),
    ("L", "Service Revenue", 0.0, 400.0),
    ("N", "Depreciation Expense", 30.0, 0.0),
    ("N", "Goodwill Impairment", 120.0, 0.0),
]
IMPAIRED_THROUGH_AN_ACCUMULATED_ACCOUNT = [
    *(("F", "Goodwill", 500.0, 0.0) if row[1] == "Goodwill" else row for row in IMPAIRED_DIRECTLY),
    ("F", "Accumulated Impairment - Goodwill", 0.0, 120.0),
]
UNNAMED_IMPAIRMENT = [
    (("N", "Impairment Loss", 120.0, 0.0) if row[1] == "Goodwill Impairment" else row) for row in IMPAIRED_DIRECTLY
]


@pytest.mark.parametrize("current", [IMPAIRED_DIRECTLY, IMPAIRED_THROUGH_AN_ACCUMULATED_ACCOUNT, UNNAMED_IMPAIRMENT])
def test_an_impairment_is_added_back_and_is_not_an_investing_receipt(current):
    cf = _tied_cash_flow(current, BEFORE_IMPAIRMENT)
    assert _section(cf.operating) == {
        "Net Income": 250.0,
        "Depreciation & Amortization": 30.0,
        "Impairments & Write-Downs": 120.0,
    }
    assert _section(cf.investing) == {
        "Purchases of Property, Plant & Equipment": -80.0,
        "Change in Loans to Others": -50.0,
    }
    assert float(cf.net_change) == 270.0


@pytest.mark.parametrize("credited_to", ["Equipment", "Accumulated Depreciation"])
def test_an_equipment_impairment_leaves_purchases_at_cost(credited_to):
    # Equipment 300 + 80 bought; an impairment of 40; depreciation 30. Cash 100 - 80 = 20.
    cost, accumulated = (340.0, 90.0) if credited_to == "Equipment" else (380.0, 130.0)
    cf = _tied_cash_flow(
        [
            ("A", "Cash", 20.0, 0.0),
            ("E", "Equipment", cost, 0.0),
            ("E", "Accumulated Depreciation", 0.0, accumulated),
            ("F", "Goodwill", 500.0, 0.0),
            ("K", "Common Stock", 0.0, 840.0),
            ("N", "Depreciation Expense", 30.0, 0.0),
            ("N", "Impairment of Equipment", 40.0, 0.0),
        ],
        BEFORE_IMPAIRMENT,
    )
    assert _section(cf.operating)["Impairments & Write-Downs"] == 40.0
    assert _section(cf.investing) == {"Purchases of Property, Plant & Equipment": -80.0}


def test_an_inventory_write_down_is_not_a_sale_of_inventory():
    # 90 of inventory bought and 40 written down: 200 + 90 - 40 = 250.
    cf = _tied_cash_flow(
        [
            ("A", "Cash", 10.0, 0.0),
            ("C", "Inventory", 250.0, 0.0),
            ("K", "Common Stock", 0.0, 300.0),
            ("M", "Inventory Write-down", 40.0, 0.0),
        ],
        [("A", "Cash", 100.0, 0.0), ("C", "Inventory", 200.0, 0.0), ("K", "Common Stock", 0.0, 300.0)],
    )
    assert _section(cf.operating) == {
        "Net Income": -40.0,
        "Impairments & Write-Downs": 40.0,
        "Change in Inventory": -90.0,
    }
    assert cf.investing.items == []


def test_only_principal_collected_on_loans_is_an_investing_receipt():
    # Loans 200: 50 collected, 20 written off against the allowance. The allowance is 10 + 30 - 20 = 20.
    cf = _tied_cash_flow(
        [
            ("A", "Cash", 150.0, 0.0),
            ("B", "Loans Receivable", 130.0, 0.0),
            ("B", "Allowance for Loan Losses", 0.0, 20.0),
            ("K", "Common Stock", 0.0, 290.0),
            ("N", "Provision for Loan Losses", 30.0, 0.0),
        ],
        [
            ("A", "Cash", 100.0, 0.0),
            ("B", "Loans Receivable", 200.0, 0.0),
            ("B", "Allowance for Loan Losses", 0.0, 10.0),
            ("K", "Common Stock", 0.0, 290.0),
        ],
    )
    assert float(cf.operating.subtotal) == 0.0
    assert _section(cf.investing) == {"Change in Loans to Others": 50.0}


def test_trade_and_employee_receivables_stay_in_operating_activities():
    # Trade 20, employees 10, loan interest 5 and notes 15 = 50 of revenue not yet received.
    cf = _tied_cash_flow(
        [
            ("A", "Cash", 100.0, 0.0),
            ("B", "Accounts Receivable", 20.0, 0.0),
            ("B", "Employee Receivables", 10.0, 0.0),
            ("B", "Loan Interest Receivable", 5.0, 0.0),
            ("B", "Notes Receivable", 15.0, 0.0),
            ("K", "Common Stock", 0.0, 100.0),
            ("L", "Service Revenue", 0.0, 50.0),
        ],
        [("A", "Cash", 100.0, 0.0), ("K", "Common Stock", 0.0, 100.0)],
    )
    assert _section(cf.operating) == {"Net Income": 50.0, "Change in Accounts Receivable": -50.0}
    assert cf.investing.items == []
    assert any(note.startswith("Notes receivable are shown in operating activities") for note in cf.notes)


def test_a_receivable_written_off_has_no_separate_add_back():
    # Receivables 100 less 30 written off: the fall in receivables already offsets the charge.
    cf = _tied_cash_flow(
        [
            ("A", "Cash", 100.0, 0.0),
            ("B", "Accounts Receivable", 70.0, 0.0),
            ("K", "Common Stock", 0.0, 200.0),
            ("N", "Bad Debt Write-off", 30.0, 0.0),
        ],
        [("A", "Cash", 100.0, 0.0), ("B", "Accounts Receivable", 100.0, 0.0), ("K", "Common Stock", 0.0, 200.0)],
    )
    assert _section(cf.operating) == {"Net Income": -30.0, "Change in Accounts Receivable": 30.0}
