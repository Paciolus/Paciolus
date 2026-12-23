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
  contains ``<digit>e-`` or ``0.0000``. If the body contains either sequence anywhere (a string
  value can too), the body is encoded the old way instead (``encode_json_content``), so the
  bytes never change.
- **Exact numbers.** The markers are rewritten here (``restore_exact_numbers``); the middleware
  then finds none and passes the body through.
- **Errors while encoding** (an amount above the supported limit, text that is not valid UTF-8)
  used to surface after the route returned, as a 500. They are raised as ``ResponseBuildError``,
  which is not a ``ValueError``, so a route's ``except ValueError`` cannot turn them into a 400.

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

# A float Pydantic writes differently from ``json.dumps`` always contains one of these.
_FLOAT_TEXT_MAY_DIFFER = re.compile(rb"[0-9]e-|0\.0000")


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


def prebuilt_json_response(model: Any, produce_content: Callable[[], Any]) -> Response:
    """Validate and encode a route's result into a finished JSON response. Call it in the worker thread.

    ``produce_content`` returns the dict the route used to return. It is called here, so the
    dict's only reference is dropped once it is validated and before the body is written.
    """
    adapter = _adapter(model)
    value = _validated(adapter, produce_content())
    try:
        body = adapter.dump_json(value, by_alias=True)
        if _FLOAT_TEXT_MAY_DIFFER.search(body):
            del body
            body = encode_json_content(adapter.dump_python(value, mode="json", by_alias=True))
    except Exception as exc:  # noqa: BLE001 — every encoding failure was a 500 before
        raise ResponseBuildError(f"{type(exc).__name__} while encoding the {model.__name__} response") from exc
    del value
    return Response(content=restore_exact_numbers(body), media_type="application/json")
