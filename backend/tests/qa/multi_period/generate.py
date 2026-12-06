"""Sprint 823 multi-period discovery — realistic two- and three-period trial balances.

Writes the input files under ``data/`` next to this script (git-ignored by the zero-storage
``*.csv`` / ``*.xlsx`` rule, so they are regenerated, not committed). Re-runnable and
deterministic (no randomness). Not a pytest module (no ``test_`` prefix).

    python tests/qa/multi_period/generate.py

The company is fictional: a mid-size light manufacturer, FY2024 (prior),
FY2025 (current, pre-close) and an FY2025 budget. Balances are debit-positive
in this script; the writers split them into Debit / Credit columns.

Planted cases (see ``PLANTED`` at the bottom; drive.py checks each one):
  closed account, new accounts, a renamed account (same number), a
  renumbered account (same name), a sign flip (cash into overdraft), a
  zero-prior balance, large % swings on tiny balances, duplicate account
  codes, one name used for an asset and a liability, an abbreviation
  rename (A/P), a balance that goes to zero but stays on the TB, a dormant
  account, mixed number formats, blank rows, CSV and XLSX, a budget that
  does not balance, a budget-only account and a budget line split in two.
"""

from __future__ import annotations

import csv
from decimal import Decimal
from pathlib import Path

import openpyxl

HERE = Path(__file__).resolve().parent
DATA = HERE / "data"

D = Decimal

