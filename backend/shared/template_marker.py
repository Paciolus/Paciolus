"""Paciolus input-template marker (Sprint 941).

A Paciolus input template (``shared/input_templates.py``) is one workbook with a data
sheet plus two guide sheets, "Instructions" and "Example". A filled-in template is
uploaded as it is, guide sheets included, so every reader must skip them — the
example rows must never reach an analysis.

The template marks itself twice, and the readers check either mark:

- a hidden workbook-level defined name ``PaciolusTemplate`` (value: the tool slug)
  and the same name as a custom document property — Excel, LibreOffice and
  openpyxl keep both through an open-and-save;
- a hidden *sheet-scoped* defined name ``PaciolusGuideSheet`` on each guide sheet.
  Excel stores it by sheet position and renumbers it when sheets are moved, so a
  renamed or reordered guide sheet is still known.

In a marked workbook a sheet is a guide sheet if it carries the sheet-scoped name
or is titled "Instructions" / "Example". An unmarked workbook — any file a user
built themselves — has no guide sheets: nothing about ordinary uploads changes.

This module only reads workbooks; it is imported by the upload readers
(``shared.upload_pipeline``, ``security_utils``, ``workbook_inspector``,
``audit.pipeline``), so it must stay free of engine imports.
"""

from __future__ import annotations

import io
import logging
from typing import Any

logger = logging.getLogger(__name__)

TEMPLATE_MARKER_NAME = "PaciolusTemplate"
GUIDE_SHEET_MARKER_NAME = "PaciolusGuideSheet"
INSTRUCTIONS_SHEET_TITLE = "Instructions"
EXAMPLE_SHEET_TITLE = "Example"
GUIDE_SHEETS_ONLY_MESSAGE = (
    "This template has only its Instructions and Example tabs. Enter your data on the "
    "template's data sheet, then upload it again."
)
_GUIDE_SHEET_TITLES = frozenset({INSTRUCTIONS_SHEET_TITLE.lower(), EXAMPLE_SHEET_TITLE.lower()})


def is_template_workbook(wb: Any) -> bool:
    """Whether an openpyxl workbook carries the Paciolus template marker."""
    try:
        if TEMPLATE_MARKER_NAME in wb.defined_names:
            return True
    except (AttributeError, TypeError):
        pass
    try:
        return any(getattr(prop, "name", None) == TEMPLATE_MARKER_NAME for prop in wb.custom_doc_props)
    except (AttributeError, TypeError):
        return False


def guide_sheet_names(wb: Any) -> set[str]:
    """Titles of the template guide sheets in an openpyxl workbook (empty when unmarked)."""
    if not is_template_workbook(wb):
        return set()
    guides: set[str] = set()
    for ws in wb.worksheets:
        sheet_names: Any = getattr(ws, "defined_names", None) or {}
        try:
            marked = GUIDE_SHEET_MARKER_NAME in sheet_names
        except TypeError:
            marked = False
        if marked or str(ws.title).strip().lower() in _GUIDE_SHEET_TITLES:
            guides.add(ws.title)
    return guides


def _open_xlsx(file_bytes: bytes) -> Any:
    import openpyxl

    return openpyxl.load_workbook(
        io.BytesIO(file_bytes),
        read_only=True,
        data_only=True,
        keep_vba=False,
        keep_links=False,
    )


def template_guide_sheets(file_bytes: bytes) -> set[str]:
    """Guide-sheet titles of an .xlsx given as bytes; empty when unmarked or unreadable."""
    try:
        wb = _open_xlsx(file_bytes)
    except Exception:  # not an xlsx, or unreadable — the caller's own reader reports that
        return set()
    try:
        return guide_sheet_names(wb)
    finally:
        wb.close()


def template_data_sheet(file_bytes: bytes) -> str | None:
    """The sheet to read in a marked template: the first sheet that is not a guide sheet.

    None for an unmarked workbook (callers keep their usual sheet choice). Codex #436: a
    marked workbook whose only sheets are guide sheets raises ValueError — its example
    rows must never become audit input.
    """
    try:
        wb = _open_xlsx(file_bytes)
    except Exception:
        return None
    try:
        guides = guide_sheet_names(wb)
        if not guides:
            return None
        for ws in wb.worksheets:
            if ws.title not in guides:
                return str(ws.title)
        raise ValueError(GUIDE_SHEETS_ONLY_MESSAGE)
    finally:
        wb.close()


def drop_guide_sheets(file_bytes: bytes, sheet_names: list[str]) -> list[str]:
    """``sheet_names`` without a marked template's guide sheets (unchanged when unmarked)."""
    guides = template_guide_sheets(file_bytes)
    if not guides:
        return list(sheet_names)
    kept = [name for name in sheet_names if name not in guides]
    if len(kept) != len(sheet_names):
        logger.info("Template guide sheets left out of the analysis: %d", len(sheet_names) - len(kept))
    return kept
