"""The one reader for legacy Excel (.xls, BIFF) uploads.

Every place that reads a .xls goes through this module, and names the engine
explicitly (``XLS_ENGINE``) instead of relying on pandas' automatic choice.

Reader: xlrd 2.0.x (pinned in requirements.txt; the choice and its measurements are in
docs/compliance/DEPENDENCY_DECISIONS.md). xlrd 2.x reads only .xls, never evaluates a
formula (a formula cell returns the value Excel cached when the file was saved), and
has no macro or external-link support.

Bounded reading: the workbook is opened ``on_demand``, so a sheet's cells are loaded only
when that sheet is asked for. ``sheet_data_rows`` loads one sheet, takes its row count
from the reader's sheet dimensions and unloads it again, so a caller can refuse an
oversized file before any rows become a DataFrame or row dictionaries. ``read_sheet``
then reads at most ``nrows`` data rows of the one sheet it is given.

Errors: a file the reader cannot parse raises ``XlsReadError`` (a ValueError, which the
upload routes turn into a 400 "could not be read" message). A missing reader or any
other import problem is *not* converted: it propagates as ImportError and reaches the
user as a 500, logged as a server error, never as an invalid-file message.
"""

from __future__ import annotations

import logging
import warnings
from typing import Any

import pandas as pd

from shared.delimited_text import MISSING_MARKERS

logger = logging.getLogger(__name__)

#: The pandas engine for .xls. Application code passes this explicitly everywhere.
XLS_ENGINE = "xlrd"


class XlsReadError(ValueError):
    """The .xls file could not be parsed (corrupt, truncated, or not a BIFF workbook)."""


class _NullLog:
    """xlrd writes parse warnings to a log file (stdout by default); keep them out of the output."""

    def write(self, _text: str) -> int:
        return 0

    def flush(self) -> None:
        return None


def _describe(exc: BaseException) -> str:
    # The class name only (the message can quote file content). "XlsReadError" lets
    # shared/error_messages map it to the "could not be read" message.
    return f"XlsReadError ({type(exc).__name__})"


def _reraise_unless_parse_error(exc: BaseException) -> None:
    if isinstance(exc, (ImportError, MemoryError)):
        if isinstance(exc, ImportError):
            logger.exception("The .xls reader could not be imported")
        raise exc


def open_book(file_bytes: bytes) -> Any:
    """Open a .xls workbook without loading any sheet's cells (xlrd ``on_demand``)."""
    try:
        import xlrd
    except ImportError:
        # Propagates: a missing reader is a server error, never an invalid-file message.
        logger.exception("The .xls reader could not be imported")
        raise

    try:
        return xlrd.open_workbook(file_contents=file_bytes, on_demand=True, logfile=_NullLog())
    except Exception as exc:  # noqa: BLE001 — xlrd raises XLRDError, CompDocError, IndexError, struct.error, ...
        _reraise_unless_parse_error(exc)
        raise XlsReadError(_describe(exc)) from exc


def sheet_names(book: Any) -> list[str]:
    return list(book.sheet_names())


def _sheet_index(book: Any, sheet: str | int) -> int:
    if isinstance(sheet, int):
        if sheet < 0 or sheet >= book.nsheets:
            raise XlsReadError(f"XlsReadError (sheet index {sheet} out of range)")
        return sheet
    names = sheet_names(book)
    if sheet not in names:
        # The same wording pandas uses for a missing sheet, so callers see one message.
        raise ValueError(f"Worksheet named '{sheet}' not found")
    return names.index(sheet)


def sheet_dimensions(book: Any, sheet: str | int, *, keep_loaded: bool = False) -> tuple[int, int]:
    """(rows including the header, columns) of one sheet, from the reader's sheet dimensions.

    Loads the sheet's cells into xlrd (bounded by BIFF8 at 65,536 x 256). They are unloaded
    again unless ``keep_loaded`` (a caller about to read this one sheet keeps it, so it is
    not parsed twice); a caller checking several sheets holds only one at a time. No
    DataFrame or row dictionaries are built.
    """
    index = _sheet_index(book, sheet)
    loaded = False
    try:
        ws = book.sheet_by_index(index)
        loaded = True
        return int(ws.nrows), int(ws.ncols)
    except Exception as exc:  # noqa: BLE001
        _reraise_unless_parse_error(exc)
        raise XlsReadError(_describe(exc)) from exc
    finally:
        if not (keep_loaded and loaded):
            try:
                book.unload_sheet(index)
            except Exception:  # noqa: BLE001 — unloading a sheet that never loaded
                pass


def sheet_summary(book: Any, sheet: str | int) -> tuple[int, int, list[Any]]:
    """(rows including the header, columns, header cell values) of one sheet, loaded once."""
    index = _sheet_index(book, sheet)
    try:
        ws = book.sheet_by_index(index)
        header = list(ws.row_values(0)) if ws.nrows > 0 else []
        return int(ws.nrows), int(ws.ncols), header
    except Exception as exc:  # noqa: BLE001
        _reraise_unless_parse_error(exc)
        raise XlsReadError(_describe(exc)) from exc
    finally:
        try:
            book.unload_sheet(index)
        except Exception:  # noqa: BLE001
            pass


def sheet_data_rows(book: Any, sheet: str | int, *, keep_loaded: bool = False) -> int:
    """Data rows (the header row excluded) of one sheet."""
    rows, _cols = sheet_dimensions(book, sheet, keep_loaded=keep_loaded)
    return max(rows - 1, 0)


def data_row_counts(file_bytes: bytes, sheets: list[str] | list[int] | list[str | int]) -> dict[str | int, int]:
    """Data rows of each named sheet, one sheet loaded at a time."""
    book = open_book(file_bytes)
    try:
        return {sheet: sheet_data_rows(book, sheet) for sheet in sheets}
    finally:
        book.release_resources()


def read_sheet(
    book: Any,
    sheet: str | int = 0,
    *,
    nrows: int | None = None,
    dtype: Any = None,
) -> pd.DataFrame:
    """Read one sheet (header + at most ``nrows`` data rows) into a DataFrame."""
    _sheet_index(book, sheet)
    try:
        with warnings.catch_warnings():
            # pandas 3 deprecates its xlrd engine (recorded in DEPENDENCY_DECISIONS.md); the
            # warning would otherwise be logged on every .xls upload.
            warnings.filterwarnings("ignore", message="The xlrd engine is deprecated")
            # Wrapped in an ExcelFile: read_excel releases a workbook it opened itself when it
            # returns, and callers read several sheets from one open (then release it).
            workbook = pd.ExcelFile(book, engine=XLS_ENGINE)
            return pd.read_excel(
                workbook,
                engine=XLS_ENGINE,
                sheet_name=sheet,
                nrows=nrows,
                dtype=dtype,
                keep_default_na=False,
                na_values=list(MISSING_MARKERS),
            )
    except Exception as exc:  # noqa: BLE001
        _reraise_unless_parse_error(exc)
        raise XlsReadError(_describe(exc)) from exc
