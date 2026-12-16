#!/usr/bin/env python3
"""Two parallel ~100 MB trial-balance uploads against a LOCAL server — Sprint 971 (council O-2).

Question: with production's settings (2 workers, 2 parse slots per worker, the
100 MB upload limit), do two users uploading the largest allowed file at the
same time finish, and how much memory does the server use while they do?
Render Standard gives the whole container 2 GB.

MEMORY WARNING (measured 2026-12-16, Windows, uvicorn): two parallel 10 MB files
peaked at ~3.5 GB for the server tree and took ~9 minutes; 25 MB and 100 MB did
not answer within 15 / 10 minutes and pushed the machine into a low-memory stop.
The default is therefore 10 MB. Close other work first and do not go above
10 MB on a 16 GB machine.

LOCAL ONLY. The script starts its own server on 127.0.0.1 with a throwaway
SQLite database and two seeded test users. It never takes a URL and cannot be
pointed at production.

Usage (from the repo root, with the backend venv)::

    backend/venv/Scripts/python scripts/load_test_parallel_uploads.py [--mb 10] [--workers 2]
        [--report out.md]

Steps: generate two different balanced TB CSVs of ``--mb`` MB each; start
``uvicorn main:app --workers N`` (gunicorn does not run on Windows; on Linux
pass ``--gunicorn`` to use the Dockerfile's command); seed two verified Solo
users; sign both in; POST both files to /audit/trial-balance at once; sample
the server's process tree (RSS) every 100 ms until both answer.
"""

from __future__ import annotations

import argparse
import asyncio
import os
import random
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
BACKEND = REPO / "backend"
HOST = "127.0.0.1"  # fixed: this script never talks to another host
ORIGIN = "http://localhost:3000"
PASSWORD = "Load-Test-Local-Only-1!"


def make_tb_csv(path: Path, target_mb: int, seed: int) -> int:
    """A balanced trial balance of about ``target_mb`` MB. Returns the row count."""
    rng = random.Random(seed)
    kinds = [
        "Cash",
        "Accounts Receivable",
        "Inventory",
        "Prepaid Expenses",
        "Equipment",
        "Accounts Payable",
        "Accrued Liabilities",
        "Revenue",
        "Cost of Goods Sold",
        "Salaries Expense",
        "Rent Expense",
        "Utilities Expense",
        "Retained Earnings",
        "Common Stock",
    ]
    target = target_mb * 1024 * 1024
    rows = 0
    total_debit = 0
    with path.open("w", encoding="utf-8", newline="") as handle:
        handle.write("Account Number,Account Name,Debit,Credit\n")
        size = 0
        while size < target - 200:
            amount = rng.randint(100, 9_999_999)
            name = f"{rng.choice(kinds)} {rows:07d}"
            line = f"{10000 + rows},{name},{amount // 100}.{amount % 100:02d},0.00\n"
            total_debit += amount
            handle.write(line)
            size += len(line)
            rows += 1
        handle.write(
            f"{10000 + rows},Suspense Offset {rows:07d},0.00,{total_debit // 100}.{total_debit % 100:02d}\n"
        )
    return rows + 1


def seed_user(env: dict[str, str], email: str) -> None:
    subprocess.run(
        [sys.executable, str(REPO / "scripts" / "seed_e2e_user.py")],
        cwd=BACKEND,
        env={**env, "E2E_USER": email, "E2E_PASS": PASSWORD},
        check=True,
        capture_output=True,
    )


class RssSampler(threading.Thread):
    """Sum of RSS over the server's process tree, sampled every 100 ms."""

    def __init__(self, pid: int) -> None:
        super().__init__(daemon=True)
        import psutil

        self.root = psutil.Process(pid)
        self.peak_total = 0
        self.peak_single = 0
        self.stop = threading.Event()

    def run(self) -> None:
        import psutil

        while not self.stop.is_set():
            try:
                procs = [self.root, *self.root.children(recursive=True)]
                rss = []
                for proc in procs:
                    try:
                        rss.append(proc.memory_info().rss)
                    except psutil.Error:
                        pass
                self.peak_total = max(self.peak_total, sum(rss))
                self.peak_single = max(self.peak_single, max(rss, default=0))
            except psutil.Error:
                pass
            time.sleep(0.1)


async def upload(
    port: int, email: str, path: Path, timeout: float
) -> tuple[str, int, float, str]:
    """Status 0 = no answer within ``timeout`` (the run still reports peak memory)."""
    import httpx

    async with httpx.AsyncClient(
        base_url=f"http://{HOST}:{port}", timeout=timeout
    ) as client:
        login = await client.post(
            "/auth/login",
            json={"email": email, "password": PASSWORD},
            headers={"Origin": ORIGIN, "X-Requested-With": "XMLHttpRequest"},
        )
        login.raise_for_status()
        csrf = login.json()["csrf_token"]
        start = time.perf_counter()
        try:
            with path.open("rb") as handle:
                response = await client.post(
                    "/audit/trial-balance",
                    files={"file": (path.name, handle, "text/csv")},
                    data={"materiality_threshold": "0"},
                    headers={"Origin": ORIGIN, "X-CSRF-Token": csrf},
                )
        except httpx.TimeoutException:
            return (
                email,
                0,
                time.perf_counter() - start,
                f"no answer within {timeout:.0f} s",
            )
        elapsed = time.perf_counter() - start
        detail = response.text[:300] if response.status_code != 200 else ""
        return email, response.status_code, elapsed, detail


