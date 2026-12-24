"""Upload validation + parsing pipeline.

Ten-step defense from request ingress through DataFrame materialization:

  Request → MaxBodySizeMiddleware (110 MB global)
    → validate_file_size():
      1. Extension check (.csv, .xlsx, .xls, .tsv, .txt, .ofx, .qbo, .iif,
         .pdf, .ods, .docx)
      2. Content-Type check (all allowed MIME types)
      3. Chunked read with 100 MB per-file limit
      4. Empty file detection
      5. Magic byte validation (PK / OLE / binary rejection)
      6. XLSX archive inspection:
         a. ZIP entry count ≤ 10,000
         b. No nested archives
         c. Total uncompressed ≤ 1 GB
         d. Compression ratio ≤ 100:1
         e. XML bomb scan (no <!DOCTYPE> or <!ENTITY>)
    → parse_uploaded_file_by_format():
      7. Row count ≤ the tool's limit (shared/row_limits.py), counted on a bounded read
      8. Column count ≤ 1,000
      9. Cell length ≤ 100,000 chars
      10. Formula injection sanitization (CWE-1236, on export)
"""

from __future__ import annotations

import asyncio
import io
import itertools
import logging
import math
import os
import zipfile
import zlib
from collections import Counter
from collections.abc import Generator
from contextlib import contextmanager

import pandas as pd
from fastapi import HTTPException, UploadFile

from security_utils import clear_memory, log_secure_operation
from shared.file_formats import (
    ALLOWED_CONTENT_TYPES,
    ALLOWED_EXTENSIONS,
    XLS_MAGIC,
    XLSX_MAGIC,
    FileFormat,
    detect_format,
    get_active_extensions_display,
)
from shared.parse_concurrency import limit_parse_concurrency
from shared.row_limits import (
    DEFAULT_MAX_ROWS,
    TRIAL_BALANCE,
    max_rows_for,
    refuse_rows_over,
    row_limit_message,
)
from shared.text_encoding import bom_encoding, decode_text, text_encodings

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Limits
# ---------------------------------------------------------------------------

MAX_FILE_SIZE_BYTES = 100 * 1024 * 1024
MAX_FILE_SIZE_MB = 100
# Row limits are per tool and live in shared/row_limits.py (pre-launch order 20).
MAX_COL_COUNT = 1_000
MAX_CELL_LENGTH = 100_000

# Archive bomb detection limits (XLSX, ODS and DOCX are ZIP containers)
MAX_ZIP_ENTRIES = 10_000
# Sprint 840 (S7): the first limits were 1 GB uncompressed at 100:1, so a 10 MB
# upload could expand to 1 GB of XML before parsing began. Measured on a
# 50,000-row, 6-column ledger (2026-10-24): openpyxl peaks at ~6x the XLSX's
# XML size (15 MB -> 98 MB) and real XLSX compresses 10-13:1; odfpy builds a
# full DOM and peaks at ~19x (37 MB -> 706 MB), and real ODS compresses ~37:1.
# The caps keep the worst-case parse near 1-1.3 GB on either path.
MAX_ZIP_UNCOMPRESSED_BYTES = 200 * 1024 * 1024
MAX_COMPRESSION_RATIO = 50
MAX_ODS_UNCOMPRESSED_BYTES = 50 * 1024 * 1024
MAX_ODS_COMPRESSION_RATIO = 100  # ODS legitimately runs near 37:1

# XML bomb detection (billion laughs / entity expansion attacks)
_XML_HEADER_SCAN_SIZE = 8192
_XML_SCAN_EXTENSIONS = (".xml", ".rels", ".vml")
_XML_BOMB_PATTERNS = (b"<!doctype", b"<!entity")

# Backward-compat aliases (existing code references underscore-prefixed names)
_XLSX_MAGIC = XLSX_MAGIC
_XLS_MAGIC = XLS_MAGIC


# ---------------------------------------------------------------------------
# XLSX archive inspection
# ---------------------------------------------------------------------------


def _scan_xlsx_xml_for_bombs(zf: zipfile.ZipFile, entries: list[zipfile.ZipInfo]) -> None:
    """Scan XML entries inside an XLSX ZIP for entity-expansion attacks.

    OOXML (ISO/IEC 29500) does NOT use DTDs. Legitimate XLSX files never
    contain ``<!DOCTYPE>`` or ``<!ENTITY>``. Scanning raw bytes before the
    XML parser touches them has zero false positives.
    """
    for entry in entries:
        entry_lower = entry.filename.lower()
        if not entry_lower.endswith(_XML_SCAN_EXTENSIONS):
            continue
        try:
            with zf.open(entry.filename) as f:
                header = f.read(_XML_HEADER_SCAN_SIZE).lower()
            for pattern in _XML_BOMB_PATTERNS:
                if pattern in header:
                    log_secure_operation(
                        "xml_bomb_detected",
                        f"XML bomb pattern {pattern!r} in '{entry.filename}'",
                    )
                    raise HTTPException(
                        status_code=400,
                        detail="The file contains prohibited XML constructs "
                        "(DTD/entity declarations) and cannot be processed.",
                    )
        except (zlib.error, KeyError):
            log_secure_operation("corrupted_xml_entry", f"Corrupted ZIP entry '{entry.filename}'")
            raise HTTPException(
                status_code=400,
                detail="The file contains a corrupted XML entry and cannot be processed.",
            )


