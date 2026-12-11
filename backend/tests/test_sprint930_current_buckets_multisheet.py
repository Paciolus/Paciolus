"""Sprint 930: current-asset / current-liability buckets and the multi-sheet AR / AP totals.

Found by the 2026-12-11 overnight evaluation (reports/tb-evaluation-2026-12-11.md, P1-3 and P1-4):
- QuickBooks-style cash accounts ("Checking", "Savings", "Undeposited Funds") were left out of current assets — the
  current ratio read 1.05 where 1.95 was right; a credit card balance was non-current; bonds payable were current.
- A multi-sheet workbook consolidated every total except accounts receivable and accounts payable, so DSO and DPO
  said "no receivables" while AR was $38,000.50.
"""

from __future__ import annotations

import io
import logging
from decimal import Decimal

import pandas as pd

from audit.pipeline import audit_trial_balance_multi_sheet, audit_trial_balance_streaming


def _run(csv: str) -> dict:
    logging.disable(logging.CRITICAL)
    try:
        return audit_trial_balance_streaming(csv.encode(), "tb.csv", materiality_threshold=1000.0)
    finally:
        logging.disable(logging.NOTSET)


def _d(value) -> Decimal:
    return Decimal(str(value))


def test_quickbooks_cash_names_and_a_credit_card_are_current():
    result = _run(
        "Account Name,Debit,Credit\n"
        "Checking,20000,\nSavings,15000,\nUndeposited Funds,5000,\n"
        "Equipment,30000,\nCredit Card,,3500\nAccounts Payable,,6500\n"
        "Owner's Capital,,60000\n"
    )
    totals = result["category_totals"]
    assert _d(totals["current_assets"]) == Decimal("40000")
    assert _d(totals["current_liabilities"]) == Decimal("10000")


def test_bonds_payable_are_non_current_but_their_current_portion_is_current():
    result = _run(
        "Account Name,Debit,Credit\n"
        "Cash,100000,\nAccounts Payable,,10000\nBonds Payable,,50000\n"
        "Current Portion of Bonds Payable,,5000\nCommon Stock,,35000\n"
    )
    assert _d(result["category_totals"]["current_liabilities"]) == Decimal("15000")


def test_multi_sheet_consolidates_receivables_and_payables():
    output = io.BytesIO()
    sheet_a = pd.DataFrame(
        {
            "Account Name": ["Cash", "Accounts Receivable", "Accounts Payable", "Common Stock"],
            "Debit": [10000.0, 25000.25, 0, 0],
            "Credit": [0, 0, 20000.0, 15000.25],
        }
    )
    sheet_b = pd.DataFrame(
        {
            "Account Name": ["Cash", "Accounts Receivable", "Accounts Payable", "Retained Earnings"],
            "Debit": [5000.0, 13000.25, 0, 0],
            "Credit": [0, 0, 11000.25, 7000.0],
        }
    )
    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        sheet_a.to_excel(writer, sheet_name="A", index=False)
        sheet_b.to_excel(writer, sheet_name="B", index=False)
    logging.disable(logging.CRITICAL)
    try:
        result = audit_trial_balance_multi_sheet(
            file_bytes=output.getvalue(), filename="m.xlsx", selected_sheets=["A", "B"], materiality_threshold=0
        )
    finally:
        logging.disable(logging.NOTSET)
    totals = result["category_totals"]
    assert _d(totals["accounts_receivable"]) == Decimal("38000.50")
    assert _d(totals["accounts_payable"]) == Decimal("31000.25")
    assert _d(totals["current_assets"]) == Decimal("53000.50")
