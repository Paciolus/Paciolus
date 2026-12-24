"""Sprint 1046 (pre-launch order 39, item 39C): a large response is encoded once.

``prebuilt_json_response`` wrote the body with Pydantic's ``dump_json``, and if the body contained
``<digit>e-`` or ``0.0000`` anywhere it threw the body away and encoded it again the old way
(``dump_python(mode="json")`` then ``json.dumps``). On large results the pattern almost always
appears, so the second encode almost always ran (order 19, item 6.2). Now only the float tokens
Pydantic writes differently are rewritten, in place, to ``json.dumps``'s text.

- the body never goes through the fallback encoding;
- a fuzz over floats near 1e-4, exponents, negative zero, huge values and look-alike strings gives
  the old fallback's bytes exactly;
- the standard fixtures' endpoint responses are unchanged (``test_sprint1009_prebuilt_responses``
  and ``test_sprint1045_tb_prebuilt_response`` compare each endpoint with the old path).
"""

from __future__ import annotations

import json
import math
import random
import struct
from decimal import Decimal
from typing import Any, Optional
from unittest.mock import patch

import pytest
from pydantic import BaseModel, TypeAdapter

from shared.exact_json import ExactMoney, restore_exact_numbers
from shared.json_response_builder import encode_json_content, prebuilt_json_response


def _old_fallback(model: Any, content: Any) -> bytes:
    """What the fallback path (and FastAPI before Sprint 1009) wrote."""
    adapter = TypeAdapter(model)
    value = adapter.validate_python(content, from_attributes=True)
    return restore_exact_numbers(encode_json_content(adapter.dump_python(value, mode="json", by_alias=True)))


class Row(BaseModel):
    label: str
    rate: float
    ratio: Optional[float] = None
    amount: ExactMoney
    values: list[float] = []
    meta: dict[str, Any] = {}


class Doc(BaseModel):
    rows: list[Row]
    top: float
    note: str


def _floats(rng: random.Random, n: int) -> list[float]:
    out: list[float] = [0.0, -0.0, 1e-4, 9.999999999999999e-05, 0.0001000001, 1e-5, -1e-5, 1e-7, 5e-324,
                        2.2250738585072014e-308, 1.7976931348623157e308, -1.7976931348623157e308, 1e16, 1e15,
                        1e21, 1e22, 1e300, 1e-300, 0.1, 123.0, 0.00010]  # fmt: skip
    for _ in range(n):
        kind = rng.randrange(6)
        if kind == 0:
            out.append(rng.uniform(0.5e-4, 2e-4) * rng.choice([1, -1]))  # near 1e-4
        elif kind == 1:
            out.append(rng.random() * 10.0 ** rng.randrange(-320, 308))  # every exponent
        elif kind == 2:
            f = struct.unpack("d", struct.pack("Q", rng.getrandbits(64)))[0]
            out.append(f if math.isfinite(f) else 0.5)  # any bit pattern
        elif kind == 3:
            out.append(float(rng.randrange(-(10**18), 10**18)))  # huge integers
        elif kind == 4:
            out.append(rng.random())
        else:
            out.append(round(rng.random(), rng.randrange(1, 9)) / 10 ** rng.randrange(0, 8))
    return out


_LOOKALIKES = [
    "0.00001", "1e-05", "ratio 3e-7 here", '"0.0000"', "x\\", '\\"1e-7\\"', "a\\\\", "\u00e9 2e-9",
    "\\u0022", "0.00001,0.00002", "[1e-7]", '{"r":1e-7}',
]  # fmt: skip


def _doc(rng: random.Random, floats: list[float]) -> dict:
    rows = []
    it = iter(floats)
    for i in range(len(floats) // 4):
        rows.append(
            {
                "label": rng.choice(_LOOKALIKES) + str(i),
                "rate": next(it),
                "ratio": next(it) if i % 3 else None,
                "amount": Decimal(rng.randrange(-(10**12), 10**12)).scaleb(-2),
                "values": [next(it), next(it)],
                "meta": {rng.choice(_LOOKALIKES): rng.choice(floats), "s": rng.choice(_LOOKALIKES)},
            }
        )
    return {"rows": rows, "top": rng.choice(floats), "note": "".join(rng.choice(_LOOKALIKES) for _ in range(5))}


def test_fuzz_matches_the_old_fallback_byte_for_byte():
    rng = random.Random(1046)
    for _ in range(40):
        content = _doc(rng, _floats(rng, 400))
        assert prebuilt_json_response(Doc, lambda c=content: c).body == _old_fallback(Doc, content)


@pytest.mark.parametrize(
    "value", [1e-5, -1e-5, 1e-7, 2.5e-08, 5e-324, 9.999999999999999e-05, 1e-4, -0.0, 0.0, 1e16, 1e300, 1e-300]
)
def test_single_values(value):
    content = {"rows": [], "top": value, "note": "n"}
    body = prebuilt_json_response(Doc, lambda: content).body
    assert body == _old_fallback(Doc, content)
    assert f'"top":{json.dumps(value)}'.encode() in body


def test_the_body_is_encoded_once():
    """A body with floats Pydantic writes differently no longer goes through the fallback encoding."""
    rng = random.Random(7)
    content = _doc(rng, [1e-5, 2e-7, 0.25, 3e-9] * 50)

    def refuse(*_a: Any, **_k: Any) -> bytes:
        raise AssertionError("the body was encoded a second time")

    with patch("shared.json_response_builder.encode_json_content", side_effect=refuse):
        body = prebuilt_json_response(Doc, lambda: content).body
    assert body == _old_fallback(Doc, content)
    assert b"1e-05" in body and b"2e-07" in body
