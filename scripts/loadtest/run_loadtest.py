#!/usr/bin/env python3
"""Load test inside a 2 GB container — pre-launch order 19 (prompt 18).

Measures what the production image carries: the image is built from
``backend/Dockerfile`` unchanged (from a clean ``git archive`` of ``backend/`` at HEAD,
as the host builds it from git), and run with a hard 2 GiB memory limit, no swap
(``--memory-swap`` = ``--memory``) and one CPU, with the Dockerfile's own command,
worker count and environment. The database is PostgreSQL and rate limiting uses
Redis, each in its own container on a private Docker network.

LOCAL ONLY. Every container is started here, on this machine; the harness never takes
a URL and cannot be pointed at a deployed service. All input is synthetic and generated
at run time (gen_data.py) into the work directory, outside the repository.

Commands (from the repo root, with the backend venv's Python)::

    python scripts/loadtest/run_loadtest.py setup        # build image, start Postgres + Redis, seed users
    python scripts/loadtest/run_loadtest.py run [--tools je,ap] [--sizes 1000,50000] [--scenarios A,B]
                                                [--padded] [--adverse] [--no-matrix]
    python scripts/loadtest/run_loadtest.py run --diag --tools twm --sizes 50000 --scenarios B
                                                     # same run with py-spy stack dumps (where in the code)
  python scripts/loadtest/run_loadtest.py summary      # markdown tables from results.jsonl
    python scripts/loadtest/run_loadtest.py teardown     # remove the containers and network

Sizes above a tool's row limit (``backend/shared/row_limits.py``) can only be measured with the
limits out of the way, so the container gets a copy of that file with the numbers raised
(``raised_limits_file``). Everything else is the image as built.

``run`` is resumable: a (tool, size, scenario) already in results.jsonl is skipped.
Delete the results file (or pass --fresh) to measure again.

Scenarios per tool and size:
  A  one request end to end: analysis, then the PDF export, then the CSV export
  B  two of those at once (two users); D runs during B
  C  four at once (four users); the server admits one heavy request per worker and
     answers the rest 503 SERVER_BUSY + Retry-After; the client waits and retries
     exactly as the browser does (frontend/src/utils/serverBusy.ts: up to 30 retries)
  D  during B: a sign-in, then GET /auth/me every 2 s, each timed
  E  an analysis cancelled (connection closed) mid-analysis, then a new analysis
  F  an analysis in flight when its worker is recycled (SIGTERM to that worker, which
     is what Gunicorn's max-requests recycling does: a graceful worker exit)

The container is restarted before every scenario, so each scenario's cgroup
memory.peak and each worker's VmHWM belong to that scenario alone.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import subprocess
import sys
import threading
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import httpx

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
BACKEND = REPO / "backend"
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(BACKEND))

import gen_data

from shared.export_compact import build_export_specs, compact_request

WORK = Path(os.environ.get("LOADTEST_WORK", Path.home() / "paciolus-loadtest"))
DATA = WORK / "data"
RESULTS = WORK / "results.jsonl"
DIAG = False
NET = "plt"
APP, PG, REDIS, SIDE = "plt-app", "plt-pg", "plt-redis", "plt-sampler"
APP_PORT, PG_PORT = 58000, 55432
BASE = f"http://127.0.0.1:{APP_PORT}"
PG_DSN = f"postgresql://paciolus:loadtest@127.0.0.1:{PG_PORT}/paciolus"
ORIGIN = "https://loadtest.invalid"
PASSWORD = "Load-Test-Local-Only-1!"
USERS = [f"loadtest{i}@example.com" for i in range(1, 6)]
MEM_LIMIT = 2 * 1024**3
PASS_FRACTION = 0.85
PROBE_GAP_LIMIT = 2.0
CLIENT_TIMEOUT = 1800.0
BUSY_RETRIES = 30  # frontend/src/utils/serverBusy.ts

# Per tool (pre-launch order 40B): its order-20 row limit and the next two sizes above it. The
# tools orders 19 and 39 did not measure step up from 10,000 until two at once fails.
NEW_SIZES = [10_000, 25_000, 50_000, 75_000, 100_000]
SIZES: dict[str, list[int]] = {
    "je": [50_000, 75_000, 100_000],
    "ap": [150_000, 250_000, 500_000],
    "payroll": [150_000, 250_000, 500_000],
    "twm": [25_000, 50_000, 75_000],
    "bank": [75_000, 100_000, 150_000],
    "tb": [50_000, 75_000, 100_000],
    "revenue": NEW_SIZES,
    "ar": NEW_SIZES,
    "fa": NEW_SIZES,
    "inventory": NEW_SIZES,
    "sampling": NEW_SIZES,
}
PADDED_ROWS = 100_000
TOOLS = list(SIZES)
PADDED_TOOLS = [
    "je",
    "ap",
    "payroll",
    "twm",
    "bank",
    "tb",
]  # the padded files order 19 ran

ANALYSIS = {
    "je": "/audit/journal-entries",
    "ap": "/audit/ap-payments",
    "payroll": "/audit/payroll-testing",
    "twm": "/audit/three-way-match",
    "bank": "/audit/bank-reconciliation",
    "tb": "/audit/trial-balance",
    "revenue": "/audit/revenue-testing",
    "ar": "/audit/ar-aging",
    "fa": "/audit/fixed-assets",
    "inventory": "/audit/inventory-testing",
    "sampling": "/audit/sampling/design",
}

APP_ENV = {
    # Production mode, so every production guard applies. Secrets are throwaway values for
    # this local container only. DB TLS is bypassed with the documented dated override
    # because the local Postgres has no certificate; nothing leaves the Docker network.
    "ENV_MODE": "production",
    "API_HOST": "0.0.0.0",
    "API_PORT": "8000",
    "CORS_ORIGINS": ORIGIN,
    "FRONTEND_URL": ORIGIN,
    "DATABASE_URL": f"postgresql://paciolus:loadtest@{PG}:5432/paciolus",
    "DB_TLS_OVERRIDE": "LOADTEST-ORDER19:2026-12-31",
    "REDIS_URL": f"redis://{REDIS}:6379/0",
    "JWT_SECRET_KEY": "loadtest-jwt-" + "0123456789abcdef" * 2,
    "CSRF_SECRET_KEY": "loadtest-csrf-" + "0123456789abcdef" * 2,
    "AUDIT_CHAIN_SECRET_KEY": "loadtest-chain-" + "0123456789abcdef" * 2,
    "RESEND_API_KEY": "re_loadtest_not_used",
}


def sh(
    *args: str, check: bool = True, capture: bool = True, input_: str | None = None
) -> str:
    r = subprocess.run(
        list(args), capture_output=capture, text=True, input=input_, check=False
    )
    if check and r.returncode != 0:
        raise RuntimeError(
            f"{' '.join(args)} -> {r.returncode}\n{r.stdout}\n{r.stderr}"
        )
    return (r.stdout or "") + ((r.stderr or "") if not check else "")


def head_sha() -> str:
    return sh("git", "-C", str(REPO), "rev-parse", "--short=8", "HEAD").strip()


def image() -> str:
    return f"paciolus-loadtest:{head_sha()}"


# ---------------------------------------------------------------------------
# Infrastructure
# ---------------------------------------------------------------------------


def setup() -> None:
    WORK.mkdir(parents=True, exist_ok=True)
    print("building", image(), "from git archive HEAD:backend")
    archive = subprocess.Popen(
        ["git", "-C", str(REPO), "archive", "--format=tar", "HEAD:backend"],
        stdout=subprocess.PIPE,
    )
    subprocess.run(
        ["docker", "build", "-q", "-t", image(), "-"], stdin=archive.stdout, check=True
    )
    archive.wait()
    sh("docker", "network", "create", NET, check=False)
    sh("docker", "rm", "-f", PG, REDIS, check=False)
    sh("docker", "run", "-d", "--name", PG, "--network", NET, "-e", "POSTGRES_USER=paciolus",
       "-e", "POSTGRES_PASSWORD=loadtest", "-e", "POSTGRES_DB=paciolus", "-p", f"127.0.0.1:{PG_PORT}:5432",
       "postgres:17-alpine")  # fmt: skip
    sh("docker", "run", "-d", "--name", REDIS, "--network", NET, "redis:7-alpine")
    sh(
        "docker", "build", "-q", "-t", PYSPY_IMAGE, "-", input_=PYSPY_DOCKERFILE
    )  # for run --diag
    time.sleep(8)
    start_app()
    seed = f"""
