"""Sprint 1045 (pre-launch order 39, item 39B): the trial-balance response is built in the worker thread.

Order 19 (item 6.3) found ``POST /audit/trial-balance`` returned its dict to FastAPI, which validated
and encoded it on the event loop (``serialize_response`` -> ``DecimalJSONResponse.render``). A TB
worker answered nothing, health probes included, for the whole encode of a 12-50 MB response.
Sprint 1009 had moved the other large analyses to ``prebuilt_json_response`` in the worker thread;
the TB route now does the same.

- The bytes are those of the old path (the route handing its dict to FastAPI), on the standard
  fixtures and a 25,000-row file, gzip and identity, status and headers included.
- An event-loop ticker shows no gap over a small bound while a large TB response is built.
"""

from __future__ import annotations

import asyncio
import importlib.util
import time
from contextlib import ExitStack, contextmanager
from datetime import datetime
from pathlib import Path
from typing import Any
from unittest.mock import patch

import httpx
import pytest

_REPO = Path(__file__).resolve().parents[2]


def _gen_data():
    spec = importlib.util.spec_from_file_location("lt_gen_data", _REPO / "scripts" / "loadtest" / "gen_data.py")
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _tb_file(rows: int) -> bytes:
    gen = _gen_data()
    headers, data, _ = gen.tb_rows(rows, seed=1045)
    return gen._csv_bytes(headers, data)


_SMALL = (
    "Account Name,Debit,Credit\nCash,1234.50,0\nAccounts Receivable,0.10,0\nAccounts Payable,0,1234.60\n"
).encode()

_FIXTURES = [
    ("small.csv", _SMALL),
    ("paciolus_test_tb_fy2025.csv", (_REPO / "tests" / "qa" / "paciolus_test_tb_fy2025.csv").read_bytes()),
    (
        "paciolus_test_tb_cascade_fy2025.csv",
        (_REPO / "tests" / "qa" / "paciolus_test_tb_cascade_fy2025.csv").read_bytes(),
    ),
]


def _old_route_path(model: Any, produce: Any) -> Any:
    """The route as it was: hand the dict to FastAPI, which validates and encodes it on the loop."""
    return produce()


async def _post(name: str, content: bytes, encoding: str, data: dict | None = None):
    from main import app

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        response = await client.post(
            "/audit/trial-balance",
            files={"file": (name, content, "text/csv")},
            data={"force_resubmit": "true", **(data or {})},
            headers={"accept-encoding": encoding},
        )
    headers = {k: v for k, v in response.headers.items() if k not in ("x-request-id", "date")}
    return response.status_code, headers, response.content


class _FrozenDatetime(datetime):
    """The analysis stamps ``timestamp`` with the time it ran; both runs get the same one."""

    @classmethod
    def now(cls, tz=None):  # type: ignore[override]
        return datetime(2026, 1, 2, 3, 4, 5, 678901, tzinfo=tz)


@contextmanager
def _frozen_clock():
    with ExitStack() as stack:
        for module in ("audit.ingestion", "audit.pipeline", "audit.streaming_auditor"):
            stack.enter_context(patch(f"{module}.datetime", _FrozenDatetime))
        yield


async def _assert_same_as_old(name: str, content: bytes, data: dict | None = None) -> None:
    import routes.audit_pipeline as target

    for encoding in ("gzip", "identity"):
        with _frozen_clock():
            new = await _post(name, content, encoding, data)
            with patch.object(target, "prebuilt_json_response", _old_route_path):
                old = await _post(name, content, encoding, data)
        assert new[0] == old[0] == 200, new[2][:300]
        assert new[1] == old[1]
        assert new[2] == old[2]


@pytest.mark.asyncio
@pytest.mark.usefixtures("bypass_csrf", "override_auth_verified")
@pytest.mark.parametrize("name,content", _FIXTURES, ids=[f[0] for f in _FIXTURES])
async def test_tb_bytes_match_the_old_path(name, content):
    await _assert_same_as_old(name, content)


@pytest.mark.asyncio
@pytest.mark.usefixtures("bypass_csrf", "override_auth_verified")
async def test_tb_bytes_match_the_old_path_with_materiality():
    await _assert_same_as_old("fy2025.csv", _FIXTURES[1][1], {"materiality_threshold": "25000"})


@pytest.mark.asyncio
@pytest.mark.usefixtures("bypass_csrf", "override_auth_verified")
async def test_tb_bytes_match_the_old_path_at_25000_rows():
    await _assert_same_as_old("tb25k.csv", _tb_file(25_000))


# How long the event loop may go without a tick while the response is built. The old path held it
# for the whole validation and encode of the response (about 1 s for 25,000 rows on a desktop).
MAX_TICK_GAP_SECONDS = 0.25


@pytest.mark.asyncio
@pytest.mark.usefixtures("bypass_csrf", "override_auth_verified")
async def test_building_a_large_tb_response_leaves_the_loop_free():
    from main import app

    content = _tb_file(25_000)
    gaps: list[float] = []
    done = asyncio.Event()

    async def ticker() -> None:
        last = time.perf_counter()
        while not done.is_set():
            await asyncio.sleep(0.005)
            now = time.perf_counter()
            gaps.append(now - last)
            last = now

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        tick = asyncio.create_task(ticker())
        try:
            response = await client.post(
                "/audit/trial-balance",
                files={"file": ("tb25k.csv", content, "text/csv")},
                data={"force_resubmit": "true"},
                headers={"accept-encoding": "identity"},
            )
        finally:
            done.set()
            await tick
    assert response.status_code == 200, response.text[:300]
    assert len(response.content) > 5_000_000  # a large response really was built
    assert max(gaps) < MAX_TICK_GAP_SECONDS, f"the event loop stalled for {max(gaps):.2f} s"