def _validate_xlsx_archive(file_bytes: bytes, filename: str) -> None:
    """Inspect a ZIP container (XLSX/ODS/DOCX) for archive-bomb indicators."""
    is_ods = filename.lower().endswith(".ods")
    max_uncompressed = MAX_ODS_UNCOMPRESSED_BYTES if is_ods else MAX_ZIP_UNCOMPRESSED_BYTES
    max_ratio = MAX_ODS_COMPRESSION_RATIO if is_ods else MAX_COMPRESSION_RATIO
    try:
        with zipfile.ZipFile(io.BytesIO(file_bytes)) as zf:
            entries = zf.infolist()

            if len(entries) > MAX_ZIP_ENTRIES:
                log_secure_operation(
                    "archive_bomb_entries",
                    f"ZIP has {len(entries)} entries (limit {MAX_ZIP_ENTRIES})",
                )
                raise HTTPException(
                    status_code=400,
                    detail=f"The file contains {len(entries):,} archive entries, "
                    f"exceeding the maximum of {MAX_ZIP_ENTRIES:,}.",
                )

            total_compressed = 0
            total_uncompressed = 0

            for entry in entries:
                entry_lower = entry.filename.lower()
                if entry_lower.endswith((".zip", ".gz", ".tar", ".7z", ".rar", ".bz2")):
                    log_secure_operation(
                        "nested_archive_detected",
                        f"Nested archive '{entry.filename}' found",
                    )
                    raise HTTPException(
                        status_code=400,
                        detail="The file contains nested archives, which are not permitted.",
                    )

                total_compressed += entry.compress_size
                total_uncompressed += entry.file_size

            if total_uncompressed > max_uncompressed:
                log_secure_operation(
                    "archive_bomb_size",
                    f"ZIP uncompressed size {total_uncompressed} exceeds limit",
                )
                raise HTTPException(
                    status_code=400,
                    detail="The file's uncompressed content exceeds the maximum allowed size.",
                )

            if total_compressed > 0:
                ratio = total_uncompressed / total_compressed
                if ratio > max_ratio:
                    log_secure_operation(
                        "archive_bomb_ratio",
                        f"Compression ratio {ratio:.1f}:1 exceeds limit of {max_ratio}:1",
                    )
                    raise HTTPException(
                        status_code=400,
                        detail="The file has a suspiciously high compression ratio and may be malformed.",
                    )

            _scan_xlsx_xml_for_bombs(zf, entries)

    except zipfile.BadZipFile:
        raise HTTPException(
            status_code=400,
            detail="The .xlsx file is not a valid ZIP archive. Please verify the file is a valid Excel workbook.",
        )


XLS_CONTAINER_INVALID_MESSAGE = (
    "The .xls file is not a valid Excel 97-2003 workbook. Please verify the file is a valid Excel workbook."
)


def _validate_xls_container(file_bytes: bytes) -> None:
    """Open a legacy .xls's container and workbook globals, as the .xlsx ZIP check does for .xlsx.

    Pre-launch order 24 (11D): a truncated file or an OLE container with no Workbook stream
    is refused at upload, like a broken .xlsx archive, instead of with a different message on
    each route. Only the container and workbook globals are parsed (no sheet is loaded). A
    missing reader is not caught: it is a server error, never an invalid-file message.
    """
    from shared import xls_reader

    try:
        xls_reader.open_book(file_bytes).release_resources()
    except xls_reader.XlsReadError as exc:
        log_secure_operation("xls_container_invalid", f"Legacy .xls could not be opened ({exc})")
        raise HTTPException(status_code=400, detail=XLS_CONTAINER_INVALID_MESSAGE)


# ---------------------------------------------------------------------------
# Content sniff
# ---------------------------------------------------------------------------


