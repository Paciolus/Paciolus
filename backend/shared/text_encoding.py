"""Pick the text encoding of an uploaded CSV/TSV/TXT file.

Text files were read as UTF-8 with a Latin-1 fallback. Excel's "Unicode Text" export is
UTF-16 with a byte-order mark: Latin-1 decodes any bytes, so the file "succeeded" with a NUL
after every character and the user landed in column mapping with nonsense header names (or the
upload sniff refused the NUL bytes outright). A UTF-16 or UTF-32 byte-order mark is now read
first and decides the encoding; files without one are tried as UTF-8, then as Windows-1252
(what Excel's plain "CSV" writes, with the euro sign and curly quotes), then as Latin-1.
"""

from __future__ import annotations

# Longest first: the UTF-32 LE mark begins with the UTF-16 LE mark.
_BOMS: tuple[tuple[bytes, str], ...] = (
    (b"\xff\xfe\x00\x00", "utf-32"),
    (b"\x00\x00\xfe\xff", "utf-32"),
    (b"\xff\xfe", "utf-16"),
    (b"\xfe\xff", "utf-16"),
)

_FALLBACK: tuple[str, ...] = ("utf-8", "cp1252", "latin-1")


def bom_encoding(data: bytes) -> str | None:
    """The UTF-16/UTF-32 codec a byte-order mark names, or None (UTF-8 marks are left to UTF-8)."""
    for mark, codec in _BOMS:
        if data.startswith(mark):
            return codec
    return None


def text_encodings(data: bytes) -> tuple[str, ...]:
    """Encodings to try, in order: the byte-order mark's alone, else UTF-8, Windows-1252, Latin-1."""
    codec = bom_encoding(data)
    return (codec,) if codec else _FALLBACK


def decode_text(data: bytes) -> str | None:
    """Decode with the first encoding in ``text_encodings`` that works, or None."""
    for codec in text_encodings(data):
        try:
            return data.decode(codec)
        except UnicodeDecodeError:
            continue
    return None