# (code, name, prior, current, budget) — debit-positive. None = absent from that file.
# The plug account (3200 Retained Earnings) is computed so each period balances.
BASE: list[tuple[str, str, D | None, D | None, D | None]] = [
    # ---- Assets
    ("1010", "Cash - Operating Account", D("245000.00"), D("-18500.00"), D("150000.00")),  # E: sign flip
    ("1020", "Petty Cash", D("50.00"), D("500.00"), D("500.00")),  # G: tiny swing
    ("1030", "Cash - Payroll Account", D("35000.00"), D("41250.00"), D("40000.00")),
    ("1040", "Money Market Account", D("400000.00"), D("425000.00"), D("425000.00")),
    ("1100", "Accounts Receivable - Trade", D("1150000.00"), None, D("1300000.00")),  # C: renamed in current
    ("1110", "Allowance for Doubtful Accounts", D("-46000.00"), D("-58000.00"), D("-52000.00")),
    ("1120", "Employee Advances", D("2500.00"), D("1800.00"), D("2000.00")),
    ("1200", "Raw Materials Inventory", D("610000.00"), D("655000.00"), D("640000.00")),
    ("1210", "Work in Process Inventory", D("180000.00"), D("205000.00"), D("190000.00")),
    ("1220", "Finished Goods Inventory", D("720000.00"), D("695000.00"), D("700000.00")),
    ("1230", "Inventory Reserve", D("-38000.00"), D("-41000.00"), D("-40000.00")),
    ("1300", "Prepaid Insurance", D("0.00"), D("12000.00"), D("12000.00")),  # F: zero prior, row present
    ("1310", "Prepaid Rent", D("18000.00"), D("18000.00"), D("18000.00")),
    ("1320", "Prepaid Software Subscriptions", D("9600.00"), D("14400.00"), D("12000.00")),
    ("1350", "Deferred Financing Costs", D("0.00"), D("0.00"), D("0.00")),  # N: dormant
    ("1450", "Deposits", D("15000.00"), D("15000.00"), D("15000.00")),  # I: same name as 2450
    ("1500", "Land", D("350000.00"), D("350000.00"), D("350000.00")),
    ("1510", "Buildings", D("1850000.00"), D("1850000.00"), D("1850000.00")),
    ("1520", "Machinery and Equipment", D("2240000.00"), D("2515000.00"), D("2400000.00")),
    ("1530", "Furniture and Fixtures", D("145000.00"), D("152000.00"), D("150000.00")),
    ("1540", "Vehicles", D("210000.00"), D("185000.00"), D("210000.00")),
    ("1550", "Computer Equipment", D("96000.00"), D("118000.00"), D("110000.00")),
    ("1560", "Leasehold Improvements", D("120000.00"), D("120000.00"), D("120000.00")),
    ("1810", "Equipment Under Capital Lease", D("85000.00"), None, None),  # A: closed
    ("1820", "Right-of-Use Asset - Operating", None, D("240000.00"), D("250000.00")),  # B: new
    ("1910", "Accumulated Depreciation - Buildings", D("-555000.00"), D("-601250.00"), D("-601250.00")),
    ("1920", "Accumulated Depreciation - Machinery", D("-980000.00"), D("-1150000.00"), D("-1140000.00")),
    ("1930", "Accumulated Depreciation - Other", D("-210000.00"), D("-241000.00"), D("-240000.00")),
    # ---- Liabilities
    ("2000", "A/P - Trade", D("-640000.00"), None, D("-650000.00")),  # K: renamed to "Accounts Payable - Trade"
    ("2010", "Accrued Payroll", D("-88000.00"), D("-94500.00"), D("-92000.00")),
    ("2020", "Accrued Vacation", D("-41000.00"), D("-44000.00"), D("-43000.00")),
    ("2030", "Accrued Interest", D("-6200.00"), D("-5400.00"), D("-5500.00")),
    ("2040", "Accrued Utilities", D("-4800.00"), D("-5100.00"), D("-5000.00")),
    ("2050", "Accrued Professional Fees", D("-22000.00"), D("-31000.00"), D("-25000.00")),
    ("2100", "Sales Tax Payable", D("-17400.00"), D("-19800.00"), D("-18000.00")),
    ("2110", "Federal Income Tax Payable", D("-52000.00"), D("-38000.00"), D("-45000.00")),
    ("2120", "State Income Tax Payable", D("-11000.00"), D("-9500.00"), D("-10000.00")),
    ("2130", "Payroll Taxes Payable", D("-23500.00"), D("-25200.00"), D("-24000.00")),
    ("2140", "401k Withholding Payable", D("-9800.00"), D("-10400.00"), D("-10000.00")),
    ("2200", "Customer Deposits Received", D("-35000.00"), D("-28000.00"), D("-30000.00")),
    ("2300", "Line of Credit", D("-150000.00"), D("0.00"), D("0.00")),  # O: paid off, row kept
    ("2310", "Current Portion of Long-Term Debt", D("-120000.00"), D("-120000.00"), D("-120000.00")),
    ("2450", "Deposits", D("-60000.00"), D("-72000.00"), D("-65000.00")),  # I: same name as 1450
    ("2500", "Term Loan Payable", D("-960000.00"), D("-840000.00"), D("-840000.00")),
    ("2510", "Equipment Note Payable", D("-210000.00"), D("-275000.00"), D("-250000.00")),
    ("2600", "Capital Lease Obligation", D("-62000.00"), None, None),  # A: closed
    ("2620", "Operating Lease Liability", None, D("-244500.00"), D("-250000.00")),  # B: new
    ("2700", "Deferred Revenue", D("-48000.00"), D("-66000.00"), D("-55000.00")),
    ("2800", "Deferred Tax Liability", D("-74000.00"), D("-81000.00"), D("-80000.00")),
    # ---- Equity
    ("3000", "Common Stock", D("-100000.00"), D("-100000.00"), D("-100000.00")),
    ("3100", "Additional Paid-in Capital", D("-900000.00"), D("-900000.00"), D("-900000.00")),
    ("3300", "Distributions", D("120000.00"), D("150000.00"), D("150000.00")),
    # ---- Revenue
    ("4000", "Product Revenue", D("-8200000.00"), D("-9100000.00"), D("-9500000.00")),  # L
    ("4010", "Service Revenue", D("-640000.00"), D("-712000.00"), D("-700000.00")),
    ("4020", "Freight Revenue", D("-94000.00"), D("-101000.00"), D("-100000.00")),
    ("4100", "Sales Returns and Allowances", D("118000.00"), D("131000.00"), D("125000.00")),
    ("4110", "Sales Discounts", D("61000.00"), D("70500.00"), D("66000.00")),
    ("4200", "Interest Income", D("-14200.00"), D("-17800.00"), D("-15000.00")),
    ("4300", "Gain on Sale of Assets", D("0.00"), D("-12500.00"), D("0.00")),
    # ---- COGS
    ("5000", "Cost of Goods Sold - Materials", D("3480000.00"), D("3910000.00"), None),  # budget split below
    ("5010", "Cost of Goods Sold - Direct Labor", D("1260000.00"), D("1395000.00"), D("1380000.00")),
    ("5020", "Manufacturing Overhead Applied", D("905000.00"), D("990000.00"), D("980000.00")),
    ("5030", "Freight In", D("142000.00"), D("161000.00"), D("150000.00")),
    ("5040", "Purchase Price Variance", D("-8200.00"), D("23400.00"), D("0.00")),  # sign flip on an expense
    ("5050", "Inventory Shrinkage", D("21000.00"), D("26500.00"), D("22000.00")),
    ("5060", "Standard Cost Variance", D("12000.00"), D("-4100.00"), D("0.00")),
    # ---- Operating expenses
    ("6000", "Salaries - Administrative", D("820000.00"), D("865000.00"), D("870000.00")),
    ("6010", "Salaries - Sales", D("540000.00"), D("602000.00"), D("590000.00")),
    ("6020", "Commissions", D("188000.00"), D("214000.00"), D("225000.00")),
    ("6030", "Payroll Taxes", D("142000.00"), D("151500.00"), D("152000.00")),
    ("6040", "Employee Benefits - Health", D("265000.00"), D("298000.00"), D("290000.00")),
    ("6050", "401k Employer Match", D("54000.00"), D("58200.00"), D("58000.00")),
    ("6060", "Workers Compensation", D("31000.00"), D("29500.00"), D("32000.00")),
    ("6070", "Recruiting Expense", D("12000.00"), D("38000.00"), D("15000.00")),
    ("6080", "Training and Education", D("9500.00"), D("11200.00"), D("10000.00")),
    ("6100", "Office Supplies", D("23000.00"), None, D("24000.00")),  # D: renumbered to 6150
    ("6110", "Postage and Shipping Supplies", D("8400.00"), D("9100.00"), D("9000.00")),
    ("6120", "Printing and Reproduction", D("3100.00"), D("2800.00"), D("3000.00")),
    ("6200", "Utilities", D("49000.00"), None, D("52000.00")),  # H: current splits into two 6200 rows
    ("6210", "Telephone and Internet", D("22000.00"), D("23800.00"), D("23000.00")),
    ("6300", "Rent Expense", D("216000.00"), D("216000.00"), D("216000.00")),
    ("6310", "Building Maintenance", D("41000.00"), D("47500.00"), D("45000.00")),
    ("6320", "Janitorial Services", D("26000.00"), D("27200.00"), D("27000.00")),
    ("6330", "Security Services", D("14000.00"), D("15600.00"), D("15000.00")),
    ("6400", "Insurance - General Liability", D("48000.00"), D("52500.00"), D("52000.00")),
    ("6410", "Insurance - Property", D("37000.00"), D("39800.00"), D("40000.00")),
    ("6420", "Insurance - Officers and Directors", D("18000.00"), D("18000.00"), D("18000.00")),
    ("6500", "Depreciation Expense", D("214000.00"), D("247250.00"), D("246250.00")),
    ("6510", "Amortization Expense", D("4000.00"), D("4000.00"), D("4000.00")),
    ("6600", "Legal Fees", D("46000.00"), D("118000.00"), D("50000.00")),
    ("6610", "Audit and Accounting Fees", D("72000.00"), D("78000.00"), D("78000.00")),
    ("6620", "Consulting Fees", D("35000.00"), D("12000.00"), D("30000.00")),
    ("6630", "Board Fees", D("24000.00"), D("24000.00"), D("24000.00")),
    ("6700", "Advertising", D("96000.00"), D("121000.00"), D("110000.00")),
    ("6710", "Trade Shows", D("38000.00"), D("44000.00"), D("40000.00")),
    ("6720", "Website and Digital Marketing", D("27000.00"), D("33500.00"), D("30000.00")),
    ("6800", "Travel", D("58000.00"), D("71000.00"), D("65000.00")),
    ("6810", "Meals and Entertainment", D("17500.00"), D("19800.00"), D("18000.00")),
    ("6820", "Vehicle Expense", D("31000.00"), D("28500.00"), D("30000.00")),
    ("6900", "Software Subscriptions", D("41000.00"), D("56000.00"), D("50000.00")),
    ("6910", "Bank Service Charges", D("12.50"), D("187.50"), D("150.00")),  # G: tiny swing
    ("6920", "Credit Card Processing Fees", D("28000.00"), D("31500.00"), D("30000.00")),
    ("6930", "Dues and Subscriptions", D("6200.00"), D("6800.00"), D("6500.00")),
    ("6940", "Licenses and Permits", D("4100.00"), D("4300.00"), D("4200.00")),
    ("6950", "Charitable Contributions", D("5000.00"), D("0.00"), D("5000.00")),
    ("6960", "Bad Debt Expense", D("19000.00"), D("27500.00"), D("22000.00")),
    ("6970", "Miscellaneous Expense", D("3400.00"), D("2900.00"), D("3000.00")),
    ("7000", "Interest Expense", D("71000.00"), D("64800.00"), D("65000.00")),
    ("7010", "Loss on Disposal of Assets", D("0.00"), D("8700.00"), D("0.00")),
    ("7100", "Repairs and Maintenance", D("27000.00"), None, D("30000.00")),  # H: current has two rows 7100
    ("7200", "Income Tax Expense - Federal", D("152000.00"), D("171000.00"), D("165000.00")),
    ("7210", "Income Tax Expense - State", D("38000.00"), D("42500.00"), D("41000.00")),
]