def _sniff_text_format(file_bytes: bytes, declared_extension: str) -> bool:
    """Lightweight content validation for text-based upload formats."""
    header = file_bytes[:512]
    if not header:
        return True

    try:
        header_text = header.decode("utf-8", errors="replace")
    except Exception:
        header_text = ""

    ext = declared_extension.lower()

    if ext in (".csv", ".tsv", ".txt"):
        # Sprint 925 (QE-6): UTF-16/32 text has NUL bytes by design; check the decoded text instead.
        codec = bom_encoding(header)
        if codec:
            return "\x00" not in header.decode(codec, errors="ignore")
        return b"\x00" not in header

    if ext == ".qbo":
        upper = header_text.upper()
        return "OFXHEADER" in upper or "<OFX" in upper

    if ext == ".ofx":
        upper = header_text.upper()
        return "OFXHEADER" in upper or "<OFX>" in upper

    if ext == ".iif":
        return header_text.lstrip("\ufeff").startswith("!")

    return True


# ---------------------------------------------------------------------------
# validate_file_size — ingress gate
# ---------------------------------------------------------------------------


def _check_upload_headers(file: UploadFile) -> tuple[str, str]:
    """Extension and content-type checks (no bytes read). Returns (lower-case filename, extension)."""
    filename = (file.filename or "").lower()
    ext = os.path.splitext(filename)[1]

    detected = detect_format(filename=file.filename, content_type=file.content_type)
    logger.debug(
        "File format detection: %s (confidence=%s, source=%s)",
        detected.format,
        detected.confidence,
        detected.source,
    )
    if ext and ext not in ALLOWED_EXTENSIONS:
        log_secure_operation("file_type_rejected", f"Rejected file with extension: {ext}")
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type '{ext}'. Please upload a {get_active_extensions_display()} file.",
        )

    content_type = (file.content_type or "").lower()
    if content_type and content_type not in ALLOWED_CONTENT_TYPES:
        log_secure_operation(
            "content_type_rejected",
            f"Rejected content type: {content_type} for file: {file.filename}",
        )
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type. Please upload a {get_active_extensions_display()} file.",
        )

    return filename, ext


def _refuse_oversize(file: UploadFile, size: int) -> None:
    if size > MAX_FILE_SIZE_BYTES:
        log_secure_operation(
            "file_size_exceeded",
            f"File {file.filename} exceeds {MAX_FILE_SIZE_MB}MB limit",
        )
        raise HTTPException(
            status_code=413,
            detail=f"File size exceeds maximum allowed size of {MAX_FILE_SIZE_MB}MB. "
            f"Please reduce file size or split into smaller files.",
        )


async def validate_file_size(file: UploadFile) -> bytes:
    """Read uploaded file with size, content-type, and extension validation."""
    filename, ext = _check_upload_headers(file)

    # Sprint 1013: one bounded read straight into bytes. The multipart parser has already
    # buffered the part in memory; the old loop copied it again into a bytearray and then a
    # third time into bytes. Reading one byte past the limit shows an oversized file without
    # reading the rest of it.
    if isinstance(file.size, int):
        _refuse_oversize(file, file.size)
    file_bytes = await file.read(MAX_FILE_SIZE_BYTES + 1)
    _refuse_oversize(file, len(file_bytes))

    # Sprint 890 (15E step 3): reading needs the event loop; validating does not. The checks
    # below open ZIP entries and decompress XML, so they run in the thread pool.
    await asyncio.to_thread(validate_upload_bytes, file_bytes, ext, filename, file.filename)
    return file_bytes


async def validate_upload_contents(file: UploadFile, file_bytes: bytes) -> bytes:
    """``validate_file_size`` for bytes the route has already read (Sprint 892, 17A step 3).

    The trial balance route reads the whole upload to hash it for de-duplication; it used to
    rewind and have ``validate_file_size`` read it again. The checks and their order are the same:
    headers, size, then the content checks in the thread pool.
    """
    filename, ext = _check_upload_headers(file)
    _refuse_oversize(file, len(file_bytes))
    await asyncio.to_thread(validate_upload_bytes, file_bytes, ext, filename, file.filename)
    return file_bytes


