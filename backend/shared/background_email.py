"""Background-task wrapper for transactional email dispatches (Resend).

Catches all exceptions so a failed background send is observable via
structured logs but never crashes the ASGI server.
"""

import logging
from collections.abc import Callable
from typing import Any

from security_utils import log_secure_operation

logger = logging.getLogger(__name__)


def safe_background_email(send_func: Callable[..., Any], *, label: str = "email", **kwargs: Any) -> None:
    """Dispatch an email send safely from a FastAPI BackgroundTasks queue."""
    try:
        result = send_func(**kwargs)
        if not result.success:
            detail = getattr(result, "message", None) or "unknown"
            # Sprint 905 (A7): ERROR, so Sentry records it — a failed verification
            # email was invisible at WARNING. The label (an internal constant)
            # is in the template so Sentry groups by email type; the detail is
            # a parameter, which the Sentry scrubber drops. Never the address.
            logger.error("Background email send failed: " + label + " (%s)", detail)
            log_secure_operation(
                f"background_{label}_failed",
                f"Background email send failed: {detail}",
            )
    except Exception as e:
        logger.exception("Background %s exception", label)
        log_secure_operation(
            f"background_{label}_error",
            f"Background email exception: {type(e).__name__}",
        )
