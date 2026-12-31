"""Read one sheet of an uploaded .xlsx workbook, the same way for every route.

The sheet read is the one the workbook opens on; a Paciolus input template is read from its data
sheet instead of its guide tabs. When the workbook has other sheets, the result says which one was read.

A row is checked against the column limit as it is read, before the next one is, and the cells are
counted as they arrive, so a small file cannot unpack into a very large table.
"""

from __future__ import annotations

import io
import itertools
from typing import Any

import pandas as pd
from fastapi import HTTPException

from shared.delimited_text import MISSING_MARKERS

MAX_COL_COUNT = 1_000
# Rows times columns. The largest row limit is 150,000 rows, so this allows 130 columns even there.
MAX_CELL_COUNT = 20_000_000

_MISSING = frozenset(MISSING_MARKERS)

TOO_MANY_CELLS_MESSAGE = (
    f"The sheet has more than {MAX_CELL_COUNT:,} cells (rows times columns). Please remove the columns you do not need."
)
NO_HEADER_ROW_MESSAGE = "Uploaded workbook contains no header row."


def too_many_columns_message(count: int) -> str:
    return (
        f"The file contains {count:,} columns, which exceeds the maximum of {MAX_COL_COUNT:,}. "
        "Please reduce the number of columns."
    )


def open_workbook(file_bytes: bytes) -> Any:
    """Open read-only: cached formula results, no macros, no external links."""
    import openpyxl

    return openpyxl.load_workbook(
        io.BytesIO(file_bytes), read_only=True, data_only=True, keep_vba=False, keep_links=False
    )


def sheet_to_read(wb: Any) -> tuple[Any, str | None]:
    """The worksheet to read when the user picked none, and a note naming it if there are others."""
    from shared.template_marker import GUIDE_SHEETS_ONLY_MESSAGE, guide_sheet_names

    guides = guide_sheet_names(wb)
    sheets = [sheet for sheet in wb.worksheets if sheet.title not in guides]
    if not sheets:
        # Never read the Example tab's fictional rows as the upload.
        raise HTTPException(status_code=400, detail=GUIDE_SHEETS_ONLY_MESSAGE)
    active = wb.active
    sheet = next((s for s in sheets if active is not None and s.title == active.title), sheets[0])
    if len(sheets) == 1:
        return sheet, None
    return sheet, (
        f"The workbook has {len(sheets):,} sheets. Only the sheet “{sheet.title}”, the one it opens on, was read."
    )


def _cell_text(value: object) -> object:
    """A cell as text, a missing one as None. A whole number has no decimal point: 1000, not 1000.0."""
    if value is None or value in _MISSING:
        return None
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value)


def read_sheet(ws: Any, *, max_rows: int | None = None, as_text: bool = False) -> pd.DataFrame:
    """The sheet's first row as headers and at most ``max_rows`` rows under it. Headers are as in the file."""
    # Without the recorded dimensions each row is as wide as its own last cell.
    ws.reset_dimensions()
    rows: list[list[Any]] = []
    width = 0
    last_filled = -1
    limit = None if max_rows is None else max_rows + 1
    for index, values in enumerate(itertools.islice(ws.iter_rows(values_only=True), limit)):
        if len(values) > MAX_COL_COUNT:
            raise HTTPException(status_code=400, detail=too_many_columns_message(len(values)))
        row = list(values)
        while row and row[-1] is None:
            row.pop()
        if row:
            width = max(width, len(row))
            last_filled = index
            if width * (index + 1) > MAX_CELL_COUNT:
                raise HTTPException(
                    status_code=400,
                    detail=TOO_MANY_CELLS_MESSAGE,
                )
        rows.append([_cell_text(value) for value in row] if as_text and index else row)
    if not rows or not rows[0] and last_filled < 0:
        raise HTTPException(status_code=400, detail=NO_HEADER_ROW_MESSAGE)
    header, body = rows[0], rows[1 : last_filled + 1]
    columns = header + [None] * (width - len(header))
    for row in body:
        row.extend([None] * (width - len(row)))
    df = pd.DataFrame(body, columns=range(width), dtype=str if as_text and body else None)
    df.columns = pd.Index(columns)
    return df
