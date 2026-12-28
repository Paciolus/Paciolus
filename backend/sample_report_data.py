"""Synthetic input files for the published sample reports (``generate_sample_reports.py``).

Every builder returns the columns and rows of a file a user would upload. The data is invented for
the fictional Example Company, Inc.: no real company, person, address, bank or account number.
Vendor, customer and employee names say so (Example ..., Sample ..., or a word pair no one is
called). Each builder has its own fixed seed and fixed dates, so the files never change unless this
module does.

The files are written to look like a real year-end extract with a few planted exceptions, so each
memo shows its main sections. No engine setting or threshold is touched to get there.
"""

from __future__ import annotations

import csv
import io
import random
from datetime import date, timedelta
from typing import Any

Table = tuple[list[str], list[list[Any]]]

YEAR = 2025
YEAR_END = date(YEAR, 12, 31)


def csv_bytes(table: Table) -> bytes:
    """The table as the CSV file a user uploads."""
    columns, rows = table
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(columns)
    writer.writerows([["" if v is None else v for v in row] for row in rows])
    return out.getvalue().encode("utf-8")


def _money(value: float) -> str:
    return f"{value:.2f}"


def _amount(rng: random.Random, low: float, high: float) -> float:
    """An uneven amount, spread evenly over the orders of magnitude between ``low`` and ``high``.

    Over a whole order of magnitude (high = 10, 100 ... times low) the first digits follow Benford's
    law, as the amounts of a real ledger do.
    """
    value: float = round(low * (high / low) ** rng.random(), 2)
    return value + 0.37 if value % 1 == 0 else value


def _weekday(rng: random.Random, start: date, end: date) -> date:
    while True:
        day = start + timedelta(days=rng.randrange((end - start).days + 1))
        if day.weekday() < 5 and (day.month, day.day) not in _HOLIDAYS:
            return day


# US federal holidays in 2025, so that only the planted postings fall on one.
_HOLIDAYS = {(1, 1), (1, 20), (2, 17), (5, 26), (6, 19), (7, 4), (9, 1), (10, 13), (11, 11), (11, 27), (12, 25)}


# ─────────────────────────────────────────────────────────────────────
# Trial balance: FY 2025 and FY 2024 (debits positive, credits negative)
# ─────────────────────────────────────────────────────────────────────

# number, name, type, FY 2025, FY 2024. Retained earnings balance each year.
_ACCOUNTS: list[tuple[str, str, str, float, float]] = [
    ("1000", "Cash - Operating Account", "Current Asset", 1_327_272.48, 611_208.19),
    ("1010", "Cash - Payroll Account", "Current Asset", 96_420.10, 88_915.62),
    ("1020", "Petty Cash", "Current Asset", 1_500.00, 1_500.00),
    ("1100", "Money Market Account", "Current Asset", 305_118.27, 297_640.05),
    ("1200", "Accounts Receivable - Trade", "Current Asset", 918_442.75, 764_310.28),
    ("1290", "Allowance for Doubtful Accounts", "Current Asset", -21_350.00, -19_200.00),
    ("1300", "Inventory - Finished Goods", "Current Asset", 402_775.61, 371_048.90),
    ("1310", "Inventory - Raw Materials", "Current Asset", 187_233.18, 165_902.44),
    ("1400", "Prepaid Insurance", "Current Asset", 38_640.25, 35_117.80),
    ("1410", "Prepaid Software Subscriptions", "Current Asset", 22_815.90, 17_340.35),
    ("1450", "Loan Receivable - Officer", "Current Asset", 85_000.00, 40_000.00),
    ("1490", "Suspense - Unreconciled Items", "Current Asset", 67_850.32, 4_120.18),
    ("1500", "Machinery and Equipment", "Non-current Asset", 1_846_220.00, 1_702_480.00),
    ("1510", "Office Furniture and Fixtures", "Non-current Asset", 214_905.50, 208_330.50),
    ("1520", "Computer Equipment", "Non-current Asset", 168_744.20, 141_290.75),
    ("1530", "Vehicles", "Non-current Asset", 236_180.00, 236_180.00),
    ("1540", "Leasehold Improvements", "Non-current Asset", 318_655.00, 318_655.00),
    ("1590", "Accumulated Depreciation", "Non-current Asset", -1_142_617.83, -968_204.36),
    ("1700", "Intangible Assets - Customer Lists", "Non-current Asset", 240_000.00, 240_000.00),
    ("1790", "Accumulated Amortization", "Non-current Asset", -96_000.00, -72_000.00),
    ("1800", "Security Deposits", "Non-current Asset", 27_500.00, 27_500.00),
    ("2000", "Accounts Payable - Trade", "Current Liability", -512_866.39, -448_172.51),
    ("2100", "Accrued Expenses", "Current Liability", -148_207.66, -131_455.20),
    ("2110", "Accrued Payroll", "Current Liability", -86_514.92, -79_338.47),
    ("2120", "Accrued Interest Payable", "Current Liability", 6_412.50, -9_875.00),
    ("2200", "Sales Tax Payable", "Current Liability", -41_928.73, -36_704.11),
    ("2210", "Payroll Taxes Payable", "Current Liability", -28_316.04, -25_880.92),
    ("2300", "Income Taxes Payable", "Current Liability", -64_250.00, -52_800.00),
    ("2400", "Deferred Revenue", "Current Liability", -184_330.80, -142_615.45),
    ("2500", "Current Portion of Long-Term Debt", "Current Liability", -120_000.00, -120_000.00),
    ("2700", "Long-Term Debt - Term Loan", "Non-current Liability", -960_000.00, -1_080_000.00),
    ("2800", "Deferred Tax Liability", "Non-current Liability", -98_460.00, -91_215.00),
    ("3000", "Common Stock", "Equity", -250_000.00, -250_000.00),
    ("3100", "Additional Paid-In Capital", "Equity", -400_000.00, -400_000.00),
    ("3200", "Retained Earnings", "Equity", 0.0, 0.0),
    ("3300", "Dividends Declared", "Equity", 60_000.00, 50_000.00),
    ("4000", "Product Sales", "Revenue", -4_318_906.72, -3_842_517.36),
    ("4100", "Service Revenue", "Revenue", -1_604_275.18, -1_498_330.64),
    ("4200", "Maintenance Contract Revenue", "Revenue", -927_418.55, -701_264.90),
    ("4900", "Sales Returns and Allowances", "Revenue", 88_214.36, 71_905.22),
    ("4950", "Interest Income", "Other Income", -9_318.41, -7_204.86),
    ("4960", "Other Income - Miscellaneous", "Other Income", -60_000.00, -11_845.30),
    ("5000", "Cost of Goods Sold - Materials", "Cost of Goods Sold", 1_706_482.95, 1_498_210.77),
    ("5100", "Cost of Goods Sold - Direct Labor", "Cost of Goods Sold", 812_630.41, 744_918.03),
    ("5200", "Freight In", "Cost of Goods Sold", 134_577.28, 101_346.59),
    ("6000", "Salaries and Wages", "Operating Expense", 1_384_209.66, 1_281_554.12),
    ("6010", "Payroll Taxes", "Operating Expense", 112_845.37, 104_066.95),
    ("6020", "Employee Benefits", "Operating Expense", 168_330.12, 151_208.44),
    ("6100", "Rent Expense", "Operating Expense", 246_000.00, 238_800.00),
    ("6110", "Utilities", "Operating Expense", 58_264.71, 54_917.38),
    ("6120", "Repairs and Maintenance", "Operating Expense", 73_918.05, 39_442.16),
    ("6200", "Insurance Expense", "Operating Expense", 81_436.90, 76_205.57),
    ("6300", "Professional Fees", "Operating Expense", 124_780.44, 96_315.20),
    ("6310", "Consulting Fees", "Operating Expense", 97_612.83, 62_480.75),
    ("6400", "Advertising and Marketing", "Operating Expense", 143_285.62, 118_744.09),
    ("6410", "Travel and Entertainment", "Operating Expense", 46_971.28, 41_330.66),
    ("6500", "Software Subscriptions", "Operating Expense", 88_452.19, 71_608.33),
    ("6510", "Office Supplies", "Operating Expense", 31_207.54, 29_864.41),
    ("6520", "Telephone and Internet", "Operating Expense", 24_618.93, 23_905.80),
    ("6600", "Depreciation Expense", "Operating Expense", 174_413.47, 161_287.92),
    ("6610", "Amortization Expense", "Operating Expense", 24_000.00, 24_000.00),
    ("6700", "Bad Debt Expense", "Operating Expense", 14_862.18, 9_437.55),
    ("6800", "Bank Service Charges", "Operating Expense", 7_934.26, 7_118.03),
    ("7000", "Interest Expense", "Other Expense", 71_285.00, 79_415.00),
    ("7100", "Loss on Disposal of Equipment", "Other Expense", 12_480.66, 0.0),
    ("8000", "Income Tax Expense", "Other Expense", 118_340.00, 104_260.00),
]
_RETAINED = "3200"
_TB_COLUMNS = ["Account Number", "Account Name", "Account Type", "Debit", "Credit"]


