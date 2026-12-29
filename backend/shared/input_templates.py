"""Excel input templates (Sprints 941-942).

One downloadable .xlsx per tool, built on request with openpyxl — never a file kept
in the repo — so a template cannot drift from the reader it is meant for:

- every column names the detector field it fills (``TemplateColumn.field``), and the
  header is a name that field's patterns recognise. ``tests/test_input_templates.py``
  runs each template's headers through the tool's own ``detect_columns`` and uploads
  a filled template through the tool's own route; a detector change that stops
  recognising a template header fails CI.
- each template carries ``detector_configs`` — the same ``ColumnFieldConfig`` list the
  tool detects with — and the guard test checks that every field the detector marks
  required has a required column in the template.

CSV-input tools (Sprint 942): SoD, Intercompany, W-2/W-3 and 1099 read their files in
the browser with a CSV-only parser (``frontend/src/components/*/parseCsv.ts``). Their
templates (``input_format="csv"``) are served two ways: ``GET /templates/{slug}.csv``
(the header row only - the file to fill in and upload) and the same .xlsx guide as the
other tools, whose Instructions tab says to save the data tab as CSV. Their headers are
the parser's own canonical names; ``scripts/generate_csv_template_fixture.py`` writes
them, with the example rows as CSV, to a fixture the frontend's jest guard feeds
through the real parser (``frontend/src/__tests__/csvInputTemplates.test.ts``).

Workbook layout: the data sheet first (active, empty except a styled header row),
then "Instructions" and "Example". The guide sheets are marked
(``shared.template_marker``) so the upload readers never analyse them.

Zero-Storage: the bytes are built in memory (``shared.xlsx_in_memory``), returned and
dropped; nothing is written to disk or stored. The example rows are fictional.
"""

from __future__ import annotations

import io
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from datetime import UTC, date, datetime
from functools import lru_cache
from typing import Any, Literal, get_args

from openpyxl import Workbook
from openpyxl.packaging.custom import StringProperty
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.workbook.defined_name import DefinedName
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.worksheet.worksheet import Worksheet

from shared.column_detector import ColumnFieldConfig
from shared.template_marker import (
    EXAMPLE_SHEET_TITLE,
    GUIDE_SHEET_MARKER_NAME,
    INSTRUCTIONS_SHEET_TITLE,
    TEMPLATE_MARKER_NAME,
)
from shared.xlsx_in_memory import workbook_to_bytes

XLSX_MEDIA_TYPE = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"

# Oat & Obsidian
OBSIDIAN = "212121"
OATMEAL = "EBE9E4"
SAGE = "4A7C59"
CLAY = "BC4749"

ColumnKind = Literal["text", "id", "amount", "date", "integer", "choice", "list", "text_date"]
InputFormat = Literal["xlsx", "csv"]

_NUMBER_FORMATS: dict[str, str] = {
    "amount": "#,##0.00;-#,##0.00",
    "date": "yyyy-mm-dd",
    "integer": "0",
    "id": "@",  # text, so account codes keep leading zeros
    "list": "@",
    "text_date": "@",  # a reader that needs the YYYY-MM-DD text, not an Excel date
}
# CSV-input templates: Excel saves a CSV as the cells are displayed, so no thousands
# separators.
_CSV_NUMBER_FORMATS: dict[str, str] = {**_NUMBER_FORMATS, "amount": "0.00"}

_FORMAT_TEXT: dict[str, str] = {
    "text": "Text.",
    "id": "Text or number; leading zeros are kept.",
    "amount": "Number, e.g. 1234.50 or -1234.50. No currency symbols needed.",
    "date": "Excel date, or text as YYYY-MM-DD.",
    "integer": "Whole number.",
    "choice": "Pick from the list.",
    "list": "One or more values separated by | (a vertical bar), e.g. AP_CLERK|AP_MANAGER.",
    "text_date": "Text written as YYYY-MM-DD (the column is formatted as text).",
}


@dataclass(frozen=True)
class TemplateColumn:
    """One column of a template's data sheet."""

    header: str
    field: str  # the detector field this header fills, e.g. "debit_column"
    kind: ColumnKind
    required: bool
    meaning: str
    requirement_note: str = ""  # overrides "Required" / "Optional" on the Instructions tab
    choices: tuple[str, ...] = ()
    width: int = 18


@dataclass(frozen=True)
class InputTemplate:
    """A tool's input template: its columns, example rows and the detector it must satisfy."""

    slug: str
    title: str
    data_sheet: str
    row_unit: str
    used_by: str
    columns: tuple[TemplateColumn, ...]
    detector_configs: Sequence[ColumnFieldConfig]
    example_rows: Callable[[int], list[list[Any]]]  # (reference year) -> rows, in column order
    notes: tuple[str, ...] = ()
    aliases: tuple[str, ...] = field(default=())
    tool: str = ""  # the catalog tool (tools_registry slug) when it differs from ``slug``
    input_format: InputFormat = "xlsx"
    # CSV-input templates: the backend request models whose fields the columns fill,
    # and the frontend parser that reads the file ("<module>#<function>").
    request_models: tuple[Any, ...] = ()
    frontend_parser: str = ""

    @property
    def tool_slug(self) -> str:
        return self.tool or self.slug

    @property
    def filename(self) -> str:
        return f"Paciolus_{self.title.replace(' ', '_').replace('/', '-')}_Template.xlsx"

    @property
    def csv_filename(self) -> str:
        return self.filename.removesuffix(".xlsx") + ".csv"

    @property
    def headers(self) -> list[str]:
        return [c.header for c in self.columns]


# ─────────────────────────────────────────────────────────────────────
# Example rows (fictional). Dates fall in the calendar year before the one
# the template is built in, so the example never looks stale.
# ─────────────────────────────────────────────────────────────────────


def _tb_examples(year: int) -> list[list[Any]]:
    return [
        ["1000", "Cash - Operating Account", "Current Asset", 30000.00, None],
        ["1200", "Accounts Receivable", "Current Asset", 12000.00, None],
        ["2000", "Accounts Payable", "Current Liability", None, 7000.00],
        ["3000", "Owner's Equity", "Equity", None, 20000.00],
        ["4000", "Sales Revenue", "Revenue", None, 48000.00],
        ["6100", "Rent Expense", "Operating Expense", 33000.00, None],
    ]


def _je_examples(year: int) -> list[list[Any]]:
    return [
        ["JE-1001", date(year, 3, 2), date(year, 3, 3), "Rent Expense", "March office rent", 3000.00, None,
         "INV-5521", "j.sample", "Manual"],
        ["JE-1001", date(year, 3, 2), date(year, 3, 3), "Cash - Operating Account", "March office rent", None,
         3000.00, "INV-5521", "j.sample", "Manual"],
        ["JE-1002", date(year, 3, 14), date(year, 3, 14), "Accounts Receivable", "Invoice 2041 - Example Client A",
         5400.00, None, "SI-2041", "system", "Sales"],
        ["JE-1002", date(year, 3, 14), date(year, 3, 14), "Sales Revenue", "Invoice 2041 - Example Client A",
         None, 5400.00, "SI-2041", "system", "Sales"],
    ]  # fmt: skip


def _ap_examples(year: int) -> list[list[Any]]:
    return [
        ["INV-7781", date(year, 4, 2), date(year, 4, 30), "V-100", "Sample Office Supplies Ltd", 1250.00, "10452",
         "PO-3301", "6200", "Printer paper and toner", "Check"],
        ["INV-7790", date(year, 4, 5), date(year, 5, 3), "V-215", "Example Logistics LLC", 4820.75, None,
         "PO-3307", "6400", "April freight", "ACH"],
        ["INV-0193", date(year, 4, 11), date(year, 5, 10), "V-318", "Demo Software Co", 899.00, None,
         None, "6500", "Annual software licence", "Credit Card"],
        ["INV-7802", date(year, 4, 20), date(year, 5, 19), "V-100", "Sample Office Supplies Ltd", 310.40, "10471",
         "PO-3312", "6200", "Desk chairs (2)", "Check"],
    ]  # fmt: skip


def _revenue_examples(year: int) -> list[list[Any]]:
    return [
        [date(year, 6, 3), "4000", "Product Sales", "Invoice 3101 - Example Client A", 12500.00, "Automated",
         "SI-3101", "system"],
        [date(year, 6, 9), "4000", "Product Sales", "Invoice 3102 - Example Client B", 7340.00, "Automated",
         "SI-3102", "system"],
        [date(year, 6, 15), "4100", "Service Revenue", "June consulting - Example Client C", 4200.00, "Manual",
         "JE-2210", "j.sample"],
        [date(year, 6, 30), "4900", "Sales Returns", "Return on invoice 3101", -650.00, "Manual",
         "CN-0412", "j.sample"],
    ]  # fmt: skip


def _ar_examples(year: int) -> list[list[Any]]:
    return [
        ["C-001", "Example Client A", "SI-3101", date(year, 10, 3), date(year, 11, 2), 12500.00, 25000.00],
        ["C-002", "Example Client B", "SI-3102", date(year, 11, 9), date(year, 12, 9), 7340.00, 15000.00],
        ["C-003", "Example Client C", "SI-3088", date(year, 8, 15), date(year, 9, 14), 4200.00, 10000.00],
        ["C-001", "Example Client A", "SI-3120", date(year, 12, 12), date(year + 1, 1, 11), 2980.00, 25000.00],
    ]


