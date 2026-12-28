#!/usr/bin/env python3
"""Time of the two long-text paths at different cell lengths (pre-launch order 39E; measurement only).

Order 19 (item 6.7) found two paths that slow down badly on very long text cells:

- **TB account names:** ``account_classifier._calculate_keyword_scores`` (per account) and
  ``lead_sheet_mapping._assign_by_keywords``, inside ``audit_trial_balance_streaming``;
- **payroll addresses:** ``shared.fuzzy_match.pairs_that_flag`` over one address per employee
  (``payroll_testing._test_duplicate_bank_accounts``), pairwise string similarity.

Each (path, rows, length) runs in a fresh subprocess with a time cap. Text is padded with random
words from a fixed pool (as ``gen_data.write_csv`` pads), so long values are not alike. Payroll
uses one employee per 25 rows (a year of biweekly pay), so 25,000 rows = 1,000 employees and
50,000 rows = 2,000. Synthetic data only; nothing is written to disk.

    backend/venv/Scripts/python.exe scripts/loadtest/measure_cells.py [--cap 300]
"""

from __future__ import annotations

import argparse
import json
import os
import random
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
BACKEND = HERE.parents[1] / "backend"
LENGTHS = (100, 250, 500, 1000)
ROWS = (25_000, 50_000)


def _pad(rng: random.Random, pool: list[str], base: str, length: int) -> str:
    out = base
    while len(out) < length:
        out += pool[rng.randrange(len(pool))]
    return out[:length]


def _pool(rng: random.Random) -> list[str]:
    import gen_data

    return [" " + gen_data._word(rng).lower() for _ in range(4096)]


def _tb(rows: int, length: int) -> dict:
    import account_classifier
    import gen_data
    import lead_sheet_mapping
    from audit.pipeline import audit_trial_balance_streaming

    spent = {"keyword_scores": 0.0, "assign_by_keywords": 0.0}

    def timed(key, fn):
        def wrapper(*a, **k):
            t = time.perf_counter()
            try:
                return fn(*a, **k)
            finally:
                spent[key] += time.perf_counter() - t

        return wrapper

    cls = account_classifier.AccountClassifier
    cls._calculate_keyword_scores = timed(
        "keyword_scores", cls._calculate_keyword_scores
    )
    lead_sheet_mapping._assign_by_keywords = timed(
        "assign_by_keywords", lead_sheet_mapping._assign_by_keywords
    )

    rng = random.Random(39)
    pool = _pool(rng)
    headers, data, name_col = gen_data.tb_rows(rows, seed=39)
    for r in data:
        r[name_col] = _pad(rng, pool, r[name_col], length)
    body = gen_data._csv_bytes(headers, data)
    t = time.perf_counter()
    audit_trial_balance_streaming(
        file_bytes=body, filename="tb.csv", materiality_threshold=0.0
    )
    total = time.perf_counter() - t
    return {"total_s": round(total, 1), **{k: round(v, 1) for k, v in spent.items()}}


def _payroll(rows: int, length: int) -> dict:
    import gen_data
    from shared.fuzzy_match import pairs_that_flag

    employees = rows // 25
    headers, data, _ = gen_data.payroll_rows(rows, seed=39, employees=employees)
    addr_col = headers.index("Address")
    name_col = headers.index("Employee Name")
    rng = random.Random(39)
    pool = _pool(rng)
    first: dict[str, str] = {}
    for r in data:
        first.setdefault(
            r[name_col].strip().lower(),
            _pad(rng, pool, r[addr_col], length).strip().lower(),
        )
    addresses = [first[n] for n in sorted(first)]
    t = time.perf_counter()
    hits = sum(1 for _ in pairs_that_flag(addresses, 0.90))
    return {
        "pairs_s": round(time.perf_counter() - t, 1),
        "employees": len(addresses),
        "hits": hits,
    }


def _child(path: str, rows: int, length: int) -> None:
    sys.path.insert(0, str(BACKEND))
    sys.path.insert(0, str(HERE))
    result = _tb(rows, length) if path == "tb" else _payroll(rows, length)
    print(json.dumps({"path": path, "rows": rows, "length": length, **result}))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--cap", type=int, default=300, help="seconds per measurement")
    parser.add_argument("--paths", default="tb,payroll")
    parser.add_argument("--child", nargs=3, metavar=("PATH", "ROWS", "LENGTH"))
    args = parser.parse_args()
    if args.child:
        _child(args.child[0], int(args.child[1]), int(args.child[2]))
        return
    env = {**os.environ, "ENV_MODE": os.environ.get("ENV_MODE", "development")}
    for path in args.paths.split(","):
        for rows in ROWS:
            for length in LENGTHS:
                cmd = [
                    sys.executable,
                    __file__,
                    "--child",
                    path,
                    str(rows),
                    str(length),
                ]
                t = time.perf_counter()
                try:
                    out = subprocess.run(cmd, cwd=BACKEND, env=env, capture_output=True, text=True,
                                         timeout=args.cap, check=True)  # fmt: skip
                    print(out.stdout.strip().splitlines()[-1], flush=True)
                except subprocess.TimeoutExpired:
                    print(json.dumps({"path": path, "rows": rows, "length": length,
                                      "over_cap_s": args.cap}), flush=True)  # fmt: skip
                except subprocess.CalledProcessError as e:
                    print(json.dumps({"path": path, "rows": rows, "length": length,
                                      "error": (e.stderr or "")[-400:]}), flush=True)  # fmt: skip
                _ = t


if __name__ == "__main__":
    main()