def _balances(period: int) -> dict[str, float]:
    """Account number -> signed balance for the period (0 = FY 2025, 1 = FY 2024)."""
    out = {number: (current, prior)[period] for number, _, _, current, prior in _ACCOUNTS}
    out[_RETAINED] = -round(sum(out.values()), 2)
    return out


def trial_balance(period: int = 0) -> Table:
    """FY 2025 (0) or FY 2024 (1), in balance."""
    balances = _balances(period)
    rows = []
    for number, name, kind, *_ in _ACCOUNTS:
        value = balances[number]
        if value == 0:
            continue
        rows.append([number, name, kind, _money(value) if value > 0 else None, _money(-value) if value < 0 else None])
    return _TB_COLUMNS, rows


def budget() -> Table:
    """The FY 2025 budget: FY 2024 plus 6%, to the hundred, with equity to balance."""
    prior = _balances(1)
    kinds = {a[0]: a[2] for a in _ACCOUNTS}
    names = {a[0]: a[1] for a in _ACCOUNTS}
    out = {n: round(v * 1.06, -2) if kinds[n] != "Equity" else v for n, v in prior.items()}
    out[_RETAINED] = 0.0
    out[_RETAINED] = -round(sum(out.values()), 2)
    rows = [
        [n, names[n], kinds[n], _money(v) if v > 0 else None, _money(-v) if v < 0 else None]
        for n, v in out.items()
        if v
    ]
    return _TB_COLUMNS, rows


def trial_balance_with_file_problems() -> Table:
    """The first export of the FY 2025 trial balance, before clean-up, for the pre-flight report.

    It has the faults a first export has: two accounts keyed twice, blank account names, a number
    stored with stray characters and a line posted to both sides.
    """
    columns, rows = trial_balance()
    rows = [list(r) for r in rows]
    rows.append(list(rows[8]))
    rows.append(list(rows[47]))
    for i in (13, 40, 55):
        rows[i][1] = None
    rows[21][4] = f"{rows[21][4]} CR"
    rows[50][4] = "1250.00"
    return columns, rows


# ─────────────────────────────────────────────────────────────────────
# General ledger
# ─────────────────────────────────────────────────────────────────────

_GL_PAIRS = [  # debit account, credit account, description, source, low, high, weight
    ("1200 Accounts Receivable - Trade", "4000 Product Sales", "Customer invoice", "Sales", 85, 8_500, 26),
    ("1200 Accounts Receivable - Trade", "4100 Service Revenue", "Service invoice", "Sales", 60, 6_000, 14),
    ("1000 Cash - Operating Account", "1200 Accounts Receivable - Trade", "Customer receipt", "Cash", 75, 7_500, 22),
    ("5000 Cost of Goods Sold - Materials", "1300 Inventory - Finished Goods", "Cost of shipment", "Inventory", 40, 4_000, 14),
    ("1310 Inventory - Raw Materials", "2000 Accounts Payable - Trade", "Material purchase", "Payables", 55, 5_500, 12),
    ("2000 Accounts Payable - Trade", "1000 Cash - Operating Account", "Vendor payment", "Cash", 65, 6_500, 16),
    ("6300 Professional Fees", "2000 Accounts Payable - Trade", "Professional services", "Payables", 45, 4_500, 6),
    ("6110 Utilities", "2000 Accounts Payable - Trade", "Utility bill", "Payables", 25, 2_500, 6),
    ("6510 Office Supplies", "2000 Accounts Payable - Trade", "Supplies order", "Payables", 12, 1_200, 6),
    ("6410 Travel and Entertainment", "2000 Accounts Payable - Trade", "Employee expense report", "Payables", 15, 1_500, 6),
    ("6120 Repairs and Maintenance", "2000 Accounts Payable - Trade", "Equipment repair", "Payables", 35, 3_500, 6),
]  # fmt: skip
_GL_USERS = {"Sales": "sales.clerk", "Cash": "cash.clerk", "Inventory": "stock.clerk", "Payables": "ap.clerk"}