def validate_upload_bytes(file_bytes: bytes, ext: str, filename: str, original_filename: str | None) -> None:
    """Synchronous content checks for an upload already read into memory (Sprint 890, 15E step 3).

    Empty file, file signature against the extension, text-format sniffing, and the ZIP / XML bomb
    scan for ZIP-based formats. Raises HTTPException exactly as ``validate_file_size`` always did.
    """
    if len(file_bytes) == 0:
        raise HTTPException(status_code=400, detail="The uploaded file is empty. Please select a file with data.")

    # File signature (magic byte) validation
    if ext == ".xlsx":
        if not file_bytes.startswith(_XLSX_MAGIC):
            log_secure_operation("magic_byte_mismatch", "File has .xlsx extension but invalid ZIP signature")
            raise HTTPException(
                status_code=400,
                detail="File content does not match .xlsx format. Please verify the file is a valid Excel workbook.",
            )
    elif ext == ".xls":
        if not file_bytes.startswith(_XLS_MAGIC):
            log_secure_operation("magic_byte_mismatch", "File has .xls extension but invalid OLE signature")
            raise HTTPException(
                status_code=400,
                detail="File content does not match .xls format. Please verify the file is a valid Excel workbook.",
            )
        _validate_xls_container(file_bytes)
    elif ext == ".ods":
        if not file_bytes.startswith(_XLSX_MAGIC):
            log_secure_operation("magic_byte_mismatch", "File has .ods extension but invalid ZIP signature")
            raise HTTPException(
                status_code=400,
                detail="File content does not match ODS format. Please verify the file is a valid OpenDocument Spreadsheet.",
            )
    elif ext == ".docx":
        if not file_bytes.startswith(_XLSX_MAGIC):
            log_secure_operation("magic_byte_mismatch", "File has .docx extension but invalid ZIP signature")
            raise HTTPException(
                status_code=400,
                detail="File content does not match DOCX format. Please verify the file is a valid Word document.",
            )
    elif ext == ".pdf":
        if not file_bytes.startswith(b"%PDF"):
            log_secure_operation("magic_byte_mismatch", "File has .pdf extension but missing %PDF signature")
            raise HTTPException(
                status_code=400,
                detail="File content does not match PDF format. Please verify the file is a valid PDF document.",
            )
    elif ext in (".qbo", ".ofx", ".iif"):
        if file_bytes.startswith(_XLSX_MAGIC) or file_bytes.startswith(_XLS_MAGIC):
            log_secure_operation("magic_byte_mismatch", f"File appears to be a binary spreadsheet, not {ext}")
            raise HTTPException(
                status_code=400,
                detail="File appears to be a binary spreadsheet. Please provide a valid text-based file.",
            )
    elif ext in (".csv", ".tsv", ".txt") or not ext:
        if file_bytes.startswith(_XLSX_MAGIC) or file_bytes.startswith(_XLS_MAGIC):
            log_secure_operation(
                "magic_byte_mismatch",
                f"File appears to be a binary spreadsheet, not {ext or 'text'}",
            )
            raise HTTPException(
                status_code=400,
                detail="File appears to be a binary spreadsheet. "
                "Please use the correct .xlsx or .xls extension, "
                "or provide a valid text-based file.",
            )

    if ext in (".csv", ".tsv", ".txt", ".qbo", ".ofx", ".iif"):
        if not _sniff_text_format(file_bytes, ext):
            log_secure_operation(
                "content_sniff_rejected",
                f"File '{original_filename}' content inconsistent with declared extension {ext}",
            )
            raise HTTPException(
                status_code=400,
                detail="The uploaded file content does not match the expected format for "
                f"'{ext}' files. Please verify the file and try again.",
            )

    if file_bytes.startswith(_XLSX_MAGIC):
        _validate_xlsx_archive(file_bytes, filename)


# ---------------------------------------------------------------------------
# memory_cleanup — post-processing context manager
# ---------------------------------------------------------------------------


@contextmanager
def memory_cleanup() -> Generator[None, None, None]:
    """Context manager guaranteeing gc.collect() after CPU-bound file processing."""
    try:
        yield
    finally:
        clear_memory()


# ---------------------------------------------------------------------------
# Format-specific parsers
# ---------------------------------------------------------------------------


def _row_cap(max_rows: int | None) -> int | None:
    """Records to read from a delimited text file: one past the limit shows it is exceeded."""
    return None if max_rows is None else max_rows + 1


def _refuse_rows_past_limit(df: pd.DataFrame, max_rows: int | None, tool: str | None = None) -> None:
    """Refuse a file on its actual row count, read bounded (Sprint 993, pre-launch order 20).

    The read stops at ``max_rows + 1`` rows, so the full count of an oversized file is
    never known; the message says "more than" instead of an estimate. The message is
    ``row_limits.row_limit_message``, the same for every format and every check.
    """
    refuse_rows_over(len(df), max_rows, tool)


def _parse_csv(file_bytes: bytes, filename: str, max_rows: int | None = None, tool: str | None = None) -> pd.DataFrame:
    """Parse CSV bytes: a UTF-16/32 byte-order mark decides, else UTF-8 → Latin-1 (Sprint 925)."""
    df = None
    for encoding in text_encodings(file_bytes):
        try:
            df = pd.read_csv(io.BytesIO(file_bytes), encoding=encoding, nrows=_row_cap(max_rows))
            break
        except UnicodeDecodeError:
            continue
        except pd.errors.EmptyDataError:
            raise HTTPException(
                status_code=400,
                detail="The uploaded file appears to be empty or has no readable columns.",
            )
        except pd.errors.ParserError:
            raise HTTPException(
                status_code=400,
                detail="The CSV file format is invalid. Please verify it is a properly formatted CSV file.",
            )
    if df is None:
        raise HTTPException(
            status_code=400,
            detail="The file contains characters that could not be decoded. Try saving the file as UTF-8 CSV.",
        )
    _refuse_rows_past_limit(df, max_rows, tool)
    return df