def _fa_examples(year: int) -> list[list[Any]]:
    # Straight-line, no part-year convention: accumulated depreciation to 31 Dec of
    # the example year from a 1 January acquisition.
    return [
        ["FA-0001", "Delivery Van", "Vehicles", "Main Warehouse", date(year - 2, 1, 1), 36000.00, 5,
         "Straight-Line", 6000.00, 18000.00, 18000.00],
        ["FA-0002", "Office Laptops (10)", "Computer Equipment", "Head Office", date(year - 1, 1, 1), 15000.00, 3,
         "Straight-Line", 0.00, 10000.00, 5000.00],
        ["FA-0003", "Warehouse Racking", "Furniture & Fixtures", "Main Warehouse", date(year, 1, 1), 22000.00, 10,
         "Straight-Line", 2000.00, 2000.00, 20000.00],
    ]  # fmt: skip


# ─────────────────────────────────────────────────────────────────────
# Template definitions
# ─────────────────────────────────────────────────────────────────────

TB_ACCOUNT_TYPES: tuple[str, ...] = (
    "Current Asset",
    "Non-current Asset",
    "Current Liability",
    "Non-current Liability",
    "Equity",
    "Revenue",
    "Other Income",
    "Cost of Goods Sold",
    "Operating Expense",
    "Other Expense",
)


def _tb_template() -> InputTemplate:
    from column_detector import TB_COLUMN_CONFIGS

    return InputTemplate(
        slug="trial_balance",
        title="Trial Balance",
        data_sheet="Trial Balance",
        row_unit="account",
        used_by="Trial Balance Diagnostics, Multi-Period Comparison and AR Aging (the trial balance file)",
        columns=(
            TemplateColumn("Account Number", "account_column", "id", False,
                           "The general-ledger account code.", "Recommended", width=16),
            TemplateColumn("Account Name", "account_name_column", "text", False,
                           "The account's name, e.g. Cash - Operating Account.", "Recommended", width=36),
            TemplateColumn("Account Type", "account_type_column", "choice", False,
                           "The account's classification. When given, Paciolus uses it instead of "
                           "inferring the type from the account name.", choices=TB_ACCOUNT_TYPES, width=22),
            TemplateColumn("Debit", "debit_column", "amount", True,
                           "The account's debit balance. Leave blank or 0 when the balance is a credit."),
            TemplateColumn("Credit", "credit_column", "amount", True,
                           "The account's credit balance, as a positive number. Leave blank or 0 when the "
                           "balance is a debit."),
        ),
        detector_configs=TB_COLUMN_CONFIGS,
        example_rows=_tb_examples,
        notes=(
            "Give at least one of Account Number and Account Name on every row; both is best.",
            "Total debits should equal total credits.",
        ),
        aliases=("multi_period",),
    )  # fmt: skip


def _je_template() -> InputTemplate:
    from services.audit.je_testing.analysis import GL_COLUMN_CONFIGS

    return InputTemplate(
        slug="journal_entry_testing",
        title="Journal Entries",
        data_sheet="Journal Entries",
        row_unit="journal line",
        used_by="Journal Entry Testing",
        columns=(
            TemplateColumn("Entry ID", "entry_id_column", "id", False,
                           "The journal entry number; every line of one entry shares it.", width=14),
            TemplateColumn("Entry Date", "entry_date_column", "date", False,
                           "The date the entry was keyed in. With Posting Date it enables the "
                           "entry-to-posting timing tests.", width=14),
            TemplateColumn("Posting Date", "posting_date_column", "date", True,
                           "The date the entry was posted to the ledger.", width=14),
            TemplateColumn("Account", "account_column", "text", True,
                           "The account the line posts to (name or code).", width=30),
            TemplateColumn("Description", "description_column", "text", False,
                           "The line or entry description.", width=36),
            TemplateColumn("Debit", "debit_column", "amount", True,
                           "The line's debit amount. Leave blank or 0 on a credit line.", width=14),
            TemplateColumn("Credit", "credit_column", "amount", True,
                           "The line's credit amount, as a positive number. Leave blank or 0 on a debit line.",
                           width=14),
            TemplateColumn("Reference", "reference_column", "id", False,
                           "Source document number (invoice, voucher, batch).", width=14),
            TemplateColumn("Posted By", "posted_by_column", "text", False,
                           "The user who posted the entry.", width=14),
            TemplateColumn("Source", "source_column", "text", False,
                           "The ledger or module the entry came from, e.g. Manual, Sales, Payables.", width=14),
        ),
        detector_configs=GL_COLUMN_CONFIGS,
        example_rows=_je_examples,
        notes=(
            "Instead of Debit and Credit you may use one signed Amount column (debits positive, credits "
            "negative); delete Debit and Credit if you do.",
            "Benford's Law tests need at least 300 entries; smaller files run the other tests.",
        ),
    )  # fmt: skip


AP_PAYMENT_METHODS: tuple[str, ...] = ("Check", "ACH", "Wire", "Credit Card", "Cash", "Other")


def _ap_template() -> InputTemplate:
    from services.audit.ap_testing.analysis import AP_COLUMN_CONFIGS

    return InputTemplate(
        slug="ap_testing",
        title="AP Payments",
        data_sheet="AP Payments",
        row_unit="payment",
        used_by="AP Payment Testing",
        columns=(
            TemplateColumn("Invoice Number", "invoice_number_column", "id", False,
                           "The vendor's invoice number. Enables the duplicate-invoice tests.", width=16),
            TemplateColumn("Invoice Date", "invoice_date_column", "date", False,
                           "The invoice date.", width=14),
            TemplateColumn("Payment Date", "payment_date_column", "date", True,
                           "The date the payment was made.", width=14),
            TemplateColumn("Vendor ID", "vendor_id_column", "id", False,
                           "The vendor's code in your system.", width=12),
            TemplateColumn("Vendor Name", "vendor_name_column", "text", True,
                           "The vendor paid.", width=30),
            TemplateColumn("Payment Amount", "amount_column", "amount", True,
                           "The amount paid.", width=16),
            TemplateColumn("Check Number", "check_number_column", "id", False,
                           "The check number, for check payments.", width=14),
            TemplateColumn("PO Number", "po_number_column", "id", False,
                           "The purchase order the invoice relates to. Enables the invoice-without-PO test.",
                           width=14),
            TemplateColumn("GL Account", "gl_account_column", "id", False,
                           "The expense or balance-sheet account charged.", width=12),
            TemplateColumn("Description", "description_column", "text", False,
                           "What the payment was for.", width=32),
            TemplateColumn("Payment Method", "payment_method_column", "choice", False,
                           "How the payment was made.", choices=AP_PAYMENT_METHODS, width=16),
        ),
        detector_configs=AP_COLUMN_CONFIGS,
        example_rows=_ap_examples,
    )  # fmt: skip


REVENUE_ENTRY_TYPES: tuple[str, ...] = ("Manual", "Automated")


def _revenue_template() -> InputTemplate:
    from services.audit.revenue_testing.analysis import REVENUE_COLUMN_CONFIGS

    return InputTemplate(
        slug="revenue_testing",
        title="Revenue Entries",
        data_sheet="Revenue Entries",
        row_unit="revenue posting",
        used_by="Revenue Testing",
        columns=(
            TemplateColumn("Entry Date", "date_column", "date", True,
                           "The date the revenue was posted.", width=14),
            TemplateColumn("Account Number", "account_number_column", "id", True,
                           "The revenue account code.", "Required - or Account Name", width=16),
            TemplateColumn("Account Name", "account_name_column", "text", True,
                           "The revenue account's name.", "Required - or Account Number", width=24),
            TemplateColumn("Description", "description_column", "text", False,
                           "The posting description.", width=36),
            TemplateColumn("Amount", "amount_column", "amount", True,
                           "The revenue amount: positive for revenue, negative for returns and reversals.",
                           width=14),
            TemplateColumn("Entry Type", "entry_type_column", "choice", False,
                           "Manual or Automated. Large manual entries are tested separately.",
                           choices=REVENUE_ENTRY_TYPES, width=14),
            TemplateColumn("Reference", "reference_column", "id", False,
                           "Invoice, credit note or journal number.", width=14),
            TemplateColumn("Posted By", "posted_by_column", "text", False,
                           "The user who posted the entry.", width=14),
        ),
        detector_configs=REVENUE_COLUMN_CONFIGS,
        example_rows=_revenue_examples,
        notes=(
            "Contract columns for the ASC 606 / IFRS 15 tests are optional and can be added to the right: "
            "Contract ID, Performance Obligation ID, Recognition Method, Contract Modification, "
            "Allocation Basis, Obligation Satisfaction Date.",
        ),
    )  # fmt: skip


