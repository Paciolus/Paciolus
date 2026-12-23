"""Synthetic files with a chosen number of round amounts, one per testing tool
that caps its round-amount list (pre-launch order 21, items 10A-10C).

Every other row is a non-round amount below the round-amount minimum, so it
can never be a round flag.
"""

from __future__ import annotations

from datetime import date, timedelta

# Severity cycle per row. 100,000 is HIGH everywhere and 10,000-multiples LOW
# everywhere; 50,000 is HIGH on the four-tier tools and MEDIUM on JE. Every
# amount is a round amount on all four tools.
_ROUND_CYCLE = (100000, 10000, 50000, 20000, 30000, 40000)


def round_amount(i: int) -> int:
    return _ROUND_CYCLE[i % len(_ROUND_CYCLE)]


def _filler(i: int) -> str:
    # Below the 10,000 minimum and never a whole thousand.
    return f"{1234 + (i * 37) % 7000}.{(i * 13) % 97 + 1:02d}"


def _day(i: int) -> str:
    return (date(2025, 1, 2) + timedelta(days=i % 360)).isoformat()


JE_COLUMNS = [
    "Entry ID",
    "Entry Date",
    "Posting Date",
    "Account",
    "Debit",
    "Credit",
    "Description",
    "Posted By",
    "Source",
]


def je_rows(n_round: int, n_other: int = 300) -> list[dict]:
    rows: list[dict] = []
    for i in range(n_round + n_other):
        amt = f"{round_amount(i)}.00" if i < n_round else _filler(i)
        rows.append(
            {
                "Entry ID": f"JE{i:05d}",
                "Entry Date": _day(i),
                "Posting Date": _day(i),
                "Account": ["Cash", "Revenue", "Inventory", "Accounts Payable"][i % 4],
                "Debit": amt,
                "Credit": "0",
                "Description": f"Posting {i}",
                "Posted By": ["akim", "jsmith", "mjones", "bnoor", "clee"][i % 5],
                "Source": "GL",
            }
        )
    return rows


AP_COLUMNS = ["Vendor Name", "Vendor ID", "Invoice Number", "Invoice Date", "Payment Date", "Amount", "Description"]


def ap_rows(n_round: int, n_other: int = 300) -> list[dict]:
    rows: list[dict] = []
    for i in range(n_round + n_other):
        amt = f"{round_amount(i)}.00" if i < n_round else _filler(i)
        rows.append(
            {
                "Vendor Name": f"Vendor {i % 40:02d}",
                "Vendor ID": f"V{i % 40:03d}",
                "Invoice Number": f"INV-{i:06d}",
                "Invoice Date": _day(i),
                "Payment Date": _day(i + 5),
                "Amount": amt,
                "Description": f"Service {i}",
            }
        )
    return rows


PAYROLL_COLUMNS = ["Employee Name", "Employee ID", "Gross Pay", "Pay Date", "Department"]


def payroll_rows(n_round: int, n_other: int = 300) -> list[dict]:
    rows: list[dict] = []
    for i in range(n_round + n_other):
        amt = f"{round_amount(i)}.00" if i < n_round else _filler(i)
        rows.append(
            {
                "Employee Name": f"Employee {i:05d}",
                "Employee ID": f"E{i:05d}",
                "Gross Pay": amt,
                "Pay Date": _day(i),
                "Department": ["Ops", "Sales", "Finance"][i % 3],
            }
        )
    return rows


REVENUE_COLUMNS = ["Date", "Amount", "Account Name", "Account Number", "Description", "Reference"]


def revenue_rows(n_round: int, n_other: int = 300) -> list[dict]:
    rows: list[dict] = []
    for i in range(n_round + n_other):
        amt = f"{round_amount(i)}.00" if i < n_round else _filler(i)
        rows.append(
            {
                "Date": _day(i),
                "Amount": amt,
                "Account Name": ["Product Revenue", "Service Revenue", "Subscription Revenue"][i % 3],
                "Account Number": ["4000", "4100", "4200"][i % 3],
                "Description": f"Sale {i}",
                "Reference": f"R{i:06d}",
            }
        )
    return rows


def run_tool(tool: str, n_round: int, *, cap: int | None = None, n_other: int = 300) -> dict:
    """Run one tool's full pipeline and return ``to_dict()``. ``cap`` overrides the round-amount cap."""
    return run_tool_result(tool, n_round, cap=cap, n_other=n_other).to_dict()


def run_tool_result(tool: str, n_round: int, *, cap: int | None = None, n_other: int = 300):
    if tool == "je":
        from je_testing_engine import JETestingConfig, run_je_testing

        cfg = JETestingConfig() if cap is None else JETestingConfig(round_amount_max_flags=cap)
        return run_je_testing(je_rows(n_round, n_other), JE_COLUMNS, config=cfg)
    if tool == "ap":
        from ap_testing_engine import APTestingConfig, run_ap_testing

        cfg = APTestingConfig() if cap is None else APTestingConfig(round_amount_max_flags=cap)
        return run_ap_testing(ap_rows(n_round, n_other), AP_COLUMNS, config=cfg)
    if tool == "payroll":
        from payroll_testing_engine import PayrollTestingConfig, run_payroll_testing

        cfg = PayrollTestingConfig() if cap is None else PayrollTestingConfig(round_amount_max_flags=cap)
        return run_payroll_testing(PAYROLL_COLUMNS, payroll_rows(n_round, n_other), config=cfg)
    if tool == "revenue":
        from revenue_testing_engine import RevenueTestingConfig, run_revenue_testing

        cfg = RevenueTestingConfig() if cap is None else RevenueTestingConfig(round_amount_max_flags=cap)
        return run_revenue_testing(revenue_rows(n_round, n_other), REVENUE_COLUMNS, config=cfg)
    raise ValueError(tool)


ROUND_TEST_KEY = {
    "je": "round_amounts",
    "ap": "round_dollar_amounts",
    "payroll": "PR-T3",
    "revenue": "round_revenue_amounts",
}

ROUND_TEST_NAME = {
    "je": "Round Dollar Amounts",
    "ap": "Round Dollar Amounts",
    "payroll": "Round Salary Amounts",
    "revenue": "Round Revenue Amounts",
}


def round_test(result: dict, tool: str) -> dict:
    return next(t for t in result["test_results"] if t["test_key"] == ROUND_TEST_KEY[tool])
