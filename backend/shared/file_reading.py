"""What a reader had to decide about an uploaded file, applied once and said in plain words.

Four things about a file are not certain from its cells, and each has one rule here:

* **Headers**: surrounding spaces are dropped and a repeated header is numbered ("Amount", "Amount.1").
* **Dr/Cr column**: one balance column beside a column of Dr/Cr marks becomes Debit and Credit columns.
* **Date order**: 03/04/2026 is read in the order the rest of its column shows, else month first.
* **Amounts that cannot be read** count as zero, and are counted.

Each function returns notes: short sentences the result carries to the screen and to every export.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping, Sequence
from decimal import Decimal
from typing import Any, Optional

import pandas as pd
from fastapi import HTTPException

from shared.parsing_helpers import (
    DateOrder,
    DayFirstDate,
    date_order,
    is_unreadable_amount,
    is_unreadable_number,
    parse_amount,
)
from shared.plurals import counted, pick

EXAMPLES_SHOWN = 3
NOTES_ATTR = "reading_notes"


class UploadedRows(list[dict]):
    """An upload's rows with the notes made while reading it."""

    def __init__(self, rows: Iterable[dict] = (), notes: Sequence[str] = ()) -> None:
        super().__init__(rows)
        self.notes: list[str] = list(notes)


def reading_notes(rows: object) -> list[str]:
    """The notes the file reader left on ``rows`` (none for rows built by hand)."""
    return list(getattr(rows, "notes", ()))


def first_sheet_note(sheet_names: Sequence[str]) -> str:
    """The note for a legacy .xls, whose first sheet is the one read."""
    return f"The workbook has {len(sheet_names):,} sheets. Only the first, “{sheet_names[0]}”, was read."


# ---------------------------------------------------------------------------
# Headers
# ---------------------------------------------------------------------------


def clean_headers(df: pd.DataFrame) -> list[str]:
    """Give every column its own text header, in place, and say which headers were repeated.

    The numbering is the one pandas gives a CSV, so a workbook and its CSV have the same headers.
    """
    used: set[str] = set()
    names: list[str] = []
    repeated: list[str] = []
    for position, raw in enumerate(df.columns):
        blank = raw is None or (isinstance(raw, float) and raw != raw) or not str(raw).strip()
        base = f"Unnamed: {position}" if blank else str(raw).strip()
        name, number = base, 0
        while name in used:
            number += 1
            name = f"{base}.{number}"
        copy_of = base if number else _numbered_copy_of(base, used)
        if copy_of and copy_of not in repeated:
            repeated.append(copy_of)
        used.add(name)
        names.append(name)
    df.columns = pd.Index(names)
    return [
        f"More than one column is headed “{name}”. The later ones are named “{name}.1” onwards." for name in repeated
    ]


def _numbered_copy_of(name: str, used: set[str]) -> str | None:
    """The header ``name`` repeats, when pandas has numbered it already ("Amount.1" after "Amount")."""
    base, dot, number = name.rpartition(".")
    return base if dot and number.isdigit() and base in used else None


# ---------------------------------------------------------------------------
# One balance column with a Dr/Cr column
# ---------------------------------------------------------------------------

_DEBIT_MARKS = frozenset({"dr", "dr.", "d", "debit"})
_CREDIT_MARKS = frozenset({"cr", "cr.", "c", "credit"})


def _mark(value: object) -> str:
    text = "" if value is None or value != value else str(value).strip().lower()
    if text in _DEBIT_MARKS:
        return "debit"
    return "credit" if text in _CREDIT_MARKS else text


# Headers a bank or ledger export gives its Dr/Cr column. "Type" can also be a transaction type, so
# these count only when every value under them is a Dr/Cr mark.
_MARK_HEADERS = frozenset(
    "dr/cr drcr cr/dr crdr d/c dc c/d debit/credit credit/debit type transaction_type entry_type sign side "
    "indicator nature".split()
)
_AMOUNT_HEADER = re.compile(r"\bamounts?\b|\bamt\b", re.IGNORECASE)
_BALANCE_HEADER = re.compile(r"\bbalance\b", re.IGNORECASE)


