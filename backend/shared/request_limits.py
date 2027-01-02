"""How large a request body each kind of route accepts.

``MaxBodySizeMiddleware`` asks ``body_limit`` before it reads a body. A route with no entry gets the
default, 1 MB, so a new JSON route is small until someone gives it a reason to be larger, and
``tests/test_request_limits.py`` fails when a route that takes a file is missing from the upload list.

========================  =======  ====================================================================
Requests                  Limit    Why
========================  =======  ====================================================================
File analyses             110 MB   the 100 MB per-file limit plus multipart overhead
Public forms              64 KB    sign-in family, contact, waitlist, share download: a few short fields
Results sent for export   64 MB    the largest compacted request measured was 28 MB (50,000 journal
                                   entries in a 30 MB file, 37,681 of them flagged); three trial
                                   balances posted for comparison are in the same class
A report to share         70 MB    the 50 MB file limit, carried as base64 (4/3 of the size)
Rows typed or read in     32 MB    the largest a tool's own field limits allow is about 25 MB (50
the browser                        entities of 5,000 accounts)
Everything else           1 MB
========================  =======  ====================================================================

JSON takes many times its own size once parsed when it is mostly brackets and commas, so the JSON
classes above 1 MB also have a limit on the number of values. The largest real request measured
carried 1.6 million; the limit is 5 million.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from security_middleware import MAX_REQUEST_BODY_BYTES
from shared.heavy_admission import HEAVY_COMPARISON_PATHS, HEAVY_UPLOAD_PATHS, is_heavy

KIB = 1024
MIB = 1024 * 1024

DEFAULT_BODY_BYTES = 1 * MIB
PUBLIC_FORM_BODY_BYTES = 64 * KIB
RESULTS_BODY_BYTES = 64 * MIB
SHARE_BODY_BYTES = 70 * MIB
ROWS_BODY_BYTES = 32 * MIB
MAX_JSON_VALUES = 5_000_000


@dataclass(frozen=True)
class BodyLimit:
    max_bytes: int
    # None: not counted (files, and bodies too small to matter).
    max_json_values: int | None = None


UPLOAD_LIMIT = BodyLimit(MAX_REQUEST_BODY_BYTES)
DEFAULT_LIMIT = BodyLimit(DEFAULT_BODY_BYTES)
PUBLIC_FORM_LIMIT = BodyLimit(PUBLIC_FORM_BODY_BYTES)
RESULTS_LIMIT = BodyLimit(RESULTS_BODY_BYTES, MAX_JSON_VALUES)
SHARE_LIMIT = BodyLimit(SHARE_BODY_BYTES, MAX_JSON_VALUES)
ROWS_LIMIT = BodyLimit(ROWS_BODY_BYTES, MAX_JSON_VALUES)

# Bulk upload answers 501 without reading the body; a file sent to it should get that answer.
UPLOAD_PATHS: frozenset[str] = HEAVY_UPLOAD_PATHS | {"/upload/bulk"}

# Tools whose rows are typed or read in the browser and posted as JSON. Their CSV exports post the
# same rows and are in the results class with every other export.
ROW_ENTRY_PATHS: frozenset[str] = frozenset(
    {
        "/audit/account-risk-heatmap",
        "/audit/form-1099",
        "/audit/intercompany-elimination",
        "/audit/sod/analyze",
        "/audit/w2-reconciliation",
    }
)

SHARE_CREATE_PATH = "/export-sharing/create"

_PUBLIC_FORM_PATHS: frozenset[str] = frozenset({"/contact/submit", "/waitlist"})
_PUBLIC_FORM_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"^/auth/"),
    re.compile(r"^/export-sharing/[^/]+/download$"),
)


def is_public_form(path: str) -> bool:
    return path in _PUBLIC_FORM_PATHS or any(p.match(path) for p in _PUBLIC_FORM_PATTERNS)


def body_limit(method: str, path: str) -> BodyLimit:
    """The limit for one request. Only POST routes take anything larger than the default."""
    if is_public_form(path):
        return PUBLIC_FORM_LIMIT
    if method != "POST":
        return DEFAULT_LIMIT
    if path in UPLOAD_PATHS:
        return UPLOAD_LIMIT
    if path == SHARE_CREATE_PATH:
        return SHARE_LIMIT
    if path in ROW_ENTRY_PATHS:
        return ROWS_LIMIT
    if path in HEAVY_COMPARISON_PATHS or is_heavy(method, path):
        return RESULTS_LIMIT
    return DEFAULT_LIMIT


def count_json_values(chunk: bytes) -> int:
    """Values a chunk of JSON adds: one per opening bracket and one per comma.

    Commas inside text count too, so this reads high, never low.
    """
    return chunk.count(b"[") + chunk.count(b"{") + chunk.count(b",")