def _ar_template() -> InputTemplate:
    from services.audit.ar_aging.analysis import SL_COLUMN_CONFIGS

    return InputTemplate(
        slug="ar_aging",
        title="AR Sub-ledger",
        data_sheet="AR Sub-ledger",
        row_unit="open invoice",
        used_by="AR Aging (the optional sub-ledger file)",
        columns=(
            TemplateColumn("Customer ID", "customer_id_column", "id", False,
                           "The customer's code in your system.", "Required - or Customer Name", width=14),
            TemplateColumn("Customer Name", "customer_name_column", "text", True,
                           "The customer.", "Required - or Customer ID", width=28),
            TemplateColumn("Invoice Number", "invoice_number_column", "id", False,
                           "The open invoice's number.", width=16),
            TemplateColumn("Invoice Date", "invoice_date_column", "date", False,
                           "The invoice date.", width=14),
            TemplateColumn("Due Date", "due_date_column", "date", False,
                           "The date payment is due; ageing is measured from it when given.", width=14),
            TemplateColumn("Outstanding Balance", "amount_column", "amount", True,
                           "The amount still open on the invoice.", width=20),
            TemplateColumn("Credit Limit", "credit_limit_column", "amount", False,
                           "The customer's approved credit limit (same on every row for a customer).",
                           width=14),
        ),
        detector_configs=SL_COLUMN_CONFIGS,
        example_rows=_ar_examples,
        notes=(
            "AR Aging also needs your trial balance as a separate file - use the Trial Balance template.",
            "When you upload a sub-ledger, enter the as-of date on the tool page; ageing is measured to it.",
        ),
    )  # fmt: skip


FA_DEPRECIATION_METHODS: tuple[str, ...] = (
    "Straight-Line",
    "Double-Declining Balance",
    "150% Declining Balance",
)


def _fa_template() -> InputTemplate:
    from services.audit.fixed_asset_testing.analysis import FA_COLUMN_CONFIGS

    return InputTemplate(
        slug="fixed_asset_testing",
        title="Fixed Assets",
        data_sheet="Fixed Assets",
        row_unit="asset",
        used_by="Fixed Asset Testing",
        columns=(
            TemplateColumn("Asset ID", "asset_id_column", "id", True,
                           "The asset or tag number.", "Required - or Description", width=12),
            TemplateColumn("Description", "description_column", "text", True,
                           "What the asset is.", "Required - or Asset ID", width=28),
            TemplateColumn("Asset Category", "category_column", "text", False,
                           "The asset class, e.g. Vehicles, Computer Equipment.", width=20),
            TemplateColumn("Location", "location_column", "text", False,
                           "Where the asset is held.", width=18),
            TemplateColumn("Acquisition Date", "acquisition_date_column", "date", False,
                           "The date the asset was acquired or placed in service.", width=16),
            TemplateColumn("Original Cost", "cost_column", "amount", True,
                           "The capitalised cost.", width=16),
            TemplateColumn("Useful Life", "useful_life_column", "integer", False,
                           "The useful life in whole years. For months, rename the header "
                           "Useful Life (Months).", width=12),
            TemplateColumn("Depreciation Method", "depreciation_method_column", "choice", False,
                           "How the asset is depreciated.", choices=FA_DEPRECIATION_METHODS, width=24),
            TemplateColumn("Residual Value", "residual_value_column", "amount", False,
                           "The expected value at the end of its useful life.", width=16),
            TemplateColumn("Accumulated Depreciation", "accumulated_depreciation_column", "amount", False,
                           "Depreciation charged to date. Enables the depreciation tests.", width=24),
            TemplateColumn("Net Book Value", "net_book_value_column", "amount", False,
                           "Cost less accumulated depreciation.", width=16),
        ),
        detector_configs=FA_COLUMN_CONFIGS,
        example_rows=_fa_examples,
    )  # fmt: skip


# ─────────────────────────────────────────────────────────────────────
# Sprint 942: the remaining file-based tools
# ─────────────────────────────────────────────────────────────────────


def _payroll_examples(year: int) -> list[list[Any]]:
    return [
        ["E-001", "Example Employee A", "Operations", date(year, 3, 15), 4200.00, 3150.00, 1050.00, "20481",
         "Salary", 86.67, 48.46, date(year - 3, 5, 1), None, "000111222", "1 Sample Street, Exampletown",
         "000-00-0001"],
        ["E-002", "Example Employee B", "Finance", date(year, 3, 15), 2600.00, 2002.00, 598.00, "20482",
         "Hourly", 80.00, 32.50, date(year - 1, 9, 12), None, "000333444", "22 Demo Road, Exampletown",
         "000-00-0002"],
        ["E-003", "Example Employee C", "Operations", date(year, 3, 15), 1980.00, 1564.20, 415.80, "20483",
         "Hourly", 88.00, 22.50, date(year - 2, 1, 4), date(year, 3, 31), "000555666",
         "7 Specimen Lane, Exampletown", "000-00-0003"],
        ["E-001", "Example Employee A", "Operations", date(year, 3, 31), 4200.00, 3150.00, 1050.00, "20501",
         "Salary", 86.67, 48.46, date(year - 3, 5, 1), None, "000111222", "1 Sample Street, Exampletown",
         "000-00-0001"],
    ]  # fmt: skip


def _payroll_template() -> InputTemplate:
    from services.audit.payroll_testing.analysis import PAYROLL_COLUMN_CONFIGS

    return InputTemplate(
        slug="payroll_testing",
        title="Payroll Register",
        data_sheet="Payroll Register",
        row_unit="payment to an employee",
        used_by="Payroll & Employee Testing",
        columns=(
            TemplateColumn("Employee ID", "employee_id_column", "id", False,
                           "The employee's number. Enables the duplicate-ID and ghost-employee tests.",
                           "Recommended", width=13),
            TemplateColumn("Employee Name", "employee_name_column", "text", True,
                           "The employee paid.", width=26),
            TemplateColumn("Department", "department_column", "text", False,
                           "The department or cost centre.", width=16),
            TemplateColumn("Pay Date", "pay_date_column", "date", True,
                           "The date the pay was made.", width=13),
            TemplateColumn("Gross Pay", "gross_pay_column", "amount", True,
                           "Gross pay for this payment, before deductions.", width=14),
            TemplateColumn("Net Pay", "net_pay_column", "amount", False,
                           "Net pay after deductions. With Deductions it enables the gross-to-net test.",
                           width=14),
            TemplateColumn("Deductions", "deductions_column", "amount", False,
                           "Total deductions (tax, benefits) on this payment.", width=14),
            TemplateColumn("Check Number", "check_number_column", "id", False,
                           "The check or payment number. Enables the check-number gap test.", width=14),
            TemplateColumn("Pay Type", "pay_type_column", "text", False,
                           "e.g. Salary, Hourly, Bonus, Overtime.", width=12),
            TemplateColumn("Hours", "hours_column", "amount", False,
                           "Hours paid in this payment.", width=10),
            TemplateColumn("Pay Rate", "rate_column", "amount", False,
                           "The hourly (or equivalent) rate.", width=11),
            TemplateColumn("Hire Date", "hire_date_column", "date", False,
                           "The employee's start date.", width=13),
            TemplateColumn("Termination Date", "term_date_column", "date", False,
                           "The leaving date, if the employee has left. Enables the pay-after-termination "
                           "test.", width=17),
            TemplateColumn("Bank Account", "bank_account_column", "id", False,
                           "The direct-deposit account number. Enables the shared-bank-account test.",
                           width=15),
            TemplateColumn("Address", "address_column", "text", False,
                           "The employee's address. Enables the shared-address test.", width=30),
            TemplateColumn("Tax ID", "tax_id_column", "id", False,
                           "The employee's SSN or tax ID. Enables the duplicate-tax-ID test.", width=13),
        ),
        detector_configs=PAYROLL_COLUMN_CONFIGS,
        example_rows=_payroll_examples,
        notes=("One row per payment: an employee paid twice in the period has two rows.",),
    )  # fmt: skip


def _inventory_examples(year: int) -> list[list[Any]]:
    return [
        ["SKU-1001", "Steel Bracket 40mm", "Components", "Main Warehouse", 1200, 2.35, 2820.00, 3.90,
         date(year, 12, 18)],
        ["SKU-1002", "Copper Wire 2.5mm (100m)", "Raw Materials", "Main Warehouse", 85, 64.00, 5440.00, 89.00,
         date(year, 12, 2)],
        ["SKU-2040", "Display Unit Model X", "Finished Goods", "Showroom", 6, 410.00, 2460.00, 375.00,
         date(year - 1, 10, 7)],
        ["SKU-3300", "Packing Carton Large", "Supplies", "Annex", 640, 0.85, 544.00, 1.20,
         date(year, 11, 26)],
    ]  # fmt: skip