def _marked_amount(df: pd.DataFrame) -> tuple[str, str] | None:
    """(amount column, Dr/Cr column) of a file with one amount per row and the side in words."""
    from shared.tb_layout import TBLayoutMode, detect_tb_layout

    names = [str(c) for c in df.columns]
    layout = detect_tb_layout(names)
    if layout.mode is TBLayoutMode.NET_BALANCE_WITH_INDICATOR and layout.debit_column and layout.indicator_column:
        return layout.debit_column, layout.indicator_column
    marked = []
    for name in names:
        if re.sub(r"[\s_-]+", "_", name.strip().lower()).replace("_/_", "/") not in _MARK_HEADERS:
            continue
        marks = {_mark(value) for value in df[name]} - {""}
        if marks and marks <= {"debit", "credit"}:
            marked.append(name)
    others = [name for name in names if name not in marked]
    # A statement often has a running balance as well: the amount is the transaction.
    amounts = [n for n in others if _AMOUNT_HEADER.search(n)] or [n for n in others if _BALANCE_HEADER.search(n)]
    return (amounts[0], marked[0]) if len(marked) == 1 and len(amounts) == 1 else None


def split_marked_balances(df: pd.DataFrame, *, required: bool) -> tuple[pd.DataFrame, list[str]]:
    """Debit and Credit columns in place of one amount column and its Dr/Cr column.

    The mark decides the side. Where every credit in the file is written as a negative number the mark
    only repeats the sign, so the size is used; otherwise a negative amount is on the opposite side. An
    amount whose mark is missing or is not Dr/Cr stays as unreadable text: no side is guessed. A totals
    row needs no mark, and its amount is left out.

    ``required``: the caller cannot use the file any other way, so marks that are not Dr/Cr are refused.
    """
    from shared.intake_utils import is_subtotal_label, is_total_label

    found = None if df.empty else _marked_amount(df)
    if found is None:
        return df, []
    amount_column, mark_column = found
    marks = [_mark(value) for value in df[mark_column]]
    if not any(mark in ("debit", "credit") for mark in marks):
        if not required:
            return df, []
        raise HTTPException(
            status_code=400,
            detail=f"The column “{mark_column}” should say Dr or Cr for each amount in “{amount_column}”, but it "
            "has no such values. Write Dr or Cr on each row, or use separate Debit and Credit columns.",
        )

    raw_amounts = df[amount_column].tolist()
    amounts = [None if is_unreadable_amount(raw) else parse_amount(raw) for raw in raw_amounts]
    credits_written_negative = [a < 0 for a, mark in zip(amounts, marks) if mark == "credit" and a]
    sign_repeats_mark = bool(credits_written_negative) and all(credits_written_negative)

    debit: list[object] = []
    credit: list[object] = []
    for index, (raw, amount, mark) in enumerate(zip(raw_amounts, amounts, marks)):
        if mark == "" and any(is_total_label(cell) or is_subtotal_label(cell) for cell in df.iloc[index]):
            debit.append("")
            credit.append("")
        elif amount is None:
            debit.append(raw if mark != "credit" else "")
            credit.append(raw if mark == "credit" else "")
        elif amount == 0:
            debit.append("")
            credit.append("")
        elif mark not in ("debit", "credit"):
            debit.append(f"{raw} ({mark or 'no Dr/Cr'})")
            credit.append("")
        else:
            net = amount if sign_repeats_mark or mark == "debit" else -amount
            debit.append(str(net) if net > 0 else "")
            credit.append(str(-net) if net < 0 else "")

    position = list(df.columns).index(amount_column)
    out = df.drop(columns=[amount_column, mark_column])
    position = min(position, len(out.columns))
    out.insert(position, "Debit", debit)
    out.insert(position + 1, "Credit", credit)
    return out, [
        f"The amounts in “{amount_column}” were put in Debit or Credit from the Dr/Cr marks in “{mark_column}”."
    ]


# ---------------------------------------------------------------------------
# Dates
# ---------------------------------------------------------------------------


