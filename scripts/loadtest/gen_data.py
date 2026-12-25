#!/usr/bin/env python3
"""Synthetic input files for the 2 GB container load test (pre-launch order 19).

Every file is generated at run time from a fixed seed. Nothing here reads a real
client file, and no generated file belongs in the repository: the harness writes
them under its work directory (outside the repo by default).

Headers are the tool's own input-template headers (``backend/shared/input_templates.py``),
so the tools' column detectors map every column without a manual mapping.

Usage (standalone, for inspection)::

    python scripts/loadtest/gen_data.py --tool je --rows 1000 --out /tmp/lt
"""

from __future__ import annotations

import argparse
import csv
import io
import math
import random
from collections.abc import Callable, Iterable
from datetime import date, timedelta
from pathlib import Path

MiB = 1024 * 1024
UPLOAD_LIMIT_BYTES = 100 * MiB  # shared/upload_pipeline.py MAX_FILE_SIZE_BYTES
REQUEST_LIMIT_BYTES = 110 * MiB  # security_middleware.MAX_REQUEST_BODY_BYTES
PAD_MARGIN = 64 * 1024  # stay this far under a byte limit

YEAR = 2026
START = date(YEAR, 1, 1)

WORDS = [
    "alpha",
    "bravo",
    "cedar",
    "delta",
    "ember",
    "falcon",
    "granite",
    "harbor",
    "iris",
    "juniper",
    "kestrel",
    "lumen",
    "maple",
    "nova",
    "onyx",
    "pioneer",
    "quartz",
    "raven",
    "summit",
    "timber",
    "umber",
    "vector",
    "willow",
    "xenon",
    "yarrow",
    "zephyr",
    "atlas",
    "beacon",
    "cobalt",
    "drift",
    "echo",
    "forge",
    "glacier",
    "haven",
    "ironwood",
    "jasper",
    "keystone",
    "lantern",
    "meridian",
    "northwind",
    "orchard",
    "prairie",
    "quill",
    "ridge",
    "sterling",
    "tundra",
    "unity",
    "vista",
    "westbrook",
]
SUFFIXES = ("LLC", "Inc", "Co", "Group", "Partners", "Supply", "Services", "Holdings")
FIRST = [
    "James",
    "Mary",
    "Robert",
    "Patricia",
    "John",
    "Jennifer",
    "Michael",
    "Linda",
    "David",
    "Elizabeth",
    "William",
    "Barbara",
    "Richard",
    "Susan",
    "Joseph",
    "Jessica",
    "Thomas",
    "Sarah",
    "Charles",
    "Karen",
    "Daniel",
    "Lisa",
    "Matthew",
    "Nancy",
    "Anthony",
    "Betty",
    "Mark",
    "Sandra",
    "Donald",
    "Ashley",
    "Steven",
    "Kimberly",
    "Paul",
    "Emily",
    "Andrew",
    "Donna",
    "Joshua",
    "Michelle",
]
LAST = [
    "Smith",
    "Johnson",
    "Williams",
    "Brown",
    "Jones",
    "Garcia",
    "Miller",
    "Davis",
    "Rodriguez",
    "Martinez",
    "Hernandez",
    "Lopez",
    "Gonzalez",
    "Wilson",
    "Anderson",
    "Thomas",
    "Taylor",
    "Moore",
    "Jackson",
    "Martin",
    "Lee",
    "Perez",
    "Thompson",
    "White",
    "Harris",
    "Sanchez",
    "Clark",
    "Ramirez",
    "Lewis",
    "Robinson",
    "Walker",
    "Young",
    "Allen",
    "King",
    "Wright",
    "Scott",
    "Torres",
    "Nguyen",
    "Hill",
]
STREETS = (
    "Main St",
    "Oak Ave",
    "Pine Rd",
    "Maple Dr",
    "Cedar Ln",
    "Elm St",
    "Lake Blvd",
    "Hill Ct",
)
CITIES = (
    ("Springfield", "IL"),
    ("Riverton", "WY"),
    ("Fairview", "TX"),
    ("Greenville", "SC"),
    ("Madison", "WI"),
)
DEPARTMENTS = (
    "Finance",
    "Operations",
    "Sales",
    "Engineering",
    "Warehouse",
    "Administration",
    "Marketing",
)
PREPARERS = tuple(f"user{i:02d}" for i in range(1, 21))