def general_ledger() -> Table:
    """FY 2025 journal lines: 520 routine two-line entries and a few planted exceptions."""
    rng = random.Random(27_003)
    columns = [
        "Entry ID", "Entry Date", "Posting Date", "Account", "Description",
        "Debit", "Credit", "Reference", "Posted By", "Source",
    ]  # fmt: skip
    weights = [p[6] for p in _GL_PAIRS]
    entries: list[list[Any]] = []
    for i in range(520):
        debit, credit, text, source, low, high, _ = rng.choices(_GL_PAIRS, weights)[0]
        amount = _amount(rng, low, high)
        day = _weekday(rng, date(YEAR, 1, 2), YEAR_END)
        user = _GL_USERS[source] if rng.random() > 0.25 else "gl.accountant"
        entries.append([day, debit, credit, f"{text} {4100 + i}", amount, amount, user, source, 0])
    planted = [
        # day, debit account, credit account, description, debit, credit, user, source, days entered later
        (date(2025, 3, 14), "1200 Accounts Receivable - Trade", "4100 Service Revenue", "Q1 service accrual", 48_216.40, 48_066.40, "gl.accountant", "Manual", 0),
        (date(2025, 6, 30), "5000 Cost of Goods Sold - Materials", "1310 Inventory - Raw Materials", "Stock count difference", 27_432.18, 27_430.18, "stock.clerk", "Manual", 0),
        (date(2025, 11, 28), "6310 Consulting Fees", "2100 Accrued Expenses", "Consulting accrual", 14_850.75, 14_350.75, "gl.accountant", "Manual", 0),
        (date(2025, 7, 4), "6120 Repairs and Maintenance", "2100 Accrued Expenses", "Compressor repair accrual", 12_640.35, 12_640.35, "gl.accountant", "Manual", 0),
        (date(2025, 11, 27), "1200 Accounts Receivable - Trade", "4000 Product Sales", "Late November shipment", 34_218.60, 34_218.60, "sales.clerk", "Manual", 0),
        (date(2025, 12, 25), "4000 Product Sales", "1200 Accounts Receivable - Trade", "Customer credit", 8_915.22, 8_915.22, "gl.accountant", "Manual", 0),
        (date(2025, 2, 15), "6400 Advertising and Marketing", "2000 Accounts Payable - Trade", "Trade show stand", 11_480.90, 11_480.90, "ap.clerk", "Payables", 0),
        (date(2025, 5, 17), "1000 Cash - Operating Account", "1200 Accounts Receivable - Trade", "Customer receipt", 3_264.18, 3_264.18, "cash.clerk", "Cash", 0),
        (date(2025, 8, 23), "6510 Office Supplies", "2000 Accounts Payable - Trade", "Supplies order", 418.77, 418.77, "ap.clerk", "Payables", 0),
        (date(2025, 10, 5), "5000 Cost of Goods Sold - Materials", "1300 Inventory - Finished Goods", "Cost of shipment", 6_872.31, 6_872.31, "stock.clerk", "Inventory", 0),
        (date(2025, 12, 31), "1450 Loan Receivable - Officer", "1000 Cash - Operating Account", "Officer advance", 45_000.00, 45_000.00, "gl.accountant", "Manual", 0),
        (date(2025, 12, 31), "1000 Cash - Operating Account", "4960 Other Income - Miscellaneous", "Miscellaneous income", 60_000.00, 60_000.00, "gl.accountant", "Manual", 0),
        (date(2025, 9, 30), "6100 Rent Expense", "1000 Cash - Operating Account", "Third quarter rent", 61_500.00, 61_500.00, "ap.clerk", "Payables", 0),
        (date(2025, 6, 30), "1500 Machinery and Equipment", "1000 Cash - Operating Account", "Packaging line deposit", 50_000.00, 50_000.00, "ap.clerk", "Payables", 0),
        (date(2025, 10, 31), "6400 Advertising and Marketing", "1000 Cash - Operating Account", "Campaign retainer", 20_000.00, 20_000.00, "ap.clerk", "Payables", 0),
        (date(2025, 4, 10), "6310 Consulting Fees", "1000 Cash - Operating Account", "Process review", 9_875.00, 9_875.00, "ap.clerk", "Payables", 0),
        (date(2025, 4, 24), "6310 Consulting Fees", "1000 Cash - Operating Account", "Process review, second stage", 9_860.00, 9_860.00, "ap.clerk", "Payables", 0),
        (date(2025, 9, 10), "1490 Suspense - Unreconciled Items", "1000 Cash - Operating Account", "Unidentified receipt, to clear", 24_312.64, 24_312.64, "cash.clerk", "Manual", 0),
        (date(2025, 1, 31), "6300 Professional Fees", "2100 Accrued Expenses", "Legal fees for prior quarter", 7_318.25, 7_318.25, "gl.accountant", "Manual", 47),
        (date(2025, 8, 29), "4000 Product Sales", "2400 Deferred Revenue", "Contract billing moved to deferred", 31_706.12, 31_706.12, "gl.accountant", "Manual", 38),
        (date(2025, 12, 30), "2400 Deferred Revenue", "4200 Maintenance Contract Revenue", "Manual adjustment to maintenance revenue", 26_944.51, 26_944.51, "gl.accountant", "Manual", 0),
        (date(2025, 12, 30), "2100 Accrued Expenses", "6300 Professional Fees", "Reversal of legal accrual", 7_318.25, 7_318.25, "gl.accountant", "Manual", 0),
    ]  # fmt: skip
    entries.extend([list(p) for p in planted])
    entries.sort(key=lambda e: (e[0], e[3]))
    rows: list[list[Any]] = []
    number = 1000
    for i, (day, debit, credit, text, dr, cr, user, source, late) in enumerate(entries):
        number += 5 if i in (210, 440) else 1  # two gaps in the numbering
        entry, entered, ref = f"JE-{number}", day + timedelta(days=late), f"R{50_000 + i}"
        rows.append([entry, entered, day, debit, text, _money(dr), None, ref, user, source])
        rows.append([entry, entered, day, credit, text, None, _money(cr), ref, user, source])
    rows.extend([list(rows[300]), list(rows[301])])  # one entry loaded twice
    rows[404][3] = None  # a line with no account
    rows[905][2] = None  # a line with no posting date
    return columns, rows