def _inventory_template() -> InputTemplate:
    from services.audit.inventory_testing.analysis import INV_COLUMN_CONFIGS

    return InputTemplate(
        slug="inventory_testing",
        title="Inventory Register",
        data_sheet="Inventory Register",
        row_unit="item (per location)",
        used_by="Inventory Testing",
        columns=(
            TemplateColumn("Item ID", "item_id_column", "id", True,
                           "The item code or SKU.", "Required - or Description", width=12),
            TemplateColumn("Description", "description_column", "text", False,
                           "What the item is.", "Recommended - or Item ID", width=28),
            TemplateColumn("Item Category", "category_column", "text", False,
                           "The item group, e.g. Raw Materials, Finished Goods.", width=16),
            TemplateColumn("Location", "location_column", "text", False,
                           "The warehouse or site holding the stock.", width=16),
            TemplateColumn("Quantity", "quantity_column", "amount", True,
                           "Quantity on hand.", width=11),
            TemplateColumn("Unit Cost", "unit_cost_column", "amount", True,
                           "Cost per unit.", "Required - or Extended Value", width=11),
            TemplateColumn("Extended Value", "extended_value_column", "amount", False,
                           "Quantity x unit cost: the line's carrying value. Enables the extension test.",
                           "Recommended - or Unit Cost", width=15),
            TemplateColumn("Selling Price", "selling_price_column", "amount", False,
                           "Current selling price or net realisable value per unit. Enables the "
                           "lower-of-cost-or-NRV test.", width=13),
            TemplateColumn("Last Movement Date", "last_movement_date_column", "date", False,
                           "The last receipt, issue or sale of the item. Enables the slow-moving test.",
                           width=19),
        ),
        detector_configs=INV_COLUMN_CONFIGS,
        example_rows=_inventory_examples,
        notes=("Enter the as-of date (period end) on the tool page; slow-moving items are measured to it.",),
    )  # fmt: skip


def _bank_examples(year: int) -> list[list[Any]]:
    return [
        [date(year, 12, 2), "Deposit - Example Client A", "DEP-0412", 5400.00, 25400.00],
        [date(year, 12, 5), "Check 1001", "1001", -3000.00, 22400.00],
        [date(year, 12, 12), "ACH payment - Example Logistics LLC", "ACH-7790", -4820.75, 17579.25],
        [date(year, 12, 31), "Monthly service fee", "FEE-1231", -25.00, 17554.25],
    ]


def _ledger_examples(year: int) -> list[list[Any]]:
    return [
        [date(year, 12, 2), "Receipt - Example Client A", "DEP-0412", 5400.00],
        [date(year, 12, 5), "Check 1001 - December office rent", "1001", -3000.00],
        [date(year, 12, 12), "Example Logistics LLC - freight", "ACH-7790", -4820.75],
        [date(year, 12, 29), "Check 1002 - Sample Office Supplies Ltd", "1002", -1250.00],
    ]


def _bank_rec_template(side: Literal["bank", "ledger"]) -> InputTemplate:
    from bank_reconciliation import BANK_COLUMN_CONFIGS

    if side == "bank":
        return InputTemplate(
            slug="bank_rec_bank",
            tool="bank_reconciliation",
            title="Bank Statement",
            data_sheet="Bank Statement",
            row_unit="bank transaction",
            used_by="Bank Reconciliation (the bank statement file)",
            columns=(
                TemplateColumn("Date", "date_column", "date", True,
                               "The date the transaction cleared the bank.", width=13),
                TemplateColumn("Description", "description_column", "text", False,
                               "The bank's description of the transaction.", width=36),
                TemplateColumn("Reference", "reference_column", "id", False,
                               "Check number or bank reference. Matching on it is the most reliable.",
                               width=14),
                TemplateColumn("Amount", "amount_column", "amount", True,
                               "Deposits positive, withdrawals (checks, payments, fees) negative.", width=14),
                TemplateColumn("Balance", "balance_column", "amount", False,
                               "The running balance after the transaction.", width=14),
            ),
            detector_configs=BANK_COLUMN_CONFIGS,
            example_rows=_bank_examples,
            notes=("Bank Reconciliation also needs the general-ledger cash account as a second file - use "
                   "the Ledger Cash template. Use the same sign on both: money in positive, money out "
                   "negative.",),
        )  # fmt: skip
    return InputTemplate(
        slug="bank_rec_ledger",
        tool="bank_reconciliation",
        title="Ledger Cash",
        data_sheet="Ledger Cash",
        row_unit="ledger posting to the bank account",
        used_by="Bank Reconciliation (the general ledger file)",
        columns=(
            TemplateColumn("Date", "date_column", "date", True,
                           "The posting date. A ledger line matches a bank line of the same amount on the "
                           "same date.", width=13),
            TemplateColumn("Description", "description_column", "text", False,
                           "The posting description.", width=36),
            TemplateColumn("Reference", "reference_column", "id", False,
                           "Check number or the same reference the bank shows.", width=14),
            TemplateColumn("Amount", "amount_column", "amount", True,
                           "Receipts positive, payments negative - the same sign as the bank statement.",
                           width=14),
        ),
        detector_configs=BANK_COLUMN_CONFIGS,
        example_rows=_ledger_examples,
        notes=("Bank Reconciliation also needs the bank statement as a second file - use the Bank Statement "
               "template.",),
    )  # fmt: skip


def _po_examples(year: int) -> list[list[Any]]:
    return [
        ["PO-3301", "Sample Office Supplies Ltd", "Printer paper and toner", 50, 25.00, 1250.00,
         date(year, 3, 20), date(year, 4, 1), "a.manager", "Administration"],
        ["PO-3307", "Example Logistics LLC", "April freight", 1, 4820.75, 4820.75,
         date(year, 3, 28), date(year, 4, 5), "a.manager", "Operations"],
        ["PO-3312", "Sample Office Supplies Ltd", "Desk chairs", 2, 155.20, 310.40,
         date(year, 4, 10), date(year, 4, 18), "b.director", "Administration"],
    ]  # fmt: skip


def _invoice_examples(year: int) -> list[list[Any]]:
    return [
        ["INV-7781", "PO-3301", "Sample Office Supplies Ltd", "Printer paper and toner", 50, 25.00, 1250.00,
         date(year, 4, 2), date(year, 4, 30)],
        ["INV-7790", "PO-3307", "Example Logistics LLC", "April freight", 1, 4820.75, 4820.75,
         date(year, 4, 5), date(year, 5, 3)],
        ["INV-7802", "PO-3312", "Sample Office Supplies Ltd", "Desk chairs", 2, 155.20, 310.40,
         date(year, 4, 20), date(year, 5, 19)],
    ]  # fmt: skip


def _receipt_examples(year: int) -> list[list[Any]]:
    return [
        ["GRN-0501", "PO-3301", "INV-7781", "Sample Office Supplies Ltd", "Printer paper and toner", 50,
         date(year, 4, 1), "w.receiver", "Good"],
        ["GRN-0507", "PO-3307", "INV-7790", "Example Logistics LLC", "April freight", 1,
         date(year, 4, 5), "w.receiver", "Good"],
        ["GRN-0512", "PO-3312", "INV-7802", "Sample Office Supplies Ltd", "Desk chairs", 2,
         date(year, 4, 18), "w.receiver", "Good"],
    ]  # fmt: skip


_TWM_NOTE = (
    "Three-Way Match needs three files: purchase orders, invoices and receipts. Each has its own "
    "template; the PO number links them."
)


