"""Backward-compatibility shim for the flux engine.

The implementation is ``services.audit.flux.analysis`` (ADR-018). This module re-exports
the public API so existing ``from flux_engine import ...`` statements
work.

New code should import directly from the per-tool package:

    from services.audit.flux.analysis import FluxEngine, FluxResult

See ``docs/03-engineering/adr-018-domain-package-relocation.md`` for the
migration approach.
"""

from services.audit.flux.analysis import (  # noqa: F401
    NEAR_ZERO,
    FluxEngine,
    FluxItem,
    FluxResult,
    FluxRisk,
)

__all__ = [
    "FluxEngine",
    "FluxItem",
    "FluxResult",
    "FluxRisk",
    "NEAR_ZERO",
]