def _parse_tsv(file_bytes: bytes, filename: str, max_rows: int | None = None, tool: str | None = None) -> pd.DataFrame:
    """Parse TSV bytes: a UTF-16/32 byte-order mark decides, else UTF-8 → Latin-1 (Sprint 925)."""
    df = None
    for encoding in text_encodings(file_bytes):
        try:
            df = pd.read_csv(io.BytesIO(file_bytes), sep="\t", encoding=encoding, nrows=_row_cap(max_rows))
            break
        except UnicodeDecodeError:
            continue
        except pd.errors.EmptyDataError:
            raise HTTPException(
                status_code=400,
                detail="The uploaded file appears to be empty or has no readable columns.",
            )
        except pd.errors.ParserError:
            raise HTTPException(
                status_code=400,
                detail="The TSV file format is invalid. Please verify it is a properly formatted tab-separated file.",
            )
    if df is None:
        raise HTTPException(
            status_code=400,
            detail="The file contains characters that could not be decoded. Try saving the file as UTF-8.",
        )
    _refuse_rows_past_limit(df, max_rows, tool)
    return df


def _detect_delimiter(file_bytes: bytes, filename: str) -> str:
    """Detect the delimiter in a text file by analyzing up to 20 non-empty lines."""
    text = decode_text(file_bytes)
    if text is None:
        raise HTTPException(
            status_code=400,
            detail="The file contains characters that could not be decoded. Try saving the file as UTF-8.",
        )

    lines = [line for line in text.splitlines() if line.strip()][:20]
    if len(lines) < 2:
        raise HTTPException(
            status_code=400,
            detail="The text file has too few lines to determine its format. "
            "Please provide a file with a header row and at least one data row.",
        )

    candidates = ["\t", ",", "|", ";"]
    best_delimiter = None
    best_score = 0.0
    best_consistency = 0.0

    for delim in candidates:
        counts = [len(line.split(delim)) for line in lines]
        if all(c == 1 for c in counts):
            continue

        counter = Counter(counts)
        mode_count, mode_freq = counter.most_common(1)[0]
        consistency = mode_freq / len(counts)
        score = consistency * mode_count

        if score > best_score:
            best_score = score
            best_consistency = consistency
            best_delimiter = delim

    if best_delimiter is None or best_consistency < 0.75:
        raise HTTPException(
            status_code=400,
            detail="Could not determine the delimiter in the text file. "
            "Please save the file as CSV (.csv) or TSV (.tsv) with a consistent delimiter.",
        )

    return best_delimiter


def _parse_txt(file_bytes: bytes, filename: str, max_rows: int | None = None, tool: str | None = None) -> pd.DataFrame:
    """Parse a plain text file by detecting its delimiter, then reading as CSV."""
    delimiter = _detect_delimiter(file_bytes, filename)

    df = None
    for encoding in text_encodings(file_bytes):
        try:
            df = pd.read_csv(io.BytesIO(file_bytes), sep=delimiter, encoding=encoding, nrows=_row_cap(max_rows))
            break
        except UnicodeDecodeError:
            continue
        except pd.errors.EmptyDataError:
            raise HTTPException(
                status_code=400,
                detail="The uploaded file appears to be empty or has no readable columns.",
            )
        except pd.errors.ParserError:
            raise HTTPException(
                status_code=400,
                detail="The text file format is invalid. Please verify it has a consistent delimiter.",
            )
    if df is None:
        raise HTTPException(
            status_code=400,
            detail="The file contains characters that could not be decoded. Try saving the file as UTF-8.",
        )
    _refuse_rows_past_limit(df, max_rows, tool)
    return df


def _parse_ofx(file_bytes: bytes, filename: str, max_rows: int | None = None, tool: str | None = None) -> pd.DataFrame:
    from shared.ofx_parser import parse_ofx

    return parse_ofx(file_bytes, filename, max_rows=max_rows, tool=tool)


def _parse_iif(file_bytes: bytes, filename: str, max_rows: int | None = None, tool: str | None = None) -> pd.DataFrame:
    from shared.iif_parser import parse_iif

    return parse_iif(file_bytes, filename, max_rows=max_rows, tool=tool)


def _parse_pdf(file_bytes: bytes, filename: str) -> pd.DataFrame:
    from shared.pdf_parser import parse_pdf

    return parse_pdf(file_bytes, filename)


def _parse_ods(file_bytes: bytes, filename: str) -> pd.DataFrame:
    from shared.ods_parser import parse_ods

    return parse_ods(file_bytes, filename)


