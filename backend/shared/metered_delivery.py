"""A successful analysis is recorded, and its upload counted, only when its response is sent (Sprint 1044).

The metering rule (``shared.entitlement_checks.uploads_used_this_period``) is that a run that
fails costs nothing. The routes used to record a successful run, and so advance the upload
counter, inside the worker thread as soon as the engine finished, before the response was
validated, encoded and sent. The 2 GB load test (pre-launch order 19, item 6.5) found what that
costs a user:

- a cancelled request (the browser closed the connection) kept running in its thread and was
  counted, though no result reached anyone;
- a worker killed or recycled after the engine finished, or an error while validating or
  encoding the response, also counted.

**The shared path.** A route that consumes an upload never records its success itself. It
queues the record with ``record_run_on_delivery`` (or, for a run with no tool run to record,
``consume_upload_on_delivery``). ``MeteredDeliveryMiddleware`` holds the queue for the request
and runs it at the moment the response starts to go out:

- only if the response status is 2xx, so a validation or encoding error (500), a refusal, or any
  error answer records nothing;
- only if the client is still connected, so a cancelled request records nothing. A result that
  finishes after its client has gone is discarded without recording;
- before ``http.response.start`` is passed on, so the ToolActivity row and the ToolRun exist
  when the browser receives the result (the Sprint 791 dashboard hooks refresh the moment it
  arrives; PR #183 review);
- after the whole body is built: the middleware sits outside ``ExactNumberMiddleware``, which
  sends ``http.response.start`` only once the complete JSON body is in hand.

A worker that dies before the response starts records nothing. The queue only exists while a
request is in the middleware, so recording early is impossible by construction:
``tests/test_sprint1044_metered_delivery.py`` also checks that ``consumes_upload=True`` and
``consume_upload(`` appear nowhere else.

What is recorded for a delivered run is unchanged: the same ``maybe_record_tool_run`` call, with
the same arguments, in a session from the route's own ``session_scope``. Admission (Sprint 1013)
is unchanged: a refused request never reaches the route, so it queues nothing.
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Callable
from contextlib import AbstractContextManager, nullcontext
from contextvars import ContextVar
from typing import TYPE_CHECKING, Optional

import anyio
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from shared.tool_run_recorder import consume_upload, maybe_record_tool_run

if TYPE_CHECKING:
    from sqlalchemy.orm import Session

logger = logging.getLogger(__name__)

SessionFactory = Callable[[], AbstractContextManager["Session"]]

# The current request's queued records. A list is shared by reference, so a unit queued in a
# worker thread (``asyncio.to_thread`` and the thread pool copy the context) lands in it.
_pending: ContextVar[Optional[list[Callable[[], None]]]] = ContextVar("metered_delivery_pending", default=None)


class MeteringOutsideRequestError(RuntimeError):
    """A metered run was queued outside a request handled by ``MeteredDeliveryMiddleware``."""


def _queue(unit: Callable[[], None]) -> None:
    pending = _pending.get()
    if pending is None:
        raise MeteringOutsideRequestError(
            "A successful run is recorded when its response is sent; queue it inside a request "
            "that passes through MeteredDeliveryMiddleware."
        )
    pending.append(unit)


def session_factory_for(db: "Session") -> SessionFactory:
    """A factory that hands back a request's own session (for routes that hold one, not a scope)."""
    return lambda: nullcontext(db)


def record_run_on_delivery(
    session_scope: SessionFactory,
    engagement_id: Optional[int],
    user_id: int,
    tool_name: str,
    composite_score: Optional[float] = None,
    flagged_accounts: Optional[list[str]] = None,
    filename: Optional[str] = None,
    record_count: Optional[int] = None,
    summary: Optional[dict] = None,
    *,
    flag_count: Optional[int] = None,
) -> None:
    """Queue a successful, upload-consuming run to be recorded when its response is sent.

    The arguments are ``maybe_record_tool_run``'s for a success. The activity summary is
    validated now, so a bad caller still fails loudly in the request, as it did before.
    """
    if summary:
        from shared.activity_summary import validate_activity_summary

        validate_activity_summary(tool_name, summary)

    def unit() -> None:
        with session_scope() as db:
            maybe_record_tool_run(
                db,
                engagement_id,
                user_id,
                tool_name,
                True,
                composite_score,
                flagged_accounts,
                filename,
                record_count,
                summary,
                consumes_upload=True,
                flag_count=flag_count,
            )

    _queue(unit)


def consume_upload_on_delivery(session_scope: SessionFactory, user_id: int, tool_name: str) -> None:
    """Queue one upload's consumption, with no tool run, for when the response is sent (Sprint 878 JE sampling)."""

    def unit() -> None:
        with session_scope() as db:
            consume_upload(db, user_id, tool_name)

    _queue(unit)


def _run_units(units: list[Callable[[], None]]) -> None:
    for unit in units:
        try:
            unit()
        except Exception:  # noqa: BLE001 — the user has the result; never turn it into a 500
            logger.exception("Could not record a delivered run")


async def client_disconnected(receive: Receive) -> bool:
    """Has the client gone? Checks without waiting (the pattern of Starlette's ``Request.is_disconnected``).

    Only called once the route has read its whole body, so the only message left is a disconnect.
    """
    message: Optional[Message] = None
    with anyio.CancelScope() as scope:
        scope.cancel()
        message = await receive()
    if message is None:
        return False
    return message.get("type") == "http.disconnect"


class MeteredDeliveryMiddleware:
    """Run the request's queued records as its 2xx response starts, if the client is still there."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        pending: list[Callable[[], None]] = []
        token = _pending.set(pending)

        async def send_on_delivery(message: Message) -> None:
            if message["type"] == "http.response.start" and pending:
                units = pending[:]
                pending.clear()
                status = int(message.get("status", 0))
                if 200 <= status < 300:
                    if await client_disconnected(receive):
                        logger.info("Client disconnected before its result was sent; the run is not recorded")
                    else:
                        await asyncio.to_thread(_run_units, units)
            await send(message)

        try:
            await self.app(scope, receive, send_on_delivery)
        finally:
            # Anything still queued belongs to a response that never started: not recorded.
            pending.clear()
            _pending.reset(token)


__all__ = [
    "MeteredDeliveryMiddleware",
    "MeteringOutsideRequestError",
    "client_disconnected",
    "consume_upload_on_delivery",
    "record_run_on_delivery",
    "session_factory_for",
]
