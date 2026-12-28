#!/usr/bin/env python3
"""One large response built whole against in pieces (pre-launch order 40A).

For each tool: run the engine on synthetic rows (``gen_data.py``), build the response with one
validate call and one encode call over the whole result (before Sprint 1074) and in pieces, and
report whether the bytes are equal, the build time, and the longest time another thread waited for
the GIL while one and while two of the responses were built. Measurement only.

    backend/venv/Scripts/python.exe scripts/loadtest/measure_pieces.py --rows 100000 je ap twm

Tools run in two processes at a time. Nothing is written to disk.
"""

from __future__ import annotations

import argparse
import gc
import json
import os
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
BACKEND = HERE.parents[1] / "backend"
TOOLS = ("je", "ap", "payroll", "twm", "bank")


def _result(tool: str, rows: int) -> tuple[object, dict]:
    sys.path[:0] = [str(BACKEND), str(HERE)]
    import gen_data

    from shared import testing_response_schemas as schemas
    from shared.upload_pipeline import parse_uploaded_file

    def parsed(data: gen_data.Rows) -> tuple[list[str], list[dict]]:
        return parse_uploaded_file(
            gen_data._csv_bytes(data[0], data[1]), "f.csv", max_rows=10_000_000
        )

    if tool in ("je", "ap", "payroll"):
        cols, data = parsed(gen_data.SINGLE[tool](rows, 1074))
        if tool == "je":
            from je_testing_engine import run_je_testing as run

            model = schemas.JETestingResponse
        elif tool == "ap":
            from ap_testing_engine import run_ap_testing as run

            model = schemas.APTestingResponse
        else:
            from payroll_testing_engine import run_payroll_testing as run

            model = schemas.PayrollTestingResponse
        names = "headers" if tool == "payroll" else "column_names"
        return model, run(rows=data, **{names: cols}).to_dict()
    if tool == "bank":
        import bank_reconciliation as engine

        (bank_cols, bank), (led_cols, led) = map(parsed, gen_data.bank_rows(rows, 1074))
        result = engine.reconcile_bank_statement(bank, led, bank_cols, led_cols)
        return schemas.BankRecResponse, result.to_dict()
    import three_way_match_engine as engine
    from shared.exact_json import exact_numbers

    (pc, po), (ic, inv), (rc, rec) = map(parsed, gen_data.twm_rows(rows, 1074))
    detected = (
        engine.detect_po_columns(pc),
        engine.detect_invoice_columns(ic),
        engine.detect_receipt_columns(rc),
    )
    docs = (
        engine.parse_purchase_orders(po, detected[0]),
        engine.parse_invoices(inv, detected[1]),
        engine.parse_receipts(rec, detected[2]),
    )
    result = engine.run_three_way_match(*docs)
    result.data_quality = engine.assess_three_way_data_quality(*docs)
    result.column_detection = dict(
        zip(("po", "invoice", "receipt"), (d.to_dict() for d in detected), strict=True)
    )
    content = result.to_dict()
    for key in ("unmatched_pos", "unmatched_invoices", "unmatched_receipts"):
        content[key] = exact_numbers(content[key])
    return schemas.ThreeWayMatchResponse, content


def _build(model: object, content: dict, copies: int) -> tuple[bytes, float, float]:
    """Build ``copies`` responses at once; the body, the wall time and the longest GIL wait."""
    from shared.json_response_builder import prebuilt_json_response

    gaps, stop = [0.0], threading.Event()

    def tick() -> None:
        last = time.perf_counter()
        while not stop.is_set():
            time.sleep(0.002)
            now = time.perf_counter()
            gaps.append(now - last)
            last = now

    ticker = threading.Thread(target=tick)
    ticker.start()
    started = time.perf_counter()
    with ThreadPoolExecutor(copies) as pool:
        bodies = [
            r.body
            for r in pool.map(
                lambda _: prebuilt_json_response(model, lambda: content), range(copies)
            )
        ]
    seconds = time.perf_counter() - started
    stop.set()
    ticker.join()
    assert len(set(bodies)) == 1
    return bodies[0], seconds, max(gaps)


def _child(tool: str, rows: int) -> None:
    model, content = _result(tool, rows)
    gc.collect()
    out: dict[str, object] = {"tool": tool, "rows": rows}
    bodies = {}
    for name in ("whole", "pieces"):
        for copies in (1, 2):
            if name == "whole":
                with patch(
                    "shared.json_response_builder.is_large", lambda content: False
                ):
                    built = _build(model, content, copies)
            else:
                built = _build(model, content, copies)
            bodies[name] = built[0]
            out[f"{name}_x{copies}"] = {
                "s": round(built[1], 2),
                "longest_wait_s": round(built[2], 3),
            }
    out["body_mib"] = round(len(bodies["whole"]) / 2**20, 1)
    out["bytes_equal"] = bodies["whole"] == bodies["pieces"]
    print(json.dumps(out))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("tools", nargs="*", default=list(TOOLS))
    parser.add_argument("--rows", type=int, default=100_000)
    parser.add_argument("--child", action="store_true")
    args = parser.parse_args()
    if args.child:
        _child(args.tools[0], args.rows)
        return

    def run(tool: str) -> str:
        r = subprocess.run(
            [sys.executable, __file__, "--child", tool, "--rows", str(args.rows)],
            cwd=BACKEND,
            env={**os.environ, "ENV_MODE": os.environ.get("ENV_MODE", "development")},
            capture_output=True,
            text=True,
            check=False,
        )
        return (
            r.stdout.strip().splitlines()[-1]
            if r.returncode == 0
            else f"{tool}: {r.stderr[-1500:]}"
        )

    with ThreadPoolExecutor(2) as pool:
        for line in pool.map(run, args.tools):
            print(line, flush=True)


if __name__ == "__main__":
    main()
