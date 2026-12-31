"""Security utilities for zero-storage data processing."""

import gc
import io
import logging
import re
from collections.abc import Callable, Generator
from types import TracebackType
from typing import Any

import pandas as pd
from fastapi import HTTPException

DEFAULT_CHUNK_SIZE = 10000


class SecureBuffer:
    """BytesIO wrapper with automatic cleanup on exit."""

    def __init__(self, initial_bytes: bytes = b""):
        self._buffer = io.BytesIO(initial_bytes)

    def __enter__(self) -> io.BytesIO:
        return self._buffer

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: TracebackType | None,
    ) -> None:
        self.clear()

    def clear(self) -> None:
        self._buffer.seek(0)
        self._buffer.truncate(0)
        self._buffer.close()

    def get_buffer(self) -> io.BytesIO:
        return self._buffer


def read_csv_secure(file_bytes: bytes, dtype: type | None = None) -> pd.DataFrame:
    """Read CSV from bytes into DataFrame without disk writes."""
    from shared.delimited_text import read_delimited

    return read_delimited(file_bytes, as_text=dtype is str)


def excel_engine_for(file_bytes: bytes, filename: str = "") -> str | None:
    """The pandas engine to name for a workbook: the .xls reader for a legacy BIFF file.

    ``None`` for everything else, which leaves the .xlsx path exactly as it was (pandas reads
    a ZIP workbook with openpyxl). A .xls is recognised by its extension or, when the name
    says nothing, by its OLE signature, so no .xls read relies on pandas' automatic choice.
    """
    from shared.xls_reader import XLS_ENGINE

    if filename.lower().endswith(".xls") or file_bytes[:8] == _OLE_MAGIC:
        return XLS_ENGINE
    return None


_OLE_MAGIC = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"


def read_excel_secure(
    file_bytes: bytes,
    sheet_name: int | str = 0,
    dtype: dict[str, Any] | type | None = None,
    engine: str | None = None,
) -> pd.DataFrame:
    """Read Excel from bytes into DataFrame without disk writes."""
    if engine is None:
        engine = excel_engine_for(file_bytes)
    with SecureBuffer(file_bytes) as buffer:
        df = pd.read_excel(buffer, sheet_name=sheet_name, dtype=dtype, engine=engine)
    return df


def _yield_frame_in_chunks(full_df: pd.DataFrame, chunk_size: int) -> Generator[tuple[pd.DataFrame, int], None, None]:
    total_rows = len(full_df)
    for start_idx in range(0, total_rows, chunk_size):
        end_idx = min(start_idx + chunk_size, total_rows)
        chunk = full_df.iloc[start_idx:end_idx].copy()
        yield chunk, end_idx
        del chunk
        gc.collect()


def _prepare_tb_frame(df: pd.DataFrame, amount_columns: tuple[str, str] | None = None) -> pd.DataFrame:
    """The reading rules every trial balance shares (``shared.file_reading``), with their notes on the frame."""
    from shared.file_reading import NOTES_ATTR, clean_headers, read_negative_credits, split_marked_balances

    notes = [*df.attrs.pop(NOTES_ATTR, []), *clean_headers(df)]
    df, mark_notes = split_marked_balances(df, required=True)
    df.attrs[NOTES_ATTR] = notes + mark_notes + read_negative_credits(df, amount_columns)
    return df


def read_csv_chunked(
    file_bytes: bytes,
    chunk_size: int = DEFAULT_CHUNK_SIZE,
    dtype: type | None = None,
    max_rows: int | None = None,
    refuse_rows: Callable[[int], None] | None = None,
    amount_columns: tuple[str, str] | None = None,
) -> Generator[tuple[pd.DataFrame, int], None, None]:
    """Yield CSV chunks as (DataFrame, rows_processed) tuples.

    With ``max_rows``, at most ``max_rows + 1`` records are read
    and their count is passed to ``refuse_rows`` before the first chunk is yielded, so a file
    over the limit is refused before any row is processed.
    """
    from shared.delimited_text import read_delimited

    log_secure_operation("read_csv_chunked", f"Starting chunked read (chunk_size={chunk_size})")
    full_df = read_delimited(file_bytes, max_rows=None if max_rows is None else max_rows + 1, as_text=dtype is str)
    if refuse_rows is not None:
        refuse_rows(len(full_df))
    yield from _yield_frame_in_chunks(_prepare_tb_frame(full_df, amount_columns), chunk_size)