# Extra current-period rows that replace absent ones above.
CURRENT_EXTRA: list[tuple[str, str, D]] = [
    ("1100", "Trade Receivables", D("1410000.00")),  # C: same number, new name
    ("2000", "Accounts Payable - Trade", D("-702000.00")),  # K: A/P spelled out
    ("6150", "Office Supplies", D("25500.00")),  # D: same name, new number
    ("6200", "Utilities - Electric", D("38000.00")),  # H: duplicate code, two names
    ("6200", "Utilities - Gas", D("14000.00")),
    ("7100", "Repairs and Maintenance", D("21000.00")),  # H: same code+name twice (two departments)
    ("7100", "Repairs and Maintenance", D("9500.00")),
]

# Budget extras: COGS materials split into two lines that share code + name,
# and a budget-only account with no actuals in either period.
BUDGET_EXTRA: list[tuple[str, str, D]] = [
    ("5000", "Cost of Goods Sold - Materials", D("2400000.00")),
    ("5000", "Cost of Goods Sold - Materials", D("1500000.00")),
    ("6730", "Sponsorships", D("45000.00")),  # budget-only
]

PLUG = ("3200", "Retained Earnings")
BUDGET_IMBALANCE = D("12500.00")  # budget deliberately out of balance by this (debits > credits)
CURRENT_UNBALANCED_DELTA = D("47250.00")  # variant: current out of balance by this