def mark_date_order(rows: list[dict], columns: Iterable[Optional[str]]) -> list[str]:
    """Settle how each date column is written, column by column.

    The cells of a day-first column become :class:`DayFirstDate`: the same text, which ``parse_date``
    reads day first.
    """
    notes: list[str] = []
    for column in dict.fromkeys(c for c in columns if c):
        order = date_order(column, (row.get(column) for row in rows))
        label = f"“{column}”"
        if order is DateOrder.DAY_FIRST or order is DateOrder.DAY_FIRST_MIXED:
            for row in rows:
                value = row.get(column)
                if type(value) is str:
                    row[column] = DayFirstDate(value)
        if order is DateOrder.DAY_FIRST:
            notes.append(f"Dates in {label} were read as day/month/year.")
        elif order is DateOrder.UNSETTLED:
            notes.append(
                f"Dates in {label} could be day/month or month/day. They were read as month/day/year. If that is "
                "wrong, write them as YYYY-MM-DD and run the file again."
            )
        elif order in (DateOrder.MONTH_FIRST_MIXED, DateOrder.DAY_FIRST_MIXED):
            read_as = "month/day/year" if order is DateOrder.MONTH_FIRST_MIXED else "day/month/year"
            notes.append(
                f"{label} has both day/month and month/day dates. A date that could be either was read as {read_as}. "
                "Write them as YYYY-MM-DD and run the file again."
            )
    return notes


# ---------------------------------------------------------------------------
# Amounts
# ---------------------------------------------------------------------------


def unreadable_amounts_note(count: int, column: str, examples: Sequence[str]) -> str:
    shown = ", ".join(f"“{example}”" for example in examples)
    return (
        f"{counted(count, 'value')} in “{column}” could not be read as a number and "
        f"{pick(count, 'counts', 'count')} as zero (for example {shown}). Use a period for decimals and an optional "
        "comma for thousands: 1,234.50."
    )


class UnreadableCells:
    """Counts the unreadable cells of each column, with the first few as examples."""

    def __init__(self) -> None:
        self._found: dict[str, tuple[int, list[str]]] = {}

    def add(self, column: str, value: object) -> None:
        count, examples = self._found.get(column, (0, []))
        text = str(value).strip()[:40]
        if len(examples) < EXAMPLES_SHOWN and text not in examples:
            examples.append(text)
        self._found[column] = (count + 1, examples)

    def notes(self) -> list[str]:
        return [unreadable_amounts_note(count, column, examples) for column, (count, examples) in self._found.items()]


def unreadable_amount_notes(
    rows: Iterable[dict], amounts: Iterable[Optional[str]], numbers: Iterable[Optional[str]] = ()
) -> list[str]:
    """One note per column holding cells that are neither blank nor a number.

    ``amounts`` are read with ``parse_amount``, ``numbers`` (quantities, hours) with ``safe_float``.
    """
    checks: list[tuple[str, Any]] = [(c, is_unreadable_amount) for c in dict.fromkeys(amounts) if c]
    checks += [(c, is_unreadable_number) for c in dict.fromkeys(numbers) if c]
    cells = UnreadableCells()
    for row in rows:
        for column, unreadable in checks:
            if unreadable(row.get(column)):
                cells.add(column, row.get(column))
    return cells.notes()


# ---------------------------------------------------------------------------
# A detected layout, whichever tool detected it
# ---------------------------------------------------------------------------

_AMOUNT_FIELDS = frozenset(
    {
        "amount_column",
        "debit_column",
        "credit_column",
        "gross_pay_column",
        "net_pay_column",
        "deductions_column",
        "rate_column",
        "cost_column",
        "accumulated_depreciation_column",
        "residual_value_column",
        "unit_cost_column",
        "extended_value_column",
        "unit_price_column",
        "selling_price_column",
        "net_book_value_column",
        "total_amount_column",
        "balance_column",
        "credit_limit_column",
    }
)
_NUMBER_FIELDS = frozenset({"hours_column", "quantity_column", "quantity_received_column"})
_DATE_FIELD = re.compile(r"(?:^|_)date_column$|^expected_delivery_column$")


def apply_reading_rules(rows: list[dict], detection: object, file: str = "") -> list[str]:
    """Settle the date order in ``rows`` for the columns ``detection`` found; return every reading note.

    ``file`` starts each note when the tool reads more than one ("Bank statement").
    """
    fields: Mapping[str, Any] = vars(detection)
    notes = [
        *reading_notes(rows),
        *mark_date_order(rows, [v for k, v in fields.items() if _DATE_FIELD.search(k)]),
        *unreadable_amount_notes(
            rows,
            [v for k, v in fields.items() if k in _AMOUNT_FIELDS],
            [v for k, v in fields.items() if k in _NUMBER_FIELDS],
        ),
    ]
    return [f"{file}: {note}" for note in notes] if file else notes