JE_ACCOUNTS = (
    ("1000", "Cash - Operating"),
    ("1010", "Cash - Payroll"),
    ("1100", "Accounts Receivable"),
    ("1200", "Inventory"),
    ("1300", "Prepaid Expenses"),
    ("1500", "Equipment"),
    ("1510", "Accumulated Depreciation"),
    ("2000", "Accounts Payable"),
    ("2100", "Accrued Liabilities"),
    ("2200", "Payroll Liabilities"),
    ("2500", "Notes Payable"),
    ("3000", "Common Stock"),
    ("3100", "Retained Earnings"),
    ("4000", "Revenue - Product"),
    ("4100", "Revenue - Services"),
    ("5000", "Cost of Goods Sold"),
    ("6000", "Salaries Expense"),
    ("6100", "Rent Expense"),
    ("6200", "Utilities Expense"),
    ("6300", "Office Supplies Expense"),
    ("6400", "Travel Expense"),
    ("6500", "Depreciation Expense"),
    ("6600", "Insurance Expense"),
    ("6700", "Professional Fees"),
    ("7000", "Interest Expense"),
)

_A = dict(JE_ACCOUNTS)
JE_PAIRS = tuple(
    ((d, _A[d]), (c, _A[c]))
    for d, c in (
        ("1000", "4000"),
        ("1100", "4000"),
        ("1100", "4100"),
        ("1000", "1100"),
        ("6300", "2000"),
        ("6700", "2000"),
        ("2000", "1000"),
        ("6000", "1010"),
        ("2200", "1010"),
        ("6500", "1510"),
        ("5000", "1200"),
        ("1200", "2000"),
        ("1300", "1000"),
        ("6100", "1000"),
        ("6200", "2000"),
        ("6400", "2000"),
        ("6600", "1300"),
        ("7000", "1000"),
        ("2500", "1000"),
        ("6000", "2100"),
    )
)

TB_KINDS = (
    ("Cash", "Asset", "D"),
    ("Accounts Receivable", "Asset", "D"),
    ("Inventory", "Asset", "D"),
    ("Prepaid Expenses", "Asset", "D"),
    ("Equipment", "Asset", "D"),
    ("Accounts Payable", "Liability", "C"),
    ("Accrued Liabilities", "Liability", "C"),
    ("Notes Payable", "Liability", "C"),
    ("Common Stock", "Equity", "C"),
    ("Revenue", "Revenue", "C"),
    ("Cost of Goods Sold", "Expense", "D"),
    ("Salaries Expense", "Expense", "D"),
    ("Rent Expense", "Expense", "D"),
    ("Utilities Expense", "Expense", "D"),
    ("Travel Expense", "Expense", "D"),
)


def _money(cents: int) -> str:
    sign = "-" if cents < 0 else ""
    cents = abs(cents)
    return f"{sign}{cents // 100}.{cents % 100:02d}"