def _rows(period: int) -> list[tuple[str, str, D]]:
    out = []
    for code, name, *bals in BASE:
        v = bals[period]
        if v is not None:
            out.append((code, name, v))
    if period == 1:
        out.extend(CURRENT_EXTRA)
    if period == 2:
        out.extend(BUDGET_EXTRA)
    total = sum((r[2] for r in out), D("0"))
    plug = -total
    if period == 2:
        plug += BUDGET_IMBALANCE  # leave debits > credits by BUDGET_IMBALANCE
    # Insert the plug after equity accounts for a natural order.
    out.append((PLUG[0], PLUG[1], plug))
    out.sort(key=lambda r: r[0])
    return out


def rows_prior() -> list[tuple[str, str, D]]:
    return _rows(0)


def rows_current() -> list[tuple[str, str, D]]:
    return _rows(1)


def rows_budget() -> list[tuple[str, str, D]]:
    return _rows(2)


def _split(v: D) -> tuple[D, D]:
    return (v, D("0")) if v >= 0 else (D("0"), -v)


def _fmt_plain(v: D) -> str:
    return f"{v:.2f}"


def _fmt_us(v: D) -> str:
    return f"{v:,.2f}"


def _fmt_dollar(v: D) -> str:
    return f"${v:,.2f}"


def _fmt_eu(v: D) -> str:
    s = f"{v:,.2f}"
    return s.replace(",", "_").replace(".", ",").replace("_", ".")


