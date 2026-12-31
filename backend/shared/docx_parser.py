"""
Paciolus — DOCX (Word Document) Parser

Parses .docx files by extracting tabular data from Word document tables
using the python-docx library. Trial balances embedded in Word documents
are expected to be in table format.

Design:
- Uses python-docx to open the document and iterate over tables
- First table with >= 2 rows is used (row 1 = headers, rest = data)
- DocxMetadata frozen dataclass attached to df.attrs for downstream consumers
- If no usable tables found, raises HTTP 400

Security:
- DOCX is ZIP-based — archive bomb checks reuse _validate_xlsx_archive()
- Binary content read via io.BytesIO — no temp files
- All processing runs inside asyncio.to_thread() + memory_cleanup() at route level
"""

import io
import logging
import zipfile
from dataclasses import dataclass
from typing import Any

import pandas as pd
from fastapi import HTTPException

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class DocxMetadata:
    """Metadata extracted from a DOCX file, attached to df.attrs['docx_metadata']."""

    table_count: int
    table_index: int  # which table was used (0-based)
    original_row_count: int
    original_col_count: int


def _is_docx_zip(file_bytes: bytes) -> bool:
    """Determine whether a PK-signature ZIP file is a DOCX document.

    DOCX files contain a 'word/' directory structure (word/document.xml).
    XLSX files contain 'xl/' and ODS files contain 'content.xml' or ODS mimetype.

    Returns True if the ZIP is DOCX, False otherwise.
    """
    try:
        with zipfile.ZipFile(io.BytesIO(file_bytes)) as zf:
            names = zf.namelist()
            has_word_dir = any(n.startswith("word/") for n in names)
            has_xl_dir = any(n.startswith("xl/") for n in names)
            # DOCX: has word/ directory but NOT xl/ directory
            return has_word_dir and not has_xl_dir
    except zipfile.BadZipFile:
        return False


def _table_text(table: Any) -> list[list[str]]:
    """The text of each row, a merged cell's text repeated in every column (and row) it covers.

    The width of a merged cell is a number in the file, so each row's width is added up and checked
    against the column limit before any cell is read.
    """
    from docx.oxml.ns import qn
    from docx.table import _Cell

    from shared.xlsx_reader import MAX_COL_COUNT, too_many_columns_message

    rows: list[list[str]] = []
    for tr in table._tbl.tr_lst:
        width = sum(tc.grid_span for tc in tr.tc_lst)
        if width > MAX_COL_COUNT:
            raise HTTPException(status_code=400, detail=too_many_columns_message(width))
        cells: list[str] = []
        for tc in tr.tc_lst:
            above = rows[-1][len(cells)] if rows and len(rows[-1]) > len(cells) else ""
            properties = tc.tcPr
            merge = properties.find(qn("w:vMerge")) if properties is not None else None
            continues = merge is not None and merge.get(qn("w:val"), "continue") == "continue"
            text = above if continues else _Cell(tc, table).text.strip()
            cells.extend([text] * tc.grid_span)
        rows.append(cells)
    return rows


def parse_docx(file_bytes: bytes, filename: str) -> pd.DataFrame:
    """Parse DOCX file bytes into a pandas DataFrame by extracting table data.

    Scans all tables in the document and uses the first table that has
    at least one header row and one data row. The first row of the chosen
    table is treated as column headers.
    """
    try:
        from docx import Document
    except ImportError:
        raise HTTPException(
            status_code=500,
            detail="DOCX parsing is not available. The python-docx package is not installed.",
        )

    try:
        doc = Document(io.BytesIO(file_bytes))
    except Exception as e:
        logger.warning("DOCX file open failed [%s]", type(e).__name__)  # No filename/text
        raise HTTPException(
            status_code=400,
            detail="The DOCX file could not be opened. Please verify it is a valid Word document.",
        )

    tables = doc.tables
    if not tables:
        raise HTTPException(
            status_code=400,
            detail="The DOCX file contains no tables. "
            "Please provide a Word document with tabular data, "
            "or use a spreadsheet format (CSV, XLSX) instead.",
        )

    # Find first table with at least 2 rows (header + data)
    chosen_table = None
    chosen_index = 0
    for idx, table in enumerate(tables):
        if len(table.rows) >= 2:
            chosen_table = table
            chosen_index = idx
            break

    if chosen_table is None:
        # Fall back to first table even if it only has headers
        chosen_table = tables[0]
        chosen_index = 0

    header_row, *data_rows = _table_text(chosen_table)

    # Deduplicate headers (Word tables can have merged cells producing duplicates)
    seen: dict[str, int] = {}
    deduped_headers: list[str] = []
    for h in header_row:
        label = h if h else f"Column {len(deduped_headers) + 1}"
        if label in seen:
            seen[label] += 1
            label = f"{label}_{seen[label]}"
        else:
            seen[label] = 0
        deduped_headers.append(label)

    # Extract data rows
    rows: list[dict[str, str]] = []
    for cells in data_rows:
        # Pad or truncate to match header count
        if len(cells) < len(deduped_headers):
            cells.extend([""] * (len(deduped_headers) - len(cells)))
        elif len(cells) > len(deduped_headers):
            cells = cells[: len(deduped_headers)]
        rows.append(dict(zip(deduped_headers, cells)))

    df = pd.DataFrame(rows, columns=deduped_headers)

    # Attach metadata
    metadata = DocxMetadata(
        table_count=len(tables),
        table_index=chosen_index,
        original_row_count=len(df),
        original_col_count=len(df.columns),
    )
    df.attrs["docx_metadata"] = metadata

    return df