# ─────────────────────────────────────────────────────────────────────
# Accounts payable
# ─────────────────────────────────────────────────────────────────────

_VENDORS = [  # name, GL account, low, high, description
    ("Example Paper Supply Ltd", "6510", 85, 2_400, "Office paper and toner"),
    ("Sample Freight Lines", "5200", 240, 7_800, "Inbound freight"),
    ("Demo Software Co", "6500", 310, 5_900, "Software subscription"),
    ("Placeholder Metals Inc", "1310", 900, 28_000, "Sheet metal"),
    ("Fictional Packaging Works", "1310", 420, 12_500, "Cartons and inserts"),
    ("Specimen Electric Utility", "6110", 380, 4_100, "Electricity"),
    ("Imaginary Legal Group", "6300", 800, 9_200, "Legal services"),
    ("Invented Machine Repair", "6120", 150, 6_700, "Equipment repair"),
    ("Mock Insurance Brokers", "6200", 1_900, 8_800, "Insurance instalment"),
    ("Test Pattern Media", "6400", 500, 14_500, "Advertising placement"),
    ("Dummy Component Traders", "1310", 650, 19_000, "Electronic components"),
    ("Pretend Cleaning Services", "6120", 220, 1_700, "Site cleaning"),
]


def ap_payments() -> Table:
    """FY 2025 payment register: 420 routine payments and planted exceptions."""
    rng = random.Random(27_004)
    columns = [
        "Invoice Number", "Invoice Date", "Payment Date", "Vendor ID", "Vendor Name", "Payment Amount",
        "Check Number", "PO Number", "GL Account", "Description", "Payment Method",
    ]  # fmt: skip
    payments: list[list[Any]] = []
    for i in range(420):
        v = rng.randrange(len(_VENDORS))
        name, account, low, high, text = _VENDORS[v]
        paid = _weekday(rng, date(YEAR, 1, 6), date(YEAR, 12, 30))
        invoiced = paid - timedelta(days=rng.choice([14, 21, 30, 30, 30, 45]))
        method = "Check" if rng.random() < 0.35 else "ACH"
        po = None if account in {"6110", "6200", "6300"} else f"PO-{30_100 + i}"
        payments.append(
            [f"INV-{70_200 + 7 * i}", invoiced, paid, v, name, _amount(rng, low, high), method, po, account, text]
        )
    planted: list[list[Any]] = [
        # the same invoice paid twice
        ["INV-81204", date(2025, 5, 6), date(2025, 6, 5), 3, None, 18_426.55, "ACH", "PO-31001", None, "Sheet metal"],
        ["INV-81204", date(2025, 5, 6), date(2025, 6, 5), 3, None, 18_426.55, "ACH", "PO-31001", None, "Sheet metal"],
        ["INV-81377", date(2025, 8, 12), date(2025, 9, 11), 9, None, 7_215.40, "ACH", "PO-31002", None, "Advertising placement"],
        ["INV-81377", date(2025, 8, 12), date(2025, 9, 11), 9, None, 7_215.40, "ACH", "PO-31002", None, "Advertising placement"],
        # equal amounts to one vendor within the month, different invoice numbers
        ["INV-81410", date(2025, 9, 2), date(2025, 10, 2), 10, None, 12_884.20, "ACH", "PO-31003", None, "Electronic components"],
        ["INV-81433", date(2025, 9, 9), date(2025, 10, 14), 10, None, 12_884.20, "ACH", "PO-31004", None, "Electronic components"],
        # paid before the invoice date
        ["INV-81502", date(2025, 7, 25), date(2025, 6, 18), 7, None, 5_640.80, "ACH", "PO-31005", None, "Equipment repair"],
        ["INV-81519", date(2025, 11, 14), date(2025, 11, 3), 1, None, 3_118.65, "ACH", "PO-31006", None, "Inbound freight"],
        # just under an approval limit
        ["INV-81540", date(2025, 3, 3), date(2025, 4, 2), 11, None, 9_850.00, "ACH", "PO-31007", None, "Warehouse deep clean"],
        ["INV-81541", date(2025, 3, 4), date(2025, 4, 3), 11, None, 9_790.00, "ACH", "PO-31008", None, "Warehouse deep clean, second visit"],
        # round amounts, one without a purchase order
        ["INV-81560", date(2025, 10, 1), date(2025, 10, 31), 9, None, 20_000.00, "ACH", "PO-31009", None, "Campaign retainer"],
        ["INV-81561", date(2025, 11, 20), date(2025, 12, 19), 6, None, 25_000.00, "Check", None, None, "Settlement retainer"],
        # paid on a Saturday
        ["INV-81570", date(2025, 7, 18), date(2025, 8, 16), 4, None, 11_306.45, "ACH", "PO-31010", None, "Cartons and inserts"],
    ]  # fmt: skip
    for p in planted:
        name, account, *_ = _VENDORS[p[3]]
        p[4], p[8] = name, account
    payments.extend(planted)
    # one small vendor set up under two spellings
    for n, (name, vendor, month, amount) in enumerate(
        [("Sample Calibration Services", 12, 2, 642.18), ("Sample Calibration Services", 12, 5, 688.40),
         ("Sample Calibration Services", 12, 11, 671.95), ("Sample Calibration Service", 13, 9, 1_842.36)]
    ):  # fmt: skip
        payments.append([f"INV-{81_590 + n}", date(YEAR, month, 3), date(YEAR, month, 25 if month == 11 else 24), vendor,
                         name, amount, "ACH", f"PO-{31_011 + n}", "6120", "Gauge calibration"])  # fmt: skip
    payments.sort(key=lambda p: (p[2], p[0]))
    rows, check = [], 10_450
    for invoice, invoiced, paid, vendor, name, amount, method, po, account, text in payments:
        number = None
        if method == "Check":
            check += 4 if check == 10_502 else 1  # three checks missing from the run
            number = str(check)
        rows.append(
            [invoice, invoiced, paid, f"V-{100 + vendor}", name, _money(amount), number, po, account, text, method]
        )
    return columns, rows


