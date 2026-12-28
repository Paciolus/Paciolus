"""The settings a run used, as words for memo text (Sprint 1113).

Memo text names a setting as ``{field}``, the key the tool's methodology record gives it. The value
comes from the record the memo prints, so the text and the record cannot disagree. A default is
never written into the text.
"""

from __future__ import annotations

from collections.abc import Mapping
from decimal import Decimal
from typing import Any

from shared.methodology_common import AMOUNT, DAYS, SHARE
from shared.methodology_record import value_text


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float, Decimal)) and not isinstance(value, bool)


def setting_words(value: Any, unit: str) -> str:
    """``$10,000``, ``7.5%``, ``1 day``, ``2.5``: one setting's value in a sentence."""
    if isinstance(value, (list, tuple)):
        return ", ".join(setting_words(v, unit) for v in value) or "none"
    if not _is_number(value):
        return value_text(value)
    number = Decimal(str(value))
    if unit == AMOUNT:
        return f"${number:,.0f}" if number == number.to_integral_value() else f"${number:,.2f}"
    if unit == SHARE:
        return f"{(number * 100).normalize():f}%"
    text = f"{number.normalize():,f}"
    return f"{text} {'day' if number == 1 else 'days'}" if unit == DAYS else text


def run_values(tool: str, result: Mapping[str, Any]) -> dict[str, str]:
    """Every adjustable setting of ``tool`` in words, as the run behind ``result`` applied it.

    From the result's methodology record. A result without one (from a page loaded before the
    record existed) gives its changed settings in ``settings_applied``, its per-run ones in
    ``settings_run_overrides`` and, for three-way match, all of them in ``config``; every other
    setting was at its default.
    """
    record = result.get("methodology")
    if record:
        return {p["key"]: setting_words(p["value"], p["unit"]) for p in record["parameters"] if p["adjustable"]}

    from shared.methodology_specs import SPECS  # the specs read the engines' constants

    spec = SPECS[tool]
    default = spec.config_cls()
    changed: dict[str, Any] = {}
    for source in ("config", "settings_applied", "settings_run_overrides"):
        changed.update(result.get(source) or {})
    return {
        s.field: setting_words(changed.get(s.field, getattr(default, s.field)), s.unit)
        for s in spec.settings
        if not s.withheld_as
    }


def fill_run_values(text: str, values: Mapping[str, str]) -> str:
    """``text`` with its ``{field}`` names replaced. ``KeyError`` for a name without a value."""
    return text.format_map(values) if "{" in text else text
