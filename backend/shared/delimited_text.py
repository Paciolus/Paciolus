"""Read an uploaded CSV, TSV or TXT file into a table without losing or shifting a value.

Every delimited upload goes through :func:`read_delimited`, whichever route receives it:

* The encoding comes from ``shared.text_encoding``.
* A row may end with more delimiters than the header has (``1000 Cash,500,0,``). Empty extra fields are
  dropped; an extra field with a value in it is refused, because the columns no longer line up.
* Every cell is read as text first. A column becomes numeric only when no digit is lost by it, so an
  identifier keeps its leading zeros (``00123``) and its trailing ones (``1000.10``).
* ``NA`` is text (a vendor or an account can be called that) unless the rest of its column is amounts.
"""

from __future__ import annotations

import csv
import io
import re
from typing import Any

import pandas as pd
from fastapi import HTTPException
from pandas._libs.parsers import STR_NA_VALUES

from shared.parsing_helpers import is_unreadable_amount
from shared.text_encoding import text_encodings

NA_TEXT = "NA"
# The markers read as an empty cell: pandas' own list without "NA".
MISSING_MARKERS: tuple[str, ...] = tuple(sorted(STR_NA_VALUES - {NA_TEXT}))

IDENTIFIER_HINTS = frozenset({"account", "acct", "code", "id", "number", "no", "num", "gl"})

# At most 15 digits: a longer number does not survive a float.
_LOSSLESS_NUMBER = re.compile(r"\s*[-+]?(?=(?:\.?\d){1,15}\.?\s*$)(?:0|[1-9]\d*)?(?:\.\d*)?\s*", re.ASCII)
_WHOLE_NUMBER_AS_DECIMAL = re.compile(r"^(\s*[-+]?\d+)\.0\s*$", re.ASCII)


def is_identifier_header(name: object) -> bool:
    """A header that names an account code, an ID or another number that is really a label."""
    lowered = str(name).lower().strip()
    return any(hint in lowered for hint in IDENTIFIER_HINTS)


def read_delimited(
    file_bytes: bytes, sep: str = ",", *, max_rows: int | None = None, as_text: bool = False
) -> pd.DataFrame:
    """The file as a DataFrame of at most ``max_rows`` rows.

    ``as_text`` keeps every column as text (the trial balance reader); otherwise columns that are
    plainly numbers become numeric. Raises pandas' ``EmptyDataError`` / ``ParserError``,
    ``UnicodeDecodeError`` when no encoding fits, and an ``HTTPException`` for a row that has values
    beyond the header's last column.
    """
    encodings = text_encodings(file_bytes)
    for position, encoding in enumerate(encodings):
        try:
            df = _read(file_bytes, sep, encoding, max_rows)
            break
        except UnicodeDecodeError:
            if position == len(encodings) - 1:
                raise
    for column in df.columns:
        df[column] = _blank_na_among_amounts(df[column])
        if not as_text:
            df[column] = _typed(df[column], identifier=is_identifier_header(column))
    return df


def _read(file_bytes: bytes, sep: str, encoding: str, max_rows: int | None) -> pd.DataFrame:
    options: dict[str, Any] = {
        "sep": sep,
        "dtype": str,
        "keep_default_na": False,
        "na_values": list(MISSING_MARKERS),
        "nrows": max_rows,
    }
    if not _first_row_is_longer_than_header(file_bytes, sep, encoding):
        try:
            return pd.read_csv(io.BytesIO(file_bytes), encoding=encoding, **options)
        except pd.errors.EmptyDataError:
            raise
        except pd.errors.ParserError:
            trimmed = _without_empty_extra_fields(file_bytes, sep, encoding, max_rows)
            if trimmed is None:
                raise
            return pd.read_csv(trimmed, **options)
    trimmed = _without_empty_extra_fields(file_bytes, sep, encoding, max_rows)
    return pd.read_csv(trimmed if trimmed is not None else io.BytesIO(file_bytes), **options)


def _records(file_bytes: bytes, sep: str, encoding: str) -> tuple[io.TextIOWrapper, Any]:
    codec = "utf-8-sig" if encoding == "utf-8" else encoding
    stream = io.TextIOWrapper(io.BytesIO(file_bytes), encoding=codec, newline="")
    return stream, csv.reader(stream, delimiter=sep)


def _first_row_is_longer_than_header(file_bytes: bytes, sep: str, encoding: str) -> bool:
    """pandas takes the first field as a row label, and loses it, when this is true."""
    stream, reader = _records(file_bytes, sep, encoding)
    try:
        lengths = []
        for record in reader:
            if record:
                lengths.append(len(record))
            if len(lengths) == 2:
                return lengths[1] > lengths[0]
        return False
    except csv.Error:
        return False
    finally:
        stream.close()


def _quoted(record: list[str], sep: str) -> str:
    """The record as a line for pandas to read back, every value as it was in the file."""
    return sep.join(f'"{field.replace(chr(34), chr(34) * 2)}"' for field in record) + "\n"


def _without_empty_extra_fields(file_bytes: bytes, sep: str, encoding: str, max_rows: int | None) -> io.StringIO | None:
    """The file rewritten with each row cut to the header's length; None if it cannot be read as CSV."""
    stream, reader = _records(file_bytes, sep, encoding)
    out = io.StringIO()
    width = 0
    rows = 0
    try:
        for record in reader:
            if not record:
                continue
            if not width:
                width = len(record)
            else:
                if any(field.strip() for field in record[width:]):
                    raise HTTPException(
                        status_code=400,
                        detail=f"Line {reader.line_num:,} has more values than the header row has columns, so the "
                        "columns do not line up. If an amount contains a comma, put it in quotes or save the file "
                        "as .xlsx.",
                    )
                rows += 1
            out.write(_quoted(record[:width], sep))
            if max_rows is not None and rows >= max_rows:
                break
    except csv.Error:
        return None
    finally:
        stream.close()
    out.seek(0)
    return out


def _blank_na_among_amounts(column: pd.Series) -> pd.Series:
    """ "NA" is an empty cell in a column whose other values are all amounts, and text anywhere else."""
    marked = column == NA_TEXT
    if not marked.any():
        return column
    others = column[~marked].dropna()
    if others.empty or any(is_unreadable_amount(value) for value in others):
        return column
    return column.mask(marked)


def _typed(column: pd.Series, *, identifier: bool) -> pd.Series:
    """The column as numbers when that loses nothing, else its text."""
    values = column.dropna()
    if values.empty:
        return column
    if not values.str.fullmatch(_LOSSLESS_NUMBER).all():
        return column
    if identifier:
        # A number that another program saved as "1001.0" is the identifier 1001.
        return column.str.replace(_WHOLE_NUMBER_AS_DECIMAL, r"\1", regex=True).fillna("")
    return pd.to_numeric(column)
