"""Validate and encode a large response a few thousand values at a time (Sprint 1074, order 40A).

One ``validate_python`` call over a 100,000-row result, and one ``dump_json`` call after it, each
hold the GIL for over a second, so nothing else on the worker runs, health probes included.
``encoded_pieces`` makes the same two calls on parts of the result (some of a list's items, some
of a dict's entries, some of a model's fields) and returns the encoded parts in order. Between two
calls the interpreter can switch threads. Joined, the parts are the bytes the single pair of calls
would write.

Every value still goes through the validator and serializer its place in the response model
declares; only the size of each call changes. A part is cut only where cutting cannot matter:

- lists, and dicts whose keys are all strings, typed or free-form (``Any``);
- models that declare nothing but fields (``_is_plain``): no validators, serializers, computed
  fields, aliases or settings other than ``extra="ignore"``.

Anything else is validated and encoded whole.

A validation error raised here names a position inside a part, not inside the response. The caller
(``shared/json_response_builder.py``) discards it and validates the whole result, which raises the
error the response model has always raised.
"""

from __future__ import annotations

import json
from collections.abc import Callable, Iterable, Iterator
from functools import lru_cache
from types import NoneType, UnionType
from typing import Annotated, Any, NamedTuple, Union, get_args, get_origin

from pydantic import BaseModel, ConfigDict, Field, RootModel, TypeAdapter, create_model
from pydantic.fields import FieldInfo

# Values (scalars and containers) in one validate + encode call: a few milliseconds' work.
MAX_PIECE_VALUES = 5_000

# Applied to each encoded part before it is joined to the others.
Finish = Callable[[bytes], bytes]


@lru_cache(maxsize=None)
def _adapter(annotation: Any) -> TypeAdapter[Any]:
    return TypeAdapter(annotation)


def _count(value: Any, limit: int) -> int:
    """Values in ``value``, nested ones included. Stops soon after passing ``limit``."""
    kind = type(value)
    if kind is dict:
        children: Iterable[Any] = value.values()
    elif kind is list:
        children = value
    else:
        return 1
    total = 1 + len(value)
    if total > limit:
        return total
    for child in children:
        if type(child) is dict or type(child) is list:
            total += _count(child, limit - total + 1) - 1  # the child itself is in len(value)
            if total > limit:
                break
    return total


def is_large(value: Any) -> bool:
    """Whether ``value`` is worth more than one piece."""
    return _count(value, MAX_PIECE_VALUES) > MAX_PIECE_VALUES


class _Shape(NamedTuple):
    """How a value of one annotation may be cut: ``list`` / ``dict`` / ``any`` / ``model`` / ``whole``."""

    kind: str
    item: Any = None


def _is_plain(model: type[BaseModel]) -> bool:
    """Whether a model declares only fields, so validating them apart equals validating them together."""
    decorators = model.__pydantic_decorators__
    return (
        not issubclass(model, RootModel)
        and set(model.model_config) <= {"extra"}
        and model.model_config.get("extra", "ignore") == "ignore"
        and not any(getattr(decorators, name) for name in decorators.__dataclass_fields__)
        and not model.__pydantic_custom_init__
        and model.__pydantic_post_init__ is None
        and "__get_pydantic_core_schema__" not in {k for c in model.__mro__[: -len(BaseModel.__mro__)] for k in vars(c)}
        and not any(_renamed_or_conditional(f) for f in model.model_fields.values())
    )


def _renamed_or_conditional(field: FieldInfo) -> bool:
    return bool(
        field.alias or field.validation_alias or field.serialization_alias or field.exclude_if or field.discriminator
    )


@lru_cache(maxsize=None)
def _shape(annotation: Any) -> _Shape:
    if annotation is Any:
        return _Shape("any")
    if annotation is list:
        return _Shape("list", Any)
    if annotation is dict:
        return _Shape("dict", Any)
    origin, args = get_origin(annotation), get_args(annotation)
    if origin in (Union, UnionType):
        others = [a for a in args if a is not NoneType]
        return _shape(others[0]) if len(others) == 1 else _Shape("whole")
    if origin is list:
        return _Shape("list", args[0])
    if origin is dict and args[0] is str:
        return _Shape("dict", args[1])
    if isinstance(annotation, type) and issubclass(annotation, BaseModel) and _is_plain(annotation):
        return _Shape("model", annotation)
    return _Shape("whole")


