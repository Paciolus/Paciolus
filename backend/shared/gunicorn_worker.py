"""The Gunicorn worker class: a recycle waits for in-flight work (Sprint 1047, pre-launch order 39D).

Gunicorn recycles a worker after ``--max-requests`` requests (plus jitter) as a guard against slow
memory growth. With uvicorn's stock ``UvicornWorker`` that recycle could lose a request:

- the worker stops its main loop, logs ``Shutting down`` and waits for in-flight requests;
- while it waits it no longer sends Gunicorn its heartbeat (``notify`` runs from the main loop);
- the arbiter sees no heartbeat for ``--timeout`` seconds and SIGKILLs the worker.

So an analysis with more than ~``--timeout`` seconds left when the recycle began was killed and
its user got no result (order 19, item 6.6: a padded payroll analysis, killed 118 s after the
recycle started). The stock worker also ignores ``--graceful-timeout``: it waits for in-flight
requests without limit, relying on the arbiter's kill.

This worker:

- keeps sending the heartbeat once a second while it shuts down, so the arbiter does not kill a
  worker that is finishing a request;
- passes ``--graceful-timeout`` to uvicorn as ``timeout_graceful_shutdown``, so in-flight work gets
  that long to finish and is then cancelled. A worker whose event loop is blocked still stops
  sending the heartbeat and is killed after ``--timeout``, as before.

The values and their reasoning are in ``docs/ops/ENVIRONMENT_VARIABLES.md`` (Gunicorn / Docker).
Only the container imports this module; Gunicorn is not installed on Windows. The server
subclass lives in ``shared.uvicorn_shutdown`` so it can be tested without Gunicorn.
"""

from __future__ import annotations

import sys

from gunicorn.arbiter import Arbiter
from uvicorn.workers import UvicornWorker

from shared.uvicorn_shutdown import HeartbeatDuringShutdownServer


class PaciolusUvicornWorker(UvicornWorker):
    """``UvicornWorker`` whose recycle and shutdown wait up to ``--graceful-timeout`` for in-flight work."""

    def __init__(self, *args: object, **kwargs: object) -> None:
        super().__init__(*args, **kwargs)
        self.config.timeout_graceful_shutdown = int(self.cfg.graceful_timeout)

    async def _serve(self) -> None:
        self.config.app = self.wsgi
        server = HeartbeatDuringShutdownServer(config=self.config)
        self._install_sigquit_handler()
        await server.serve(sockets=self.sockets)
        if not server.started:
            sys.exit(Arbiter.WORKER_BOOT_ERROR)