# ─────────────────────────────────────────────────────────────────────
# Payroll
# ─────────────────────────────────────────────────────────────────────

# Word pairs, so no employee has a person's name and no two are alike.
_EMPLOYEES = [
    "Amber Lantern", "Birch Compass", "Copper Thistle", "Dune Harbor", "Ember Willow", "Flint Meadow",
    "Granite Finch", "Hazel Anchor", "Indigo Quarry", "Juniper Vale", "Kestrel Moss", "Linden Brook",
    "Marble Heron", "Nettle Cove", "Opal Ridge", "Pebble Orchard", "Quartz Sparrow", "Russet Canyon",
    "Saffron Tide", "Timber Wren", "Umber Prairie", "Velvet Dune", "Walnut Glacier", "Yarrow Summit",
    "Zephyr Croft", "Cobalt Fern", "Maple Lagoon", "Slate Otter",
]  # fmt: skip
_DEPARTMENTS = ["Operations", "Operations", "Warehouse", "Finance", "Sales", "Customer Service", "Engineering"]


def payroll_register() -> Table:
    """Twice-monthly payroll for FY 2025: 28 employees, 24 pay dates, planted exceptions."""
    rng = random.Random(27_005)
    columns = [
        "Employee ID", "Employee Name", "Department", "Pay Date", "Gross Pay", "Net Pay", "Deductions",
        "Check Number", "Hire Date", "Termination Date", "Bank Account", "Address", "Tax ID",
    ]  # fmt: skip
    pay_dates = [d for m in range(1, 13) for d in (date(YEAR, m, 15), _month_end(m))]
    staff: list[dict[str, Any]] = []
    for i, name in enumerate(_EMPLOYEES):
        staff.append(
            {
                "id": f"E-{101 + i}",
                "name": name,
                "dept": _DEPARTMENTS[i % len(_DEPARTMENTS)],
                "gross": round(rng.uniform(1_850, 5_900), 2),
                "hired": date(rng.randrange(2014, 2024), rng.randrange(1, 13), rng.randrange(1, 28)),
                "left": None,
                "bank": f"000{rng.randrange(100_000, 999_999)}",
                "address": f"{rng.randrange(11, 989)} {name.split()[1]} Street, Exampletown",
                "tax": f"000-00-{1000 + i}",
            }
        )
    staff[5]["left"] = date(YEAR, 8, 29)  # last day worked; still paid on two later dates
    staff[17]["left"] = date(YEAR, 6, 30)
    rows: list[list[Any]] = []
    check = 20_400
    for pay in pay_dates:
        if pay == date(YEAR, 11, 30):
            staff[21]["bank"] = staff[9]["bank"] = "000418827"  # two employees move to one account
        if pay == date(YEAR, 12, 15):
            staff[24]["address"] = staff[24]["dept"] = None
        for i, e in enumerate(staff):
            if e["left"] and pay > e["left"] and not (i == 5 and pay <= date(YEAR, 9, 30)):
                continue
            gross = e["gross"] if rng.random() < 0.7 else round(e["gross"] * rng.uniform(1.01, 1.12), 2)
            if i == 12 and pay == date(YEAR, 12, 15):
                gross = 50_000.00  # year-end bonus
            if i == 2 and pay == date(YEAR, 12, 15):
                gross = 20_000.00
            deductions = round(gross * 0.236, 2)
            net = round(gross - deductions, 2)
            if i == 19 and pay == date(YEAR, 10, 15):
                net = round(net + 180, 2)  # net pay does not follow from gross and deductions
            check += 6 if check == 20_633 else 1
            rows.append([e["id"], e["name"], e["dept"], pay, _money(gross), _money(net), _money(deductions),
                         str(check), e["hired"], e["left"], e["bank"], e["address"], e["tax"]])  # fmt: skip
    rows.append(list(rows[200]))  # one payment recorded twice
    return columns, rows


def _month_end(month: int) -> date:
    return date(YEAR, 12, 31) if month == 12 else date(YEAR, month + 1, 1) - timedelta(days=1)


# ─────────────────────────────────────────────────────────────────────
# Revenue
# ─────────────────────────────────────────────────────────────────────

CUSTOMERS = [
    "Example Hardware Stores", "Sample Garden Centers", "Demo Marine Supply", "Placeholder Builders",
    "Fictional Farm Equipment", "Specimen Auto Parts", "Imaginary Workshop Tools", "Invented Home Goods",
    "Mock Industrial Supply", "Test Pattern Printing", "Dummy Electrical Wholesale", "Pretend Plumbing Trade",
]  # fmt: skip


