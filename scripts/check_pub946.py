#!/usr/bin/env python3
"""Sprint 975: compare the engine's MACRS tables with the current IRS Publication 946.

Downloads https://www.irs.gov/pub/irs-pdf/p946.pdf (the current edition), reads
Table A-1 (half-year convention, 3- to 20-year property) and Tables A-2 to A-5
(mid-quarter convention, 5-year property, quarters 1-4), and compares each with
``backend/depreciation_engine.py``. Never writes the engine: a difference is
reported for a person to review (docs/runbooks/figure-currency.md).

Usage:
    python scripts/check_pub946.py [--pdf path/to/p946.pdf] [--report out.md]

Exit codes: 0 every table matches; 1 the PDF could not be read or a table was
not found; 2 a table differs from the engine.
"""

from __future__ import annotations

import argparse
import io
import logging
import re
import sys
import urllib.request
from decimal import Decimal
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "backend"))

PUB946_URL = "https://www.irs.gov/pub/irs-pdf/p946.pdf"
NUMBER = re.compile(r"\b\d{1,2}\.\d{2,3}\b")
A1_COLUMNS = (3, 5, 7, 10, 15, 20)  # left to right in Table A-1


def load_pdf(path: str | None) -> bytes:
    if path:
        return Path(path).read_bytes()
    req = urllib.request.Request(PUB946_URL, headers={"User-Agent": "paciolus-source-check"})
    with urllib.request.urlopen(req, timeout=60) as resp:  # noqa: S310 — fixed https URL
        return resp.read()


def page_texts(pdf: bytes) -> list[str]:
    from pypdf import PdfReader

    logging.getLogger("pypdf").setLevel(logging.ERROR)
    return [(p.extract_text() or "") for p in PdfReader(io.BytesIO(pdf)).pages]


def numbers_after(text: str, marker: str) -> list[Decimal]:
    return [Decimal(x) for x in NUMBER.findall(text[text.find(marker) :])]


def contains_run(nums: list[Decimal], run: list[Decimal]) -> bool:
    n = len(run)
    return any(nums[i : i + n] == run for i in range(len(nums) - n + 1))


def check(texts: list[str]) -> tuple[int, list[str]]:
    import depreciation_engine as de

    lines: list[str] = []
    worst = 0
    engine_a1 = {**de.MACRS_HY_200DB, **de.MACRS_HY_150DB}

    a1 = next((t for t in texts if "Table A-1." in t and "Half-Year Convention" in t), None)
    if a1 is None:
        return 1, ["Table A-1 not found in the PDF"]
    nums = numbers_after(a1, "Table A-1.")
    i = 0
    for life in A1_COLUMNS:
        want = engine_a1[life]
        got = nums[i : i + len(want)]
        i += len(want)
        if got == want:
            lines.append(f"- Table A-1, {life}-year: matches")
        else:
            worst = 2
            lines.append(f"- **Table A-1, {life}-year: differs** — Pub 946 {got}, engine {want}")

    for quarter, schedule in de.MACRS_MQ_5YR_200DB.items():
        marker = f"Table A-{quarter + 1}."
        page = next((t for t in texts if marker in t and "Mid-Quarter" in t), None)
        if page is None:
            worst = max(worst, 1)
            lines.append(f"- {marker[:-1]} not found in the PDF")
        elif contains_run(numbers_after(page, marker), schedule):
            lines.append(f"- {marker[:-1]} (quarter {quarter}), 5-year: matches")
        else:
            worst = 2
            lines.append(f"- **{marker[:-1]} (quarter {quarter}), 5-year: not found as in the engine** {schedule}")
    return worst, lines


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--pdf", help="read this file instead of downloading the current edition")
    ap.add_argument("--report", help="write a Markdown report here")
    args = ap.parse_args(argv)
    try:
        texts = page_texts(load_pdf(args.pdf))
    except Exception as exc:  # noqa: BLE001 — network and PDF errors alike
        code, lines = 1, [f"Could not read Publication 946: {type(exc).__name__}: {exc}"]
    else:
        code, lines = check(texts)
        edition = next((m.group(0) for t in texts[:2] if (m := re.search(r"Publication 946\s*\(\d{4}\)", t))), "")
        lines.insert(0, f"Source: {PUB946_URL} {edition}".rstrip())
    report = "\n".join(["## IRS Publication 946 — MACRS tables", "", *lines, ""])
    print(report)
    if args.report:
        Path(args.report).write_text(report, encoding="utf-8")
    return code


if __name__ == "__main__":
    sys.exit(main())