import model_registry
model_registry.import_all_models()
from auth import hash_password
from database import SessionLocal
from models import User, UserTier
db = SessionLocal()
for email in {USERS!r}:
    u = db.query(User).filter(User.email == email).first()
    if u is None:
        u = User(email=email, name="Load Test", hashed_password=hash_password({PASSWORD!r}))
        db.add(u)
    u.hashed_password = hash_password({PASSWORD!r})
    u.is_active = True
    u.is_verified = True
    u.tier = UserTier.ENTERPRISE
db.commit()
print("seeded", len({USERS!r}))
"""
    print(sh("docker", "exec", "-i", APP, "python", "-", input_=seed).strip())
    stop_app()


def teardown() -> None:
    sh("docker", "rm", "-f", APP, PG, REDIS, check=False)
    sh("docker", "network", "rm", NET, check=False)


def stop_app() -> None:
    sh("docker", "rm", "-f", APP, check=False)


ROW_LIMITS = "shared/row_limits.py"


def raised_limits_file() -> Path:
    """HEAD's row limits with every number raised, mounted over the image's copy.

    Order 20's limits refuse the sizes above them, which are the ones to measure. Nothing else
    in the image differs, and the limit's own checks still run.
    """
    source = sh("git", "-C", str(REPO), "show", f"HEAD:backend/{ROW_LIMITS}")
    path = WORK / "row_limits_raised.py"
    path.write_text(
        source + "\n\n# Load test only (scripts/loadtest/run_loadtest.py).\n"
        "DEFAULT_MAX_ROWS = 1_000_000\n"
        "MAX_ROWS_BY_TOOL = dict.fromkeys(UPLOAD_TOOLS, 1_000_000)\n",
        encoding="utf-8",
        newline="\n",
    )
    return path


def start_app(extra_env: dict[str, str] | None = None) -> float:
    """Fresh app container (fresh cgroup, so memory.peak starts over); returns the start time."""
    stop_app()
    sh(
        "docker", "exec", REDIS, "redis-cli", "FLUSHALL"
    )  # rate-limit counters start empty each scenario
    args = ["docker", "run", "-d", "--name", APP, "--network", NET, "--memory", "2g", "--memory-swap", "2g",
            "--cpus", "1", "-p", f"127.0.0.1:{APP_PORT}:8000",
            "-v", f"{raised_limits_file()}:/app/{ROW_LIMITS}:ro"]  # fmt: skip
    for k, v in {**APP_ENV, **(extra_env or {})}.items():
        args += ["-e", f"{k}={v}"]
    args.append(image())
    t0 = time.time()
    sh(*args)
    deadline = time.time() + 180
    while time.time() < deadline:
        logs = sh("docker", "logs", APP, check=False)
        if logs.count("Application startup complete") >= 2:
            try:
                if httpx.get(f"{BASE}/health/live", timeout=5).status_code == 200:
                    return t0
            except httpx.HTTPError:
                pass
        time.sleep(0.5)
    raise RuntimeError(
        "app did not start:\n" + sh("docker", "logs", "--tail", "50", APP, check=False)
    )


def cgroup_dir() -> str:
    cid = sh("docker", "inspect", "-f", "{{.Id}}", APP).strip()
    return f"/sys/fs/cgroup/docker/{cid}"


class Sampler:
    """The sidecar sampler process; keeps its latest line and a short CPU history."""

    def __init__(self) -> None:
        sh("docker", "rm", "-f", SIDE, check=False)
        self.proc = subprocess.Popen(
            ["docker", "run", "--rm", "-i", "--name", SIDE, "--cgroupns=host", f"--pid=container:{APP}",
             "-v", f"{HERE}:/lt:ro", "--entrypoint", "python", image(), "/lt/sampler.py", cgroup_dir()],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True,
        )  # fmt: skip
        self.latest: dict[str, Any] = {}
        self.history: list[dict[str, Any]] = []
        self.threshold_at: float | None = None
        threading.Thread(target=self._read, daemon=True).start()
        deadline = time.time() + 30
        while not self.latest and time.time() < deadline:
            time.sleep(0.1)

    def _read(self) -> None:
        assert self.proc.stdout
        for line in self.proc.stdout:
            try:
                d = json.loads(line)
            except json.JSONDecodeError:
                continue
            if "memory_peak" not in d:
                continue
            self.latest = d
            self.history = [*self.history[-30:], d]
            if (
                self.threshold_at is None
                and d["memory_peak"] > PASS_FRACTION * MEM_LIMIT
            ):
                self.threshold_at = d["t"]

    def workers(self) -> list[int]:
        master = self.latest.get("master")
        return [int(p) for p in self.latest.get("procs", {}) if int(p) != master]

    def busiest_worker(self) -> int | None:
        if len(self.history) < 2:
            return None
        a, b = self.history[-2], self.history[-1]
        best, best_delta = None, -1
        for pid in self.workers():
            delta = b["procs"].get(str(pid), {}).get("cpu", 0) - a["procs"].get(
                str(pid), {}
            ).get("cpu", 0)
            if delta > best_delta:
                best, best_delta = pid, delta
        return best

    def stop(self) -> dict[str, Any]:
        time.sleep(1.2)  # one more line after the last request
        try:
            assert self.proc.stdin
            self.proc.stdin.close()
        except OSError:
            pass
        try:
            self.proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            sh("docker", "rm", "-f", SIDE, check=False)
        return self.latest


PYSPY_IMAGE = "plt-pyspy"
PYSPY_DOCKERFILE = "FROM public.ecr.aws/docker/library/python:3.15-slim-bookworm\nRUN pip install --no-cache-dir py-spy==0.4.4\n"
PYSPY_LOOP = r"""
while true; do
  for d in /proc/[0-9]*; do
    if grep -q gunicorn "$d/cmdline" 2>/dev/null; then
      echo "=== $(date +%s.%N) pid ${d#/proc/}"
      py-spy dump --nonblocking --pid "${d#/proc/}" 2>&1
    fi
  done
  sleep 1