def _three_way_match_template(document: Literal["po", "invoice", "receipt"]) -> InputTemplate:
    from three_way_match_engine import INV_COLUMN_CONFIGS, PO_COLUMN_CONFIGS, REC_COLUMN_CONFIGS

    if document == "po":
        return InputTemplate(
            slug="three_way_match_po",
            tool="three_way_match",
            title="Purchase Orders",
            data_sheet="Purchase Orders",
            row_unit="purchase order line",
            used_by="Three-Way Match (the purchase orders file)",
            columns=(
                TemplateColumn("PO Number", "po_number_column", "id", True,
                               "The purchase order number.", width=12),
                TemplateColumn("Vendor", "vendor_column", "text", True,
                               "The supplier the order is placed with.", width=28),
                TemplateColumn("Description", "description_column", "text", False,
                               "What was ordered.", width=28),
                TemplateColumn("Quantity", "quantity_column", "amount", False,
                               "Quantity ordered.", width=10),
                TemplateColumn("Unit Price", "unit_price_column", "amount", False,
                               "Agreed price per unit.", width=11),
                TemplateColumn("Total Amount", "total_amount_column", "amount", True,
                               "The order line's total.", width=14),
                TemplateColumn("Order Date", "order_date_column", "date", False,
                               "The date the order was placed.", width=13),
                TemplateColumn("Expected Delivery", "expected_delivery_column", "date", False,
                               "The date delivery is expected.", width=17),
                TemplateColumn("Approved By", "approver_column", "text", False,
                               "Who approved the order.", width=13),
                TemplateColumn("Department", "department_column", "text", False,
                               "The ordering department.", width=15),
            ),
            detector_configs=PO_COLUMN_CONFIGS,
            example_rows=_po_examples,
            notes=(_TWM_NOTE,),
        )  # fmt: skip
    if document == "invoice":
        return InputTemplate(
            slug="three_way_match_invoice",
            tool="three_way_match",
            title="Vendor Invoices",
            data_sheet="Vendor Invoices",
            row_unit="invoice line",
            used_by="Three-Way Match (the invoices file)",
            columns=(
                TemplateColumn("Invoice Number", "invoice_number_column", "id", True,
                               "The vendor's invoice number.", width=15),
                TemplateColumn("PO Reference", "po_reference_column", "id", False,
                               "The purchase order the invoice bills. Matching relies on it.",
                               "Recommended", width=13),
                TemplateColumn("Vendor", "vendor_column", "text", True,
                               "The supplier that sent the invoice.", width=28),
                TemplateColumn("Description", "description_column", "text", False,
                               "What was billed.", width=28),
                TemplateColumn("Quantity", "quantity_column", "amount", False,
                               "Quantity billed.", width=10),
                TemplateColumn("Unit Price", "unit_price_column", "amount", False,
                               "Price per unit billed.", width=11),
                TemplateColumn("Total Amount", "total_amount_column", "amount", True,
                               "The invoice line's total.", width=14),
                TemplateColumn("Invoice Date", "invoice_date_column", "date", False,
                               "The invoice date.", width=13),
                TemplateColumn("Due Date", "due_date_column", "date", False,
                               "The payment due date.", width=13),
            ),
            detector_configs=INV_COLUMN_CONFIGS,
            example_rows=_invoice_examples,
            notes=(_TWM_NOTE,),
        )  # fmt: skip
    return InputTemplate(
        slug="three_way_match_receipt",
        tool="three_way_match",
        title="Goods Receipts",
        data_sheet="Goods Receipts",
        row_unit="receipt line",
        used_by="Three-Way Match (the receipts file)",
        columns=(
            TemplateColumn("Receipt Number", "receipt_number_column", "id", False,
                           "The goods-received note (GRN) number.", width=15),
            TemplateColumn("PO Reference", "po_reference_column", "id", False,
                           "The purchase order received against. Matching relies on it.", "Recommended",
                           width=13),
            TemplateColumn("Invoice Number", "invoice_reference_column", "id", False,
                           "The vendor invoice for the delivery, if known.", width=15),
            TemplateColumn("Vendor", "vendor_column", "text", True,
                           "The supplier that delivered.", width=28),
            TemplateColumn("Description", "description_column", "text", False,
                           "What was received.", width=28),
            TemplateColumn("Quantity Received", "quantity_received_column", "amount", True,
                           "Quantity received.", width=17),
            TemplateColumn("Receipt Date", "receipt_date_column", "date", False,
                           "The date the goods arrived.", width=13),
            TemplateColumn("Received By", "received_by_column", "text", False,
                           "Who signed for the delivery.", width=13),
            TemplateColumn("Condition", "condition_column", "text", False,
                           "e.g. Good, Damaged, Partial.", width=11),
        ),
        detector_configs=REC_COLUMN_CONFIGS,
        example_rows=_receipt_examples,
        notes=(_TWM_NOTE,),
    )  # fmt: skip


def _sampling_population_examples(year: int) -> list[list[Any]]:
    return [
        ["INV-3101", "Example Client A", 12500.00],
        ["INV-3102", "Example Client B", 7340.00],
        ["INV-3088", "Example Client C", 4200.00],
        ["INV-3120", "Example Client A", 2980.00],
        ["INV-3131", "Example Client D", 18650.00],
        ["INV-3140", "Example Client B", 960.00],
    ]


def _sampling_results_examples(year: int) -> list[list[Any]]:
    return [
        ["INV-3101", "Example Client A", 12500.00, 12500.00],
        ["INV-3131", "Example Client D", 18650.00, 18150.00],
        ["INV-3102", "Example Client B", 7340.00, 7340.00],
        ["INV-3088", "Example Client C", 4200.00, 4200.00],
    ]


def _sampling_template(phase: Literal["population", "results"]) -> InputTemplate:
    from sampling_engine import POPULATION_COLUMN_CONFIGS

    common = (
        TemplateColumn("Item ID", "item_id", "id", False,
                       "The item's reference (invoice, voucher, account).", "Recommended", width=13),
        TemplateColumn("Description", "description", "text", False,
                       "The customer, vendor or account.", width=28),
        TemplateColumn("Recorded Amount", "recorded_amount", "amount", True,
                       "The book amount. Zero rows are left out.", width=17),
    )  # fmt: skip
    if phase == "population":
        return InputTemplate(
            slug="sampling_population",
            tool="statistical_sampling",
            title="Sampling Population",
            data_sheet="Population",
            row_unit="population item",
            used_by="Statistical Sampling (Design: the population file)",
            columns=common,
            detector_configs=POPULATION_COLUMN_CONFIGS,
            example_rows=_sampling_population_examples,
            notes=("The population needs at least 5 non-zero items.",),
        )
    return InputTemplate(
        slug="sampling_results",
        tool="statistical_sampling",
        title="Sample Results",
        data_sheet="Sample Results",
        row_unit="sampled item",
        used_by="Statistical Sampling (Evaluate: the completed sample file)",
        columns=(
            *common,
            TemplateColumn(
                "Audited Amount",
                "audited_amount",
                "amount",
                True,
                "The amount your testing supports. An item left blank is reported as not assessed.",
                width=16,
            ),
        ),  # fmt: skip
        detector_configs=POPULATION_COLUMN_CONFIGS,
        example_rows=_sampling_results_examples,
        notes=("List the items the Design step selected, with what your testing found for each.",),
    )


def _currency_examples(year: int) -> list[list[Any]]:
    return [
        [f"{year}-12-31", "EUR", "USD", 1.0845],
        [f"{year}-12-31", "GBP", "USD", 1.2710],
        [f"{year}-12-31", "CAD", "USD", 0.7365],
        [f"{year}-06-30", "EUR", "USD", 1.0712],
    ]


def _currency_template() -> InputTemplate:
    from currency_engine import RATE_TABLE_REQUIRED_COLUMNS

    # The rate-table reader matches these headers exactly (no detector); the configs
    # say so in the detector's terms, so the shared definition checks apply.
    exact = [
        ColumnFieldConfig(name, [(rf"^{name}$", 1.0, True)], required=True) for name in RATE_TABLE_REQUIRED_COLUMNS
    ]
    effective_date, from_currency, to_currency, rate = RATE_TABLE_REQUIRED_COLUMNS
    return InputTemplate(
        slug="currency_rates",
        title="Exchange Rates",
        data_sheet="Exchange Rates",
        row_unit="rate",
        used_by="Multi-Currency Conversion (the rate table)",
        columns=(
            TemplateColumn(
                effective_date, effective_date, "text_date", True, "The date the rate applies from.", width=16
            ),
            TemplateColumn(
                from_currency, from_currency, "text", True, "The 3-letter ISO code converted from, e.g. EUR.", width=15
            ),
            TemplateColumn(
                to_currency,
                to_currency,
                "text",
                True,
                "The 3-letter ISO code converted to - normally your presentation currency.",
                width=13,
            ),
            TemplateColumn(
                rate,
                rate,
                "amount",
                True,
                "Units of to_currency for one unit of from_currency (EUR to USD 1.0845).",
                width=12,
            ),
        ),  # fmt: skip
        detector_configs=exact,
        example_rows=_currency_examples,
        notes=(
            "Keep the headers exactly as they are, in lower case with underscores.",
            "One rate per currency pair per date; choose the presentation currency on the tool page.",
        ),
    )


# CSV-input tools (parsed in the browser). Headers are the parser's canonical names.


def _sod_users_examples(year: int) -> list[list[Any]]:
    return [
        ["U-001", "Example User A", "AP_CLERK|AP_MANAGER"],
        ["U-002", "Example User B", "GL_ACCOUNTANT"],
        ["U-003", "Example User C", "PAYROLL_ADMIN"],
    ]


def _sod_roles_examples(year: int) -> list[list[Any]]:
    return [
        ["AP_CLERK", "vendor_create|ap_invoice_create"],
        ["AP_MANAGER", "ap_payment_release"],
        ["GL_ACCOUNTANT", "je_create|je_post"],
        ["PAYROLL_ADMIN", "payroll_employee_create|payroll_payment_release"],
    ]


_SOD_NOTE = (
    "Segregation of Duties needs two CSV files: user assignments and role permissions. Each has its "
    "own template; role codes link them."
)


