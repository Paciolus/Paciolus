"""Keep Gunicorn's heartbeat going while a worker finishes its in-flight requests (Sprint 1047).

Used by ``shared.gunicorn_worker.PaciolusUvicornWorker``; see that module for why.
"""

from __future__ import annotations

import asyncio
import contextlib
import socket

from uvicorn.server import Server

HEARTBEAT_DURING_SHUTDOWN_SECONDS = 1.0


class HeartbeatDuringShutdownServer(Server):
    """A uvicorn ``Server`` that keeps calling ``callback_notify`` while it shuts down."""

    async def shutdown(self, sockets: list[socket.socket] | None = None) -> None:
        heartbeat = asyncio.create_task(self._heartbeat())
        try:
            await super().shutdown(sockets=sockets)
        finally:
            heartbeat.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await heartbeat

    async def _heartbeat(self) -> None:
        notify = self.config.callback_notify
        if notify is None:
            return
        while True:
            await notify()
            await asyncio.sleep(HEARTBEAT_DURING_SHUTDOWN_SECONDS)