def read_excel_chunked(
    file_bytes: bytes,
    chunk_size: int = DEFAULT_CHUNK_SIZE,
    sheet_name: str | None = None,
    dtype: type | None = None,
    max_rows: int | None = None,
    refuse_rows: Callable[[int], None] | None = None,
    amount_columns: tuple[str, str] | None = None,
) -> Generator[tuple[pd.DataFrame, int], None, None]:
    """Yield .xlsx chunks as (DataFrame, rows_processed) tuples. Reads the sheet first.

    Without ``sheet_name`` the sheet is ``shared.xlsx_reader.sheet_to_read``'s choice, as in every
    other reader. With ``max_rows``, at most ``max_rows + 1`` data rows are read and their count is
    passed to ``refuse_rows`` before the first chunk is yielded.
    """
    sheets = None if sheet_name is None else [sheet_name]
    for chunk, rows_processed, _sheet in _read_xlsx_sheets(
        file_bytes,
        sheets,
        chunk_size,
        dtype=dtype,
        max_rows=max_rows,
        refuse_rows=refuse_rows,
        amount_columns=amount_columns,
    ):
        yield chunk, rows_processed


def _read_xlsx_sheets(
    file_bytes: bytes,
    sheet_names: list[str] | None,
    chunk_size: int,
    *,
    dtype: type | None,
    max_rows: int | None,
    refuse_rows: Callable[[int], None] | None,
    amount_columns: tuple[str, str] | None = None,
) -> Generator[tuple[pd.DataFrame, int, str], None, None]:
    """The named sheets (or the one sheet to read) from one open of the workbook."""
    from shared.file_reading import NOTES_ATTR
    from shared.xlsx_reader import open_workbook, read_sheet, sheet_to_read

    workbook = open_workbook(file_bytes)
    try:
        note = None
        if sheet_names is None:
            sheet, note = sheet_to_read(workbook)
            sheets = [sheet]
        else:
            for name in sheet_names:
                if name not in workbook.sheetnames:
                    raise ValueError(f"Worksheet named '{name}' not found")
            sheets = [workbook[name] for name in sheet_names]
        for sheet in sheets:
            full_df = read_sheet(sheet, max_rows=None if max_rows is None else max_rows + 1, as_text=dtype is str)
            if refuse_rows is not None:
                refuse_rows(len(full_df))
            full_df.attrs[NOTES_ATTR] = [note] if note else []
            for chunk, rows_processed in _yield_frame_in_chunks(_prepare_tb_frame(full_df, amount_columns), chunk_size):
                yield chunk, rows_processed, str(sheet.title)
            del full_df
            gc.collect()
    finally:
        workbook.close()


def read_xls_chunked(
    file_bytes: bytes,
    sheet_names: list[str] | list[int] | list[str | int],
    chunk_size: int = DEFAULT_CHUNK_SIZE,
    dtype: type | None = None,
    max_rows: int | None = None,
    refuse_rows: Callable[[int], None] | None = None,
    amount_columns: tuple[str, str] | None = None,
) -> Generator[tuple[pd.DataFrame, int, str | int], None, None]:
    """Bounded chunked read of a legacy .xls.

    Before any row becomes a DataFrame, the data rows of every sheet in ``sheet_names`` are
    counted from the reader's sheet dimensions (one sheet loaded at a time) and their total
    is passed to ``refuse_rows``, which raises when it is over the limit. Only the named
    sheets are then read, each with at most ``max_rows + 1`` rows, one after the other.
    """
    from shared import xls_reader
    from shared.file_reading import NOTES_ATTR, first_sheet_note
    from shared.xlsx_reader import NO_HEADER_ROW_MESSAGE

    book = xls_reader.open_book(file_bytes)
    try:
        if refuse_rows is not None:
            # One sheet: keep it loaded for the read. Several: hold one at a time while counting.
            keep = len(sheet_names) == 1
            refuse_rows(sum(xls_reader.sheet_data_rows(book, sheet, keep_loaded=keep) for sheet in sheet_names))
        for sheet in sheet_names:
            full_df = xls_reader.read_sheet(book, sheet, nrows=None if max_rows is None else max_rows + 1, dtype=dtype)
            if not len(full_df.columns):
                raise HTTPException(status_code=400, detail=NO_HEADER_ROW_MESSAGE)
            if len(sheet_names) == 1 and sheet == 0 and len(xls_reader.sheet_names(book)) > 1:
                full_df.attrs[NOTES_ATTR] = [first_sheet_note(xls_reader.sheet_names(book))]
            for chunk, end_idx in _yield_frame_in_chunks(_prepare_tb_frame(full_df, amount_columns), chunk_size):
                yield chunk, end_idx, sheet
            del full_df
            gc.collect()
    finally:
        book.release_resources()