def revenue_entries() -> Table:
    """FY 2025 revenue postings: 520 routine invoices and planted exceptions; no contract columns."""
    rng = random.Random(27_006)
    columns = [
        "Entry Date", "Account Number", "Account Name", "Description", "Amount", "Entry Type", "Reference", "Posted By",
    ]  # fmt: skip
    accounts = [
        ("4000", "Product Sales", 46),
        ("4100", "Service Revenue", 41),
        ("4200", "Maintenance Contract Revenue", 13),
    ]
    postings: list[list[Any]] = []
    for i in range(520):
        number, name, _ = rng.choices(accounts, [a[2] for a in accounts])[0]
        day = _weekday(rng, date(YEAR, 1, 2), date(YEAR, 12, 30))
        customer = rng.choice(CUSTOMERS)
        postings.append(
            [
                day,
                number,
                name,
                f"Invoice {3100 + i} - {customer}",
                _amount(rng, 180, 18_000),
                "Automated",
                f"SI-{3100 + i}",
                "sales.clerk",
            ]
        )
    postings += [
        [date(2025, 12, 31), "4000", "Product Sales", "Year-end shipment accrual", 86_420.18, "Manual", "JE-2904", "gl.accountant"],
        [date(2025, 9, 30), "4100", "Service Revenue", "Milestone billing - Placeholder Builders", 64_318.75, "Manual", "JE-2611", "gl.accountant"],
        [date(2025, 12, 30), "4000", "Product Sales", "Invoice 3702 - Example Hardware Stores", 58_250.40, "Automated", "SI-3702", "sales.clerk"],
        [date(2025, 6, 30), "4200", "Maintenance Contract Revenue", "Annual maintenance - Mock Industrial Supply", 30_000.00, "Automated", "SI-3711", "sales.clerk"],
        [date(2025, 3, 31), "4100", "Service Revenue", "Installation contract - Demo Marine Supply", 25_000.00, "Automated", "SI-3712", "sales.clerk"],
        [date(2025, 5, 20), "4000", "Product Sales", "Correction to invoice 3240", -4_318.22, "Manual", "JE-2388", "gl.accountant"],
        [date(2025, 8, 14), "4000", "Product Sales", "Invoice 3720 - Sample Garden Centers", 11_604.35, "Automated", "SI-3720", "sales.clerk"],
        [date(2025, 8, 14), "4000", "Product Sales", "Invoice 3720 - Sample Garden Centers", 11_604.35, "Automated", "SI-3720", "sales.clerk"],
        [date(2026, 1, 2), "4000", "Product Sales", "Invoice 3731 - Specimen Auto Parts", 9_412.90, "Automated", "SI-3731", "sales.clerk"],
        [date(2025, 7, 22), "4900", "Sales Returns", "Credit note - Invented Home Goods", -6_180.44, "Manual", "CN-0412", "gl.accountant"],
        [date(2025, 11, 6), "4900", "Sales Returns", "Credit note - Dummy Electrical Wholesale", -9_736.10, "Manual", "CN-0431", "gl.accountant"],
        [date(2025, 10, 10), "4000", "Product Sales", None, 2_315.67, "Manual", "JE-2702", "gl.accountant"],
    ]  # fmt: skip
    postings.sort(key=lambda p: (p[0], str(p[6])))
    return columns, [[*p[:4], _money(p[4]), *p[5:]] for p in postings]


# ─────────────────────────────────────────────────────────────────────
# Accounts receivable sub-ledger
# ─────────────────────────────────────────────────────────────────────


def ar_subledger() -> Table:
    """Open invoices at 31 December 2025. The total is 8,450.00 less than the control account."""
    rng = random.Random(27_007)
    columns = ["Customer ID", "Customer Name", "Invoice Number", "Invoice Date", "Due Date", "Outstanding Balance", "Credit Limit"]  # fmt: skip
    limits = [150_000, 120_000, 100_000, 120_000, 100_000, 110_000, 100_000, 90_000, 240_000, 125_000, 100_000, 100_000]
    rows: list[list[Any]] = []
    for i in range(118):
        c = rng.randrange(len(CUSTOMERS))
        age = rng.choices([-20, 5, 45, 75, 105, 190], [52, 22, 12, 6, 5, 3])[0] + rng.randrange(0, 14)
        due = YEAR_END - timedelta(days=age)
        amount = _amount(rng, 1_200, 24_000)
        rows.append([f"C-{101 + c}", CUSTOMERS[c], f"SI-{3400 + i}", due - timedelta(days=30), due, amount, limits[c]])
    rows.append(["C-103", CUSTOMERS[2], "CN-0440", date(2025, 10, 9), date(2025, 11, 8), -12_480.00, limits[2]])
    rows.append(["C-106", CUSTOMERS[5], "SI-3388", date(2025, 9, 2), date(2025, 10, 2), 71_300.25, limits[5]])
    target = _balances(0)["1200"] - 8_450.00
    rest = round(target - sum(r[5] for r in rows), 2)
    rows.append(["C-109", CUSTOMERS[8], "SI-3391", date(2025, 12, 5), date(2026, 1, 4), rest, limits[8]])
    return columns, [[*r[:5], _money(r[5]), _money(r[6])] for r in rows]


# ─────────────────────────────────────────────────────────────────────
# Fixed assets
# ─────────────────────────────────────────────────────────────────────

_ASSET_KINDS = [  # category, item, low, high, life in years
    ("Machinery", "Packaging machine", 28_000, 96_000, 10),
    ("Machinery", "Metal press", 34_000, 110_000, 12),
    ("Machinery", "Conveyor section", 9_000, 31_000, 10),
    ("Computer Equipment", "Server", 6_500, 18_000, 5),
    ("Computer Equipment", "Laptop set", 4_200, 12_500, 3),
    ("Furniture and Fixtures", "Office furniture", 2_100, 14_000, 7),
    ("Vehicles", "Delivery vehicle", 31_000, 54_000, 5),
    ("Leasehold Improvements", "Site fit-out", 18_000, 82_000, 15),
]


