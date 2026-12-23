#!/usr/bin/env python3
"""Memory sampler for the load test — runs in a sidecar container, outside the app's cgroup.

Started by run_loadtest.py as::

    docker run --rm -i --cgroupns=host --pid=container:<app> -v <this dir>:/lt:ro \
        --entrypoint python <image> /lt/sampler.py <cgroup dir>

It shares the app container's PID namespace (to read each Gunicorn process's
/proc status) and the host cgroup namespace (to read the app container's cgroup
files). It is not inside the app's memory limit, so it does not disturb what it measures.

Every 50 ms it reads memory.current; every line it prints (one per second, and at
once when a worker appears or disappears) carries the running maxima:
memory.peak (the kernel's own high-water mark for the cgroup), the sampled maximum
of memory.current, memory.events oom_kill, and per Gunicorn process its VmHWM
(peak resident set), current VmRSS and CPU ticks. It stops when stdin closes.
"""

from __future__ import annotations

import json
import os
import sys
import threading
import time

CG = sys.argv[1]
INTERVAL = 0.05
stop = threading.Event()


def _watch_stdin() -> None:
    sys.stdin.read()
    stop.set()


def _read(name: str) -> str:
    with open(os.path.join(CG, name)) as f:
        return f.read()


def _events() -> dict[str, int]:
    out = {}
    for line in _read("memory.events").splitlines():
        k, v = line.split()
        out[k] = int(v)
    return out


def _gunicorn() -> dict[int, dict[str, int | str]]:
    procs: dict[int, dict[str, int | str]] = {}
    for d in os.listdir("/proc"):
        if not d.isdigit():
            continue
        try:
            with open(f"/proc/{d}/cmdline", "rb") as f:
                cmd = f.read().replace(b"\0", b" ").decode(errors="replace")
            if "gunicorn" not in cmd:
                continue
            info: dict[str, int | str] = {}
            with open(f"/proc/{d}/status") as f:
                for line in f:
                    if line.startswith(("VmHWM:", "VmRSS:", "PPid:")):
                        k, v = line.split(":", 1)
                        info[k] = int(v.split()[0])
            with open(f"/proc/{d}/stat") as f:
                parts = f.read().rsplit(")", 1)[1].split()
            info["cpu_ticks"] = int(parts[11]) + int(parts[12])
            procs[int(d)] = info
        except (
            FileNotFoundError,
            ProcessLookupError,
            PermissionError,
            IndexError,
            ValueError,
        ):
            continue
    return procs


def main() -> None:
    threading.Thread(target=_watch_stdin, daemon=True).start()
    max_current = 0
    hwm: dict[int, int] = {}
    seen_pids: set[int] = set()
    exits: list[dict[str, float | int]] = []
    spawns: list[dict[str, float | int]] = []
    master: int | None = None
    last_emit = 0.0
    last_scan = 0.0
    procs: dict[int, dict[str, int | str]] = {}
    while not stop.is_set():
        now = time.time()
        try:
            max_current = max(max_current, int(_read("memory.current")))
        except (FileNotFoundError, OSError):
            print(json.dumps({"t": now, "cgroup_gone": True}), flush=True)
            time.sleep(0.5)
            continue
        changed = False
        if now - last_scan >= 0.2:
            last_scan = now
            procs = _gunicorn()
            if master is None:
                masters = [p for p, i in procs.items() if i.get("PPid") not in procs]
                master = min(masters) if masters else None
            pids = set(procs)
            for pid in pids - seen_pids:
                if seen_pids:
                    spawns.append({"t": now, "pid": pid})
                changed = True
            for pid in seen_pids - pids:
                exits.append({"t": now, "pid": pid, "hwm_kb": hwm.get(pid, 0)})
                changed = True
            seen_pids = pids
            for pid, info in procs.items():
                hwm[pid] = max(hwm.get(pid, 0), int(info.get("VmHWM", 0)))
        if changed or now - last_emit >= 1.0:
            last_emit = now
            try:
                peak = int(_read("memory.peak"))
                events = _events()
            except OSError:
                peak, events = 0, {}
            print(
                json.dumps(
                    {
                        "t": now,
                        "memory_peak": peak,
                        "max_current": max_current,
                        "oom_kill": events.get("oom_kill", 0),
                        "oom": events.get("oom", 0),
                        "master": master,
                        "procs": {
                            str(p): {
                                "rss_kb": i.get("VmRSS", 0),
                                "cpu": i.get("cpu_ticks", 0),
                            }
                            for p, i in procs.items()
                        },
                        "hwm_kb": {str(p): v for p, v in hwm.items()},
                        "exits": exits,
                        "spawns": spawns,
                    }
                ),
                flush=True,
            )
        time.sleep(INTERVAL)


if __name__ == "__main__":
    main()
