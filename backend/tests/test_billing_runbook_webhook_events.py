"""Sprint 1139: the launch runbook lists every webhook event the code handles.

The runbook listed 6 of the 11. An endpoint set up from it would not receive the
dispute events, so a customer who disputed a charge would keep access.
"""

from __future__ import annotations

import re
from pathlib import Path

from billing.webhook_handler import WEBHOOK_HANDLERS

_RUNBOOK = Path(__file__).resolve().parents[2] / "docs" / "runbooks" / "billing-launch.md"


def _runbook_events() -> list[str]:
    text = _RUNBOOK.read_text(encoding="utf-8")
    step = text.split("### Step 4: Webhook Endpoint", 1)[1].split("### Step 5", 1)[0]
    listing = step.split("Events to listen for", 1)[1].split("Payload format", 1)[0]
    return re.findall(r"^\s*- `([a-z_.]+)`\s*$", listing, re.MULTILINE)


def test_runbook_lists_exactly_the_handled_events():
    events = _runbook_events()
    assert len(events) == len(set(events)), events
    assert set(events) == set(WEBHOOK_HANDLERS)


def test_runbook_states_the_number_of_events():
    assert f"all {len(WEBHOOK_HANDLERS)}" in _RUNBOOK.read_text(encoding="utf-8")
