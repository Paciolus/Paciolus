"""Excel input templates (Sprint 941).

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

Workbook layout: the data sheet first (active, empty except a styled header row),
then "Instructions" and "Example". The guide sheets are marked
(``shared.template_marker``) so the upload readers never analyse them.

Zero-Storage: the bytes are built in memory (``shared.xlsx_in_memory``), returned and
dropped; nothing is written to disk or stored. The example rows are fictional.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from datetime import UTC, date, datetime
from functools import lru_cache
from typing import Any, Literal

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

ColumnKind = Literal["text", "id", "amount", "date", "integer", "choice"]

_NUMBER_FORMATS: dict[str, str] = {
    "amount": "#,##0.00;-#,##0.00",
    "date": "yyyy-mm-dd",
    "integer": "0",
    "id": "@",  # text, so account codes keep leading zeros
}

_FORMAT_TEXT: dict[str, str] = {
    "text": "Text.",
    "id": "Text or number; leading zeros are kept.",
    "amount": "Number, e.g. 1234.50 or -1234.50. No currency symbols needed.",
    "date": "Excel date, or text as YYYY-MM-DD.",
    "integer": "Whole number.",
    "choice": "Pick from the list.",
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

    @property
    def filename(self) -> str:
        return f"Paciolus_{self.title.replace(' ', '_').replace('/', '-')}_Template.xlsx"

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


_TEMPLATE_FACTORIES: tuple[Callable[[], InputTemplate], ...] = (
    _tb_template,
    _je_template,
    _ap_template,
    _revenue_template,
    _ar_template,
    _fa_template,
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
        number_format = _NUMBER_FORMATS.get(column.kind)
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
        number_format = _NUMBER_FORMATS.get(column.kind)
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