done
"""


class PySpy:
    """--diag only: every Gunicorn process's Python stack, once a second, from a sidecar.

    Answers "where in the code" for a memory or probe-gap failure: the stacks inside a
    probe gap, or the last stack of a worker before the kernel killed it. Dumps go to
    <work>/diag/<run>.txt. The sidecar shares the app's PID namespace, with SYS_PTRACE.
    """

    def __init__(self, label: str) -> None:
        (WORK / "diag").mkdir(parents=True, exist_ok=True)
        self.path = WORK / "diag" / f"{label}.txt"
        self.out = self.path.open("w", encoding="utf-8")
        sh("docker", "rm", "-f", "plt-pyspy-run", check=False)
        self.proc = subprocess.Popen(
            ["docker", "run", "--rm", "--name", "plt-pyspy-run", "--cap-add", "SYS_PTRACE",
             f"--pid=container:{APP}", PYSPY_IMAGE, "sh", "-c", PYSPY_LOOP],
            stdout=self.out, stderr=subprocess.STDOUT,
        )  # fmt: skip

    def stop(self) -> None:
        sh("docker", "rm", "-f", "plt-pyspy-run", check=False)
        self.proc.wait(timeout=30)
        self.out.close()


class Monitor:
    def __init__(self, out: Path) -> None:
        self.out = out
        self.proc = subprocess.Popen(
            [sys.executable, str(HERE / "monitor.py"), BASE, PG_DSN, str(out)],
            stdin=subprocess.PIPE,
            text=True,
        )

    def stop(self) -> dict[str, Any]:
        assert self.proc.stdin
        self.proc.stdin.close()
        self.proc.wait(timeout=60)
        return json.loads(self.out.read_text())


def upload_counters() -> dict[str, int]:
    import psycopg2

    with psycopg2.connect(PG_DSN) as conn, conn.cursor() as cur:
        cur.execute(
            "SELECT u.email, count(e.id) FROM users u LEFT JOIN upload_usage_events e ON e.user_id = u.id "
            "WHERE u.email LIKE 'loadtest%%' GROUP BY u.email ORDER BY u.email"
        )
        events = {email: int(n) for email, n in cur.fetchall()}
        cur.execute(
            "SELECT coalesce(sum(s.uploads_used_current_period), 0) FROM subscriptions s "
            "JOIN users u ON u.id = s.user_id WHERE u.email LIKE 'loadtest%%'"
        )
        sub_total = int(cur.fetchone()[0])
    return {
        "usage_events_total": sum(events.values()),
        "subscription_counter_total": sub_total,
        **events,
    }


# ---------------------------------------------------------------------------
# Client
# ---------------------------------------------------------------------------


@dataclass
class Step:
    name: str
    status: int = 0
    wall_s: float = 0.0
    attempts: int = 0
    busy_503: int = 0
    request_bytes: int = 0
    response_bytes: int = 0
    error: str = ""
    started: float = 0.0
    note: str = ""

    def ok(self) -> bool:
        return self.status == 200


@dataclass
class Client:
    email: str
    http: httpx.AsyncClient = field(init=False)
    cookies: str = ""
    csrf: str = ""

    def __post_init__(self) -> None:
        self.http = httpx.AsyncClient(
            base_url=BASE,
            timeout=httpx.Timeout(CLIENT_TIMEOUT, connect=30.0),
            limits=httpx.Limits(max_connections=4),
        )

    async def login(self) -> Step:
        step = Step("sign-in", started=time.time())
        t = time.perf_counter()
        try:
            r = await self.http.post("/auth/login", json={"email": self.email, "password": PASSWORD},
                                     headers={"Origin": ORIGIN})  # fmt: skip
            step.status = r.status_code
            if r.status_code == 200:
                jar = {}
                for raw in r.headers.get_list("set-cookie"):
                    name, _, rest = raw.partition("=")
                    jar[name.strip()] = rest.split(";", 1)[0]
                self.cookies = "; ".join(f"{k}={v}" for k, v in jar.items())
                self.csrf = r.json()["csrf_token"]
            else:
                step.error = r.text[:300]
        except httpx.HTTPError as e:
            step.error = repr(e)[:300]
        step.wall_s = round(time.perf_counter() - t, 3)
        return step

    def headers(self, extra: dict[str, str] | None = None) -> dict[str, str]:
        h = {"Origin": ORIGIN, "X-CSRF-Token": self.csrf, "Cookie": self.cookies}
        return {**h, **(extra or {})}

    async def get(self, path: str) -> Step:
        step = Step(f"GET {path}", started=time.time())
        t = time.perf_counter()
        try:
            r = await self.http.get(path, headers=self.headers())
            step.status, step.response_bytes = r.status_code, len(r.content)
        except httpx.HTTPError as e:
            step.error = repr(e)[:300]
        step.wall_s = round(time.perf_counter() - t, 3)
        return step

    async def heavy(
        self,
        name: str,
        path: str,
        body: bytes,
        content_type: str,
        sent: asyncio.Event | None = None,
    ) -> tuple[Step, bytes]:
        """POST a heavy request; on 503 SERVER_BUSY wait Retry-After and send it again, as the browser does."""
        step = Step(name, request_bytes=len(body), started=time.time())
        t = time.perf_counter()
        content = b""
        while True:
            step.attempts += 1

            async def stream() -> Any:
                view = memoryview(body)
                for i in range(0, len(view), 1 << 20):
                    yield bytes(view[i : i + (1 << 20)])
                if sent is not None:
                    sent.set()

            try:
                r = await self.http.post(
                    path,
                    content=stream(),
                    headers=self.headers(
                        {"Content-Type": content_type, "Content-Length": str(len(body))}
                    ),
                )
                content = r.content
                step.status = r.status_code
            except httpx.HTTPError as e:
                step.status, step.error = 0, repr(e)[:300]
                break
            if r.status_code == 503 and step.attempts <= BUSY_RETRIES:
                try:
                    info = r.json()
                except ValueError:
                    info = {}
                code = (
                    info.get("code") or (info.get("detail") or {}).get("code")
                    if isinstance(info, dict)
                    else None
                )
                if code == "SERVER_BUSY" or "SERVER_BUSY" in r.text:
                    step.busy_503 += 1
                    wait = float(
                        info.get("retry_after") or r.headers.get("retry-after") or 10
                    )
                    await asyncio.sleep(min(max(wait, 1.0), 60.0))
                    continue
            if r.status_code != 200:
                step.error = r.text[:300]
            break
        step.response_bytes = len(content)
        step.wall_s = round(time.perf_counter() - t, 3)
        return step, content

    async def close(self) -> None:
        await self.http.aclose()


def multipart(
    fields: dict[str, Path], extra: dict[str, str] | None = None
) -> tuple[bytes, str]:
    boundary = f"----loadtest{uuid.uuid4().hex}"
    parts: list[bytes] = []
    for name, path in fields.items():
        parts.append(
            f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"; filename="{path.name}"\r\n'
            f"Content-Type: text/csv\r\n\r\n".encode()
        )
        parts.append(path.read_bytes())
        parts.append(b"\r\n")
    for k, v in (extra or {}).items():
        parts.append(
            f'--{boundary}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode()
        )
    parts.append(f"--{boundary}--\r\n".encode())
    return b"".join(parts), f"multipart/form-data; boundary={boundary}"


# ---------------------------------------------------------------------------
# Export requests, built the way the pages build them
# ---------------------------------------------------------------------------

SPECS = build_export_specs()


def _pick(result: dict[str, Any], *keys: str) -> dict[str, Any]:
    return {k: result.get(k) for k in keys}


def export_requests(
    tool: str, result: dict[str, Any], fields: dict[str, Path]
) -> list[tuple[str, str, dict[str, Any]]]:
    first = next(iter(fields.values()))
    stem, name = first.stem, first.name
    if tool == "je":  # app/tools/journal-entry-testing/page.tsx jeExportBody
        base = {
            **_pick(result, "composite_score", "test_results", "data_quality", "column_detection",
                    "multi_currency_warning", "benford_result", "settings_applied", "settings_ignored"),
            "filename": name,
        }  # fmt: skip
        memo = {**base, "client_name": None, "period_tested": None, "prepared_by": None, "reviewed_by": None,
                "workpaper_date": None}  # fmt: skip
        return [
            ("pdf", "/export/je-testing-memo", memo),
            ("csv", "/export/csv/je-testing", base),
        ]
    if tool in (
        "ap",
        "payroll",
    ):  # components/shared/testing/SingleFileTestingPage.tsx exportBody
        extra = (
            ("settings_applied", "settings_ignored", "duplicate_payment_summary")
            if tool == "ap"
            else ("settings_applied", "settings_ignored", "payroll_register_total", "department_summary",
                  "headcount_rollforward")
        )  # fmt: skip
        body = {**_pick(result, "composite_score", "test_results", "data_quality", "column_detection", *extra),
                "filename": stem}  # fmt: skip
        slug = "ap-testing" if tool == "ap" else "payroll-testing"
        return [
            ("pdf", f"/export/{slug}-memo", body),
            ("csv", f"/export/csv/{slug}", body),
        ]
    if tool in ("revenue", "fa", "inventory", "ar"):  # each tool page's exportBody
        extra = {
            "revenue": ("column_detection", "total_revenue", "amount_tested"),
            "ar": ("tb_column_detection", "sl_column_detection", "ar_summary", "aging_schedule"),
        }.get(tool, ("column_detection",))  # fmt: skip
        body = {
            **_pick(result, "composite_score", "test_results", "data_quality", *extra),
            "filename": stem,
        }
        memo, slug = {
            "revenue": ("revenue-testing-memo", "revenue-testing"),
            "fa": ("fixed-asset-memo", "fixed-assets"),
            "inventory": ("inventory-memo", "inventory"),
            "ar": ("ar-aging-memo", "ar-aging"),
        }[tool]
        return [("pdf", f"/export/{memo}", body), ("csv", f"/export/csv/{slug}", body)]
    if tool == "sampling":  # app/tools/statistical-sampling/page.tsx, the design phase
        memo = _pick(result, "method", "confidence_level", "confidence_factor", "tolerable_misstatement",
                     "expected_misstatement", "population_size", "population_value", "sampling_interval",
                     "calculated_sample_size", "actual_sample_size", "high_value_count", "high_value_total",
                     "remainder_count", "remainder_sample_size", "strata_summary", "mus_negative_excluded_count",
                     "mus_negative_excluded_value")  # fmt: skip
        selection = _pick(
            result, "selected_items", "method", "population_size", "population_value"
        )
        return [
            ("pdf", "/export/sampling-design-memo", {**memo, "filename": "sampling_design"}),
            ("csv", "/export/csv/sampling-selection", {**selection, "filename": "sampling_selection"}),
        ]  # fmt: skip
    if tool == "twm":  # app/tools/three-way-match/page.tsx posts the whole result
        return [
            ("pdf", "/export/three-way-match-memo", result),
            ("csv", "/export/csv/three-way-match", result),
        ]
    if tool == "bank":  # types/bankRec.ts bankRecExportBody

        def body(with_matches: bool) -> dict[str, Any]:
            summary = dict(result.get("summary") or {})
            matches = summary.pop("matches", None)
            b = {
                "summary": summary,
                **_pick(result, "bank_column_detection", "ledger_column_detection", "split_search", "rec_tests",
                        "outstanding_aging", "composite_score", "active_thresholds"),
                "filename": stem,
            }  # fmt: skip
            if with_matches:
                b["matches"] = matches
            return b

        return [
            ("pdf", "/export/bank-rec-memo", body(False)),
            ("csv", "/export/csv/bank-rec", body(True)),
        ]
    # tb: components/export/DownloadReportButton.tsx posts {...auditResult, filename}. The page has no
    # CSV button; /export/csv/trial-balance takes the same body and is measured directly.
    body = {**result, "filename": stem}
    return [("pdf", "/export/pdf", body), ("csv", "/export/csv/trial-balance", body)]


def encode_export(endpoint: str, body: dict[str, Any]) -> bytes:
    """utils/exportRequest.ts prepareExportRequest: compact (when the route has a spec), serialize once."""
    if endpoint in SPECS:
        body = compact_request(body, SPECS[endpoint])
    return json.dumps(body, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


MAX_REQUEST_BODY = 110 * 1024 * 1024


# ---------------------------------------------------------------------------
# Flows
# ---------------------------------------------------------------------------


TB_SEED_BASE = 0


def files_for(tool: str, size: int, seed: int, padded: bool) -> dict[str, Path]:
    # The TB route answers 409 to the same user sending the same file within 5 minutes (the
    # upload_dedup table), so every TB request in a run, and every TB scenario, gets its own file.
    # The other tools take the same file for every user and scenario.
    if tool == "tb":
        return gen_data.generate(tool, size, TB_SEED_BASE + seed, DATA, padded)
    return gen_data.generate(tool, size, 1, DATA, padded)


async def analysis_step(
    client: Client,
    tool: str,
    fields: dict[str, Path],
    sent: asyncio.Event | None = None,
) -> tuple[Step, dict[str, Any] | None]:
    rows = sum(1 for _ in fields["file"].open("rb")) - 1 if tool == "sampling" else 0
    body, ctype = multipart(fields, gen_data.form_fields(tool, rows))
    step, content = await client.heavy("analysis", ANALYSIS[tool], body, ctype, sent)
    if step.ok():
        try:
            result = await asyncio.to_thread(json.loads, content)
        except ValueError as e:
            step.error = f"bad json: {e}"[:300]
            return step, None
        step.note = result_note(result)
        return step, result
    return step, None


def result_note(result: dict[str, Any]) -> str:
    """What the analysis found, in one line (the flagged count drives the export sizes)."""
    cs = result.get("composite_score")
    summary = result.get("summary") if isinstance(result.get("summary"), dict) else {}
    if isinstance(cs, dict) and "total_flagged" in cs:
        return f"{cs.get('total_flagged')} of {cs.get('total_entries')} flagged"
    if "full_match_count" in summary:
        return (f"{summary.get('full_match_count')} full / {summary.get('partial_match_count')} partial matches, "
                f"{summary.get('material_variances_count')} material variances")  # fmt: skip
    if "matched_count" in summary:
        return f"{summary.get('matched_count')} matched, {summary.get('bank_only_count')} bank-only, {summary.get('ledger_only_count')} ledger-only"
    if "actual_sample_size" in result:
        return f"{result.get('actual_sample_size')} selected of {result.get('population_size')}"
    if "abnormal_balances" in result:
        return f"{len(result.get('abnormal_balances') or [])} abnormal balances, balanced={result.get('balanced')}"
    return ""


async def full_flow(
    client: Client,
    tool: str,
    fields: dict[str, Path],
    sent: asyncio.Event | None = None,
) -> list[Step]:
    steps: list[Step] = []
    login = await client.login()
    steps.append(login)
    if not login.ok():
        return steps
    step, result = await analysis_step(client, tool, fields, sent)
    steps.append(step)
    if result is None:
        return steps
    for label, endpoint, body in export_requests(tool, result, fields):
        payload = await asyncio.to_thread(encode_export, endpoint, body)
        if len(payload) > MAX_REQUEST_BODY:
            steps.append(Step(f"{label} export", request_bytes=len(payload),
                              error="not sent: over max_request_body_bytes (the browser refuses it)"))  # fmt: skip
            continue
        s, _ = await client.heavy(
            f"{label} export", endpoint, payload, "application/json"
        )
        steps.append(s)
    del result
    return steps


def _prior_analysis_wall(tool: str, size: int, padded: bool) -> float:
    for rec in load_results():
        if (
            rec.get("tool") == tool
            and rec.get("size") == size
            and rec.get("padded") == padded
            and rec.get("scenario") == "A"
        ):
            for flow in rec.get("flows", []):
                for s in flow:
                    if s["name"] == "analysis" and s["status"] == 200:
                        return float(s["wall_s"])
    return 2.0


async def scenario(sc: str, tool: str, size: int, padded: bool, adverse_fields: dict[str, Path] | None,
                   sampler: Sampler) -> dict[str, Any]:  # fmt: skip
    out: dict[str, Any] = {"flows": [], "d": [], "events": []}

    def fields(seed: int) -> dict[str, Path]:
        return (
            adverse_fields
            if adverse_fields is not None
            else files_for(tool, size, seed, padded)
        )

    if sc == "A":
        c = Client(USERS[0])
        out["flows"].append([s.__dict__ for s in await full_flow(c, tool, fields(1))])
        await c.close()
    elif sc in ("B", "C"):
        n = 2 if sc == "B" else 4
        clients = [Client(USERS[i]) for i in range(n)]
        sent = [asyncio.Event() for _ in range(n)]
        tasks = [
            asyncio.create_task(full_flow(clients[i], tool, fields(i + 1), sent[i]))
            for i in range(n)
        ]
        if sc == "B":  # D: during B, a sign-in and a light authenticated page, timed
            await asyncio.wait(
                [asyncio.create_task(e.wait()) for e in sent], timeout=CLIENT_TIMEOUT
            )
            await asyncio.sleep(1.0)
            d = Client(USERS[4])
            if not all(t.done() for t in tasks):
                login = await d.login()
                out["d"].append(login.__dict__)
                while login.ok() and not all(t.done() for t in tasks):
                    out["d"].append((await d.get("/auth/me")).__dict__)
                    await asyncio.sleep(2.0)
            else:
                out["events"].append(
                    "D: both B requests finished before the sign-in could be sent"
                )
            await d.close()
        for t in tasks:
            out["flows"].append([s.__dict__ for s in await t])
        for c in clients:
            await c.close()
    elif sc in ("E", "F"):
        c = Client(USERS[0])
        login = await c.login()
        flow = [login.__dict__]
        sent = asyncio.Event()
        task = asyncio.create_task(analysis_step(c, tool, fields(1), sent))
        await asyncio.wait([asyncio.create_task(sent.wait())], timeout=CLIENT_TIMEOUT)
        delay = max(0.3, 0.4 * _prior_analysis_wall(tool, size, padded))
        await asyncio.sleep(delay)
        if sc == "E":
            if task.done():
                out["events"].append(
                    f"E: the analysis finished before the cancel at +{delay:.1f}s"
                )
                step, _ = task.result()
                flow.append(step.__dict__)
            else:
                task.cancel()
                try:
                    await task
                except asyncio.CancelledError:
                    pass
                out["events"].append(
                    f"E: analysis cancelled {delay:.1f}s after its upload finished"
                )
                flow.append(
                    Step(
                        "analysis (cancelled)",
                        note="cancelled by closing the connection",
                    ).__dict__
                )
            await asyncio.sleep(1.0)
            c2 = Client(USERS[1])
            l2 = await c2.login()
            step2, res2 = await analysis_step(c2, tool, fields(2))
            del res2
            out["flows"].append(flow)
            out["flows"].append([l2.__dict__, step2.__dict__])
            await c2.close()
        else:
            pid = sampler.busiest_worker()
            if task.done() or pid is None:
                out["events"].append(
                    f"F: the analysis finished before the recycle at +{delay:.1f}s"
                )
                step, _ = await task
                flow.append(step.__dict__)
            else:
                sh("docker", "exec", APP, "sh", "-c", f"kill -TERM {pid}", check=False)
                out["recycled_pid"] = pid
                out["events"].append(
                    f"F: SIGTERM to worker {pid} {delay:.1f}s after the upload finished"
                )
                step, _ = await task
                flow.append(step.__dict__)
                if not step.ok():
                    out["events"].append(
                        f"F: in-flight request ended {step.status} {step.error[:120]}; retrying once"
                    )
                    retry, _ = await analysis_step(c, tool, fields(1))
                    retry.name = "analysis (retry after recycle)"
                    flow.append(retry.__dict__)
            out["flows"].append(flow)
        await c.close()
    return out


def log_events(since: float) -> list[str]:
    logs = sh("docker", "logs", "--since", str(int(since) - 1), APP, check=False)
    keys = ("Worker (pid", "SIGKILL", "WORKER TIMEOUT", "Booting worker", "MemoryError", "Traceback",
            "exited", "Shutting down", "Out of memory", "heavy_admission", "SERVER_BUSY", " 500 ", " 503 ",
            " 413 ", " 400 ", "Finished server process")  # fmt: skip
    hits = [line[:300] for line in logs.splitlines() if any(k in line for k in keys)]
    return hits[:60]


def evaluate(rec: dict[str, Any]) -> None:
    failed: list[tuple[float, str]] = []
    t_end = rec["t_end"]
    for flow in rec["flows"]:
        for s in flow:
            if s["name"].startswith("analysis (cancelled)"):
                continue
            if (
                s["name"] == "analysis"
                and rec["scenario"] == "F"
                and any(x["name"].startswith("analysis (retry") for x in flow)
            ):
                failed.append(
                    (
                        s["started"] + s["wall_s"],
                        f"in-flight request lost on recycle ({s['status']})",
                    )
                )
                continue
            if s["status"] != 200:
                failed.append(
                    (
                        s["started"] + s["wall_s"],
                        f"{s['name']} {s['status'] or 'error'}",
                    )
                )
    for s in rec.get("d", []):
        if s["status"] != 200:
            failed.append(
                (s["started"] + s["wall_s"], f"D {s['name']} {s['status'] or 'error'}")
            )
    mem = rec["memory"]
    deliberate = rec.get("recycled_pid")
    exits = [e for e in mem.get("exits", []) if e["pid"] != deliberate]
    for e in exits:
        failed.append((e["t"], f"worker {e['pid']} exited"))
    if mem.get("oom_kill", 0):
        failed.append(
            (exits[0]["t"] if exits else t_end, f"OOM kill x{mem['oom_kill']}")
        )
    if mem.get("peak_bytes", 0) > PASS_FRACTION * MEM_LIMIT:
        failed.append((rec.get("over_85_at") or t_end, "memory > 85%"))
    probe = rec["probe"]
    if probe.get("max_gap_s", 0) > PROBE_GAP_LIMIT:
        failed.append(
            (
                (probe.get("max_gap_started_at") or t_end) + PROBE_GAP_LIMIT,
                f"probe gap {probe['max_gap_s']}s",
            )
        )
    if rec.get("container_state", {}).get("status") != "running":
        failed.append((t_end, f"container {rec['container_state']}"))
    failed.sort()
    rec["failed"] = [f for _, f in failed]
    rec["first_failed"] = failed[0][1] if failed else ""
    rec["pass"] = not failed


def run_one(
    sc: str, tool: str, size: int, padded: bool = False, adverse: str | None = None
) -> dict[str, Any]:
    global TB_SEED_BASE
    TB_SEED_BASE = 10 * "ABCEF".index(sc) + (100 if DIAG else 0)
    adverse_fields = None
    if adverse:
        tool, adverse_fields = gen_data.generate_adverse(adverse, DATA)
    else:  # generate before the container starts, so generation time is not measured
        for seed in range(1, 5 if sc == "C" else 3):
            files_for(tool, size, seed, padded)
    t0 = start_app()
    sampler = Sampler()
    spy = (
        PySpy(f"{tool}-{adverse or size}{'-pad' if padded else ''}-{sc}")
        if DIAG
        else None
    )
    mon = Monitor(WORK / "monitor.json")
    before = upload_counters()
    t_start = time.time()
    try:
        out = asyncio.run(scenario(sc, tool, size, padded, adverse_fields, sampler))
    except Exception as e:  # noqa: BLE001 — recorded, never raised: the next size still runs
        out = {"flows": [], "d": [], "events": [f"harness error: {e!r}"[:300]]}
    t_end = time.time()
    time.sleep(2.0)
    probe = mon.stop()
    mem = sampler.stop()
    if spy is not None:
        spy.stop()
    state = sh("docker", "inspect", "-f", "{{.State.Status}} {{.State.OOMKilled}} {{.State.ExitCode}}", APP,
               check=False).split()  # fmt: skip
    rec: dict[str, Any] = {
        "tool": tool, "size": size, "padded": padded, "adverse": adverse, "scenario": sc,
        "image": image(), "when": time.strftime("%Y-%m-%d %H:%M:%S"), "t_start": t_start, "t_end": t_end,
        "wall_s": round(t_end - t_start, 2), **out,
        "memory": {
            "peak_bytes": mem.get("memory_peak", 0),
            "max_sampled_current": mem.get("max_current", 0),
            "oom_kill": mem.get("oom_kill", 0),
            "worker_hwm_kb": {p: v for p, v in mem.get("hwm_kb", {}).items() if int(p) != mem.get("master")},
            "master": mem.get("master"),
            "exits": mem.get("exits", []),
            "spawns": mem.get("spawns", []),
        },
        "over_85_at": sampler.threshold_at,
        "probe": probe,
        "upload_counters": {"before": before, "after": upload_counters()},
        "container_state": {"status": state[0] if state else "?", "oom_killed": state[1] if len(state) > 1 else "?"},
        "log": log_events(t0),
        "files": {k: [str(p.name), p.stat().st_size] for k, p in (adverse_fields or files_for(tool, size, 1, padded)).items()},
        "stack_dumps": str(spy.path) if spy is not None else None,
    }  # fmt: skip
    evaluate(rec)
    with RESULTS.open("a", encoding="utf-8") as f:
        f.write(json.dumps(rec) + "\n")
    stop_app()
    return rec


def load_results() -> list[dict[str, Any]]:
    if not RESULTS.exists():
        return []
    return [
        json.loads(line)
        for line in RESULTS.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def done(
    tool: str, size: int, padded: bool, sc: str, adverse: str | None = None
) -> dict[str, Any] | None:
    for rec in load_results():
        if (
            rec["tool"],
            rec["size"],
            rec["padded"],
            rec["scenario"],
            rec.get("adverse"),
        ) == (tool, size, padded, sc, adverse):
            return rec
    return None


def record_skip(tool: str, size: int, padded: bool, sc: str, reason: str) -> None:
    rec = {"tool": tool, "size": size, "padded": padded, "adverse": None, "scenario": sc, "skipped": reason,
           "pass": False, "failed": [reason], "first_failed": reason}  # fmt: skip
    with RESULTS.open("a", encoding="utf-8") as f:
        f.write(json.dumps(rec) + "\n")


def brief(rec: dict[str, Any]) -> str:
    if rec.get("skipped"):
        return (
            f"{rec['tool']} {rec['size']} {rec['scenario']}: skipped ({rec['skipped']})"
        )
    return (
        f"{rec['tool']} {rec['size']}{' padded' if rec['padded'] else ''}{' ' + rec['adverse'] if rec.get('adverse') else ''}"
        f" {rec['scenario']}: {'PASS' if rec['pass'] else 'FAIL'} peak={rec['memory']['peak_bytes'] / 2**20:.0f}MiB "
        f"wall={rec['wall_s']}s gap={rec['probe'].get('max_gap_s')}s {'; '.join(rec['failed'])}"
    )


def _smaller_size_failed_b(tool: str, size: int) -> bool:
    return any(
        r["tool"] == tool
        and r["scenario"] == "B"
        and not r["pass"]
        and r["size"] < size
        for r in load_results()
        if not r["padded"] and not r.get("adverse")
    )


def run(args: argparse.Namespace) -> None:
    global RESULTS, DIAG
    WORK.mkdir(parents=True, exist_ok=True)
    if args.diag:
        # Diagnostic re-runs: stack dumps on, recorded apart from the measurements, never skipped.
        RESULTS, DIAG = WORK / "results-diag.jsonl", True
    if args.fresh and RESULTS.exists():
        RESULTS.rename(RESULTS.with_suffix(f".{int(time.time())}.jsonl"))
    tools = args.tools.split(",") if args.tools else TOOLS
    sizes = [int(s) for s in args.sizes.split(",")] if args.sizes else None
    scenarios = (
        args.scenarios.split(",") if args.scenarios else ["A", "B", "C", "E", "F"]
    )
    plan: list[tuple[str, int, bool]] = []
    if not args.no_matrix:
        for tool in tools:
            for size in sizes or SIZES[tool]:
                plan.append((tool, size, False))
    if args.padded:
        plan += [(tool, PADDED_ROWS, True) for tool in tools if tool in PADDED_TOOLS]
    for tool, size, padded in plan:
        if args.until_fail and not padded and _smaller_size_failed_b(tool, size):
            continue
        for sc in scenarios:
            if done(tool, size, padded, sc) and not DIAG:
                continue
            a = done(tool, size, padded, "A")
            if sc != "A" and a is not None and not a.get("pass") and not DIAG:
                record_skip(
                    tool,
                    size,
                    padded,
                    sc,
                    f"not run: A failed ({a.get('first_failed')})",
                )
                print(brief(done(tool, size, padded, sc) or {}), flush=True)
                continue
            print(brief(run_one(sc, tool, size, padded)), flush=True)
    if args.adverse:
        for name in gen_data.ADVERSE:
            if not done(gen_data.ADVERSE[name][0], 0, False, "A", name):
                rec = run_one("A", gen_data.ADVERSE[name][0], 0, adverse=name)
                print(brief(rec), flush=True)


# ---------------------------------------------------------------------------
# Worker recycle during a long analysis (pre-launch order 39D)
# ---------------------------------------------------------------------------

RECYCLE_RESULTS = WORK / "results-recycle.jsonl"
# The TB route refuses the same file from the same user within 5 minutes: each run gets its own.
RECYCLE_SEED = 900 + int(time.time()) % 1000


async def _recycle_scenario(
    tool: str, size: int, sampler: Sampler, t0: float
) -> dict[str, Any]:
    """A long analysis; once it is in flight, health probes push its worker past max-requests."""
    out: dict[str, Any] = {"events": []}
    c = Client(USERS[0])
    login = await c.login()
    if not login.ok():
        out["events"].append(f"sign-in failed {login.status}")
        await c.close()
        return out
    sent = asyncio.Event()
    task = asyncio.create_task(
        analysis_step(c, tool, files_for(tool, size, RECYCLE_SEED, False), sent)
    )
    await asyncio.wait([asyncio.create_task(sent.wait())], timeout=CLIENT_TIMEOUT)
    await asyncio.sleep(2.0)
    pid = sampler.busiest_worker()
    out["busy_pid"] = pid
    probes = 0
    recycle_at: float | None = None
    # Fresh connection per probe, so the kernel spreads them over both workers.
    async with httpx.AsyncClient(
        base_url=BASE, timeout=10.0, limits=httpx.Limits(max_keepalive_connections=0)
    ) as h:
        while not task.done() and recycle_at is None:

            async def probe() -> None:
                try:
                    await h.get("/health/live")
                except httpx.HTTPError:
                    pass

            await asyncio.gather(*(probe() for _ in range(25)))
            probes += 25
            if probes % 250 == 0:
                logs = sh(
                    "docker", "logs", "--since", str(int(t0) - 1), APP, check=False
                )
                if any(
                    f"[{pid}]" in line and "Shutting down" in line
                    for line in logs.splitlines()
                ):
                    recycle_at = time.time()
    out["probes_sent"] = probes
    out["recycle_started"] = recycle_at
    if recycle_at is None:
        out["events"].append("the analysis finished before its worker began recycling")
    step, _ = await task
    out["analysis"] = step.__dict__
    out["finished_after_recycle_s"] = (
        round(time.time() - recycle_at, 1) if recycle_at else None
    )
    await c.close()
    return out


def recycle(args: argparse.Namespace) -> None:
    """Order 39D reproduction: does a long analysis survive its worker's max-requests recycle?

    ``--timeout`` shortens Gunicorn's heartbeat timeout so a worker that stops its heartbeat while
    it finishes the request is killed quickly. ``--max-requests`` lowers the recycle point so the
    probes reach it while the analysis runs. Pass: the in-flight analysis answers 200.
    """
    files_for(args.tool, args.size, RECYCLE_SEED, False)
    env = {
        "GUNICORN_MAX_REQUESTS": str(args.max_requests),
        "GUNICORN_TIMEOUT": str(args.timeout),
    }
    t0 = start_app(env)
    sampler = Sampler()
    try:
        out = asyncio.run(_recycle_scenario(args.tool, args.size, sampler, t0))
    except Exception as e:  # noqa: BLE001
        out = {"events": [f"harness error: {e!r}"[:300]]}
    time.sleep(2.0)
    mem = sampler.stop()
    analysis = out.get("analysis") or {}
    rec = {
        "tool": args.tool, "size": args.size, "image": image(), "when": time.strftime("%Y-%m-%d %H:%M:%S"),
        "env": env, **out, "exits": mem.get("exits", []), "spawns": mem.get("spawns", []),
        "log": log_events(t0),
        "pass": analysis.get("status") == 200 and out.get("recycle_started") is not None,
    }  # fmt: skip
    with RECYCLE_RESULTS.open("a", encoding="utf-8") as f:
        f.write(json.dumps(rec) + "\n")
    stop_app()
    print(
        f"recycle {args.tool} {args.size} on {image()}: {'PASS' if rec['pass'] else 'FAIL'} "
        f"analysis={analysis.get('status')} {analysis.get('error', '')[:120]} "
        f"recycle_started={'yes' if out.get('recycle_started') else 'no'} "
        f"finished_after_recycle_s={out.get('finished_after_recycle_s')} probes={out.get('probes_sent')}",
        flush=True,
    )
    for line in rec["log"]:
        if any(
            k in line
            for k in (
                "Shutting down",
                "WORKER TIMEOUT",
                "SIGKILL",
                "Booting worker",
                "exiting",
            )
        ):
            print("  ", line[:200])


# ---------------------------------------------------------------------------
# Summary
# ---------------------------------------------------------------------------


def _mib(b: float) -> str:
    return f"{b / 2**20:,.0f}"


def summary() -> None:
    recs = load_results()
    latest: dict[tuple, dict[str, Any]] = {}
    for r in recs:
        latest[(r["tool"], r["size"], r["padded"], r["scenario"], r.get("adverse"))] = r
    names = {"je": "Journal entries", "ap": "AP payments", "payroll": "Payroll", "twm": "Three-way match",
             "bank": "Bank reconciliation", "tb": "Trial balance", "revenue": "Revenue", "ar": "AR aging",
             "fa": "Fixed assets", "inventory": "Inventory", "sampling": "Statistical sampling"}  # fmt: skip
    for tool in TOOLS:
        rows = sorted({(k[1], k[2]) for k in latest if k[0] == tool and not k[4]})
        if not rows:
            continue
        print(f"\n#### {names[tool]}\n")
        print(
            "| Rows | A | B | C | D | E | F | Peak MiB (A / B / C) | Worker peak RSS MiB (B) | Wall s (A analysis / PDF / CSV) | Probe gap s (B) | First failure |"
        )
        print(
            "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |"
        )
        for size, padded in rows:
            cell = {sc: latest.get((tool, size, padded, sc, None)) for sc in "ABCEF"}

            def pf(r: dict[str, Any] | None) -> str:
                if r is None:
                    return "–"
                if r.get("skipped"):
                    return "not run"
                return "pass" if r["pass"] else "**fail**"

            b = cell["B"]
            if b is None or b.get("skipped"):
                d = "–" if b is None else "not run"
            else:
                d_ok = all(s["status"] == 200 for s in b.get("d", []))
                d_times = [s["wall_s"] for s in b.get("d", [])]
                d = ("pass" if d_ok else "**fail**") + (
                    f" ({d_times[0]}s / max {max(d_times[1:] or [0])}s)"
                    if d_times
                    else " (n/a)"
                )
            peaks = " / ".join(_mib(cell[s]["memory"]["peak_bytes"]) if cell[s] and not cell[s].get("skipped") else "–"
                               for s in "ABC")  # fmt: skip
            hwm = "–"
            if b and not b.get("skipped"):
                hwm = " / ".join(
                    f"{v / 1024:,.0f}" for v in b["memory"]["worker_hwm_kb"].values()
                )
            walls = "–"
            a = cell["A"]
            if a and not a.get("skipped") and a["flows"]:
                st = {s["name"]: s for s in a["flows"][0]}
                walls = " / ".join(
                    (
                        f"{st[n]['wall_s']}"
                        if st.get(n, {}).get("status") == 200
                        else "✗"
                    )
                    if n in st
                    else "–"
                    for n in ("analysis", "pdf export", "csv export")
                )
            gap = b["probe"]["max_gap_s"] if b and not b.get("skipped") else "–"
            first = ""
            for sc in "ABCEF":
                if cell[sc] and not cell[sc]["pass"]:
                    first = f"{sc}: {cell[sc]['first_failed']}"
                    break
            label = f"{size:,}" + (" (padded to 100 MiB)" if padded else "")
            print(
                f"| {label} | {pf(cell['A'])} | {pf(b)} | {pf(cell['C'])} | {d} | {pf(cell['E'])} | {pf(cell['F'])} | {peaks} | {hwm} | {walls} | {gap} | {first} |"
            )
    adv = [r for r in latest.values() if r.get("adverse")]
    if adv:
        print("\n#### Adverse shapes (scenario A)\n")
        print(
            "| Shape | Result | Peak MiB | Wall s (analysis / PDF / CSV) | Response bytes | Failure |"
        )
        print("| --- | --- | --- | --- | --- | --- |")
        for r in adv:
            st = {s["name"]: s for s in (r["flows"][0] if r["flows"] else [])}
            walls = " / ".join(
                f"{st[n]['wall_s']}" if n in st else "–"
                for n in ("analysis", "pdf export", "csv export")
            )
            print(f"| {r['adverse']} | {'pass' if r['pass'] else '**fail**'} | {_mib(r['memory']['peak_bytes'])} | {walls} | "
                  f"{st.get('analysis', {}).get('response_bytes', '–'):,} | {r['first_failed']} |")  # fmt: skip


def main() -> None:
    p = argparse.ArgumentParser(
        description="Load test inside a 2 GB container (local only)."
    )
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("setup")
    sub.add_parser("teardown")
    sub.add_parser("summary")
    r = sub.add_parser("run")
    r.add_argument("--tools")
    r.add_argument("--sizes")
    r.add_argument("--scenarios")
    r.add_argument("--padded", action="store_true")
    r.add_argument("--adverse", action="store_true")
    r.add_argument("--no-matrix", action="store_true")
    r.add_argument("--fresh", action="store_true")
    r.add_argument(
        "--until-fail",
        action="store_true",
        help="skip a tool's larger sizes once a smaller one failed two at once",
    )
    r.add_argument(
        "--diag",
        action="store_true",
        help="re-run with py-spy stack dumps (results-diag.jsonl)",
    )
    rc = sub.add_parser(
        "recycle", help="order 39D: a long analysis while its worker hits max-requests"
    )
    rc.add_argument("--tool", default="tb")
    rc.add_argument("--size", type=int, default=100_000)
    rc.add_argument("--max-requests", type=int, default=200)
    rc.add_argument("--timeout", type=int, default=10)
    a = p.parse_args()
    {
        "setup": lambda: setup(),
        "teardown": teardown,
        "summary": summary,
        "run": lambda: run(a),
        "recycle": lambda: recycle(a),
    }[a.cmd]()


if __name__ == "__main__":
    main()
