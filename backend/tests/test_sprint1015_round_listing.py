"""Sprint 1015 (pre-launch order 21, item 10A, decision 5; review CHG-36): a capped
round-amount list says how many it shows of how many were flagged.

The four round-amount tests (JE T4, AP-T4, payroll PR-T3, revenue RT-03) count
every round amount (``entries_flagged`` and the flag rate use the full count) and
list only the ``round_amount_max_flags`` most severe. Before this sprint nothing
said the list was cut: the screen said "+ 45 more" for 812 round amounts, and the
memo and the CSV listed 50 as if they were all. Now a cut result carries a
``listing`` and the API response, the memo, the CSV and the screen all say
"50 of 812 shown". A list that is not cut says nothing new.
"""

from __future__ import annotations

import csv
import io
import json
import re
from pathlib import Path
from typing import Any

import httpx
import pytest

from shared.flag_listing import ROUND_AMOUNT_SELECTION, build_listing, shown_text
from tests.sprint1015_round_data import (
    AP_COLUMNS,
    JE_COLUMNS,
    PAYROLL_COLUMNS,
    REVENUE_COLUMNS,
    ROUND_TEST_NAME,
    ap_rows,
    je_rows,
    payroll_rows,
    revenue_rows,
    round_test,
    run_tool,
)

REPO = Path(__file__).resolve().parents[2]
FRONTEND = REPO / "frontend" / "src"
TOOLS = ("je", "ap", "payroll", "revenue")

ROUTES = {
    "je": ("/audit/journal-entries", JE_COLUMNS, je_rows, "/export/je-testing-memo", "/export/csv/je-testing"),
    "ap": ("/audit/ap-payments", AP_COLUMNS, ap_rows, "/export/ap-testing-memo", "/export/csv/ap-testing"),
    "payroll": (
        "/audit/payroll-testing",
        PAYROLL_COLUMNS,
        payroll_rows,
        "/export/payroll-testing-memo",
        "/export/csv/payroll-testing",
    ),
    "revenue": (
        "/audit/revenue-testing",
        REVENUE_COLUMNS,
        revenue_rows,
        "/export/revenue-testing-memo",
        "/export/csv/revenue-testing",
    ),
}


# ─────────────────────────── Engines ───────────────────────────


def _core(listing: dict) -> dict:
    """The listing without ``by_severity`` (Sprint 1018), which the 10D tests check."""
    return {k: v for k, v in listing.items() if k != "by_severity"}


@pytest.mark.parametrize("tool", TOOLS)
@pytest.mark.parametrize("n", [49, 50])
def test_a_list_that_is_not_cut_carries_nothing_new(tool, n):
    t = round_test(run_tool(tool, n), tool)
    assert t["entries_flagged"] == n
    assert len(t["flagged_entries"]) == n
    assert "listing" not in t


@pytest.mark.parametrize("tool", TOOLS)
@pytest.mark.parametrize("n", [51, 812])
def test_a_cut_list_says_how_many_of_how_many(tool, n):
    t = round_test(run_tool(tool, n), tool)
    assert t["entries_flagged"] == n  # unchanged: the full count
    assert len(t["flagged_entries"]) == 50  # unchanged: the cap
    assert _core(t["listing"]) == {"shown": 50, "flagged": n, "cap": 50, "selection": ROUND_AMOUNT_SELECTION}
    assert sum(t["listing"]["by_severity"].values()) == n
    assert t["flag_rate"] == round(n / (n + 300), 4)


@pytest.mark.parametrize("tool", TOOLS)
def test_a_user_set_cap_is_the_one_reported(tool):
    t = round_test(run_tool(tool, 812, cap=5), tool)
    assert len(t["flagged_entries"]) == 5
    assert _core(t["listing"]) == {"shown": 5, "flagged": 812, "cap": 5, "selection": ROUND_AMOUNT_SELECTION}


def test_je_cap_from_saved_settings_is_the_one_reported():
    from je_testing_engine import JETestingConfig, run_je_testing
    from shared.saved_testing_config import JE_SPEC, apply_saved_config

    outcome = apply_saved_config(JETestingConfig(), {"round_amount_max_flags": 5}, JE_SPEC)
    assert outcome.config.round_amount_max_flags == 5
    result = run_je_testing(je_rows(812), JE_COLUMNS, config=outcome.config).to_dict()
    t = round_test(result, "je")
    assert t["listing"]["shown"] == 5 and t["listing"]["cap"] == 5 and t["listing"]["flagged"] == 812


def test_wording():
    listing = build_listing(shown=50, flagged=812, cap=50, selection=ROUND_AMOUNT_SELECTION)
    assert shown_text(listing) == "50 of 812 shown"
    assert shown_text(build_listing(shown=50, flagged=1812, cap=50, selection="x")) == "50 of 1,812 shown"
    assert build_listing(shown=50, flagged=50, cap=50, selection="x") is None