def _amount(rng: random.Random, low: int = 1_000, high: int = 5_000_000) -> int:
    """Cents, log-uniform between ``low`` and ``high`` (Benford-like first digits); 1 in 50 round."""
    value = int(math.exp(rng.uniform(math.log(low), math.log(high))))
    if rng.random() < 0.02:
        value = (value // 100_000) * 100_000 or 100_000
    return value


def _day(rng: random.Random) -> date:
    """A day in the year; a weekend day moves to the Friday before 98% of the time."""
    d = START + timedelta(days=rng.randrange(365))
    if d.weekday() >= 5 and rng.random() < 0.98:
        d -= timedelta(days=d.weekday() - 4)
    return d


def _bizday(d: date) -> date:
    """``d``, or the Monday after when it falls on a weekend."""
    return d + timedelta(days=(7 - d.weekday()) % 7) if d.weekday() >= 5 else d


SYLLABLES = [
    "ka",
    "lo",
    "mi",
    "ren",
    "dor",
    "vax",
    "sel",
    "tor",
    "bri",
    "qua",
    "nel",
    "fen",
    "gar",
    "hol",
    "jun",
    "pra",
    "sto",
    "vel",
    "wyn",
    "zor",
    "ab",
    "cor",
    "dun",
    "el",
    "fal",
    "gim",
    "hap",
    "ist",
    "jor",
    "kel",
    "lun",
    "mor",
    "nor",
    "ost",
    "pel",
    "rud",
    "sim",
    "tav",
    "ung",
    "vor",
]


def _word(rng: random.Random) -> str:
    return "".join(rng.choice(SYLLABLES) for _ in range(rng.choice((2, 3, 3)))).title()


def _vendor_names(rng: random.Random, count: int) -> list[str]:
    """``count`` distinct, mutually dissimilar vendor names (made-up words, so no real business)."""
    names: list[str] = []
    seen: set[str] = set()
    while len(names) < count:
        name = f"{_word(rng)} {_word(rng)} {rng.choice(SUFFIXES)}"
        if name not in seen:
            seen.add(name)
            names.append(name)
    return names


def _person(rng: random.Random) -> str:
    return f"{rng.choice(FIRST)} {_word(rng)}"


def _address(rng: random.Random) -> str:
    city, state = rng.choice(CITIES)
    return f"{rng.randint(10, 9999)} {rng.choice(STREETS)}, {city}, {state} {rng.randint(10000, 99999)}"


# ---------------------------------------------------------------------------
# Row builders. Each returns (headers, rows, pad_column_index).
# ---------------------------------------------------------------------------

Rows = tuple[list[str], list[list[str]], int]


def je_rows(rows: int, seed: int) -> Rows:
    rng = random.Random(seed)
    headers = ["Entry ID", "Entry Date", "Posting Date", "Account", "Description", "Debit", "Credit",
               "Reference", "Posted By", "Source"]  # fmt: skip
    out: list[list[str]] = []
    entries = max(1, rows // 2)
    for e in range(entries):
        d = _day(rng)
        posted = _bizday(d + timedelta(days=rng.choice((0, 0, 0, 1, 2))))
        amount = _money(_amount(rng, 1_000, 10_000_000))
        dr, cr = (
            rng.sample(JE_ACCOUNTS, 2) if rng.random() < 0.005 else rng.choice(JE_PAIRS)
        )
        eid = f"JE-{seed}-{e:07d}"
        who = rng.choice(PREPARERS)
        src = "Manual" if rng.random() < 0.2 else "Automated"
        ref = f"REF{e:07d}"
        desc = f"Journal {e} {rng.choice(WORDS)}"
        out.append(
            [
                eid,
                d.isoformat(),
                posted.isoformat(),
                f"{dr[0]} {dr[1]}",
                desc,
                amount,
                "0.00",
                ref,
                who,
                src,
            ]
        )
        out.append(
            [
                eid,
                d.isoformat(),
                posted.isoformat(),
                f"{cr[0]} {cr[1]}",
                desc,
                "0.00",
                amount,
                ref,
                who,
                src,
            ]
        )
    return headers, out[:rows] if rows % 2 == 0 else out, 4


def ap_rows(rows: int, seed: int, vendors: int = 1_000) -> Rows:
    rng = random.Random(seed)
    headers = ["Invoice Number", "Invoice Date", "Payment Date", "Vendor ID", "Vendor Name", "Payment Amount",
               "Check Number", "PO Number", "GL Account", "Description", "Payment Method"]  # fmt: skip
    names = _vendor_names(rng, min(vendors, max(1, rows)))
    methods = ("Check", "ACH", "Wire", "Credit Card")
    out = []
    for i in range(rows):
        v = rng.randrange(len(names))
        inv = _day(rng)
        paid = _bizday(inv + timedelta(days=rng.randint(5, 60)))
        gl = rng.choice(JE_ACCOUNTS[13:])
        out.append([
            f"INV-{seed}-{i:07d}", inv.isoformat(), paid.isoformat(), f"V{v:05d}", names[v],
            _money(_amount(rng, 1_000, 1_000_000)), str(100000 + i), f"PO-{seed}-{i:07d}",
            gl[0], f"Payment {i} {rng.choice(WORDS)}", rng.choice(methods),
        ])  # fmt: skip
    return headers, out, 9


def payroll_rows(rows: int, seed: int, employees: int = 1_000) -> Rows:
    rng = random.Random(seed)
    headers = ["Employee ID", "Employee Name", "Department", "Pay Date", "Gross Pay", "Net Pay", "Deductions",
               "Check Number", "Pay Type", "Hours", "Pay Rate", "Hire Date", "Termination Date", "Bank Account",
               "Address", "Tax ID"]  # fmt: skip
    n_emp = min(employees, max(1, rows))
    staff = []
    for e in range(n_emp):
        rate = rng.randint(1800, 9500)  # cents per hour
        staff.append((
            f"E{e:05d}", _person(rng), rng.choice(DEPARTMENTS), rate,
            (START - timedelta(days=rng.randint(30, 4000))).isoformat(),
            f"{rng.randint(10**9, 10**10 - 1)}", _address(rng),
            f"9{rng.randint(10, 99)}-{rng.randint(70, 88)}-{rng.randint(1000, 9999)}",
        ))  # fmt: skip
    periods = max(1, -(-rows // n_emp))
    out = []
    check = 500000
    for p in range(periods):
        pay_date = _bizday(START + timedelta(days=(p * 14) % 365))
        for emp in staff:
            if len(out) >= rows:
                break
            hours = rng.choice((80, 80, 80, 72, 88))
            gross = emp[3] * hours
            deductions = gross * rng.randint(18, 32) // 100
            check += 1
            out.append([
                emp[0], emp[1], emp[2], pay_date.isoformat(), _money(gross), _money(gross - deductions),
                _money(deductions), str(check), "Regular", str(hours), _money(emp[3]), emp[4], "", emp[5],
                emp[6], emp[7],
            ])  # fmt: skip
    return headers, out, 14


def twm_rows(rows: int, seed: int, unmatched: bool = False) -> tuple[Rows, Rows, Rows]:
    """PO, invoice and receipt files of ``rows`` documents each (about 95% clean three-way matches)."""
    rng = random.Random(seed)
    vendors = _vendor_names(rng, min(1_000, max(1, rows)))
    po_h = ["PO Number", "Vendor", "Description", "Quantity", "Unit Price", "Total Amount", "Order Date",
            "Expected Delivery", "Approved By", "Department"]  # fmt: skip
    inv_h = ["Invoice Number", "PO Reference", "Vendor", "Description", "Quantity", "Unit Price", "Total Amount",
             "Invoice Date", "Due Date"]  # fmt: skip
    rc_h = ["Receipt Number", "PO Reference", "Invoice Number", "Vendor", "Description", "Quantity Received",
            "Receipt Date", "Received By", "Condition"]  # fmt: skip
    po, inv, rc = [], [], []
    for i in range(rows):
        vendor = rng.choice(vendors)
        qty = rng.randint(1, 500)
        price = rng.randint(100, 250_000)
        od = _day(rng)
        desc = f"Item {rng.choice(WORDS)} {i % 997}"
        pon = f"PO-{seed}-{i:07d}"
        po.append([pon, vendor, desc, str(qty), _money(price), _money(qty * price), od.isoformat(),
                   (od + timedelta(days=14)).isoformat(), rng.choice(PREPARERS), rng.choice(DEPARTMENTS)])  # fmt: skip
        inv_qty, inv_price = qty, price
        r = rng.random()
        if r < 0.02:
            inv_price = price + rng.randint(1, max(1, price // 10))
        elif r < 0.04:
            inv_qty = qty + 1
        inv_ref = f"PX-{seed}-{i:07d}" if unmatched else pon
        rc_ref = f"PR-{seed}-{i:07d}" if unmatched else pon
        invn = f"INV-{seed}-{i:07d}"
        idate = od + timedelta(days=rng.randint(10, 30))
        inv.append([invn, inv_ref, vendor, desc, str(inv_qty), _money(inv_price), _money(inv_qty * inv_price),
                    idate.isoformat(), (idate + timedelta(days=30)).isoformat()])  # fmt: skip
        rc.append([f"RC-{seed}-{i:07d}", rc_ref, invn if not unmatched else f"IX-{seed}-{i:07d}", vendor, desc,
                   str(qty if rng.random() > 0.01 else qty - 1), (od + timedelta(days=rng.randint(7, 21))).isoformat(),
                   rng.choice(PREPARERS), "Good"])  # fmt: skip
    return (po_h, po, 2), (inv_h, inv, 3), (rc_h, rc, 4)


def bank_rows(rows: int, seed: int) -> tuple[Rows, Rows]:
    """Bank and ledger files of ``rows`` lines each (about 90% match; the rest outstanding either side)."""
    rng = random.Random(seed)
    bank_h = ["Date", "Description", "Reference", "Amount", "Balance"]
    led_h = ["Date", "Description", "Reference", "Amount"]
    bank, led = [], []
    balance = 50_000_000
    for i in range(rows):
        d = _day(rng)
        cents = _amount(rng, 1_000, 1_000_000) * (1 if rng.random() < 0.45 else -1)
        ref = f"T{seed}-{i:07d}"
        r = rng.random()
        balance += cents
        bank.append(
            [
                d.isoformat(),
                f"Bank txn {i} {rng.choice(WORDS)}",
                ref,
                _money(cents),
                _money(balance),
            ]
        )
        if r < 0.90:
            ld = (
                d
                if rng.random() < 0.85
                else _bizday(d - timedelta(days=rng.choice((1, 2, 3))))
            )
            led.append(
                [ld.isoformat(), f"GL txn {i} {rng.choice(WORDS)}", ref, _money(cents)]
            )
        else:
            other = _amount(rng, 1_000, 1_000_000) * (1 if rng.random() < 0.5 else -1)
            led.append(
                [
                    d.isoformat(),
                    f"GL only {i} {rng.choice(WORDS)}",
                    f"G{seed}-{i:07d}",
                    _money(other),
                ]
            )
    return (bank_h, bank, 1), (led_h, led, 1)


def tb_rows(rows: int, seed: int) -> Rows:
    rng = random.Random(seed)
    headers = ["Account Number", "Account Name", "Account Type", "Debit", "Credit"]
    out = []
    net = 0
    for i in range(rows - 1):
        name, kind, side = TB_KINDS[i % len(TB_KINDS)]
        cents = _amount(rng, 10_000, 100_000_000)
        if side == "D":
            out.append(
                [str(100000 + i), f"{name} {i:07d}", kind, _money(cents), "0.00"]
            )
            net += cents
        else:
            out.append(
                [str(100000 + i), f"{name} {i:07d}", kind, "0.00", _money(cents)]
            )
            net -= cents
    if net >= 0:
        out.append(
            [str(100000 + rows), "Retained Earnings", "Equity", "0.00", _money(net)]
        )
    else:
        out.append(
            [str(100000 + rows), "Retained Earnings", "Equity", _money(-net), "0.00"]
        )
    return headers, out, 1


def revenue_rows(rows: int, seed: int) -> Rows:
    """Revenue postings: mostly automated sales, a few manual entries and returns."""
    rng = random.Random(seed)
    headers = ["Entry Date", "Account Number", "Account Name", "Description", "Amount", "Entry Type", "Reference",
               "Posted By"]  # fmt: skip
    accounts = (
        ("4000", "Product Sales"),
        ("4010", "Online Sales"),
        ("4100", "Service Revenue"),
        ("4200", "Subscription Revenue"),
    )
    customers = _vendor_names(rng, min(1_000, max(1, rows)))
    out = []
    for i in range(rows):
        cents = _amount(rng, 1_000, 5_000_000)
        returned = rng.random() < 0.02
        number, name = (
            ("4900", "Sales Returns") if returned else accounts[rng.randrange(4)]
        )
        manual = returned or rng.random() < 0.05
        out.append([
            _day(rng).isoformat(), number, name, f"Invoice {i} {rng.choice(customers)}",
            _money(-cents if returned else cents), "Manual" if manual else "Automated", f"SI-{seed}-{i:07d}",
            rng.choice(PREPARERS) if manual else "system",
        ])  # fmt: skip
    return headers, out, 3


def ar_rows(rows: int, seed: int) -> Rows:
    """AR sub-ledger: open invoices of up to 1,000 customers, most not yet due or recently due."""
    rng = random.Random(seed)
    headers = ["Customer ID", "Customer Name", "Invoice Number", "Invoice Date", "Due Date", "Outstanding Balance",
               "Credit Limit"]  # fmt: skip
    names = _vendor_names(rng, min(1_000, max(1, rows)))
    limits = [
        rng.randint(50, 500) * 10_000_000 for _ in names
    ]  # cents: rarely breached
    out = []
    for i in range(rows):
        c = rng.randrange(len(names))
        invoiced = date(YEAR, 12, 31) - timedelta(days=int(rng.expovariate(1 / 45)))
        cents = _amount(rng, 1_000, 2_000_000)
        out.append([
            f"C{c:05d}", names[c], f"SI-{seed}-{i:07d}", invoiced.isoformat(),
            (invoiced + timedelta(days=30)).isoformat(), _money(-cents if rng.random() < 0.01 else cents),
            _money(limits[c]),
        ])  # fmt: skip
    return headers, out, 1


FA_CLASSES = (
    ("Vehicles", 5),
    ("Computer Equipment", 3),
    ("Furniture & Fixtures", 10),
    ("Machinery", 15),
    ("Buildings", 39),
)


def fa_rows(rows: int, seed: int) -> Rows:
    """Asset register: straight-line, accumulated depreciation recomputable to year end for 97%."""
    rng = random.Random(seed)
    headers = ["Asset ID", "Description", "Asset Category", "Location", "Acquisition Date", "Original Cost",
               "Useful Life", "Depreciation Method", "Residual Value", "Accumulated Depreciation",
               "Net Book Value"]  # fmt: skip
    out = []
    for i in range(rows):
        category, life = rng.choice(FA_CLASSES)
        cost = _amount(rng, 50_000, 20_000_000)
        residual = cost // 10
        acquired = date(YEAR, 12, 31) - timedelta(days=rng.randrange(30, 365 * 12))
        years = (date(YEAR, 12, 31) - acquired).days / 365.25
        dep = min(cost - residual, int((cost - residual) * years / life))
        if rng.random() < 0.03:
            dep = dep * rng.randint(110, 150) // 100
        out.append([
            f"FA-{seed}-{i:07d}", f"{category} {_word(rng)} {i}", category, rng.choice(CITIES)[0],
            acquired.isoformat(), _money(cost), str(life), "Straight-Line", _money(residual), _money(dep),
            _money(cost - dep),
        ])  # fmt: skip
    return headers, out, 1


INV_CATEGORIES = (
    "Raw Materials",
    "Components",
    "Finished Goods",
    "Packaging",
    "Spares",
)


def inventory_rows(rows: int, seed: int) -> Rows:
    """Stock listing: value = quantity x cost for 98%, a few slow movers and prices under cost."""
    rng = random.Random(seed)
    headers = ["Item ID", "Description", "Item Category", "Location", "Quantity", "Unit Cost", "Extended Value",
               "Selling Price", "Last Movement Date"]  # fmt: skip
    out = []
    for i in range(rows):
        qty = rng.randint(1, 2_000)
        cost = _amount(rng, 100, 500_000)
        value = qty * cost
        if rng.random() < 0.02:
            value += rng.randint(100, 100_000)
        price = cost * rng.randint(120, 180) // 100
        if rng.random() < 0.03:
            price = cost * 9 // 10
        moved = date(YEAR, 12, 31) - timedelta(days=int(rng.expovariate(1 / 60)))
        out.append([
            f"SKU-{seed}-{i:07d}", f"{_word(rng)} {rng.choice(WORDS)} {i}", rng.choice(INV_CATEGORIES),
            rng.choice(CITIES)[0], str(qty), _money(cost), _money(value), _money(price), moved.isoformat(),
        ])  # fmt: skip
    return headers, out, 1


def sampling_rows(rows: int, seed: int) -> Rows:
    """A sampling population: one recorded amount per item."""
    rng = random.Random(seed)
    headers = ["Invoice Number", "Description", "Amount"]
    out = [
        [
            f"INV-{seed}-{i:07d}",
            f"Item {i} {rng.choice(WORDS)}",
            _money(_amount(rng, 1_000, 2_000_000)),
        ]
        for i in range(rows)
    ]
    return headers, out, 1


# ---------------------------------------------------------------------------
# Adverse shapes
# ---------------------------------------------------------------------------


def je_same_amount_same_day(seed: int, entries: int = 340) -> Rows:
    headers, _, pad = je_rows(2, seed)
    d = date(YEAR, 6, 30).isoformat()
    out = []
    for e in range(entries):
        eid = f"JE-S-{e:05d}"
        out.append(
            [
                eid,
                d,
                d,
                "6100 Rent Expense",
                f"Same {e}",
                "5000.00",
                "0.00",
                f"R{e}",
                "user01",
                "Manual",
            ]
        )
        out.append(
            [
                eid,
                d,
                d,
                "1000 Cash - Operating",
                f"Same {e}",
                "0.00",
                "5000.00",
                f"R{e}",
                "user01",
                "Manual",
            ]
        )
    return headers, out, pad


def je_compound(seed: int, lines: int = 1_000) -> Rows:
    rng = random.Random(seed)
    headers, _, pad = je_rows(2, seed)
    d = date(YEAR, 12, 31).isoformat()
    out = []
    total = 0
    for i in range(lines - 1):
        acct = rng.choice(JE_ACCOUNTS)
        cents = _amount(rng, 1_000, 500_000)
        total += cents
        out.append(["JE-COMPOUND-1", d, d, f"{acct[0]} {acct[1]}", f"Line {i}", _money(cents), "0.00", "C1", "user02",
                    "Manual"])  # fmt: skip
    out.append(
        [
            "JE-COMPOUND-1",
            d,
            d,
            "1000 Cash - Operating",
            "Offset",
            "0.00",
            _money(total),
            "C1",
            "user02",
            "Manual",
        ]
    )
    return headers, out, pad


def ap_equal_payments_one_vendor(seed: int, payments: int = 1_500) -> Rows:
    headers, _, pad = ap_rows(1, seed)
    out = []
    for i in range(payments):
        d = (START + timedelta(days=i % 365)).isoformat()
        out.append([f"INV-EQ-{i:05d}", d, d, "V00001", "Same Vendor LLC", "2500.00", str(200000 + i), f"PO-EQ-{i:05d}",
                    "6700", f"Equal payment {i}", "ACH"])  # fmt: skip
    return headers, out, pad


def ap_distinct_vendors(seed: int, vendors: int = 10_000) -> Rows:
    return ap_rows(vendors, seed, vendors=vendors)


def bank_alternating_transfers(seed: int, rows: int = 300) -> tuple[Rows, Rows]:
    bank_h = ["Date", "Description", "Reference", "Amount", "Balance"]
    led_h = ["Date", "Description", "Reference", "Amount"]
    d = date(YEAR, 3, 15).isoformat()
    bank, led = [], []
    balance = 1_000_000
    for i in range(rows):
        cents = 500_000 if i % 2 == 0 else -500_000
        balance += cents
        bank.append(
            [d, "Transfer between accounts", "", _money(cents), _money(balance)]
        )
        led.append([d, "Transfer between accounts", "", _money(cents)])
    return (bank_h, bank, 1), (led_h, led, 1)


def bank_unmatched(seed: int, rows: int = 3_000) -> tuple[Rows, Rows]:
    rng = random.Random(seed)
    bank_h = ["Date", "Description", "Reference", "Amount", "Balance"]
    led_h = ["Date", "Description", "Reference", "Amount"]
    bank, led = [], []
    balance = 0
    for i in range(rows):
        d = _day(rng).isoformat()
        cents = rng.randint(1_001, 999_999) * 2 + 1  # odd cents: bank side
        balance += cents
        bank.append([d, f"Bank only {i}", f"B{i}", _money(cents), _money(balance)])
        led.append(
            [d, f"Ledger only {i}", f"L{i}", _money(rng.randint(1_001, 999_999) * 2)]
        )  # even cents
    return (bank_h, bank, 1), (led_h, led, 1)


# ---------------------------------------------------------------------------
# Writing
# ---------------------------------------------------------------------------


def _csv_bytes(headers: list[str], rows: Iterable[list[str]]) -> bytes:
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(headers)
    w.writerows(rows)
    return buf.getvalue().encode("utf-8")


def write_csv(path: Path, data: Rows, pad_to: int | None = None) -> dict[str, int]:
    """Write ``data``; with ``pad_to``, lengthen its text column so the file is just under ``pad_to`` bytes."""
    headers, rows, pad_col = data
    body = _csv_bytes(headers, rows)
    if pad_to is not None and len(body) < pad_to - PAD_MARGIN and rows:
        # Random words per row: the same filler on every row would make every padded value
        # alike, which turns the padded file into a duplicate-value adverse shape (it did for
        # payroll addresses). Words are drawn from a fixed pool with a fixed seed.
        extra = (pad_to - PAD_MARGIN - len(body)) // len(rows)
        rng = random.Random(len(rows))
        pool = [" " + _word(rng).lower() for _ in range(4096)]
        for r in rows:
            parts, n = [], 0
            while n < extra:
                w = pool[rng.randrange(4096)]
                parts.append(w)
                n += len(w)
            r[pad_col] = (r[pad_col] + "".join(parts))[: len(r[pad_col]) + extra]
        body = _csv_bytes(headers, rows)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(body)
    return {"rows": len(rows), "bytes": len(body)}


SINGLE: dict[str, Callable[[int, int], Rows]] = {
    "je": je_rows,
    "ap": ap_rows,
    "payroll": payroll_rows,
    "tb": tb_rows,
    "revenue": revenue_rows,
    "fa": fa_rows,
    "inventory": inventory_rows,
    "sampling": sampling_rows,
}


def form_fields(tool: str, rows: int) -> dict[str, str]:
    """Form values a tool's page sends beside its files (only the ones the analysis needs)."""
    if tool == "ar":
        return {"as_of_date": date(YEAR, 12, 31).isoformat()}
    if tool == "sampling":  # tolerable misstatement near 4% of the population's value
        return {
            "method": "mus",
            "confidence_level": "0.95",
            "tolerable_misstatement": str(rows * 100),
        }
    return {}


def generate(
    tool: str, rows: int, seed: int, out_dir: Path, padded: bool = False
) -> dict[str, Path]:
    """Files for one request of ``tool``; returns {form field: path}. Cached by name."""
    tag = f"{tool}-{rows}-s{seed}{'-pad' if padded else ''}"
    if tool in SINGLE:
        path = out_dir / f"{tag}.csv"
        if not path.exists():
            write_csv(
                path, SINGLE[tool](rows, seed), UPLOAD_LIMIT_BYTES if padded else None
            )
        return {"file": path}
    if tool == "bank":
        paths = {
            "bank_file": out_dir / f"{tag}-bank.csv",
            "ledger_file": out_dir / f"{tag}-ledger.csv",
        }
        if not all(p.exists() for p in paths.values()):
            b, led = bank_rows(rows, seed)
            write_csv(paths["ledger_file"], led)
            # Padded: the bank file is padded to the upload limit; the ledger stays as generated.
            write_csv(paths["bank_file"], b, UPLOAD_LIMIT_BYTES if padded else None)
        return paths
    if (
        tool == "ar"
    ):  # the row limit is per file: the trial balance has as many rows as the sub-ledger
        paths = {
            "tb_file": out_dir / f"{tag}-tb.csv",
            "subledger_file": out_dir / f"{tag}-subledger.csv",
        }
        if not all(p.exists() for p in paths.values()):
            write_csv(paths["tb_file"], tb_rows(rows, seed))
            write_csv(
                paths["subledger_file"],
                ar_rows(rows, seed),
                UPLOAD_LIMIT_BYTES if padded else None,
            )
        return paths
    if tool == "twm":
        paths = {
            "po_file": out_dir / f"{tag}-po.csv",
            "invoice_file": out_dir / f"{tag}-invoice.csv",
            "receipt_file": out_dir / f"{tag}-receipt.csv",
        }
        if not all(p.exists() for p in paths.values()):
            po, inv, rc = twm_rows(rows, seed)
            a = write_csv(paths["po_file"], po)
            c = write_csv(paths["receipt_file"], rc)
            # Padded: the invoice file grows until the whole request is just under the 110 MiB
            # body limit (three files cannot each reach 100 MiB in one request).
            target = min(
                UPLOAD_LIMIT_BYTES,
                REQUEST_LIMIT_BYTES - a["bytes"] - c["bytes"] - 2 * PAD_MARGIN,
            )
            write_csv(paths["invoice_file"], inv, target if padded else None)
        return paths
    raise ValueError(tool)


ADVERSE: dict[str, tuple[str, Callable[[int], object]]] = {
    "je-340-same-amount-same-date": ("je", je_same_amount_same_day),
    "je-compound-1000-lines": ("je", je_compound),
    "ap-1500-equal-payments-one-vendor": ("ap", ap_equal_payments_one_vendor),
    "ap-10000-distinct-vendors": ("ap", ap_distinct_vendors),
    "bank-300-alternating-equal-transfers": ("bank", bank_alternating_transfers),
    "bank-3000-unmatched-per-side": ("bank", bank_unmatched),
    "twm-1000-unmatched-references": (
        "twm",
        lambda seed: twm_rows(1_000, seed, unmatched=True),
    ),
}


def generate_adverse(
    name: str, out_dir: Path, seed: int = 1
) -> tuple[str, dict[str, Path]]:
    tool, fn = ADVERSE[name]
    data = fn(seed)
    if tool in SINGLE:
        path = out_dir / f"adv-{name}.csv"
        write_csv(path, data)  # type: ignore[arg-type]
        return tool, {"file": path}
    if tool == "bank":
        b, led = data  # type: ignore[misc]
        paths = {
            "bank_file": out_dir / f"adv-{name}-bank.csv",
            "ledger_file": out_dir / f"adv-{name}-ledger.csv",
        }
        write_csv(paths["bank_file"], b)
        write_csv(paths["ledger_file"], led)
        return tool, paths
    po, inv, rc = data  # type: ignore[misc]
    paths = {
        "po_file": out_dir / f"adv-{name}-po.csv",
        "invoice_file": out_dir / f"adv-{name}-invoice.csv",
        "receipt_file": out_dir / f"adv-{name}-receipt.csv",
    }
    write_csv(paths["po_file"], po)
    write_csv(paths["invoice_file"], inv)
    write_csv(paths["receipt_file"], rc)
    return tool, paths


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--tool", required=True, choices=[*SINGLE, "ar", "bank", "twm"])
    p.add_argument("--rows", type=int, required=True)
    p.add_argument("--seed", type=int, default=1)
    p.add_argument("--padded", action="store_true")
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    for field, path in generate(a.tool, a.rows, a.seed, a.out, a.padded).items():
        print(field, path, path.stat().st_size)


if __name__ == "__main__":
    main()