def _sod_template(file: Literal["users", "roles"]) -> InputTemplate:
    from routes.sod import RolePermissionRequest, UserAssignmentRequest

    if file == "users":
        return InputTemplate(
            slug="sod_users",
            tool="sod_checker",
            title="SoD User Assignments",
            data_sheet="User Assignments",
            row_unit="user",
            used_by="Segregation of Duties (the user assignments file)",
            columns=(
                TemplateColumn("user_id", "user_id", "id", True, "The user's login or ID.", width=12),
                TemplateColumn("user_name", "user_name", "text", True, "The user's name.", width=24),
                TemplateColumn(
                    "role_codes",
                    "role_codes",
                    "list",
                    True,
                    "Every role the user holds, separated by |. The column is required; a cell may be blank.",
                    width=34,
                ),
            ),  # fmt: skip
            detector_configs=(),
            example_rows=_sod_users_examples,
            notes=(_SOD_NOTE,),
            input_format="csv",
            request_models=(UserAssignmentRequest,),
            frontend_parser="components/sod/parseCsv#parseUsersCsv",
        )
    return InputTemplate(
        slug="sod_roles",
        tool="sod_checker",
        title="SoD Role Permissions",
        data_sheet="Role Permissions",
        row_unit="role",
        used_by="Segregation of Duties (the role permissions file)",
        columns=(
            TemplateColumn("role_code", "role_code", "id", True, "The role's code.", width=16),
            TemplateColumn(
                "permissions",
                "permissions",
                "list",
                True,
                "Every permission the role grants, separated by |. The conflict rules on the "
                "tool page list the permission codes they test.",
                width=48,
            ),
        ),  # fmt: skip
        detector_configs=(),
        example_rows=_sod_roles_examples,
        notes=(_SOD_NOTE,),
        input_format="csv",
        request_models=(RolePermissionRequest,),
        frontend_parser="components/sod/parseCsv#parseRolesCsv",
    )


def _intercompany_examples(year: int) -> list[list[Any]]:
    return [
        ["P", "Example Parent Co", "Cash", 50000.00, 0.00, None],
        ["P", "Example Parent Co", "Due from Example Sub", 12000.00, 0.00, "S"],
        ["P", "Example Parent Co", "Intercompany Revenue", 0.00, 8000.00, "S"],
        ["S", "Example Sub Ltd", "Cash", 20000.00, 0.00, None],
        ["S", "Example Sub Ltd", "Due to Example Parent", 0.00, 12000.00, "P"],
        ["S", "Example Sub Ltd", "Intercompany Expense", 8000.00, 0.00, "P"],
    ]


def _intercompany_template() -> InputTemplate:
    from routes.intercompany_elimination import EntityAccountRequest, EntityTBRequest

    return InputTemplate(
        slug="intercompany_elimination",
        title="Intercompany Trial Balances",
        data_sheet="Entity Balances",
        row_unit="account of one entity",
        used_by="Intercompany Elimination",
        columns=(
            TemplateColumn(
                "entity_id",
                "entity_id",
                "id",
                True,
                "A short code for the entity; every row of one entity shares it.",
                width=11,
            ),
            TemplateColumn("entity_name", "entity_name", "text", True, "The entity's name.", width=24),
            TemplateColumn("account", "account", "text", True, "The account name or code.", width=28),
            TemplateColumn(
                "debit", "debit", "amount", True, "The account's debit balance; 0 when it is a credit.", width=13
            ),
            TemplateColumn(
                "credit",
                "credit",
                "amount",
                True,
                "The account's credit balance, as a positive number; 0 when it is a debit.",
                width=13,
            ),
            TemplateColumn(
                "counterparty_entity",
                "counterparty_entity",
                "id",
                False,
                "For an intercompany account: the entity_id of the other side. Leave blank for third-party accounts.",
                width=20,
            ),
        ),  # fmt: skip
        detector_configs=(),
        example_rows=_intercompany_examples,
        notes=("At least two entities. All entities go in one file, one row per account.",),
        input_format="csv",
        request_models=(EntityTBRequest, EntityAccountRequest),
        frontend_parser="components/intercompany/parseCsv#parseIntercompanyCsv",
    )


HSA_COVERAGE_CHOICES: tuple[str, ...] = ("none", "self_only", "family")
RETIREMENT_PLAN_CHOICES: tuple[str, ...] = ("401k", "simple_ira")


def _w2_payroll_examples(year: int) -> list[list[Any]]:
    return [
        ["E-001", "Example Employee A", 34, 62000.00, 7440.00, 65000.00, 4030.00, 65000.00, 942.50, 0.00,
         "none", 3000.00, 0.00, "401k"],
        ["E-002", "Example Employee B", 51, 45500.00, 4100.00, 47500.00, 2945.00, 47500.00, 688.75, 2500.00,
         "self_only", 2000.00, 0.00, "401k"],
        ["E-003", "Example Employee C", 29, 38000.00, 3200.00, 38000.00, 2356.00, 38000.00, 551.00, 0.00,
         "none", 0.00, 0.00, None],
    ]  # fmt: skip


def _w2_drafts_examples(year: int) -> list[list[Any]]:
    return [
        ["E-001", 62000.00, 7440.00, 65000.00, 4030.00, 65000.00, 942.50, 0.00, 3000.00, 0.00],
        ["E-002", 45500.00, 4100.00, 47500.00, 2945.00, 47500.00, 688.75, 2500.00, 2000.00, 0.00],
        ["E-003", 38000.00, 3200.00, 38000.00, 2356.00, 38000.00, 551.00, 0.00, 0.00, 0.00],
    ]


def _w2_941_examples(year: int) -> list[list[Any]]:
    return [[quarter, 36375.00, 3685.00, 37625.00, 37625.00] for quarter in (1, 2, 3, 4)]


_W2_NOTE = (
    "W-2/W-3 Reconciliation reads three CSV files: payroll year-to-date totals (required), draft W-2s "
    "and Form 941 quarters (both optional). Each has its own template; employee_id links them."
)


def _w2_amount(header: str, meaning: str, width: int = 16) -> TemplateColumn:
    return TemplateColumn(header, header, "amount", False, meaning, width=width)


def _w2_template(file: Literal["payroll", "drafts", "941"]) -> InputTemplate:
    from routes.w2_reconciliation import EmployeePayrollRequest, EmployeeW2DraftRequest, Form941QuarterRequest

    amount = _w2_amount
    if file == "payroll":
        return InputTemplate(
            slug="w2_payroll",
            tool="w2_reconciliation",
            title="W-2 Payroll YTD",
            data_sheet="Payroll YTD",
            row_unit="employee",
            used_by="W-2/W-3 Reconciliation (the payroll year-to-date file)",
            columns=(
                TemplateColumn("employee_id", "employee_id", "id", True, "The employee's number.", width=12),
                TemplateColumn("employee_name", "employee_name", "text", True, "The employee's name.", width=22),
                TemplateColumn(
                    "age",
                    "age",
                    "integer",
                    False,
                    "Age at year end. Enables the catch-up contribution limits.",
                    width=6,
                ),
                amount("federal_wages", "Year-to-date federal taxable wages (W-2 box 1)."),
                amount("federal_withholding", "Year-to-date federal income tax withheld (box 2).", 19),
                amount("ss_wages", "Year-to-date Social Security wages (box 3)."),
                amount("ss_tax_withheld", "Year-to-date Social Security tax withheld (box 4)."),
                amount("medicare_wages", "Year-to-date Medicare wages (box 5)."),
                amount("medicare_tax_withheld", "Year-to-date Medicare tax withheld (box 6).", 21),
                amount("hsa_contributions", "Year-to-date HSA contributions through payroll (box 12 W).", 18),
                TemplateColumn(
                    "hsa_coverage",
                    "hsa_coverage",
                    "choice",
                    False,
                    "The HSA coverage tier, for the contribution limit. Blank is read as none.",
                    choices=HSA_COVERAGE_CHOICES,
                    width=14,
                ),
                amount("retirement_401k", "Year-to-date 401(k) deferrals (box 12 D)."),
                amount("retirement_simple_ira", "Year-to-date SIMPLE IRA deferrals (box 12 S).", 21),
                TemplateColumn(
                    "retirement_plan_type",
                    "retirement_plan_type",
                    "choice",
                    False,
                    "The employee's retirement plan, if any.",
                    choices=RETIREMENT_PLAN_CHOICES,
                    width=20,
                ),
            ),  # fmt: skip
            detector_configs=(),
            example_rows=_w2_payroll_examples,
            notes=(_W2_NOTE, "Choose the tax year on the tool page."),
            input_format="csv",
            request_models=(EmployeePayrollRequest,),
            frontend_parser="components/w2Reconciliation/parseCsv#parsePayrollCsv",
        )
    if file == "drafts":
        return InputTemplate(
            slug="w2_drafts",
            tool="w2_reconciliation",
            title="W-2 Drafts",
            data_sheet="W-2 Drafts",
            row_unit="employee's draft W-2",
            used_by="W-2/W-3 Reconciliation (the optional draft W-2 file)",
            columns=(
                TemplateColumn(
                    "employee_id", "employee_id", "id", True, "The employee's number, as in the payroll file.", width=12
                ),
                amount("box_1_federal_wages", "Box 1: wages, tips, other compensation.", 19),
                amount("box_2_federal_withholding", "Box 2: federal income tax withheld.", 25),
                amount("box_3_ss_wages", "Box 3: Social Security wages."),
                amount("box_4_ss_tax_withheld", "Box 4: Social Security tax withheld.", 21),
                amount("box_5_medicare_wages", "Box 5: Medicare wages and tips.", 20),
                amount("box_6_medicare_tax_withheld", "Box 6: Medicare tax withheld.", 27),
                amount("box_12_code_w_hsa", "Box 12 code W: HSA contributions.", 18),
                amount("box_12_code_d_401k", "Box 12 code D: 401(k) deferrals.", 18),
                amount("box_12_code_s_simple", "Box 12 code S: SIMPLE IRA deferrals.", 20),
            ),  # fmt: skip
            detector_configs=(),
            example_rows=_w2_drafts_examples,
            notes=(_W2_NOTE,),
            input_format="csv",
            request_models=(EmployeeW2DraftRequest,),
            frontend_parser="components/w2Reconciliation/parseCsv#parseW2DraftsCsv",
        )
    return InputTemplate(
        slug="w2_form_941",
        tool="w2_reconciliation",
        title="Form 941 Quarters",
        data_sheet="Form 941 Quarters",
        row_unit="quarter",
        used_by="W-2/W-3 Reconciliation (the optional Form 941 file)",
        columns=(
            TemplateColumn("quarter", "quarter", "integer", True, "1, 2, 3 or 4.", width=9),
            amount("total_federal_wages", "Form 941 line 2: wages, tips and other compensation.", 19),
            amount("total_federal_withholding", "Form 941 line 3: federal income tax withheld.", 25),
            amount("total_ss_wages", "Form 941 line 5a: taxable Social Security wages."),
            amount("total_medicare_wages", "Form 941 line 5c: taxable Medicare wages and tips.", 20),
        ),  # fmt: skip
        detector_configs=(),
        example_rows=_w2_941_examples,
        notes=(_W2_NOTE, "At most four rows. A figure column left out is not compared."),
        input_format="csv",
        request_models=(Form941QuarterRequest,),
        frontend_parser="components/w2Reconciliation/parseCsv#parseForm941Csv",
    )


