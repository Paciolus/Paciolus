"""Large analysis responses built in the worker thread (Sprint 1009, review PERF B-01).

When a route returns a dict, FastAPI validates it against the response model and encodes it on
the event loop: the model is dumped to JSON-ready Python data (``dump_python(mode="json")``),
``DecimalJSONResponse`` writes that with ``json.dumps``, and ``ExactNumberMiddleware`` rewrites
the exact-number markers. For a 50,000-row analysis that held the loop for 2-4 seconds, so every
other request on the worker waited, health probes included.

The large analysis endpoints call ``prebuilt_json_response`` inside their worker thread instead
and return the finished ``Response``, which FastAPI sends as it is. The bytes are the ones the
old path produced:

- **Validation** is the call FastAPI makes (``TypeAdapter.validate_python(..., from_attributes=True)``).
  A failure raises FastAPI's ``ResponseValidationError``, so it is still a 500.
- **Encoding.** Pydantic's ``dump_json`` writes the validated model straight to bytes, without
  the intermediate copy of the whole result. Its text equals ``json.dumps`` of the JSON-mode dump
  except for some floats: below 1e-4 it writes ``0.00001`` where ``json.dumps`` writes ``1e-05``,
  and it does not pad exponents (``1e-7`` against ``1e-07``). Every float it writes differently
  contains ``<digit>e-`` or ``0.0000``. Sprint 1046 (pre-launch order 39C): those float tokens,
  and only those, are rewritten in place to ``json.dumps``'s text (``_with_json_dumps_floats``),
  so the bytes never change and the body is encoded once. It used to be thrown away and encoded
  again the old way whenever either sequence appeared anywhere, which on a large result is
  almost always, doubling the encode time and holding the model, a JSON-ready copy of the whole
  result and the string at once.
- **Exact numbers.** The markers are rewritten here (``restore_exact_numbers``); the middleware
  then finds none and passes the body through.
- **Errors while encoding** (an amount above the supported limit, text that is not valid UTF-8)
  used to surface after the route returned, as a 500. They are raised as ``ResponseBuildError``,
  which is not a ``ValueError``, so a route's ``except ValueError`` cannot turn them into a 400.

- **In pieces.** Sprint 1074 (pre-launch order 40A): a result of more than a few thousand values is
  validated and encoded a part at a time (``shared/json_pieces.py``), because one call over a
  whole large result holds the GIL for over a second and two at once stopped the worker
  answering anything. The parts join to the same bytes. If any part fails, the parts are thrown
  away and the whole result goes through the single calls, so a malformed result raises exactly
  the error it did.

Compression is unchanged: ``GZipMiddleware`` compresses the body as before.

One difference remains: a float NaN or infinity. ``json.dumps`` refused it (a 500); ``dump_json``
writes ``null``. The upload parsers reject non-finite numbers, and no fixture produces one.
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable
from decimal import Decimal
from functools import lru_cache
from typing import Any

from fastapi.exceptions import ResponseValidationError
from pydantic import TypeAdapter, ValidationError
from starlette.responses import Response

from shared.exact_json import restore_exact_numbers
from shared.json_pieces import encoded_pieces, is_large

# A float Pydantic writes differently from ``json.dumps`` always contains one of these.
_FLOAT_TEXT_MAY_DIFFER = re.compile(rb"[0-9]e-|0\.0000")


# Characters a JSON number token is made of.
_NUMBER_BYTES = frozenset(b"0123456789+-.eE")
_QUOTE = ord('"')
_BACKSLASH = ord("\\")


def _escaped_quote_positions(body: bytes) -> list[int]:
    """Positions of the ``"`` characters that are escaped inside a string (``\\"``), in order."""
    positions: list[int] = []
    i = body.find(b'\\"')
    while i != -1:
        run = 0
        j = i
        while j >= 0 and body[j] == _BACKSLASH:
            run += 1
            j -= 1
        if run % 2 == 1:
            positions.append(i + 1)
        i = body.find(b'\\"', i + 1)
    return positions


def _with_json_dumps_floats(body: bytes) -> bytes:
    """``body`` with each float token Pydantic wrote differently replaced by ``json.dumps``'s text.

    A candidate is a match of ``_FLOAT_TEXT_MAY_DIFFER``. It is a number only if it lies outside
    every string: an even count of unescaped ``"`` before it. The token around it is re-read as a
    float (Pydantic writes the shortest text that round-trips, so the value is exact) and written
    as ``json.dumps`` writes it. Text inside strings is never touched.
    """
    first = _FLOAT_TEXT_MAY_DIFFER.search(body)
    if first is None:
        return body
    escaped = _escaped_quote_positions(body)
    escaped_before = 0
    quotes_before = 0
    counted_to = 0
    parts: list[bytes] = []
    copied_to = 0
    for match in _FLOAT_TEXT_MAY_DIFFER.finditer(body, first.start()):
        at = match.start()
        if at < copied_to:
            continue  # inside a token already rewritten
        quotes_before += body.count(b'"', counted_to, at)
        counted_to = at
        while escaped_before < len(escaped) and escaped[escaped_before] < at:
            escaped_before += 1
        if (quotes_before - escaped_before) % 2:
            continue  # inside a string
        start = at
        while start > 0 and body[start - 1] in _NUMBER_BYTES:
            start -= 1
        end = match.end()
        while end < len(body) and body[end] in _NUMBER_BYTES:
            end += 1
        token = body[start:end]
        text = json.dumps(float(token)).encode()
        if text != token:
            parts.append(body[copied_to:start])
            parts.append(text)
            copied_to = end
    if not parts:
        return body
    parts.append(body[copied_to:])
    return b"".join(parts)


class ResponseBuildError(RuntimeError):
    """A validated response could not be encoded (reported as a 500, as before)."""


def encode_json_content(content: Any) -> bytes:
    """JSON bytes for JSON-ready data, exactly as ``DecimalJSONResponse`` writes them."""
    return json.dumps(
        content,
        cls=_DecimalEncoder,
        ensure_ascii=False,
        allow_nan=False,
        indent=None,
        separators=(",", ":"),
    ).encode("utf-8")


class _DecimalEncoder(json.JSONEncoder):
    """JSON encoder that serializes Decimal as string to preserve precision."""

    def default(self, obj: Any) -> Any:
        if isinstance(obj, Decimal):
            return str(obj)
        return super().default(obj)


@lru_cache(maxsize=None)
def _adapter(model: Any) -> TypeAdapter[Any]:
    return TypeAdapter(model)


def _validated(adapter: TypeAdapter[Any], content: Any) -> Any:
    try:
        return adapter.validate_python(content, from_attributes=True)
    except ValidationError as exc:
        errors = [{**e, "loc": ("response", *e["loc"])} for e in exc.errors(include_url=False)]
        raise ResponseValidationError(errors=errors, body=content) from None


def _finished(body: bytes) -> bytes:
    """Encoded JSON (a whole body or a self-contained part) with its final number text."""
    return restore_exact_numbers(_with_json_dumps_floats(body))


def _body_in_pieces(model: Any, content: Any) -> list[bytes] | None:
    """The body in parts, or None if any part failed: the caller then raises the whole result's error."""
    try:
        return list(encoded_pieces(model, content, _finished))
    except MemoryError:
        raise
    except Exception:  # noqa: BLE001 — whatever failed, the single calls over the whole result report it
        return None


def prebuilt_json_response(model: Any, produce_content: Callable[[], Any]) -> Response:
    """Validate and encode a route's result into a finished JSON response. Call it in the worker thread.

    ``produce_content`` returns the dict the route used to return. It is called here, so the
    dict's only reference is dropped before the body is joined (a large result, built in pieces)
    or before it is written (a small one).
    """
    content = produce_content()
    if is_large(content):
        pieces = _body_in_pieces(model, content)
        if pieces is not None:
            del content
            return Response(content=b"".join(pieces), media_type="application/json")
    adapter = _adapter(model)
    value = _validated(adapter, content)
    del content
    try:
        body = _with_json_dumps_floats(adapter.dump_json(value, by_alias=True))
    except Exception as exc:  # noqa: BLE001 — every encoding failure was a 500 before
        raise ResponseBuildError(f"{type(exc).__name__} while encoding the {model.__name__} response") from exc
    del value
    return Response(content=restore_exact_numbers(body), media_type="application/json")