def read_excel_multi_sheet_chunked(
    file_bytes: bytes,
    sheet_names: list[str],
    chunk_size: int = DEFAULT_CHUNK_SIZE,
    dtype: type | None = None,
    engine: str | None = None,
    max_rows: int | None = None,
    refuse_rows: Callable[[int], None] | None = None,
    amount_columns: tuple[str, str] | None = None,
) -> Generator[tuple[pd.DataFrame, int, str], None, None]:
    """Yield chunks from multiple sheets as (DataFrame, rows_processed, sheet_name) tuples.

    ``max_rows`` bounds each sheet's read (at most ``max_rows + 1`` data rows). For a legacy
    .xls the caller checks the total across the selected sheets from their dimensions first.
    For .xlsx each sheet's bounded row count is passed to
    ``refuse_rows`` before any of that sheet's chunks is yielded.
    """
    if engine is None:
        engine = excel_engine_for(file_bytes)
    from shared.xls_reader import XLS_ENGINE

    if engine == XLS_ENGINE:
        for chunk, rows_processed, sheet in read_xls_chunked(
            file_bytes,
            list(sheet_names),
            chunk_size,
            dtype=dtype,
            max_rows=max_rows,
            refuse_rows=refuse_rows,
            amount_columns=amount_columns,
        ):
            yield chunk, rows_processed, str(sheet)
        return
    log_secure_operation("read_excel_multi_sheet", f"Reading {len(sheet_names)} sheets: {sheet_names}")

    yield from _read_xlsx_sheets(
        file_bytes,
        list(sheet_names),
        chunk_size,
        dtype=dtype,
        max_rows=max_rows,
        refuse_rows=refuse_rows,
        amount_columns=amount_columns,
    )


_CURRENCY_NUMERIC_RE = re.compile(r"^\s*[\$£€]?\s*\(?\s*[\d,]+(?:\.\d+)?\s*\)?\s*$")


def _strip_currency_formatting(value: object) -> object:
    """Strip currency formatting from a numeric-looking string cell.

    Returns the value unchanged if it does not look numeric. Used by the PDF/DOCX dispatch path to make
    currency-formatted values consumable by ``pd.to_numeric`` downstream. Examples:

    * ``"$284,500.00"``  → ``"284500.00"``
    * ``"(1,234.56)"``   → ``"-1234.56"``
    * ``"$(1,234.56)"``  → ``"-1234.56"``
    * ``"  100  "``      → ``"100"``
    * ``"Cash, Op."``    → unchanged (not numeric-shaped)
    * ``"Dr"``           → unchanged
    """
    if not isinstance(value, str):
        return value
    stripped = value.strip()
    if not stripped or not _CURRENCY_NUMERIC_RE.match(stripped):
        return value
    # Strip currency symbol first so $(1,234.56) → (1,234.56) → -1234.56.
    stripped = stripped.replace("$", "").replace("£", "").replace("€", "").strip()
    negative = stripped.startswith("(") and stripped.endswith(")")
    if negative:
        stripped = stripped[1:-1].strip()
    cleaned = stripped.replace(",", "").strip()
    if not cleaned:
        return value
    return f"-{cleaned}" if negative else cleaned