def _form_1099_vendor_examples(year: int) -> list[list[Any]]:
    return [
        ["V-100", "Example Consulting LLC", "00-0000001", "llc", "10 Sample Avenue", "Exampletown", "NY", "10001"],
        ["V-200", "Example Landlord A", "000-00-0004", "individual", "4 Demo Court", "Exampletown", "NY", "10002"],
        ["V-300", "Example Law Firm Corp", "00-0000003", "corporation", "300 Specimen Plaza", "Sampleville", "NJ",
         "07001"],
    ]  # fmt: skip


def _form_1099_payment_examples(year: int) -> list[list[Any]]:
    return [
        ["V-100", 4500.00, "nonemployee_comp", "ach", date(year, 3, 14), "INV-C-0042"],
        ["V-100", 2250.00, "nonemployee_comp", "ach", date(year, 9, 12), "INV-C-0057"],
        ["V-200", 9600.00, "rents", "check", date(year, 12, 1), "LEASE-DEC"],
        ["V-300", 12000.00, "attorney_fees", "wire", date(year, 6, 30), "LAW-2207"],
    ]


_1099_NOTE = (
    "1099 Vendor Review needs two CSV files: the vendor master and the year's payments. Each has its own "
    "template; vendor_id links them."
)


def _form_1099_template(file: Literal["vendors", "payments"]) -> InputTemplate:
    from routes.form_1099 import (
        PaymentCategoryLiteral,
        PaymentMethodLiteral,
        PaymentRequest,
        VendorEntity,
        VendorRequest,
    )

    if file == "vendors":
        return InputTemplate(
            slug="form_1099_vendors",
            tool="form_1099",
            title="1099 Vendors",
            data_sheet="Vendors",
            row_unit="vendor",
            used_by="1099 Vendor Review (the vendor master file)",
            columns=(
                TemplateColumn("vendor_id", "vendor_id", "id", True, "The vendor's code.", width=11),
                TemplateColumn("vendor_name", "vendor_name", "text", True, "The vendor's legal name.", width=26),
                TemplateColumn(
                    "tin", "tin", "id", False, "The vendor's EIN or SSN. A missing TIN is flagged.", width=13
                ),
                TemplateColumn(
                    "entity_type",
                    "entity_type",
                    "choice",
                    False,
                    "The vendor's tax classification; corporations are generally exempt except "
                    "for attorney fees. Blank or unlisted is read as unknown.",
                    choices=tuple(get_args(VendorEntity)),
                    width=14,
                ),
                TemplateColumn("address_line_1", "address_line_1", "text", False, "Street address.", width=24),
                TemplateColumn("city", "city", "text", False, "City.", width=14),
                TemplateColumn("state", "state", "text", False, "State (2-letter code).", width=7),
                TemplateColumn("postal_code", "postal_code", "id", False, "ZIP code; leading zeros kept.", width=11),
            ),  # fmt: skip
            detector_configs=(),
            example_rows=_form_1099_vendor_examples,
            notes=(_1099_NOTE, "Choose the tax year on the tool page."),
            input_format="csv",
            request_models=(VendorRequest,),
            frontend_parser="components/form1099/parseCsv#parseVendorsCsv",
        )
    return InputTemplate(
        slug="form_1099_payments",
        tool="form_1099",
        title="1099 Payments",
        data_sheet="Payments",
        row_unit="payment",
        used_by="1099 Vendor Review (the payments file)",
        columns=(
            TemplateColumn("vendor_id", "vendor_id", "id", True, "The vendor paid, as in the vendor file.", width=11),
            TemplateColumn("amount", "amount", "amount", True, "The amount paid.", width=12),
            TemplateColumn(
                "payment_category",
                "payment_category",
                "choice",
                False,
                "What the payment was for; it decides the 1099 box and threshold. Blank is read "
                "as nonemployee_comp, anything unlisted as other.",
                choices=tuple(get_args(PaymentCategoryLiteral)),
                width=18,
            ),
            TemplateColumn(
                "payment_method",
                "payment_method",
                "choice",
                False,
                "How it was paid; card and PayPal payments are reported by the processor "
                "(1099-K). Blank is read as check.",
                choices=tuple(get_args(PaymentMethodLiteral)),
                width=16,
            ),
            TemplateColumn("payment_date", "payment_date", "date", False, "The payment date.", width=13),
            TemplateColumn("invoice_number", "invoice_number", "id", False, "The vendor's invoice number.", width=15),
        ),  # fmt: skip
        detector_configs=(),
        example_rows=_form_1099_payment_examples,
        notes=(_1099_NOTE,),
        input_format="csv",
        request_models=(PaymentRequest,),
        frontend_parser="components/form1099/parseCsv#parsePaymentsCsv",
    )


_TEMPLATE_FACTORIES: tuple[Callable[[], InputTemplate], ...] = (
    _tb_template,
    _je_template,
    _ap_template,
    _revenue_template,
    _ar_template,
    _fa_template,
    # Sprint 942
    _payroll_template,
    _inventory_template,
    lambda: _bank_rec_template("bank"),
    lambda: _bank_rec_template("ledger"),
    lambda: _three_way_match_template("po"),
    lambda: _three_way_match_template("invoice"),
    lambda: _three_way_match_template("receipt"),
    lambda: _sampling_template("population"),
    lambda: _sampling_template("results"),
    _currency_template,
    lambda: _sod_template("users"),
    lambda: _sod_template("roles"),
    _intercompany_template,
    lambda: _w2_template("payroll"),
    lambda: _w2_template("drafts"),
    lambda: _w2_template("941"),
    lambda: _form_1099_template("vendors"),
    lambda: _form_1099_template("payments"),
)


@lru_cache(maxsize=1)
def all_templates() -> tuple[InputTemplate, ...]:
    """Every template, in catalog order."""
    return tuple(factory() for factory in _TEMPLATE_FACTORIES)


def get_template(slug: str) -> InputTemplate | None:
    """The template for a tool slug (or alias), or None."""
    for template in all_templates():
        if slug == template.slug or slug in template.aliases:
            return template
    return None


def template_slugs() -> list[str]:
    """Every slug the download route serves, aliases included."""
    slugs: list[str] = []
    for template in all_templates():
        slugs.append(template.slug)
        slugs.extend(template.aliases)
    return slugs


# ─────────────────────────────────────────────────────────────────────
# Workbook builder
# ─────────────────────────────────────────────────────────────────────

_HEADER_FILL = PatternFill("solid", fgColor=OBSIDIAN)
_HEADER_FONT = Font(bold=True, color=OATMEAL)
_HEADER_ALIGN = Alignment(horizontal="center", vertical="center", wrap_text=True)
_HEADER_BORDER = Border(bottom=Side(style="medium", color=SAGE))
_TITLE_FONT = Font(bold=True, size=16, color=OBSIDIAN)
_SUBTITLE_FONT = Font(italic=True, size=10, color="5A5A5A")
_SECTION_FONT = Font(bold=True, size=12, color=SAGE)
_REQUIRED_FONT = Font(bold=True, color=CLAY)
_WRAP = Alignment(wrap_text=True, vertical="top")


def _number_format(template: InputTemplate, column: TemplateColumn) -> str | None:
    formats = _CSV_NUMBER_FORMATS if template.input_format == "csv" else _NUMBER_FORMATS
    return formats.get(column.kind)


