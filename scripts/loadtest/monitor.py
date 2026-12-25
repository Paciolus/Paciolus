#!/usr/bin/env python3
"""Health probe + database-connection poller for the load test — its own process.

Started by run_loadtest.py for each scenario::

    python monitor.py <base url> <postgres dsn> <out.json>

- Sends GET /health/live every 250 ms, each on a fresh connection (``Connection: close``)
  so probes land on both workers, each in its own thread so a slow probe never delays
  the next. Records every probe's send time, finish time and status.
- Polls pg_stat_activity every 250 ms: client connections to the app database, total and
  "in use" (state active or idle in transaction), excluding this poller's own.
It runs in a separate process so the harness parsing a large JSON response (which holds
the harness's GIL) cannot stretch a probe gap. It stops when stdin closes, then writes
its summary to <out.json>.
"""

from __future__ import annotations

import itertools
import json
import sys
import threading
import time

import httpx
import psycopg2

BASE, DSN, OUT = sys.argv[1], sys.argv[2], sys.argv[3]
PROBE_EVERY = 0.25
stop = threading.Event()
lock = threading.Lock()
probes: list[
    tuple[float, float, int]
] = []  # (sent, finished, status; 0 = error/timeout)
db_samples: list[tuple[float, int, int]] = []


def _stdin() -> None:
    sys.stdin.read()
    stop.set()


def _probe(sent: float) -> None:
    status = 0
    try:
        r = httpx.get(
            f"{BASE}/health/live", headers={"Connection": "close"}, timeout=30.0
        )
        status = r.status_code
    except httpx.HTTPError:
        status = 0
    with lock:
        probes.append((sent, time.time(), status))


def _db() -> None:
    conn = None
    while not stop.is_set():
        try:
            if conn is None:
                conn = psycopg2.connect(DSN)
                conn.autocommit = True
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT count(*), count(*) FILTER (WHERE state IN ('active','idle in transaction')) "
                    "FROM pg_stat_activity WHERE datname = current_database() "
                    "AND backend_type = 'client backend' AND pid <> pg_backend_pid()"
                )
                total, in_use = cur.fetchone()
            db_samples.append((time.time(), int(total), int(in_use)))
        except psycopg2.Error:
            conn = None
        time.sleep(PROBE_EVERY)


def main() -> None:
    threading.Thread(target=_stdin, daemon=True).start()
    threading.Thread(target=_db, daemon=True).start()
    workers: list[threading.Thread] = []
    nxt = time.time()
    while not stop.is_set():
        t = threading.Thread(target=_probe, args=(time.time(),), daemon=True)
        t.start()
        workers.append(t)
        nxt += PROBE_EVERY
        time.sleep(max(0.0, nxt - time.time()))
    for t in workers[-200:]:
        t.join(timeout=31)
    with lock:
        # Any HTTP answer proves the worker is serving: /health/live is rate limited to 60 a minute
        # per client (shared/rate_limits.RATE_LIMIT_HEALTH), so a 250 ms probe from one address gets
        # 429 after 15 s. A 429 still came back from a live worker; only no answer counts as a gap.
        ok = sorted(f for _, f, s in probes if s != 0)
        failures = sum(1 for _, _, s in probes if s == 0)
        rate_limited = sum(1 for _, _, s in probes if s == 429)
        other = sum(1 for _, _, s in probes if s not in (0, 200, 429))
        latencies = [f - s for s, f, st in probes]
    gap = max((b - a for a, b in itertools.pairwise(ok)), default=0.0)
    gap_at = None
    for a, b in itertools.pairwise(ok):
        if b - a == gap:
            gap_at = a
            break
    summary = {
        "probes": len(probes),
        "probe_failures": failures,
        "probe_429": rate_limited,
        "probe_other_status": other,
        "max_gap_s": round(gap, 3),
        "max_gap_started_at": gap_at,
        "max_latency_s": round(max(latencies, default=0.0), 3),
        "db_max_total": max((t for _, t, _ in db_samples), default=0),
        "db_max_in_use": max((u for _, _, u in db_samples), default=0),
        "db_samples": len(db_samples),
    }
    with open(OUT, "w") as f:
        json.dump(summary, f)


if __name__ == "__main__":
    main()