def fixed_assets() -> Table:
    """The fixed asset register at 31 December 2025: straight-line, planted exceptions."""
    rng = random.Random(27_008)
    columns = [
        "Asset ID", "Description", "Asset Category", "Location", "Acquisition Date", "Original Cost", "Useful Life",
        "Depreciation Method", "Residual Value", "Accumulated Depreciation", "Net Book Value",
    ]  # fmt: skip
    sites = ["Main Plant", "Warehouse", "Head Office"]
    rows: list[list[Any]] = []

    def add(
        kind: str, item: str, bought: date, cost: float, life: Any, residual: float, accumulated: float | None = None
    ) -> None:
        number = len(rows) + 1
        if accumulated is None:
            years = min((YEAR_END - bought).days / 365.25, life)
            accumulated = round((cost - residual) / life * years, 2)
        rows.append([f"FA-{number:04d}", f"{item} {number}", kind, sites[number % 3], bought, _money(cost), life,
                     "Straight-Line", _money(residual), _money(accumulated), _money(cost - accumulated)])  # fmt: skip

    for _ in range(64):
        kind, item, low, high, life = rng.choice(_ASSET_KINDS)
        # half the assets are inside their life; the oldest are fully depreciated and still in use
        bought = date(rng.randrange(2015, 2026), rng.randrange(1, 13), rng.randrange(1, 28))
        cost = _amount(rng, low, high)
        add(kind, item, bought, cost, life, round(cost * 0.05, 2))
    add("Machinery", "Laser cutter", date(2024, 3, 11), 412_600.00, 10, 20_000.00)
    add("Vehicles", "Fork-lift truck", date(2018, 5, 2), 38_400.00, 5, 0.00, 44_160.00)  # over-depreciated
    add("Computer Equipment", "Network cabinet", date(2022, 9, 6), 11_250.00, 5, 500.00, 1_180.00)  # under-charged
    add("Machinery", "Shrink wrapper", date(2023, 4, 18), 46_750.00, 10, 16_800.00)  # high residual value
    add("Leasehold Improvements", "Loading dock", date(2021, 7, 1), 58_300.00, 60, 0.00)  # 60-year life
    copy = list(rows[10])
    copy[0] = f"FA-{len(rows) + 1:04d}"  # one asset entered under two numbers
    rows.append(copy)
    rows[33][4] = None  # no acquisition date
    return columns, rows


# ─────────────────────────────────────────────────────────────────────
# Inventory
# ─────────────────────────────────────────────────────────────────────

_ITEM_KINDS = [
    ("Raw Materials", "Steel sheet", 14, 62),
    ("Raw Materials", "Fastener pack", 2, 11),
    ("Components", "Control board", 21, 88),
    ("Components", "Motor", 34, 142),
    ("Finished Goods", "Hand tool", 9, 47),
    ("Finished Goods", "Workbench", 71, 205),
    ("Packaging", "Carton", 1, 4),
]


def inventory() -> Table:
    """The inventory listing at 31 December 2025, with planted exceptions."""
    rng = random.Random(27_009)
    columns = [
        "Item ID", "Description", "Item Category", "Location", "Quantity", "Unit Cost", "Extended Value",
        "Selling Price", "Last Movement Date",
    ]  # fmt: skip
    rows: list[list[Any]] = []
    for i in range(170):
        kind, item, low, high = rng.choice(_ITEM_KINDS)
        quantity, cost = rng.randrange(20, 420), round(rng.uniform(low, high), 2)
        moved = YEAR_END - timedelta(days=rng.choices([20, 80, 200, 300], [60, 30, 6, 4])[0] + rng.randrange(20))
        price = _money(cost * rng.uniform(1.25, 1.9)) if kind == "Finished Goods" else None
        rows.append([f"SKU-{4001 + i}", f"{item} {4001 + i}", kind, rng.choice(["Main Plant", "Warehouse"]), quantity,
                     _money(cost), _money(quantity * cost), price, moved])  # fmt: skip

    def change(row: int, **fields: Any) -> None:
        for name, value in fields.items():
            rows[row][{"quantity": 4, "cost": 5, "value": 6, "price": 7, "moved": 8}[name]] = value

    change(12, quantity=-36, value=_money(-36 * float(rows[12][5])))  # negative quantity on hand
    change(47, value=_money(float(rows[47][6]) + 14_250))  # value does not follow from quantity and cost
    change(83, quantity=180, cost="0.00", value="0.00")  # held at no cost
    change(101, quantity=60, cost="1184.50", value="71070.00")  # unit cost far from the rest
    change(126, moved=date(2024, 6, 14))
    change(139, moved=date(2024, 8, 30))
    finished = [r for r in rows if r[2] == "Finished Goods"]
    for r in (finished[3], finished[17]):
        r[7] = _money(float(r[5]) * 0.82)  # selling price below cost
    copy = list(rows[60])
    copy[0] = "SKU-4171"
    rows.append(copy)
    return columns, rows


# ─────────────────────────────────────────────────────────────────────
# Bank reconciliation (December 2025)
# ─────────────────────────────────────────────────────────────────────


def bank_and_ledger() -> tuple[Table, Table]:
    """The December bank statement and the cash ledger for the same account."""
    rng = random.Random(27_010)
    bank: list[list[Any]] = []
    ledger: list[list[Any]] = []
    for i in range(96):
        day = _weekday(rng, date(YEAR, 12, 1), date(YEAR, 12, 30))
        receipt = rng.random() < 0.45
        amount = _amount(rng, 240, 13_500) * (1 if receipt else -1)
        text = f"Receipt - {rng.choice(CUSTOMERS)}" if receipt else f"Payment - {rng.choice(_VENDORS)[0]}"
        ref = f"D{6200 + i}"
        bank.append([day, text, ref, _money(amount)])
        ledger.append([day, text, ref, _money(amount)])
    bank += [
        [date(2025, 12, 31), "Monthly service charge", None, "-164.50"],
        [date(2025, 12, 31), "Interest earned", None, "212.36"],
        [date(2025, 12, 17), "Returned item NSF - Test Pattern Printing", None, "-2870.45"],
        [date(2025, 12, 12), "Transfer to money market account", "T-118", "-25000.00"],
        [date(2025, 12, 12), "Transfer from money market account", "T-119", "25000.00"],
    ]
    ledger += [
        [date(2025, 12, 31), "Deposit - Example Hardware Stores", "D6310", "18425.60"],
        [date(2025, 12, 31), "Deposit - Pretend Plumbing Trade", "D6311", "3916.24"],
        [date(2025, 12, 30), "Check 10588 - Invented Machine Repair", "10588", "-4862.18"],
        [date(2025, 12, 29), "Check 10587 - Imaginary Legal Group", "10587", "-14210.00"],
        [date(2025, 12, 22), "Check 10581 - Example Paper Supply Ltd", "10581", "-618.33"],
        [date(2025, 9, 16), "Check 10502 - Pretend Cleaning Services", "10502", "-1385.00"],
        [date(2025, 7, 21), "Check 10466 - Sample Freight Lines", "10466", "-2240.75"],
    ]
    columns = ["Date", "Description", "Reference", "Amount"]
    return (columns, sorted(bank, key=lambda r: (r[0], r[1]))), (columns, sorted(ledger, key=lambda r: (r[0], r[1])))