@lru_cache(maxsize=None)
def _model_of(model: type[BaseModel], names: tuple[str, ...]) -> type[BaseModel]:
    """``model`` with only the fields in ``names``, each declared as it is there."""
    fields: dict[str, Any] = {}
    for name in names:
        info = model.model_fields[name].asdict()
        fields[name] = Annotated[(info["annotation"], *info["metadata"], Field(**info["attributes"]))]  # noqa: F821
    return create_model(model.__name__, __config__=ConfigDict(extra="ignore"), **fields)


def _whole(annotation: Any, value: Any, finish: Finish) -> bytes:
    adapter = _adapter(annotation)
    return finish(adapter.dump_json(adapter.validate_python(value, from_attributes=True), by_alias=True))


def encoded_pieces(annotation: Any, value: Any, finish: Finish) -> Iterator[bytes]:
    """The JSON of ``value`` validated as ``annotation``, in parts that join to the whole body."""
    shape = _shape(annotation)
    kind = type(value)
    if not is_large(value):
        yield _whole(annotation, value, finish)
    elif kind is list and shape.kind in ("list", "any"):
        yield from _list_pieces(annotation, shape.item or Any, value, finish)
    elif kind is dict and shape.kind in ("dict", "any") and all(type(k) is str for k in value):
        yield from _dict_pieces(annotation, shape.item or Any, value, finish)
    elif kind is dict and shape.kind == "model":
        yield from _model_pieces(shape.item, value, finish)
    else:
        yield _whole(annotation, value, finish)


def _groups(items: Iterable[tuple[Any, Any]]) -> Iterator[tuple[list[Any], bool]]:
    """``(key, value)`` items grouped up to the piece size; a large value comes alone (``True``)."""
    limit = MAX_PIECE_VALUES
    group: list[Any] = []
    total = 0
    for key, value in items:
        size = _count(value, limit)
        if group and total + size > limit:
            yield group, False
            group, total = [], 0
        if size > limit:
            yield [(key, value)], True
        else:
            group.append((key, value))
            total += size
    if group:
        yield group, False


def _list_pieces(annotation: Any, item: Any, value: list[Any], finish: Finish) -> Iterator[bytes]:
    opening = b"["
    for group, large in _groups(enumerate(value)):
        yield opening
        opening = b","
        if large:
            yield from encoded_pieces(item, group[0][1], finish)
        else:
            yield _whole(annotation, [v for _, v in group], finish)[1:-1]
    yield b"]"


def _dict_pieces(annotation: Any, item: Any, value: dict[str, Any], finish: Finish) -> Iterator[bytes]:
    opening = b"{"
    for group, large in _groups(value.items()):
        yield opening
        opening = b","
        if large:
            key, entry = group[0]
            yield _adapter(str).dump_json(key) + b":"
            yield from encoded_pieces(item, entry, finish)
        else:
            yield _whole(annotation, dict(group), finish)[1:-1]
    yield b"}"


def _model_pieces(model: type[BaseModel], value: dict[str, Any], finish: Finish) -> Iterator[bytes]:
    opening = b"{"
    fields = model.model_fields
    for group, large in _groups((name, value.get(name)) for name in fields):
        name = group[0][0]
        if large and not fields[name].metadata and not fields[name].exclude:
            yield opening + json.dumps(name).encode() + b":"
            yield from encoded_pieces(fields[name].annotation, value[name], finish)
        else:
            part = {n: value[n] for n, _ in group if n in value}
            body = _whole(_model_of(model, tuple(n for n, _ in group)), part, finish)[1:-1]
            if not body:
                continue  # every field in the group is excluded
            yield opening
            yield body
        opening = b","
    yield b"}" if opening == b"," else b"{}"