def trial_balance_notes(column_names: Sequence[str], rows: list[dict]) -> list[str]:
    """How a trial balance's rows were read, and its amounts that could not be."""
    from column_detector import detect_columns

    detection = detect_columns(list(column_names))
    return [
        *reading_notes(rows),
        *unreadable_amount_notes(rows, [detection.debit_column, detection.credit_column]),
    ]


# ---------------------------------------------------------------------------
# Credits written with a minus sign
# ---------------------------------------------------------------------------


def credits_are_written_negative(debits: Iterable[object], credits: Iterable[object]) -> bool:
    """True when the file has negative credits, no positive credit and no negative debit.

    The minus sign then only repeats what the column says. With a positive credit in the file, a negative
    one is a reversal; with a negative debit, the file uses signs for reversals.
    """
    found = False
    for value in credits:
        amount = parse_amount(value)
        if amount > 0:
            return False
        found = found or amount < 0
    return found and all(parse_amount(value) >= 0 for value in debits)


def negative_credits_note(credit_column: str) -> str:
    return (
        f"Every amount in “{credit_column}” is zero or negative and no debit is negative, so each "
        "negative amount there is read as a credit, not as a reversal: -500.00 is a credit of 500.00."
    )


def read_negative_credits(df: pd.DataFrame, amount_columns: Optional[tuple[str, str]] = None) -> list[str]:
    """Turn a trial balance's credits, all written negative, into positive ones, in place; return the note.

    ``amount_columns``: the (debit, credit) headers the user mapped. Without them the columns are the ones
    the trial balance detector finds.
    """
    from column_detector import detect_columns

    if amount_columns:
        headers = {str(c).strip().lower(): str(c) for c in df.columns}
        debit, credit = (headers.get(name.strip().lower()) for name in amount_columns)
    else:
        detection = detect_columns([str(c) for c in df.columns])
        debit, credit = detection.debit_column, detection.credit_column
    if not debit or not credit or debit == credit or not {debit, credit} <= set(df.columns):
        return []
    if not credits_are_written_negative(df[debit], df[credit]):
        return []
    if pd.api.types.is_numeric_dtype(df[credit]):
        df[credit] = df[credit].abs()
    else:
        df[credit] = [str(-amount) if (amount := parse_amount(value)) < 0 else value for value in df[credit]]
    return [negative_credits_note(credit)]


# ---------------------------------------------------------------------------
# Money in one column and money out in another
# ---------------------------------------------------------------------------

_DEBIT_WORDS = frozenset({"debit", "debits", "dr"})
_CREDIT_WORDS = frozenset({"credit", "credits", "cr"})
_OUT_WORDS = frozenset(
    {"withdrawal", "withdrawals", "withdrawn", "paid out", "money out", "payment", "payments", "disbursements"}
)
_IN_WORDS = frozenset({"deposit", "deposits", "deposited", "paid in", "money in", "receipt", "receipts"})
_ONE_AMOUNT = re.compile(r"^(?:(?:transaction|trans|net|total|gross|revenue|local|functional) )?(?:amount|amt)$")


def _side(header: str) -> tuple[str, bool] | None:
    """("debit" or "credit", True when the header says which way the money went) for a one-sided column.

    Words that say money out count as "debit" and money in as "credit", as on a bank statement.
    """
    text = re.sub(r"\([^)]*\)|[$£€]", " ", header.lower())
    text = re.sub(r"\b(?:amounts?|amt|usd|gbp|eur|cad|aud)\b", " ", text)
    words = [" ".join(re.split(r"[\s_.-]+", part)).strip() for part in re.split(r"[/&]|\band\b", text)]
    if not words or not all(words):
        return None
    if all(w in _DEBIT_WORDS or w in _OUT_WORDS for w in words):
        return "debit", any(w in _OUT_WORDS for w in words)
    if all(w in _CREDIT_WORDS or w in _IN_WORDS for w in words):
        return "credit", any(w in _IN_WORDS for w in words)
    return None


def _is_one_amount(header: str) -> bool:
    text = re.sub(r"\([^)]*\)|[$£€]", " ", header.lower())
    return bool(_ONE_AMOUNT.match(" ".join(re.split(r"[\s_.-]+", text)).strip()))


class NetAmount:
    """The one signed amount a file with two amount columns is read as."""

    def __init__(self, plus: Optional[str], minus: Optional[str], notes: list[str]) -> None:
        self.plus, self.minus, self.notes = plus, minus, notes
        self.column = f"{plus} less {minus}" if plus and minus else plus or f"Minus {minus}"