# ─────────────────────────────────────────────────────────────────────
# Three-way match
# ─────────────────────────────────────────────────────────────────────


def purchase_documents() -> tuple[Table, Table, Table]:
    """Purchase orders, invoices and receipts for the fourth quarter of 2025."""
    rng = random.Random(27_011)
    orders: list[list[Any]] = []
    invoices: list[list[Any]] = []
    receipts: list[list[Any]] = []
    goods = [v for v in _VENDORS if v[1] in {"1310", "6510", "5200"}]
    for i in range(140):
        vendor, _, _, _, text = rng.choice(goods)
        ordered = _weekday(rng, date(YEAR, 10, 1), date(YEAR, 12, 5))
        due = ordered + timedelta(days=14)
        quantity, price = rng.randrange(10, 240), round(rng.uniform(4, 120), 2)
        po = f"PO-{32_100 + i}"
        orders.append([po, vendor, text, quantity, _money(price), _money(quantity * price), ordered, due,
                       "purchasing.lead", "Operations"])  # fmt: skip
        billed_quantity, billed_price, received = quantity, price, quantity
        arrived = due + timedelta(days=rng.randrange(-3, 6))
        if i in (18, 77, 121):
            billed_price = round(price * (1.14 if i != 121 else 1.31), 2)  # billed above the order price
        if i in (33, 98):
            received = quantity - max(4, quantity // 8)  # short delivery, billed in full
        if i == 64:
            billed_quantity = quantity + 24
        if i == 109:
            arrived = due + timedelta(days=41)
        if i not in (5, 52, 88, 131):  # not yet billed
            invoices.append([f"INV-{91_000 + i}", po, vendor, text, billed_quantity, _money(billed_price),
                             _money(billed_quantity * billed_price), arrived + timedelta(days=2), arrived + timedelta(days=32)])  # fmt: skip
        if i not in (5, 41, 88):  # not yet received
            receipts.append([f"GRN-{7_400 + i}", po, None, vendor, text, received, arrived, "stock.clerk", "Good"])
    invoices.append(["INV-91902", None, "Invented Machine Repair", "Emergency repair", 1, "6480.00", "6480.00", date(2025, 11, 19), date(2025, 12, 19)])  # fmt: skip
    invoices.append(["INV-91903", "PO-39999", "Dummy Component Traders", "Electronic components", 60, "38.20", "2292.00", date(2025, 12, 2), date(2026, 1, 1)])  # fmt: skip
    po_columns = ["PO Number", "Vendor", "Description", "Quantity", "Unit Price", "Total Amount", "Order Date",
                  "Expected Delivery", "Approved By", "Department"]  # fmt: skip
    invoice_columns = ["Invoice Number", "PO Reference", "Vendor", "Description", "Quantity", "Unit Price",
                       "Total Amount", "Invoice Date", "Due Date"]  # fmt: skip
    receipt_columns = ["Receipt Number", "PO Reference", "Invoice Number", "Vendor", "Description",
                       "Quantity Received", "Receipt Date", "Received By", "Condition"]  # fmt: skip
    return (po_columns, orders), (invoice_columns, invoices), (receipt_columns, receipts)


# ─────────────────────────────────────────────────────────────────────
# Sampling
# ─────────────────────────────────────────────────────────────────────


def sampling_population() -> Table:
    """The open invoices of the AR sub-ledger, as the population for a confirmation sample."""
    _, rows = ar_subledger()
    return ["Item ID", "Description", "Recorded Amount"], [[r[2], r[1], r[5]] for r in rows]


def sampling_results(selected: list[dict[str, Any]]) -> Table:
    """The audited amounts for the selected items: three differ from the books."""
    audited = {2: 0.94, 9: 0.72, 17: 0.985}  # position in the selection -> audited share of the recorded amount
    rows = []
    for i, item in enumerate(selected):
        recorded = float(item["recorded_amount"])
        rows.append([item["item_id"], _money(recorded), _money(recorded * audited.get(i, 1))])
    return ["Item ID", "Recorded Amount", "Audited Amount"], rows


# ─────────────────────────────────────────────────────────────────────
# Multi-currency trial balance
# ─────────────────────────────────────────────────────────────────────


def currency_trial_balance() -> Table:
    """Balances the example company holds in five currencies; one (SEK) has no rate."""
    rows: list[list[Any]] = [
        ["1000", "Cash - Operating Account", "USD", 1_327_272.48],
        ["1030", "Cash - Euro Account", "EUR", 184_520.35],
        ["1040", "Cash - Sterling Account", "GBP", 61_208.90],
        ["1200", "Accounts Receivable - Trade", "USD", 918_442.75],
        ["1210", "Accounts Receivable - Euro Customers", "EUR", 246_318.40],
        ["1220", "Accounts Receivable - UK Customers", "GBP", 88_745.12],
        ["1230", "Accounts Receivable - Canadian Customers", "CAD", 132_660.00],
        ["1240", "Accounts Receivable - Swedish Customers", "SEK", 415_900.00],
        ["1300", "Inventory - Finished Goods", "USD", 402_775.61],
        ["2000", "Accounts Payable - Trade", "USD", -512_866.39],
        ["2010", "Accounts Payable - Euro Vendors", "EUR", -97_415.66],
        ["2020", "Accounts Payable - UK Vendors", "GBP", -40_118.75],
        ["2030", "Accounts Payable - Canadian Vendors", "CAD", -58_204.30],
        ["2700", "Long-Term Debt - Term Loan", "USD", -960_000.00],
        ["3000", "Common Stock", "USD", -250_000.00],
    ]
    return ["Account Number", "Account Name", "Currency", "Amount"], [[*r[:3], _money(r[3])] for r in rows]


def currency_rates() -> Table:
    """Invented closing rates to US dollars."""
    day = YEAR_END.isoformat()
    return ["effective_date", "from_currency", "to_currency", "rate"], [
        [day, "EUR", "USD", "1.0850"],
        [day, "GBP", "USD", "1.2640"],
        [day, "CAD", "USD", "0.7315"],
    ]
