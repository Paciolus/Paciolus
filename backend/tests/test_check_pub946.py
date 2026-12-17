"""Sprint 975 — scripts/check_pub946.py compares the MACRS tables with Publication 946.

Synthetic page text shaped like pypdf's extraction (headers, then each column's
numbers top to bottom); the real PDF is read by the scheduled workflow.
"""

from __future__ import annotations

import sys
from decimal import Decimal
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "scripts"))

import check_pub946 as cp  # noqa: E402

import depreciation_engine as de  # noqa: E402


def _fmt(values: list[Decimal]) -> str:
    return "\n".join(str(v) for v in values)


def _pages(a1_override: dict[int, list[Decimal]] | None = None) -> list[str]:
    a1 = {**de.MACRS_HY_200DB, **de.MACRS_HY_150DB, **(a1_override or {})}
    page_a1 = "Table A-1. 3-, 5-, 7-, 10-, 15-, and 20-Year Property\nHalf-Year Convention\nYear\n" + "\n".join(
        _fmt(a1[life]) for life in cp.A1_COLUMNS
    )
    mq = "\n".join(
        f"Table A-{q + 1}. Mid-Quarter Convention: Placed in Service in Quarter {q}\n{_fmt(s)}"
        for q, s in de.MACRS_MQ_5YR_200DB.items()
    )
    return [page_a1, mq]


def test_matching_tables_exit_0():
    code, lines = cp.check(_pages())
    assert code == 0
    assert sum("matches" in line for line in lines) == len(cp.A1_COLUMNS) + len(de.MACRS_MQ_5YR_200DB)


def test_a_changed_rate_exits_2_and_names_the_table():
    changed = list(de.MACRS_HY_200DB[7])
    changed[1] = Decimal("24.50")
    code, lines = cp.check(_pages({7: changed}))
    assert code == 2
    assert any("7-year: differs" in line for line in lines)


def test_missing_table_exits_1():
    code, lines = cp.check(["no tables here"])
    assert code == 1
    assert "Table A-1 not found" in lines[0]


def test_unreadable_pdf_exits_1(tmp_path):
    bad = tmp_path / "p946.pdf"
    bad.write_bytes(b"not a pdf")
    assert cp.main(["--pdf", str(bad)]) == 1