def process_tb_chunked(
    file_bytes: bytes,
    filename: str = "",
    chunk_size: int = DEFAULT_CHUNK_SIZE,
    amount_columns: tuple[str, str] | None = None,
) -> Generator[tuple[pd.DataFrame, int], None, None]:
    """Process trial balance in chunks, auto-detecting format. Yields (chunk, rows_processed).

    ``amount_columns``: the (debit, credit) headers when the user mapped them.

    All columns are read as ``str`` to preserve account identifiers (e.g.
    leading-zero codes like ``"0010"``).  Numeric conversion for debit/credit
    columns happens downstream via ``pd.to_numeric(errors='coerce')``.

    Formats other than CSV and Excel (PDF, DOCX, ODS, OFX, QBO, IIF, TSV, TXT) go through the same parser
    dispatch the preflight uses (``parse_uploaded_file_by_format`` in ``shared/helpers.py``); the resulting
    list-of-dicts is converted to a DataFrame chunk so the streaming auditor consumes it unchanged.
    """
    log_secure_operation("process_tb_chunked", f"Processing trial balance in chunks (file: {filename})")

    # Every format is read bounded to the trial-balance limit
    # + 1 rows and refused on that count, with the preflight's message, before any chunk is
    # yielded. Flux reads its two trial balances through here too.
    from shared.row_limits import TRIAL_BALANCE, max_rows_for
    from shared.upload_pipeline import enforce_tb_row_cap

    tb_max_rows = max_rows_for(TRIAL_BALANCE)
    filename_lower = filename.lower()

    if filename_lower.endswith(".xls"):
        # Refused from the sheet's dimensions before any row is
        # read, then read with at most the trial-balance limit + 1 rows.
        for chunk, rows_processed, _sheet in read_xls_chunked(
            file_bytes,
            [0],
            chunk_size,
            dtype=str,
            max_rows=tb_max_rows,
            refuse_rows=enforce_tb_row_cap,
            amount_columns=amount_columns,
        ):
            yield chunk, rows_processed
        return
    if filename_lower.endswith(".xlsx"):
        yield from read_excel_chunked(
            file_bytes,
            chunk_size,
            dtype=str,
            max_rows=tb_max_rows,
            refuse_rows=enforce_tb_row_cap,
            amount_columns=amount_columns,
        )
        return
    if filename_lower.endswith(".csv"):
        yield from read_csv_chunked(
            file_bytes,
            chunk_size,
            dtype=str,
            max_rows=tb_max_rows,
            refuse_rows=enforce_tb_row_cap,
            amount_columns=amount_columns,
        )
        return

    # Non-CSV/Excel formats route through the preflight parser dispatch. The result is a (columns, rows) tuple
    # of plain Python dicts which we materialise into a DataFrame in one shot — parse_uploaded_file_by_format
    # refuses them past the trial-balance limit, so a single-chunk yield is acceptable. The streaming chunk loop
    # in audit_trial_balance_streaming iterates correctly even when the generator only produces one item.
    _NON_TABULAR_EXTS = (".pdf", ".docx", ".ods", ".ofx", ".qbo", ".iif", ".tsv", ".txt")
    if filename_lower.endswith(_NON_TABULAR_EXTS):
        # Lazy import to avoid a circular dependency between
        # security_utils and shared.helpers.
        from shared.file_reading import NOTES_ATTR, read_negative_credits
        from shared.upload_pipeline import parse_uploaded_file_by_format

        try:
            columns, rows = parse_uploaded_file_by_format(file_bytes, filename, tool=TRIAL_BALANCE)
            notes = rows.notes
        except Exception as exc:
            log_secure_operation(
                "process_tb_chunked_format_error",
                f"{filename}: {type(exc).__name__}: {exc}",
            )
            raise
        # Build a string-typed DataFrame so leading-zero codes survive.
        df = pd.DataFrame(rows, columns=columns).astype(str).fillna("")
        # Replace pandas' "nan" string artefact with empty so downstream
        # null detection still fires correctly.
        df = df.replace({"nan": "", "None": ""})

        # PDF / DOCX / ODS parsers preserve currency formatting
        # (commas, leading $, parenthesised negatives). The downstream
        # streaming auditor uses ``pd.to_numeric(errors='coerce')`` which
        # does NOT understand any of these formats — every formatted
        # number coerces to NaN→0, which would silently produce a
        # phantom "balanced / total_debits=0 / total_credits=0"
        # diagnostic. Strip currency formatting on numeric-looking cells
        # only, leaving text cells untouched so account names like
        # "A/P - K.H. Owner Loan (personal?)" survive.
        # pandas 2.x deprecates DataFrame.applymap → DataFrame.map.
        for col in df.columns:
            df[col] = df[col].map(_strip_currency_formatting)
        df.attrs[NOTES_ATTR] = [*notes, *read_negative_credits(df, amount_columns)]
        yield df, len(df)
        return

    # No known extension: the file's signature says whether it is a workbook; anything else is read as CSV.
    if file_bytes[:8] == _OLE_MAGIC:
        for chunk, rows_processed, _sheet in read_xls_chunked(
            file_bytes,
            [0],
            chunk_size,
            dtype=str,
            max_rows=tb_max_rows,
            refuse_rows=enforce_tb_row_cap,
            amount_columns=amount_columns,
        ):
            yield chunk, rows_processed
        return
    read_chunked = read_excel_chunked if file_bytes[:4] == b"PK\x03\x04" else read_csv_chunked
    yield from read_chunked(
        file_bytes,
        chunk_size,
        dtype=str,
        max_rows=tb_max_rows,
        refuse_rows=enforce_tb_row_cap,
        amount_columns=amount_columns,
    )