def test_the_screen_builds_the_same_words():
    """The screen's helper builds "<shown> of <flagged> shown" with en-US grouping, like ``shown_text``."""
    ts = (FRONTEND / "utils" / "flagListing.ts").read_text(encoding="utf-8")
    assert "new Intl.NumberFormat('en-US')" in ts
    assert "`${COUNT.format(listing.shown)} of ${COUNT.format(listing.flagged)} shown`" in ts
    methodology = (FRONTEND / "content" / "methodology-sources.ts").read_text(encoding="utf-8")
    assert ROUND_AMOUNT_SELECTION in methodology


# ─────────────────────────── API, memo, CSV ───────────────────────────


def _csv_bytes(columns: list[str], rows: list[dict]) -> bytes:
    out = io.StringIO()
    w = csv.DictWriter(out, fieldnames=columns)
    w.writeheader()
    w.writerows(rows)
    return out.getvalue().encode()


def _pdf_text(pdf: bytes) -> str:
    from pypdf import PdfReader

    text = "\n".join(page.extract_text() or "" for page in PdfReader(io.BytesIO(pdf)).pages)
    text = re.sub(r"Reference ([A-Z]+)-\d{4}-\d{4}-\d+", r"Reference \1", text)
    return re.sub(r"Generated \d{1,2} \w{3} \d{4} \d\d:\d\d UTC", "Generated", text)


def _squash(text: str) -> str:
    return re.sub(r"\s+", " ", text)


async def _post(path: str, **kwargs: Any) -> httpx.Response:
    from main import app

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        response = await client.post(path, **kwargs)
    assert response.status_code == 200, response.text[:400]
    return response


async def _analyse(tool: str, n: int) -> dict:
    path, columns, rows_fn, _m, _c = ROUTES[tool]
    files = {"file": ("round.csv", _csv_bytes(columns, rows_fn(n)), "text/csv")}
    return (await _post(path, files=files)).json()


def _body(result: dict) -> dict:
    return {**{k: v for k, v in result.items() if k != "sampling_result"}, "filename": "round"}


@pytest.mark.asyncio
@pytest.mark.usefixtures("bypass_csrf", "override_auth_verified")
@pytest.mark.parametrize("tool", TOOLS)
async def test_api_memo_and_csv_say_50_of_812(tool):
    from shared.export_compact import build_export_specs, compact_request

    result = await _analyse(tool, 812)
    t = round_test(result, tool)
    assert t["entries_flagged"] == 812
    assert _core(t["listing"]) == {"shown": 50, "flagged": 812, "cap": 50, "selection": ROUND_AMOUNT_SELECTION}

    _p, _cols, _rows, memo_route, csv_route = ROUTES[tool]
    specs = build_export_specs()
    body = _body(result)
    name = ROUND_TEST_NAME[tool]

    memo_full = await _post(memo_route, json=body)
    memo_compact = await _post(memo_route, json=json.loads(json.dumps(compact_request(body, specs[memo_route]))))
    memo_text = _squash(_pdf_text(memo_full.content))
    assert _pdf_text(memo_compact.content) == _pdf_text(memo_full.content)
    assert (
        f"{name}: 50 of 812 shown in the CSV export and on screen ({ROUND_AMOUNT_SELECTION}); "
        "all 812 are counted above." in memo_text
    )

    csv_full = await _post(csv_route, json=body)
    csv_compact = await _post(csv_route, json=json.loads(json.dumps(compact_request(body, specs[csv_route]))))
    assert csv_compact.content == csv_full.content
    lines = list(csv.reader(io.StringIO(csv_full.content.decode("utf-8-sig"))))
    assert [f"{name}: 50 of 812 shown", f"Rows listed: {ROUND_AMOUNT_SELECTION}"] in lines
    # The flagged rows only: the methodology sections after them also name each test (Sprint 1088).
    flagged = lines[: lines.index(["METHODOLOGY"])] if ["METHODOLOGY"] in lines else lines
    rows_for_test = [r for r in flagged if r and r[0] == name]
    assert len(rows_for_test) == 50


@pytest.mark.asyncio
@pytest.mark.usefixtures("bypass_csrf", "override_auth_verified")
@pytest.mark.parametrize("tool", TOOLS)
async def test_api_memo_and_csv_say_nothing_at_50(tool):
    result = await _analyse(tool, 50)
    t = round_test(result, tool)
    assert t.get("listing") is None

    _p, _cols, _rows, memo_route, csv_route = ROUTES[tool]
    body = _body(result)
    memo_text = _squash(_pdf_text((await _post(memo_route, json=body)).content))
    assert " shown in the CSV export and on screen" not in memo_text
    csv_text = (await _post(csv_route, json=body)).content.decode("utf-8-sig")
    assert " shown," not in csv_text and "Rows listed:" not in csv_text