def write_xlsx(path: Path, rows: list[tuple[str, str, D]], title: str) -> None:
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Trial Balance"
    ws.append(["Account Number", "Account Name", "Debit", "Credit"])
    for code, name, v in rows:
        dr, cr = _split(v)
        # Real exports leave the zero side blank.
        ws.append([code, name, float(dr) if dr else None, float(cr) if cr else None])
    wb.save(path)


def write_csv(
    path: Path,
    rows: list[tuple[str, str, D]],
    *,
    fmt: str = "mixed",
    blank_rows: bool = True,
    codes: bool = True,
    total_row: bool = False,
    paren_contra: bool = False,
    header: tuple[str, str] = ("Account Number", "Account Name"),
) -> None:
    formatters = [_fmt_plain, _fmt_us, _fmt_dollar]
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow([*header, "Debit", "Credit"] if codes else [header[1], "Debit", "Credit"])
        tdr = tcr = D("0")
        for i, (code, name, v) in enumerate(rows):
            dr, cr = _split(v)
            tdr += dr
            tcr += cr
            if fmt == "eu":
                f_ = _fmt_eu
            elif fmt == "mixed":
                f_ = formatters[i % 3]
            else:
                f_ = _fmt_plain
            dr_s = f_(dr) if dr else ""
            cr_s = f_(cr) if cr else ""
            # Contra/returns accounts exported as a parenthesised negative in the
            # opposite column (common in QuickBooks-style exports).
            if paren_contra and name == "Sales Returns and Allowances":
                dr_s, cr_s = "", f"({v:,.2f})"
            row = [code, name, dr_s, cr_s] if codes else [name, dr_s, cr_s]
            w.writerow(row)
            if blank_rows and i in (9, 33, 60):
                w.writerow([""] * len(row))
        if total_row:
            t = ["", "TOTAL", _fmt_us(tdr), _fmt_us(tcr)] if codes else ["TOTAL", _fmt_us(tdr), _fmt_us(tcr)]
            w.writerow(t)


def main() -> None:
    DATA.mkdir(parents=True, exist_ok=True)
    prior, current, budget = rows_prior(), rows_current(), rows_budget()

    # Sanity: prior and current balance; budget is out by BUDGET_IMBALANCE.
    assert sum(r[2] for r in prior) == 0, sum(r[2] for r in prior)
    assert sum(r[2] for r in current) == 0, sum(r[2] for r in current)
    assert sum(r[2] for r in budget) == BUDGET_IMBALANCE, sum(r[2] for r in budget)

    write_xlsx(DATA / "prior_fy2024.xlsx", prior, "FY2024")
    write_csv(DATA / "prior_fy2024.csv", prior, fmt="plain", blank_rows=False)
    write_csv(DATA / "current_fy2025.csv", current, fmt="mixed", blank_rows=True, paren_contra=True)
    write_xlsx(DATA / "current_fy2025.xlsx", current, "FY2025")
    write_csv(DATA / "budget_fy2025.csv", budget, fmt="plain", blank_rows=True)

    # Variants
    unbalanced = [(c, n, v + CURRENT_UNBALANCED_DELTA) if c == "1200" else (c, n, v) for (c, n, v) in current]
    write_csv(DATA / "current_fy2025_unbalanced.csv", unbalanced, fmt="plain", blank_rows=False)
    write_csv(DATA / "current_fy2025_eu.csv", current, fmt="eu", blank_rows=False)
    write_csv(DATA / "current_fy2025_no_codes.csv", current, fmt="plain", blank_rows=False, codes=False)
    write_csv(DATA / "current_fy2025_total_row.csv", current, fmt="plain", blank_rows=False, total_row=True)

    # Code-keyed layout: "GL Code" + "Account Description" is detected as code + name,
    # so accounts are keyed "<code> — <name>" (the "Account Number" header is not).
    gl = ("GL Code", "Account Description")
    write_csv(DATA / "prior_fy2024_glcode.csv", prior, fmt="plain", blank_rows=False, header=gl)
    write_csv(DATA / "current_fy2025_glcode.csv", current, fmt="plain", blank_rows=False, header=gl)

    print(f"prior={len(prior)} current={len(current)} budget={len(budget)} rows -> {DATA}")


if __name__ == "__main__":
    main()