def clear_memory() -> None:
    """Force garbage collection to clear memory."""
    gc.collect()
    log_secure_operation("memory_clear", "Forced garbage collection")


def dataframe_to_bytes(df: pd.DataFrame, format: str = "csv") -> bytes:
    """Convert DataFrame to bytes without disk writes. Format: 'csv' or 'excel'."""
    buffer = io.BytesIO()

    if format == "csv":
        df.to_csv(buffer, index=False)
    elif format == "excel":
        # pandas' openpyxl writer saves through openpyxl's
        # temp files; build the workbook and serialize it in memory instead.
        from openpyxl import Workbook

        from shared.xlsx_in_memory import workbook_to_bytes

        wb = Workbook()
        ws = wb.active
        ws.append([str(c) for c in df.columns])
        for row in df.itertuples(index=False):
            ws.append(list(row))
        return workbook_to_bytes(wb)
    else:
        raise ValueError(f"Unsupported format: {format}")

    buffer.seek(0)
    result = buffer.read()
    buffer.close()

    return result


# =============================================================================
# Security event logging
# =============================================================================
#
# Failed logins, lockouts, CSRF blocks, upload-bomb detections and refresh-token reuse alerts must reach
# somewhere they can be read:
#
# * SECURITY_EVENTS go to the ``paciolus.security`` logger at WARNING — stdout,
#   so Render's log stream and Loki (when enabled) keep them. Details pass
#   through ``_redact_details`` first: quoted text (filenames, archive entry
#   names) is removed and emails are masked.
# * PERSISTED_EVENTS are also written to ``security_events`` when the caller
#   passes its DB session, so they survive restarts and log rotation.
# * Every other operation name (routine "pdf_generate_start" style tracing) is
#   logged at DEBUG with **no details**, because many of those detail strings
#   name the uploaded file.

_security_logger = logging.getLogger("paciolus.security")

SECURITY_EVENTS: frozenset[str] = frozenset(
    {
        # Authentication and sessions
        "auth_failed",
        "login_failed",
        "account_locked",
        "lockout_expired",
        "lockout_reset",
        "ip_blocked",
        "auth_register_blocked",
        "refresh_token_reuse_detected",
        "refresh_token_race_detected",
        "refresh_token_revoked_presented",
        "all_sessions_revoked",
        "all_tokens_revoked",
        "session_revoked",
        "password_changed",
        "password_change_failed",
        "password_reset_request",
        "password_reset_success",
        "password_reset_invalid",
        "password_reset_expired",
        "password_reset_reused",
        "email_changed",
        "impersonation_token_created",
        "account_erased",
        "account_exported",
        # Request integrity
        "csrf_blocked",
        "csrf_validation_failed",
        "rate_limit_fail_closed",
        "rate_limit_degraded",
        # Hostile or malformed uploads
        "archive_bomb_entries",
        "archive_bomb_ratio",
        "archive_bomb_size",
        "xml_bomb_detected",
        "nested_archive_detected",
        "magic_byte_mismatch",
        "content_sniff_rejected",
        "content_type_rejected",
        "file_type_rejected",
        "request_body_too_large",
        "streaming_body_too_large",
        "malformed_content_length",
        "negative_content_length",
        # Infrastructure posture
        "db_tls_enforcement_failure",
        "db_tls_override",
        "config_contradiction",
    }
)

