#!/usr/bin/env python3
"""Peak memory and time of building one analysis response, old encoding against new (pre-launch order 39C).

``prebuilt_json_response`` used to encode a body twice whenever it held a float Pydantic writes
differently (``shared/json_response_builder.py`` before Sprint 1046). This script builds the same
response both ways, each in a fresh subprocess, and reports the resident-memory rise over the
moment just before the build (sampled every 2 ms) and the wall time. Measurement only; nothing is
asserted.

    backend/venv/Scripts/python.exe scripts/loadtest/measure_encode.py --tool ap --rows 100000

Synthetic data from ``gen_data.py``; nothing is written to disk.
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
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
BACKEND = REPO / "backend"


def _old_prebuilt(model, produce):  # the Sprint 1009 version, before Sprint 1046
    from shared.exact_json import restore_exact_numbers
    from shared.json_response_builder import (
        _FLOAT_TEXT_MAY_DIFFER,
        _adapter,
        _validated,
        encode_json_content,
    )
    from starlette.responses import Response

    adapter = _adapter(model)
    value = _validated(adapter, produce())
    body = adapter.dump_json(value, by_alias=True)
    if _FLOAT_TEXT_MAY_DIFFER.search(body):
        del body
        body = encode_json_content(
            adapter.dump_python(value, mode="json", by_alias=True)
        )
    del value
    return Response(content=restore_exact_numbers(body), media_type="application/json")


def _FLOAT_TEXT_MAY_DIFFER_PATTERN():
    from shared.json_response_builder import _FLOAT_TEXT_MAY_DIFFER

    return _FLOAT_TEXT_MAY_DIFFER


def _result(tool: str, rows: int) -> tuple[object, dict]:
    sys.path.insert(0, str(BACKEND))
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import gen_data
    from shared.upload_pipeline import parse_uploaded_file

    if tool == "ap":
        from ap_testing_engine import run_ap_testing
        from shared.testing_response_schemas import APTestingResponse

        headers, data, _ = gen_data.ap_rows(rows, seed=1046)
        cols, parsed = parse_uploaded_file(gen_data._csv_bytes(headers, data), "ap.csv")
        result = run_ap_testing(rows=parsed, column_names=cols)
        return APTestingResponse, result.to_dict()
    if tool == "je":
        from je_testing_engine import run_je_testing
        from shared.testing_response_schemas import JETestingResponse

        headers, data, _ = gen_data.je_rows(rows, seed=1046)
        cols, parsed = parse_uploaded_file(gen_data._csv_bytes(headers, data), "je.csv")
        result = run_je_testing(rows=parsed, column_names=cols)
        return JETestingResponse, result.to_dict()
    raise SystemExit(f"unsupported tool {tool}")


def _child(variant: str, tool: str, rows: int) -> None:
    import psutil

    model, content = _result(tool, rows)
    gc.collect()
    proc = psutil.Process()
    base = proc.memory_info().rss
    peak = base
    stop = threading.Event()

    def sample() -> None:
        nonlocal peak
        while not stop.is_set():
            peak = max(peak, proc.memory_info().rss)
            time.sleep(0.002)

    from shared.json_response_builder import prebuilt_json_response

    build = prebuilt_json_response if variant == "new" else _old_prebuilt
    sampler = threading.Thread(target=sample, daemon=True)
    sampler.start()
    started = time.perf_counter()
    response = build(model, lambda: content)
    seconds = time.perf_counter() - started
    stop.set()
    sampler.join()
    print(
        json.dumps(
            {
                "variant": variant,
                "tool": tool,
                "rows": rows,
                "body_mib": round(len(response.body) / 2**20, 1),
                "rss_before_mib": round(base / 2**20, 1),
                "rise_mib": round((peak - base) / 2**20, 1),
                "seconds": round(seconds, 2),
                "body_sha_prefix": __import__("hashlib")
                .sha256(response.body)
                .hexdigest()[:16],
                "old_path_would_re_encode": bool(
                    _FLOAT_TEXT_MAY_DIFFER_PATTERN().search(response.body)
                ),
            }
        )
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--tool", default="ap", choices=["ap", "je"])
    parser.add_argument("--rows", type=int, default=100_000)
    parser.add_argument("--child", choices=["old", "new"])
    args = parser.parse_args()
    if args.child:
        _child(args.child, args.tool, args.rows)
        return
    env = {**os.environ, "ENV_MODE": os.environ.get("ENV_MODE", "development")}
    for variant in ("old", "new"):
        out = subprocess.run(
            [
                sys.executable,
                __file__,
                "--child",
                variant,
                "--tool",
                args.tool,
                "--rows",
                str(args.rows),
            ],
            cwd=BACKEND,
            env=env,
            capture_output=True,
            text=True,
            check=True,
        )
        print(out.stdout.strip().splitlines()[-1])


if __name__ == "__main__":
    main()