def _parse_docx(file_bytes: bytes, filename: str) -> pd.DataFrame:
    from shared.docx_parser import parse_docx

    return parse_docx(file_bytes, filename)


def _refuse_recorded_rows_past_limit(
    recorded_rows: int, max_rows: int | None, filename: str, tool: str | None = None
) -> None:
    """The pre-parse row check on a sheet's recorded dimensions (data rows, header excluded).

    Pre-launch order 20 (13C): the same message as the bounded read's check, so a file over
    the limit gets one answer whichever check refuses it first.
    """
    if max_rows is not None and recorded_rows > max_rows:
        log_secure_operation(
            "pre_parse_row_limit",
            f"File '{filename}' has {recorded_rows:,} rows in metadata (limit {max_rows:,})",
        )
        raise HTTPException(status_code=400, detail=row_limit_message(max_rows, tool))


def _parse_xls(file_bytes: bytes, filename: str, max_rows: int | None, tool: str | None = None) -> pd.DataFrame:
    """Read the first sheet of a legacy .xls, bounded (pre-launch order 24, 11B).

    The sheet's data-row count comes from the reader's sheet dimensions before any row
    becomes a DataFrame; over ``max_rows`` is refused with the row-limit message.
    The read then asks for at most ``max_rows + 1`` rows and is refused on the actual
    count, as the delimited-text parsers do.
    """
    from shared import xls_reader

    book = xls_reader.open_book(file_bytes)
    try:
        sheet_rows, _cols = xls_reader.sheet_dimensions(book, 0, keep_loaded=True)
        if sheet_rows == 0:
            raise HTTPException(status_code=400, detail="Uploaded workbook contains no header row.")
        _refuse_recorded_rows_past_limit(sheet_rows - 1, max_rows, filename, tool)
        # dtype=object keeps each cell's own value (text stays text, so "0100" keeps its
        # leading zero); infer_objects then types the columns the way the .xlsx path's
        # DataFrame constructor does, so the same data gives the same rows in both formats.
        df = xls_reader.read_sheet(book, 0, nrows=_row_cap(max_rows), dtype=object).infer_objects()
    finally:
        book.release_resources()
    _refuse_rows_past_limit(df, max_rows, tool)
    return df


def _parse_excel(
    file_bytes: bytes, filename: str, max_rows: int | None = None, tool: str | None = None
) -> pd.DataFrame:
    """Parse Excel (.xlsx/.xls) bytes into a DataFrame.

    SECURITY NOTE: XLSX ingestion explicitly disables formula evaluation,
    macro execution, and external link resolution via openpyxl's read_only
    and data_only modes. Do not replace this block with a bare
    ``pd.read_excel()`` without a security review — ``pd.read_excel()``
    engine behavior varies and does not guarantee formula suppression across
    all supported file formats.

    For .xls (legacy binary), ``_parse_xls`` reads through ``shared/xls_reader.py``
    (xlrd 2.0.x, engine named explicitly). xlrd never evaluates a formula: a formula
    cell returns the value cached in the file. The sheet's row count is checked from
    its dimensions before any row is read, and the read is bounded to max_rows + 1.

    Pre-launch order 20 (13C): the .xlsx read is bounded too. An unsized sheet (no recorded
    dimension) or one whose dimension understates it yields at most max_rows + 1 data rows,
    and the file is refused on that count before the DataFrame's rows become dictionaries.
    """
    ext = os.path.splitext(filename or "")[1].lower()

    if ext == ".xls":
        try:
            return _parse_xls(file_bytes, filename, max_rows, tool)
        except (ValueError, KeyError, OSError, UnicodeDecodeError) as e:
            logger.warning("XLS parse failed: %s", type(e).__name__)
            raise HTTPException(
                status_code=400,
                detail="The Excel file could not be read. Please verify it is a valid .xls file.",
            )

    import openpyxl

    try:
        buf = io.BytesIO(file_bytes)
        wb = openpyxl.load_workbook(
            buf,
            read_only=True,
            data_only=True,  # returns cached formula results, never re-evaluates
            keep_vba=False,  # explicitly discard VBA content
            keep_links=False,  # do not follow external links
        )
        try:
            ws = wb.active
            # Sprint 941: a Paciolus input template saved with its Instructions or Example
            # tab open makes that tab the active sheet; read the data sheet instead.
            from shared.template_marker import GUIDE_SHEETS_ONLY_MESSAGE, guide_sheet_names

            guides = guide_sheet_names(wb)
            if guides and (ws is None or ws.title in guides):
                data_sheets = [sheet for sheet in wb.worksheets if sheet.title not in guides]
                if not data_sheets:
                    # Codex #436: never read the Example tab's fictional rows as the upload.
                    raise HTTPException(status_code=400, detail=GUIDE_SHEETS_ONLY_MESSAGE)
                ws = data_sheets[0]
            # Sprint 892 (17A): the row-limit check on the sheet's recorded dimensions, made on
            # this open of the workbook — it used to open it a second time just for this.
            # Unsized sheets report None, as before; the post-parse check covers them.
            # Sprint 993: the recorded dimension includes the header row; compare data rows.
            if max_rows is not None:
                _refuse_recorded_rows_past_limit(max((ws.max_row or 0) - 1, 0), max_rows, filename, tool)
            data = ws.values
            headers = next(data, None)
            if headers is None:
                raise HTTPException(
                    status_code=400,
                    detail="Uploaded workbook contains no header row.",
                )
            df = pd.DataFrame(
                data if max_rows is None else itertools.islice(data, _row_cap(max_rows)),
                columns=headers,
            )
        finally:
            wb.close()
        _refuse_rows_past_limit(df, max_rows, tool)
        return df
    except HTTPException:
        raise
    except (ValueError, KeyError, OSError, UnicodeDecodeError, Exception) as e:
        logger.warning("XLSX parse failed: %s", type(e).__name__)
        raise HTTPException(
            status_code=400,
            detail="The Excel file could not be read. Please verify it is a valid .xlsx file.",
        )