def _money_out_note(out_column: str, in_column: Optional[str]) -> str:
    others = f" and no amount in “{in_column}” is negative" if in_column else ""
    return (
        f"Every amount in “{out_column}” is zero or negative{others}, so each negative amount there is read as "
        "money out, not as a reversal: -500.00 is 500.00 paid out."
    )


def net_two_columns(
    rows: list[dict],
    columns: Sequence[str],
    *,
    debit_is_positive: bool,
    result: str,
    one_side: bool = False,
    bank_statement: bool = False,
) -> NetAmount | None:
    """Read a Debit and a Credit column (or Withdrawals and Deposits) as one signed amount.

    Each row gets the net under ``NetAmount.column``. ``debit_is_positive`` is the convention for columns
    headed Debit and Credit; a header that says which way the money went decides for itself. ``result``
    says what a positive amount means, for the note. A file that already has one Amount column, or does
    not have exactly one column a side, is left alone (None). ``one_side``: accept one of the two.

    Credits all written negative are read as credits (``credits_are_written_negative``). Under headers
    that say which way the money went, the money-out column is the ledger's credit side and gets the same
    rule. On a ``bank_statement`` a Debit column is money out too, so it gets that rule under its own name.
    Any other negative amount is a reversal and keeps its sign.
    """
    if any(_is_one_amount(column) for column in columns):
        return None
    sides: dict[str, list[tuple[str, bool]]] = {"debit": [], "credit": []}
    for column in columns:
        side = _side(column)
        if side:
            sides[side[0]].append((column, side[1]))
    debits, credits = sides["debit"], sides["credit"]
    if len(debits) > 1 or len(credits) > 1 or not (debits or credits):
        return None
    if not (debits and credits) and not one_side:
        return None
    says_direction = any(direction for _, direction in (*debits, *credits))
    debit, credit = (side[0][0] if side else None for side in (debits, credits))
    plus, minus = (debit, credit) if debit_is_positive and not says_direction else (credit, debit)

    both = [column for column in (plus, minus) if column]
    repeating, other = (debit, credit) if says_direction else (credit, debit)
    sign_note = None
    if repeating and credits_are_written_negative(
        (row.get(other) for row in rows) if other else (), (row.get(repeating) for row in rows)
    ):
        sign_note = _money_out_note(repeating, other) if says_direction else negative_credits_note(repeating)
    size_only = repeating if sign_note else None
    if not sign_note and not says_direction and debit:
        if credits_are_written_negative(
            (row.get(credit) for row in rows) if credit else (), (r.get(debit) for r in rows)
        ):
            if bank_statement:
                sign_note, size_only = _money_out_note(debit, credit), debit
            else:
                # The rule does not settle this side of a ledger, so the result says how it was read.
                sign_note = (
                    f"Every amount in “{debit}” is zero or negative. Each negative amount there is read as a reversal "
                    "of a debit. If the minus sign only marks a debit, remove it and run the file again."
                )

    def _amount(row: dict, column: Optional[str]) -> Decimal:
        amount = parse_amount(row.get(column)) if column else Decimal("0")
        return abs(amount) if column and column == size_only else amount

    if plus and minus:
        note = f"The amount of each row is “{plus}” less “{minus}”, so {result}."
    elif plus:
        note = f"The amount of each row is “{plus}”, so {result}."
    else:
        note = f"The amount of each row is “{minus}” with a minus sign, so {result}."
    net = NetAmount(plus, minus, [note, *([sign_note] if sign_note else []), *unreadable_amount_notes(rows, both)])
    if net.column not in both:
        for row in rows:
            row[net.column] = _amount(row, plus) - _amount(row, minus)
    elif net.column == size_only:
        for row in rows:
            row[net.column] = _amount(row, net.column)
    return net


def detect_with_net_amount(detect: Any, columns: Sequence[str], net: NetAmount | None) -> Any:
    """``detect(columns)``, with the net amount as the amount column when there is one."""
    if net is None:
        return detect(list(columns))
    detection = detect([*(c for c in columns if c not in (net.plus, net.minus)), "Amount"])
    detection.amount_column = net.column
    detection.all_columns = [*columns, *([net.column] if net.column not in columns else [])]
    detection.detection_notes = [*detection.detection_notes, *net.notes]
    return detection