def _style_header_row(ws: Worksheet, template: InputTemplate) -> None:
    ws.append(template.headers)
    for index, column in enumerate(template.columns, start=1):
        cell = ws.cell(row=1, column=index)
        cell.fill = _HEADER_FILL
        cell.font = _HEADER_FONT
        cell.alignment = _HEADER_ALIGN
        cell.border = _HEADER_BORDER
        letter = get_column_letter(index)
        dimension = ws.column_dimensions[letter]
        dimension.width = max(column.width, len(column.header) + 4)
        # Column-level format: applies to whatever the user types, without
        # creating empty styled cells that a reader would count as rows.
        number_format = _number_format(template, column)
        if number_format:
            dimension.number_format = number_format
    ws.row_dimensions[1].height = 30
    ws.freeze_panes = "A2"


def _add_dropdowns(ws: Worksheet, template: InputTemplate) -> None:
    for index, column in enumerate(template.columns, start=1):
        if not column.choices:
            continue
        letter = get_column_letter(index)
        validation = DataValidation(
            type="list",
            formula1='"' + ",".join(column.choices) + '"',
            allow_blank=True,
            showDropDown=False,  # openpyxl's inverted flag: False shows the in-cell arrow
            showErrorMessage=True,
            errorStyle="warning",
            errorTitle=column.header,
            error="This value is not in the list. Paciolus may not recognise it.",
            showInputMessage=True,
            promptTitle=column.header,
            prompt="Pick from the list.",
        )
        validation.add(f"{letter}2:{letter}1048576")
        ws.add_data_validation(validation)


def _write_data_sheet(ws: Worksheet, template: InputTemplate) -> None:
    ws.title = template.data_sheet
    ws.sheet_properties.tabColor = SAGE
    _style_header_row(ws, template)
    _add_dropdowns(ws, template)


def _write_example_sheet(ws: Worksheet, template: InputTemplate, year: int) -> None:
    ws.sheet_properties.tabColor = CLAY
    _style_header_row(ws, template)
    for row in template.example_rows(year):
        ws.append(row)
    for index, column in enumerate(template.columns, start=1):
        number_format = _number_format(template, column)
        if not number_format:
            continue
        for row_index in range(2, ws.max_row + 1):
            ws.cell(row=row_index, column=index).number_format = number_format


def _requirement_text(column: TemplateColumn) -> str:
    if column.requirement_note:
        return column.requirement_note
    return "Required" if column.required else "Optional"


def _write_instructions_sheet(ws: Worksheet, template: InputTemplate) -> None:
    ws.sheet_properties.tabColor = OATMEAL
    ws.column_dimensions["A"].width = 26
    ws.column_dimensions["B"].width = 26
    ws.column_dimensions["C"].width = 64
    ws.column_dimensions["D"].width = 44

    ws["A1"] = f"Paciolus — {template.title} input template"
    ws["A1"].font = _TITLE_FONT
    ws["A2"] = f"For: {template.used_by}."
    ws["A2"].font = _SUBTITLE_FONT

    ws["A4"] = "How to use this file"
    ws["A4"].font = _SECTION_FONT
    steps = [
        f'Enter your data on the "{template.data_sheet}" tab, one row per {template.row_unit}, starting in row 2.',
        "Keep the column headers in row 1 exactly as they are. Add nothing above them and do not merge cells.",
        "Fill every required column on every row. Optional columns can be left blank or deleted.",
        "Amounts are plain numbers with a period for decimals (1234.50); no currency symbols are needed.",
    ]
    if template.input_format == "csv":
        # Sprint 942: the tool reads CSV only (parsed in the browser).
        steps += [
            "Dates are written as YYYY-MM-DD.",
            f'This tool reads CSV files. With the "{template.data_sheet}" tab open, use File > Save As > '
            "CSV UTF-8 (Excel saves only the open tab), then upload the .csv on the tool's page.",
            "Or download the CSV template (the header row only) from the tool's page and fill it in.",
        ]
    else:
        steps += [
            "Dates are Excel dates, or text written as YYYY-MM-DD.",
            f'The "{INSTRUCTIONS_SHEET_TITLE}" and "{EXAMPLE_SHEET_TITLE}" tabs are never analysed - '
            "you can leave them in the file when you upload it.",
            "Save as .xlsx and upload the file on the tool's page.",
        ]
    steps.extend(template.notes)
    row = 5
    for step in steps:
        ws.cell(row=row, column=1, value=f"• {step}")
        ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=4)
        ws.cell(row=row, column=1).alignment = _WRAP
        row += 1

    row += 1
    ws.cell(row=row, column=1, value="Columns").font = _SECTION_FONT
    row += 1
    for index, label in enumerate(("Column", "Required?", "What it holds", "Format"), start=1):
        cell = ws.cell(row=row, column=index, value=label)
        cell.fill = _HEADER_FILL
        cell.font = _HEADER_FONT
        cell.alignment = _HEADER_ALIGN
    for column in template.columns:
        row += 1
        ws.cell(row=row, column=1, value=column.header).font = Font(bold=True)
        requirement = ws.cell(row=row, column=2, value=_requirement_text(column))
        if column.required:
            requirement.font = _REQUIRED_FONT
        ws.cell(row=row, column=3, value=column.meaning)
        format_text = _FORMAT_TEXT[column.kind]
        if column.choices:
            format_text = f"{format_text} {', '.join(column.choices)}."
        ws.cell(row=row, column=4, value=format_text)
        for col_index in range(1, 5):
            ws.cell(row=row, column=col_index).alignment = _WRAP

    row += 2
    ws.cell(row=row, column=1, value="The example rows are fictional.").font = _SUBTITLE_FONT
    ws.cell(row=row + 1, column=1, value="Paciolus — paciolus.com").font = _SUBTITLE_FONT


def build_workbook(template: InputTemplate, year: int | None = None) -> Workbook:
    """The template as an openpyxl workbook (data sheet active, guide sheets marked)."""
    reference_year = (year if year is not None else datetime.now(UTC).year) - 1

    wb = Workbook()
    data_ws = wb.active
    assert data_ws is not None
    _write_data_sheet(data_ws, template)
    instructions_ws = wb.create_sheet(INSTRUCTIONS_SHEET_TITLE)
    _write_instructions_sheet(instructions_ws, template)
    example_ws = wb.create_sheet(EXAMPLE_SHEET_TITLE)
    _write_example_sheet(example_ws, template, reference_year)
    wb.active = 0

    # The marker the upload readers look for (shared.template_marker).
    wb.defined_names[TEMPLATE_MARKER_NAME] = DefinedName(
        TEMPLATE_MARKER_NAME, attr_text=f'"{template.slug}"', hidden=True
    )
    for guide in (instructions_ws, example_ws):
        guide.defined_names[GUIDE_SHEET_MARKER_NAME] = DefinedName(
            GUIDE_SHEET_MARKER_NAME, attr_text='"guide"', hidden=True
        )
    wb.custom_doc_props.append(StringProperty(name=TEMPLATE_MARKER_NAME, value=template.slug))

    wb.properties.creator = "Paciolus"
    wb.properties.title = f"Paciolus {template.title} input template"
    return wb


@lru_cache(maxsize=32)
def _cached_template_bytes(slug: str, year: int) -> bytes:
    template = get_template(slug)
    if template is None:
        raise KeyError(slug)
    return workbook_to_bytes(build_workbook(template, year))


def template_bytes(slug: str) -> bytes | None:
    """The template .xlsx for a slug, or None for an unknown slug."""
    template = get_template(slug)
    if template is None:
        return None
    return _cached_template_bytes(template.slug, datetime.now(UTC).year)


# ─────────────────────────────────────────────────────────────────────
# CSV (Sprint 942): for the tools whose upload box reads CSV only
# ─────────────────────────────────────────────────────────────────────

CSV_MEDIA_TYPE = "text/csv; charset=utf-8"


def _csv_cell(column: TemplateColumn, value: Any) -> str:
    if value is None:
        return ""
    if column.kind == "amount" and isinstance(value, (int, float)) and round(value, 2) == value:
        return f"{value:.2f}"
    if isinstance(value, (date, datetime)):
        return value.strftime("%Y-%m-%d")
    return str(value)


def _to_csv(rows: Sequence[Sequence[str]]) -> str:
    from shared.filenames import safe_csv_writer

    buffer = io.StringIO()
    # The repo-wide formula guard: every CSV goes through the escaping writer. The cells are
    # already text, so untyped=True leaves a plain number (an example amount) bare.
    writer = safe_csv_writer(buffer, untyped=True, lineterminator="\r\n")
    writer.writerows(rows)
    return buffer.getvalue()


def template_csv(template: InputTemplate) -> str:
    """The CSV template: the header row only (the file to fill in and upload)."""
    return _to_csv([template.headers])


def example_csv(template: InputTemplate, year: int) -> str:
    """The header row plus the example rows, as CSV text - what a filled-in template holds."""
    rows = [[_csv_cell(column, value) for column, value in zip(template.columns, row, strict=True)]
            for row in template.example_rows(year)]  # fmt: skip
    return _to_csv([template.headers, *rows])


def template_csv_bytes(slug: str) -> bytes | None:
    """The CSV template for a CSV-input tool's slug; None for an unknown or Excel-input slug."""
    template = get_template(slug)
    if template is None or template.input_format != "csv":
        return None
    return template_csv(template).encode("utf-8")