PERSISTED_EVENTS: frozenset[str] = frozenset(
    {
        "auth_failed",
        "login_failed",
        "account_locked",
        "ip_blocked",
        "refresh_token_reuse_detected",
        "refresh_token_race_detected",
        "all_sessions_revoked",
        "password_changed",
        "password_reset_success",
        "email_changed",
        "impersonation_token_created",
        "account_erased",
        "account_exported",
    }
)

# Quote-stripping alone is not enough — some call sites put the filename unquoted ("... for file:
# {file.filename}"). Details are written only for events whose call sites build them from IDs, counts and
# masked emails; every other security event is logged by name alone.
DETAIL_SAFE_EVENTS: frozenset[str] = frozenset(
    {
        "auth_failed",
        "login_failed",
        "account_locked",
        "ip_blocked",
        "refresh_token_reuse_detected",
        "refresh_token_race_detected",
        "all_sessions_revoked",
        "all_tokens_revoked",
        "password_changed",
        "password_reset_success",
        "email_changed",
        "impersonation_token_created",
        "rate_limit_fail_closed",
        "rate_limit_degraded",
        "account_erased",
        "account_exported",
    }
)

_QUOTED = re.compile(r"'[^']*'|\"[^\"]*\"")
_EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
_MAX_DETAIL_CHARS = 500


def _redact_details(details: str) -> str:
    from shared.log_sanitizer import mask_email

    redacted = _QUOTED.sub("'[redacted]'", details)
    redacted = _EMAIL.sub(lambda m: mask_email(m.group(0)), redacted)
    return redacted[:_MAX_DETAIL_CHARS]


def log_secure_operation(
    operation: str,
    details: str = "",
    *,
    db: Any = None,
    user_id: int | None = None,
    ip_address: str | None = None,
) -> None:
    """Record a security-relevant operation.

    ``db``/``user_id``/``ip_address`` are used only for PERSISTED_EVENTS. The
    raw IP is never stored or logged — only its hash. A failure to persist is
    logged and swallowed: losing one row must never turn a failed login into a
    500.
    """
    if operation not in SECURITY_EVENTS:
        _security_logger.debug("security_op %s", operation)
        return

    safe_details = _redact_details(details) if details and operation in DETAIL_SAFE_EVENTS else ""
    ip_hash = None
    if ip_address:
        from security_middleware import hash_ip_address

        ip_hash = hash_ip_address(ip_address)
    _security_logger.warning(
        "security_event %s user_id=%s ip_hash=%s %s", operation, user_id or "-", ip_hash or "-", safe_details
    )

    if db is None or operation not in PERSISTED_EVENTS:
        return
    try:
        from security_event_model import SecurityEvent

        db.add(SecurityEvent(event_type=operation, user_id=user_id, ip_hash=ip_hash, details=safe_details or None))
        db.commit()
    except Exception as exc:  # noqa: BLE001 — never fail the request over the log row
        _security_logger.error("security_event persist failed [%s] for %s", type(exc).__name__, operation)
        try:
            db.rollback()
        except Exception:  # noqa: BLE001
            pass


def process_tb_in_memory(file_bytes: bytes, filename: str = "") -> pd.DataFrame:
    """Process trial balance file in-memory, auto-detecting CSV or Excel format.

    All columns are read as ``str`` to preserve account identifiers (e.g.
    leading-zero codes like ``"0010"``).  Numeric conversion for debit/credit
    columns happens downstream via ``pd.to_numeric(errors='coerce')``.
    """
    log_secure_operation("process_tb", "Processing trial balance in memory")

    # Determine file type from filename or try CSV first
    filename_lower = filename.lower()

    if filename_lower.endswith((".xlsx", ".xls")):
        return read_excel_secure(file_bytes, dtype=str, engine=excel_engine_for(file_bytes, filename))
    elif filename_lower.endswith(".csv"):
        return read_csv_secure(file_bytes, dtype=str)
    else:
        # Try CSV first, then Excel — broad catch is intentional (format detection)
        try:
            return read_csv_secure(file_bytes, dtype=str)
        except Exception:
            return read_excel_secure(file_bytes, dtype=str, engine=excel_engine_for(file_bytes, filename))