# ---------------------------------------------------------------------------
# Post-parse validation
# ---------------------------------------------------------------------------


def _validate_and_convert_df(
    df: pd.DataFrame,
    max_rows: int,
    tool: str | None = None,
) -> tuple[list[str], list[dict]]:
    """Validate parsed DataFrame and convert to column names + row dicts.

    Checks: row count, column count, zero data rows, cell length, identifier dtype. The row
    count is checked before any row becomes a dictionary, with the one row-limit message.
    """
    if len(df) > max_rows:
        del df
        raise HTTPException(status_code=400, detail=row_limit_message(max_rows, tool))

    if len(df.columns) > MAX_COL_COUNT:
        col_count = len(df.columns)
        del df
        raise HTTPException(
            status_code=400,
            detail=f"The file contains {col_count:,} columns, which exceeds the maximum of "
            f"{MAX_COL_COUNT:,}. Please reduce the number of columns.",
        )

    if len(df) == 0:
        del df
        raise HTTPException(
            status_code=400,
            detail="The file has column headers but contains no data rows. "
            "Please upload a file with at least one row of data.",
        )

    # Cell content length protection (prevent OOM from oversized string operations).
    # pandas 3.0 uses pd.StringDtype() ("str") for string columns instead of object;
    # is_string_dtype() covers both the legacy object dtype and the new str dtype.
    for col in df.columns:
        if pd.api.types.is_string_dtype(df[col]):
            max_len = df[col].astype(str).str.len().max()
            if pd.notna(max_len) and max_len > MAX_CELL_LENGTH:
                del df
                raise HTTPException(
                    status_code=400,
                    detail=f"A cell in column '{col}' exceeds the maximum length of "
                    f"{MAX_CELL_LENGTH:,} characters. Please reduce cell content size.",
                )

    # Preserve leading zeros in identifier columns (account codes, IDs).
    _IDENTIFIER_HINTS = {"account", "acct", "code", "id", "number", "no", "num", "gl"}
    for col in df.columns:
        col_lower = str(col).lower().strip()
        if any(hint in col_lower for hint in _IDENTIFIER_HINTS):
            if pd.api.types.is_numeric_dtype(df[col]):
                # Sprint 814: guard on isfinite — int(inf) raised OverflowError,
                # 500ing any upload with "Infinity" or "1e999999" in an ID column.
                df[col] = df[col].apply(
                    lambda x: (
                        str(int(x))
                        if pd.notna(x) and math.isfinite(float(x)) and float(x) == int(float(x))
                        else (str(x) if pd.notna(x) else "")
                    )
                )

    column_names = list(df.columns.astype(str))
    rows = df.to_dict("records")
    del df
    return column_names, rows


# ---------------------------------------------------------------------------
# Entry points
# ---------------------------------------------------------------------------