def wait_ready(port: int, proc: subprocess.Popen, timeout: float = 120) -> None:
    import httpx

    deadline = time.time() + timeout
    while time.time() < deadline:
        if proc.poll() is not None:
            raise RuntimeError(f"server exited with {proc.returncode}")
        try:
            if (
                httpx.get(f"http://{HOST}:{port}/health/live", timeout=2).status_code
                == 200
            ):
                return
        except httpx.HTTPError:
            pass
        time.sleep(0.5)
    raise RuntimeError("server did not answer /health/live")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--mb", type=int, default=10)
    parser.add_argument("--workers", type=int, default=2)
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument(
        "--gunicorn",
        action="store_true",
        help="Linux only: the Dockerfile's gunicorn command",
    )
    parser.add_argument("--report", type=Path)
    parser.add_argument(
        "--timeout",
        type=float,
        default=600,
        help="seconds to wait for each upload's answer",
    )
    args = parser.parse_args(argv)

    work = Path(tempfile.mkdtemp(prefix="paciolus-load-"))
    db = work / "load.db"
    env = {
        **os.environ,
        "API_HOST": HOST,
        "API_PORT": str(args.port),
        "CORS_ORIGINS": ORIGIN,
        "ENV_MODE": "development",
        "DATABASE_URL": f"sqlite:///{db.as_posix()}",
        "WEB_CONCURRENCY": str(args.workers),
        "UPLOAD_PARSE_CONCURRENCY": os.environ.get("UPLOAD_PARSE_CONCURRENCY", "2"),
        "PYTHONUNBUFFERED": "1",
    }

    files = []
    for i in (1, 2):
        path = work / f"tb-{i}.csv"
        rows = make_tb_csv(path, args.mb, seed=i)
        files.append(path)
        print(f"{path.name}: {path.stat().st_size / 1024 / 1024:.1f} MB, {rows:,} rows")

    # Create the schema, then seed (the seed script needs the tables).
    subprocess.run(
        [sys.executable, "-c", "from database import init_db; init_db()"],
        cwd=BACKEND,
        env=env,
        check=True,
    )
    users = ["load-a@example.com", "load-b@example.com"]
    for email in users:
        seed_user(env, email)

    if args.gunicorn:
        command = [
            "gunicorn",
            "main:app",
            "--workers",
            str(args.workers),
            "--worker-class",
            "uvicorn.workers.UvicornWorker",
            "--timeout",
            "120",
            "--bind",
            f"{HOST}:{args.port}",
        ]
    else:
        command = [
            sys.executable,
            "-m",
            "uvicorn",
            "main:app",
            "--host",
            HOST,
            "--port",
            str(args.port),
            "--workers",
            str(args.workers),
        ]
    log = (work / "server.log").open("w", encoding="utf-8")
    server = subprocess.Popen(
        command, cwd=BACKEND, env=env, stdout=log, stderr=subprocess.STDOUT
    )
    try:
        wait_ready(args.port, server)
        time.sleep(3)  # let every worker finish booting
        sampler = RssSampler(server.pid)
        sampler.start()
        idle = sampler.peak_total
        time.sleep(1)
        idle = sampler.peak_total

        async def both() -> list[tuple[str, int, float, str]]:
            return await asyncio.gather(
                *(upload(args.port, u, f, args.timeout) for u, f in zip(users, files))
            )

        wall = time.perf_counter()
        results = asyncio.run(both())
        wall = time.perf_counter() - wall
        sampler.stop.set()
        sampler.join()
    finally:
        # The whole tree: on Windows terminate() stops only uvicorn's parent and
        # leaves its spawned workers running (seen 2026-12-16: two at ~2.4 GB each).
        import psutil

        try:
            for child in psutil.Process(server.pid).children(recursive=True):
                child.kill()
        except psutil.Error:
            pass
        server.terminate()
        try:
            server.wait(timeout=20)
        except subprocess.TimeoutExpired:
            server.kill()
        log.close()

    mib = 1024 * 1024
    lines = [
        (
            f"## Two parallel {args.mb} MB uploads — {args.workers} workers, "
            f"{env['UPLOAD_PARSE_CONCURRENCY']} parse slots per worker ({'gunicorn' if args.gunicorn else 'uvicorn'})"
        ),
        "",
        "| User | Status | Seconds | Detail |",
        "|---|---|---|---|",
        *[f"| {u} | {s} | {t:.1f} | {d.replace('|', '/')} |" for u, s, t, d in results],
        "",
        f"- Wall time for both: {wall:.1f} s",
        (
            f"- Server process tree RSS: idle {idle / mib:.0f} MiB, peak {sampler.peak_total / mib:.0f} MiB "
            f"(largest single process {sampler.peak_single / mib:.0f} MiB); Render Standard limit 2048 MiB"
        ),
        f"- Server log: {work / 'server.log'}",
    ]
    report = "\n".join(lines) + "\n"
    print(report)
    if args.report:
        args.report.write_text(report, encoding="utf-8")
    return 0 if all(status == 200 for _, status, _, _ in results) else 1


if __name__ == "__main__":
    sys.exit(main())
