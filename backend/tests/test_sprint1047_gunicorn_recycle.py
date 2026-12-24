"""Sprint 1047 (pre-launch order 39, item 39D): a worker recycle waits for in-flight work.

Order 19 (item 6.6): uvicorn's stock Gunicorn worker stopped its heartbeat while a recycled worker
waited for its in-flight request, so the arbiter killed it ``--timeout`` seconds later and the
request was lost. Health checks count toward ``--max-requests``, so at 1,000 they alone recycled
workers every few hours. Reproduced with ``scripts/loadtest/run_loadtest.py recycle`` (results in
the order 39 report).

- the image's Gunicorn values (``backend/Dockerfile``) and the documented defaults agree;
- the shutdown keeps sending the heartbeat while in-flight work finishes, and cancels it after
  the graceful timeout;
- the worker class passes ``--graceful-timeout`` to uvicorn and runs the heartbeat server.
"""

from __future__ import annotations

import asyncio
import re
from pathlib import Path

import pytest

_BACKEND = Path(__file__).resolve().parent.parent
_REPO = _BACKEND.parent

# The longest single analysis inside the current limits in the order 19 container (2 GB, 1 CPU):
# a 100,000-row trial balance, ~40 s; bank reconciliation at 250,000 lines, 44 s.
LONGEST_MEASURED_ANALYSIS_SECONDS = 45
# A worker sees about this many health checks a day at one check every 5 s over 2 workers.
HEALTH_CHECKS_PER_WORKER_PER_DAY = 86_400 // 5 // 2


def _cmd() -> str:
    text = (_BACKEND / "Dockerfile").read_text(encoding="utf-8")
    return text[text.index("CMD [") :]


def _default(flag: str, var: str) -> int:
    match = re.search(rf"--{flag} \$\{{{var}:-(\d+)\}}", _cmd())
    assert match, f"--{flag} ${{{var}:-N}} not found in the Dockerfile CMD"
    return int(match.group(1))


class TestGunicornValues:
    def test_worker_class(self):
        assert "--worker-class shared.gunicorn_worker.PaciolusUvicornWorker" in _cmd()

    def test_graceful_timeout_covers_the_longest_analysis_with_a_margin(self):
        graceful = _default("graceful-timeout", "GUNICORN_GRACEFUL_TIMEOUT")
        assert graceful == 180
        assert graceful >= 3 * LONGEST_MEASURED_ANALYSIS_SECONDS

    def test_heartbeat_timeout_is_unchanged(self):
        assert _default("timeout", "GUNICORN_TIMEOUT") == 120

    def test_health_checks_alone_recycle_a_worker_about_once_a_day_at_most(self):
        max_requests = _default("max-requests", "GUNICORN_MAX_REQUESTS")
        jitter = int(re.search(r"--max-requests-jitter (\d+)", _cmd()).group(1))  # type: ignore[union-attr]
        assert (max_requests, jitter) == (10_000, 1_000)
        assert max_requests >= HEALTH_CHECKS_PER_WORKER_PER_DAY

    def test_documented_defaults_match_the_image(self):
        doc = (_REPO / "docs" / "ops" / "ENVIRONMENT_VARIABLES.md").read_text(encoding="utf-8")
        for var, flag in (
            ("GUNICORN_TIMEOUT", "timeout"),
            ("GUNICORN_GRACEFUL_TIMEOUT", "graceful-timeout"),
            ("GUNICORN_MAX_REQUESTS", "max-requests"),
        ):
            row = re.search(rf"\| `{var}` \| `(\d+)` \|", doc)
            assert row, var
            assert int(row.group(1)) == _default(flag, var), var
        example = (_BACKEND / ".env.example").read_text(encoding="utf-8")
        assert "# GUNICORN_GRACEFUL_TIMEOUT=180" in example
        assert "# GUNICORN_MAX_REQUESTS=10000" in example


class _Lifespan:
    async def shutdown(self) -> None:
        return None


def _server(graceful: int | None, notified: list[float]):
    from uvicorn.config import Config

    from shared.uvicorn_shutdown import HeartbeatDuringShutdownServer

    async def notify() -> None:
        notified.append(asyncio.get_running_loop().time())

    config = Config(app=lambda *a: None, callback_notify=notify, timeout_graceful_shutdown=graceful)
    server = HeartbeatDuringShutdownServer(config=config)
    server.servers = []
    server.lifespan = _Lifespan()  # type: ignore[assignment]
    return server


@pytest.mark.asyncio
async def test_shutdown_keeps_the_heartbeat_while_in_flight_work_finishes(monkeypatch):
    import shared.uvicorn_shutdown as mod

    monkeypatch.setattr(mod, "HEARTBEAT_DURING_SHUTDOWN_SECONDS", 0.05)
    notified: list[float] = []
    server = _server(graceful=30, notified=notified)
    in_flight = asyncio.create_task(asyncio.sleep(0.6))
    server.server_state.tasks.add(in_flight)
    in_flight.add_done_callback(server.server_state.tasks.discard)

    await server.shutdown()

    assert in_flight.done() and not in_flight.cancelled()  # it was allowed to finish
    assert len(notified) >= 5  # the arbiter kept hearing from the worker meanwhile


@pytest.mark.asyncio
async def test_in_flight_work_is_cancelled_after_the_graceful_timeout(monkeypatch):
    import shared.uvicorn_shutdown as mod

    monkeypatch.setattr(mod, "HEARTBEAT_DURING_SHUTDOWN_SECONDS", 0.05)
    server = _server(graceful=1, notified=[])
    in_flight = asyncio.create_task(asyncio.sleep(30))
    server.server_state.tasks.add(in_flight)

    await asyncio.wait_for(server.shutdown(), timeout=10)
    await asyncio.sleep(0)
    assert in_flight.cancelled()


def test_worker_passes_the_graceful_timeout_to_uvicorn_and_uses_the_heartbeat_server():
    """Checked in the source: Gunicorn is not installed on Windows, and the worker needs a running arbiter."""
    import ast

    tree = ast.parse((_BACKEND / "shared" / "gunicorn_worker.py").read_text(encoding="utf-8"))
    worker = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "PaciolusUvicornWorker")
    assert [ast.unparse(b) for b in worker.bases] == ["UvicornWorker"]
    methods = {n.name: ast.unparse(n) for n in worker.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))}
    assert "self.config.timeout_graceful_shutdown = int(self.cfg.graceful_timeout)" in methods["__init__"]
    assert "HeartbeatDuringShutdownServer(config=self.config)" in methods["_serve"]
