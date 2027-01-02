"""UTF-16 text files (Excel "Unicode Text") are read correctly.

Before: the upload sniff refused the NUL bytes every UTF-16 character carries, and the parsers
tried UTF-8 then Latin-1 — Latin-1 decodes any bytes, so a file that reached the parser came
back with a NUL after every character in its header names. A UTF-16/32 byte-order mark now
decides the encoding; files without one keep the UTF-8 → Latin-1 order.
"""

from __future__ import annotations

import pytest

from shared.intake_utils import count_raw_data_rows
from shared.text_encoding import bom_encoding, decode_text, text_encodings
from shared.upload_pipeline import (
    _detect_delimiter,
    _parse_csv,
    _parse_tsv,
    _parse_txt,
    parse_uploaded_file_by_format,
    validate_upload_bytes,
)

ROWS = "Account,Débit,Credit\nCash,1000.00,0\nRevenue,0,1000.00\n"


def _encoded(text: str, codec: str) -> bytes:
    # Python's "utf-16"/"utf-32" codecs write a byte-order mark (little-endian on this platform);
    # the explicit -be codecs do not, so add the big-endian mark by hand.
    if codec == "utf-16-be":
        return b"\xfe\xff" + text.encode("utf-16-be")
    if codec == "utf-32-be":
        return b"\x00\x00\xfe\xff" + text.encode("utf-32-be")
    return text.encode(codec)


CODECS = ["utf-16", "utf-16-be", "utf-32", "utf-32-be"]


class TestEncodingChoice:
    @pytest.mark.parametrize("codec", CODECS)
    def test_byte_order_mark_decides(self, codec):
        data = _encoded(ROWS, codec)
        assert bom_encoding(data) in ("utf-16", "utf-32")
        assert text_encodings(data) == (bom_encoding(data),)
        assert decode_text(data) == ROWS

    def test_no_mark_tries_utf8_then_windows_1252_then_latin1(self):
        assert text_encodings(b"a,b\n1,2\n") == ("utf-8", "cp1252", "latin-1")
        assert text_encodings(b"\xef\xbb\xbfa,b\n") == ("utf-8", "cp1252", "latin-1")
        assert decode_text("Débit".encode("latin-1")) == "Débit"
        # 0x80 is the euro sign and 0x96 a dash in Windows-1252; Latin-1 has invisible control characters there.
        assert decode_text(b"Fee \x96 \x80100") == "Fee – €100"


class TestParsers:
    @pytest.mark.parametrize("codec", CODECS)
    def test_csv(self, codec):
        df = _parse_csv(_encoded(ROWS, codec), "tb.csv")
        assert list(df.columns) == ["Account", "Débit", "Credit"]
        assert df["Account"].tolist() == ["Cash", "Revenue"]

    @pytest.mark.parametrize("codec", ["utf-16", "utf-16-be"])
    def test_tsv(self, codec):
        df = _parse_tsv(_encoded(ROWS.replace(",", "\t"), codec), "tb.tsv")
        assert list(df.columns) == ["Account", "Débit", "Credit"]

    @pytest.mark.parametrize("codec", ["utf-16", "utf-16-be"])
    def test_excel_unicode_text_txt(self, codec):
        # Excel "Unicode Text" = UTF-16 LE with a mark, tab-delimited, CRLF line ends.
        data = _encoded(ROWS.replace(",", "\t").replace("\n", "\r\n"), codec)
        assert _detect_delimiter(data, "tb.txt") == "\t"
        df = _parse_txt(data, "tb.txt")
        assert list(df.columns) == ["Account", "Débit", "Credit"]
        assert df["Credit"].tolist() == [0, 1000.0]

    def test_latin1_without_mark_still_falls_back(self):
        df = _parse_csv(ROWS.encode("latin-1"), "tb.csv")
        assert list(df.columns) == ["Account", "Débit", "Credit"]


class TestUploadPath:
    @pytest.mark.parametrize("ext", [".csv", ".tsv", ".txt"])
    def test_sniff_accepts_utf16_text(self, ext):
        text = ROWS if ext == ".csv" else ROWS.replace(",", "\t")
        validate_upload_bytes(_encoded(text, "utf-16"), ext, f"tb{ext}", f"tb{ext}")  # no HTTPException

    def test_sniff_still_refuses_nul_bytes_without_a_mark(self):
        from fastapi import HTTPException

        with pytest.raises(HTTPException) as exc:
            validate_upload_bytes(b"a,b\x00\n1,2\n", ".csv", "x.csv", "x.csv")
        assert exc.value.status_code == 400

    def test_end_to_end_parse(self):
        columns, rows = parse_uploaded_file_by_format(_encoded(ROWS.replace(",", "\t"), "utf-16"), "tb.txt")
        assert columns == ["Account", "Débit", "Credit"]
        assert [r["Account"] for r in rows] == ["Cash", "Revenue"]

    def test_raw_row_count(self):
        assert count_raw_data_rows(_encoded(ROWS, "utf-16"), "tb.csv") == 3