@limit_parse_concurrency  # Sprint 897 (O-2): bounded concurrent parses per process
def parse_uploaded_file_by_format(
    file_bytes: bytes,
    filename: str,
    content_type: str | None = None,
    max_rows: int | None = None,
    *,
    tool: str | None = None,
) -> tuple[list[str], list[dict]]:
    """Parse file bytes using ``detect_format()`` to dispatch to the correct parser.

    Pre-launch order 20: ``tool`` (a ``tools_registry`` slug) sets the row limit and names
    the tool in the refusal; every route passes it. ``max_rows`` alone is for tests and
    internal callers; with neither, the ledger default applies.
    """
    max_rows, tool = _resolve_row_limit(max_rows, tool)
    from shared.file_formats import is_format_enabled
    from shared.parser_metrics import (
        active_parses,
        parse_duration_seconds,
        parse_errors_total,
        parse_total,
    )

    detected = detect_format(filename=filename, content_type=content_type, file_bytes=file_bytes)
    fmt_label = detected.format.value

    if detected.format != FileFormat.UNKNOWN and not is_format_enabled(detected.format):
        raise HTTPException(
            status_code=400,
            detail=f"File format '{detected.format.value}' is currently disabled. "
            "Please contact support or try a different format.",
        )

    parse_total.labels(format=fmt_label, stage="detect").inc()

    # Sprint 993: delimited text (CSV, TSV, TXT) is no longer refused on a sampled row
    # estimate. Its parser reads at most max_rows + 1 records with the production encoding,
    # delimiter and quoting rules and refuses on the actual count. The byte-size guard in
    # validate_file_size still applies first.

    active_parses.labels(format=fmt_label).inc()
    try:
        with parse_duration_seconds.labels(format=fmt_label, stage="parse").time():
            if detected.format in (FileFormat.XLSX, FileFormat.XLS):
                df = _parse_excel(file_bytes, filename, max_rows=max_rows, tool=tool)
            elif detected.format == FileFormat.CSV:
                df = _parse_csv(file_bytes, filename, max_rows=max_rows, tool=tool)
            elif detected.format == FileFormat.TSV:
                df = _parse_tsv(file_bytes, filename, max_rows=max_rows, tool=tool)
            elif detected.format == FileFormat.TXT:
                df = _parse_txt(file_bytes, filename, max_rows=max_rows, tool=tool)
            elif detected.format in (FileFormat.QBO, FileFormat.OFX):
                df = _parse_ofx(file_bytes, filename, max_rows, tool)
            elif detected.format == FileFormat.IIF:
                df = _parse_iif(file_bytes, filename, max_rows, tool)
            elif detected.format == FileFormat.PDF:
                df = _parse_pdf(file_bytes, filename)
            elif detected.format == FileFormat.ODS:
                df = _parse_ods(file_bytes, filename)
            elif detected.format == FileFormat.DOCX:
                df = _parse_docx(file_bytes, filename)
            elif detected.format == FileFormat.UNKNOWN:
                # A name ending .xlsx or .xls never arrives here: detect_format resolves
                # those extensions first, whatever the bytes (pre-launch order 24, 11E).
                # Guard: reject binary files that slipped through format detection.
                # Prevents binary-as-CSV parsing which produces garbage data.
                if file_bytes[:4] in (XLSX_MAGIC, XLS_MAGIC) or file_bytes.startswith(b"%PDF"):
                    raise HTTPException(
                        status_code=400,
                        detail="File appears to be a binary format but could not be identified. "
                        "Please save as CSV or a supported Excel format.",
                    )
                df = _parse_csv(file_bytes, filename, max_rows=max_rows, tool=tool)
            else:
                raise HTTPException(
                    status_code=400,
                    detail=f"Unsupported file format '{detected.format}'. "
                    f"Please upload a {get_active_extensions_display()} file.",
                )

        parse_total.labels(format=fmt_label, stage="parse").inc()

    except HTTPException as e:
        parse_errors_total.labels(format=fmt_label, stage="parse", error_code=str(e.status_code)).inc()
        raise
    finally:
        active_parses.labels(format=fmt_label).dec()

    return _validate_and_convert_df(df, max_rows, tool)


def parse_uploaded_file(
    file_bytes: bytes,
    filename: str,
    max_rows: int | None = None,
    *,
    tool: str | None = None,
) -> tuple[list[str], list[dict]]:
    """Parse CSV/Excel file bytes into column names and row dicts.

    Thin wrapper around :func:`parse_uploaded_file_by_format` for callers
    that never supply a content-type.
    """
    return parse_uploaded_file_by_format(file_bytes, filename, max_rows=max_rows, tool=tool)


def _resolve_row_limit(max_rows: int | None, tool: str | None) -> tuple[int, str | None]:
    if tool is not None:
        if max_rows is not None:
            raise ValueError("pass tool or max_rows, not both: the tool sets its own limit")
        return max_rows_for(tool), tool
    return (DEFAULT_MAX_ROWS if max_rows is None else max_rows), None


def enforce_tb_row_cap(rows_read: int) -> None:
    """Refuse a trial balance past its row limit, counted across the selected sheets (Sprint 974).

    Raised before classification and the anomaly rules run, which is where the time and
    memory go. The limit and the message are ``row_limits``' (pre-launch order 20), the same
    ones the preflight and the other trial-balance analyses use.
    """
    refuse_rows_over(rows_read, max_rows_for(TRIAL_BALANCE), TRIAL_BALANCE)
