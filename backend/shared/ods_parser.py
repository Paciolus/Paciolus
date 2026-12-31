"""
Paciolus — ODS (OpenDocument Spreadsheet) Parser

Parses .ods files via pandas with the odf engine (odfpy).
ODS files are ZIP-based (like XLSX) but contain content.xml instead of xl/.

Design:
- Uses pd.read_excel(engine='odf') for parsing (odfpy backend)
- OdsMetadata frozen dataclass attached to df.attrs for downstream consumers
- Multi-sheet support follows XLSX pattern (default: first sheet)
- ZIP disambiguation: _is_ods_zip() inspects ZIP contents to differentiate ODS vs XLSX

Security:
- Archive bomb checks reuse _validate_xlsx_archive() (both are ZIP containers)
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

from shared.file_reading import NOTES_ATTR, first_sheet_note
from shared.xlsx_reader import MAX_CELL_COUNT, MAX_COL_COUNT, TOO_MANY_CELLS_MESSAGE, too_many_columns_message

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class OdsMetadata:
    """Metadata extracted from an ODS file, attached to df.attrs['ods_metadata']."""

    sheet_name: str
    sheet_count: int
    original_row_count: int
    original_col_count: int


def _is_ods_zip(file_bytes: bytes) -> bool:
    """Determine whether a PK-signature ZIP file is an ODS document.

    ODS files contain either:
    - A 'mimetype' entry with 'opendocument.spreadsheet' content
    - A 'content.xml' entry (fallback for minimal ODS files)

    XLSX files contain an 'xl/' directory structure.

    Returns True if the ZIP is ODS, False otherwise.
    """
    try:
        with zipfile.ZipFile(io.BytesIO(file_bytes)) as zf:
            names = zf.namelist()

            # Primary check: mimetype file with ODS content
            if "mimetype" in names:
                try:
                    mimetype_content = zf.read("mimetype").decode("utf-8", errors="ignore").strip()
                    if "opendocument.spreadsheet" in mimetype_content:
                        return True
                except (KeyError, zipfile.BadZipFile):
                    pass

            # Fallback: content.xml present AND no xl/ directory AND mimetype
            # file is absent (some ODS generators omit it). If mimetype exists
            # but didn't match, this is NOT an ODS file.
            has_content_xml = "content.xml" in names
            has_xl_dir = any(n.startswith("xl/") for n in names)
            has_mimetype = "mimetype" in names

            if has_content_xml and not has_xl_dir and not has_mimetype:
                return True

            return False

    except zipfile.BadZipFile:
        return False


def _refuse_oversized_sheet(document: Any, sheet_name: str) -> None:
    """Count the first sheet's rows and cells before any is built.

    One cell or row element can stand for many (``number-columns-repeated``), so a small file can
    describe a very large sheet. Blank cells after a row's last value, and blank rows after the last
    filled one, are not read and do not count.
    """
    from odf.namespaces import OFFICENS, TABLENS
    from odf.table import CoveredTableCell, Table, TableCell, TableRow

    def _repeat(element: Any, name: str) -> int:
        return int(element.attributes.get((TABLENS, name), 1))

    table = next((t for t in document.getElementsByType(Table) if t.getAttribute("name") == sheet_name), None)
    if table is None:
        return
    widest = rows_read = blank_rows = 0
    cell_kinds = (TableCell().qname, CoveredTableCell().qname)
    for row in table.getElementsByType(TableRow):
        width = position = 0
        for cell in row.childNodes:
            if getattr(cell, "qname", None) not in cell_kinds:
                continue
            position += _repeat(cell, "number-columns-repeated")
            if cell.hasChildNodes() or (OFFICENS, "value-type") in cell.attributes:
                width = position
        if width > MAX_COL_COUNT:
            raise HTTPException(status_code=400, detail=too_many_columns_message(width))
        rows = _repeat(row, "number-rows-repeated")
        if not width:
            blank_rows += rows
            continue
        widest = max(widest, width)
        rows_read += blank_rows + rows
        blank_rows = 0
        if rows_read * widest > MAX_CELL_COUNT:
            raise HTTPException(status_code=400, detail=TOO_MANY_CELLS_MESSAGE)


def parse_ods(file_bytes: bytes, filename: str) -> pd.DataFrame:
    """Parse ODS file bytes into a pandas DataFrame.

    Reads the first sheet by default. Attaches OdsMetadata to df.attrs.
    """
    try:
        excel_file = pd.ExcelFile(io.BytesIO(file_bytes), engine="odf")
    except Exception as e:
        logger.warning("ODS file open failed [%s]", type(e).__name__)  # No filename/text
        raise HTTPException(
            status_code=400,
            detail="The ODS file could not be opened. Please verify it is a valid OpenDocument Spreadsheet.",
        )

    try:
        sheet_names = excel_file.sheet_names
        if not sheet_names:
            raise HTTPException(
                status_code=400,
                detail="The ODS file contains no sheets. Please provide a file with at least one sheet.",
            )

        # Read first sheet
        first_sheet = sheet_names[0]
        _refuse_oversized_sheet(excel_file.book, first_sheet)
        try:
            df = pd.read_excel(excel_file, sheet_name=first_sheet, engine="odf")
        except Exception as e:
            logger.warning("ODS sheet parse failed [%s]", type(e).__name__)
            raise HTTPException(
                status_code=400,
                detail=f"Could not read sheet '{first_sheet}' from the ODS file. "
                "Please verify the file contains valid spreadsheet data.",
            )

        # Attach metadata
        metadata = OdsMetadata(
            sheet_name=first_sheet,
            sheet_count=len(sheet_names),
            original_row_count=len(df),
            original_col_count=len(df.columns),
        )
        df.attrs["ods_metadata"] = metadata
        if len(sheet_names) > 1:
            df.attrs[NOTES_ATTR] = [first_sheet_note(sheet_names)]

        return df

    finally:
        excel_file.close()
