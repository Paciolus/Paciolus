"""The methodology record: what an analysis applied, in one immutable object (Sprint 1088, CHG-19).

A workpaper has to say how its result was produced. The memo used to state only the settings that
differed from the Paciolus defaults, and the CSV stated none. The engine now builds one
``MethodologyRecord`` when it runs, from the config object and constants its tests just read. The
record travels in the analysis response and back in the export request, like the rest of the
result, and every output prints that record. **Nothing here is called at export time to look a
value up**: an export of an old result states what that run applied, not today's defaults.
Nothing is stored on the server.

Each tool declares a ``MethodologySpec``: its settings (one ``setting`` per config field its tests
read), its fixed rules (``fixed``: cut-offs no setting changes) and the standards it cites, as
``standards_registry`` codes. ``tests/test_sprint1088_methodology_record.py`` fails when a config
field is neither declared nor excluded with a reason.

The version identifier
----------------------
``JE-r1-1a2b3c4d`` has two moving parts:

* ``1a2b3c4d`` is computed: a digest of every default, every fixed rule and the battery (test
  keys, tiers and the inputs they need, from ``tools_registry``). It changes by itself when one of
  those changes. A user's settings do not change it; the record lists them as user-set.
* ``r1`` is the logic revision, a number kept in ``methodology_revisions.json``. A program cannot
  tell a refactor from a change in what a test does, so a person records which it was. The file
  also holds a digest of the logic's source (comments, docstrings and layout removed); when the
  source changes, the guard test fails until ``scripts/methodology_version.py`` records either
  "logic changed" (the revision goes up) or "no logic change" (it stays).
"""

from __future__ import annotations

import ast
import dataclasses
import hashlib
import json
import re
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from datetime import UTC, date, datetime
from decimal import Decimal
from functools import lru_cache
from pathlib import Path
from typing import Any, Literal, Optional

import standards_registry
from tools_registry import TOOLS, BatteryTest
from version import __version__

ParameterValue = bool | int | float | str | tuple[float, ...] | tuple[str, ...]
Source = Literal["default", "user_set"]
TestStatus = Literal["ran", "skipped", "unavailable"]

SCORING_KEY = "composite_score"  # the group for rules that belong to the score, not to one test
SCORING_NAME = "Composite score"

_BACKEND = Path(__file__).resolve().parents[1]
_REVISIONS_PATH = Path(__file__).with_name("methodology_revisions.json")


# ---------------------------------------------------------------------------
# The record
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class MethodologyParameter:
    """One effective setting or fixed rule."""

    key: str
    test_key: str
    name: str
    value: ParameterValue
    default: ParameterValue
    unit: str
    source: Source
    adjustable: bool  # False: a fixed rule no setting changes


@dataclass(frozen=True)
class MethodologyTest:
    key: str
    name: str
    status: TestStatus
    reason: str = ""


@dataclass(frozen=True)
class MethodologyStandard:
    code: str
    title: str
    edition: str
    applicability: str


@dataclass(frozen=True)
class MethodologyRecord:
    tool: str
    tool_name: str
    methodology_version: str
    app_version: str
    run_at_utc: str  # ISO 8601, to the second, "Z"
    parameters: tuple[MethodologyParameter, ...]
    tests: tuple[MethodologyTest, ...]
    standards: tuple[MethodologyStandard, ...]

    def to_dict(self) -> dict[str, Any]:
        """JSON-ready copy (lists for tuples). Changing it does not change the record."""
        return json.loads(json.dumps(dataclasses.asdict(self)))  # type: ignore[no-any-return]


# ---------------------------------------------------------------------------
# What a tool declares
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class SettingSpec:
    field: str  # the engine config field the test reads
    test_key: str
    name: str
    unit: str
    # For a list a tested party could use to avoid detection: what its items are. Outputs state the
    # list's size and version, never its contents (see ``withheld``).
    withheld_as: str = ""


@dataclass(frozen=True)
class FixedRuleSpec:
    key: str
    test_key: str
    name: str
    unit: str
    read: Callable[[], Any]  # reads the constant the engine reads, at run time
    # What the record shows in place of the value, for a list a tested party could use to avoid
    # detection (owner 2026-12-26). Receives the version identifier, which follows the full value.
    shown: Optional[Callable[[str], str]] = None


@dataclass(frozen=True)
class MethodologySpec:
    tool: str  # tools_registry slug
    prefix: str  # the version identifier's prefix
    config_cls: type
    settings: tuple[SettingSpec, ...]
    fixed_rules: tuple[FixedRuleSpec, ...]
    standards: tuple[str, ...]  # standards_registry codes
    logic_sources: tuple[str, ...]  # backend-relative modules whose code is the tests' logic
    # Test key -> the config field that switches the test off.
    enabled_by: dict[str, str] = field(default_factory=dict)
    # The tests the engine runs, for a tool whose battery ``tools_registry`` does not list.
    battery: tuple[BatteryTest, ...] = ()
    # Groups of parameters that belong to no single test, by the name outputs print, in order. A
    # setting or rule of one names it as its test key.
    groups: tuple[str, ...] = ()
    # The defaults one run starts from, when they depend on the run (a tax year's own figures).
    # ``None``: ``config_cls()``.
    default_for: Optional[Callable[[Any], Any]] = None
    # Defaults the version identifier has to follow and one run does not show (every tax year's figures).
    pinned: Optional[Callable[[], Any]] = None
    # Config fields that hold an argument of the engine (a figure given for the run), not a setting
    # its tests read from the config.
    run_inputs: frozenset[str] = frozenset()
    # Config fields the tests do not read, with the reason they are left out of the record.
    excluded_fields: dict[str, str] = field(default_factory=dict)


def setting(field_name: str, test_key: str, name: str, unit: str = "", *, withheld_as: str = "") -> SettingSpec:
    return SettingSpec(field_name, test_key, name, unit, withheld_as)


def fixed(
    key: str,
    test_key: str,
    name: str,
    unit: str,
    read: Callable[[], Any],
    shown: Optional[Callable[[str], str]] = None,
) -> FixedRuleSpec:
    return FixedRuleSpec(key, test_key, name, unit, read, shown)


def constant(key: str, test_key: str, name: str, unit: str, module: Any, attribute: str) -> FixedRuleSpec:
    """A fixed rule that is one named constant of the engine."""
    return FixedRuleSpec(key, test_key, name, unit, lambda: getattr(module, attribute))


def withheld(key: str, test_key: str, name: str, what: str, items: Callable[[], list[str]]) -> FixedRuleSpec:
    """A fixed list of trigger words or patterns: outputs state its size and version, never its contents.

    A workpaper is often shared with the party that was tested. ``what`` names the items ("keywords
    with weights"); the version identifier follows the full list, so it pins the list exactly.
    """
    return FixedRuleSpec(
        key,
        test_key,
        name,
        "",
        lambda: "; ".join(items()),
        lambda version: _withheld_text(len(items()), what, version),
    )


def _withheld_text(count: int, what: str, version: str) -> str:
    return f"{count} {what}; the list is fixed by methodology version {version}"


NOT_SUPPLIED = "Not supplied"  # an optional run input (a prior-period total, an as-of date) left empty


def _frozen_value(value: Any) -> ParameterValue:
    """The value in a form nothing can change afterwards (lists become tuples)."""
    if value is None:
        return NOT_SUPPLIED
    if isinstance(value, (bool, int, float, str)):
        return value
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, (list, tuple, set, frozenset)):
        items = sorted(value) if isinstance(value, (set, frozenset)) else value
        return tuple(_frozen_value(v) for v in items)  # type: ignore[return-value]
    raise TypeError(f"methodology parameter of type {type(value).__name__} is not supported")


def _battery(spec: MethodologySpec) -> tuple[BatteryTest, ...]:
    return next(t.battery for t in TOOLS if t.slug == spec.tool) or spec.battery


def _tool_name(tool: str) -> str:
    return next(t.display_name for t in TOOLS if t.slug == tool)


# ---------------------------------------------------------------------------
# Version identifier
# ---------------------------------------------------------------------------


@lru_cache(maxsize=1)
def _revisions() -> dict[str, dict[str, Any]]:
    data: dict[str, dict[str, Any]] = json.loads(_REVISIONS_PATH.read_text(encoding="utf-8"))
    return data


def defaults_digest(spec: MethodologySpec) -> str:
    """Eight hex digits over every default, every fixed rule and the battery. Labels are left out."""
    default = spec.config_cls()
    payload = {
        "settings": {s.field: _frozen_value(getattr(default, s.field)) for s in spec.settings},
        "fixed": {r.key: _frozen_value(r.read()) for r in spec.fixed_rules},
        "battery": sorted([t.key, t.tier, t.requires, t.when_unavailable] for t in _battery(spec)),
    }
    if spec.pinned is not None:
        payload["pinned"] = spec.pinned()
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()[:8]


def methodology_version(spec: MethodologySpec) -> str:
    return f"{spec.prefix}-r{_revisions()[spec.tool]['revision']}-{defaults_digest(spec)}"


def _canonical(node: Any) -> Any:
    """An AST as nested lists, without docstrings, positions or empty fields.

    Not ``ast.dump``: its text differs between Python versions.
    """
    if isinstance(node, ast.AST):
        out: list[Any] = [type(node).__name__]
        for name, value in ast.iter_fields(node):
            if name == "body" and isinstance(value, list) and value:
                first = value[0]
                if (
                    isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef))
                    and isinstance(first, ast.Expr)
                    and isinstance(first.value, ast.Constant)
                    and isinstance(first.value.value, str)
                ):
                    value = value[1:]
            if value is None or value == [] or name in ("kind", "type_comment"):
                continue
            if name == "is_lazy" and not value:
                # Python 3.15 marks every ordinary import is_lazy=0; older versions have no such
                # field. A real lazy import (is_lazy=1) still changes the digest.
                continue
            out.append([name, _canonical(value)])
        return out
    if isinstance(node, list):
        return [_canonical(v) for v in node]
    return repr(node)


def source_digest(source: str) -> str:
    """Digest of Python source that comments, docstrings and layout do not change."""
    return hashlib.sha256(json.dumps(_canonical(ast.parse(source))).encode()).hexdigest()


def logic_digest(spec: MethodologySpec) -> str:
    parts = [f"{path}:{source_digest((_BACKEND / path).read_text(encoding='utf-8'))}" for path in spec.logic_sources]
    return hashlib.sha256("\n".join(parts).encode()).hexdigest()[:16]


# ---------------------------------------------------------------------------
# Building the record
# ---------------------------------------------------------------------------


def _parameters(spec: MethodologySpec, config: Any) -> Iterable[MethodologyParameter]:
    default = spec.default_for(config) if spec.default_for is not None else spec.config_cls()
    version = methodology_version(spec)
    for s in spec.settings:
        value = _frozen_value(getattr(config, s.field))
        default_value = _frozen_value(getattr(default, s.field))
        changed = value != default_value
        if s.withheld_as:
            count = len(value) if isinstance(value, tuple) else 1
            size = len(default_value) if isinstance(default_value, tuple) else 1
            default_value = _withheld_text(size, s.withheld_as, version)
            value = f"{count} {s.withheld_as}; changed for this run and not listed" if changed else default_value
        yield MethodologyParameter(
            key=s.field,
            test_key=s.test_key,
            name=s.name,
            value=value,
            default=default_value,
            unit=s.unit,
            source="user_set" if changed else "default",
            adjustable=True,
        )
    for r in spec.fixed_rules:
        value = _frozen_value(r.shown(version) if r.shown else r.read())
        yield MethodologyParameter(
            key=r.key,
            test_key=r.test_key,
            name=r.name,
            value=value,
            default=value,
            unit=r.unit,
            source="default",
            adjustable=False,
        )


def _tests(spec: MethodologySpec, config: Any, test_results: Iterable[Any]) -> Iterable[MethodologyTest]:
    """Every test of the battery, in battery order.

    ``skipped``: switched off, or the population did not meet the test's precondition.
    ``unavailable``: the file did not supply a column (or second file) the test needs.
    """
    results = {r.test_key: r for r in test_results}
    for t in _battery(spec):
        result = results.get(t.key)
        switch = spec.enabled_by.get(t.key)
        switched_off = switch is not None and not getattr(config, switch)
        if switched_off and result is not None and not getattr(result, "skipped", False):
            yield MethodologyTest(t.key, t.name, "skipped", "Switched off by its setting.")
        elif result is None:
            yield MethodologyTest(
                t.key, t.name, "unavailable", f"Requires {t.requires or 'data the file did not have'}."
            )
        elif not getattr(result, "skipped", False):
            yield MethodologyTest(t.key, t.name, "ran")
        else:
            reason = str(getattr(result, "skip_reason", None) or result.description)
            status: TestStatus = "unavailable" if t.requires and not switched_off else "skipped"
            yield MethodologyTest(t.key, t.name, status, reason)


@dataclass(frozen=True)
class RanTest:
    """A step's outcome, for an engine whose steps have no result object of their own."""

    test_key: str
    skipped: bool = False
    skip_reason: str = ""


def ran(*test_keys: str) -> tuple[RanTest, ...]:
    return tuple(RanTest(key) for key in test_keys)


def record_for_rerun(sent: Optional[dict[str, Any]], rerun: Optional[MethodologyRecord]) -> Optional[dict[str, Any]]:
    """The record an export prints when it runs the engine again on the inputs it is sent.

    The page's analysis record is printed (its run time included) as long as the run made for the
    export applied exactly the same methodology. When a setting on the page or the application
    changed in between, the file's numbers come from the new run, so its own record is printed.
    """
    if rerun is None:
        return sent
    own = rerun.to_dict()

    def applied(record: dict[str, Any]) -> Any:
        return (
            record["tool"],
            record["methodology_version"],
            record["app_version"],
            [(p["key"], value_text(p["value"]), p["source"]) for p in record["parameters"]],
            [(t["key"], t["status"]) for t in record["tests"]],
        )

    return sent if sent and applied(sent) == applied(own) else own


def standard_from_registry(code: str) -> MethodologyStandard:
    s = standards_registry.get(code)
    name = f"{s.body} {s.code}" if s.body == "PCAOB" else s.code
    return MethodologyStandard(code=name, title=s.title, edition=s.edition, applicability=s.revision_note)


def build_methodology_record(
    spec: MethodologySpec, config: Any, test_results: Iterable[Any], *, run_at: Optional[datetime] = None
) -> MethodologyRecord:
    """The record of one run. ``config`` is the object the tests just read."""
    battery_order = {key: i for i, key in enumerate((*(t.key for t in _battery(spec)), *spec.groups, SCORING_KEY))}
    return MethodologyRecord(
        tool=spec.tool,
        tool_name=_tool_name(spec.tool),
        methodology_version=methodology_version(spec),
        app_version=__version__,
        run_at_utc=(run_at or datetime.now(UTC)).strftime("%Y-%m-%dT%H:%M:%SZ"),
        # Stable sort: battery order, then settings before fixed rules within a test.
        parameters=tuple(sorted(_parameters(spec, config), key=lambda p: battery_order[p.test_key])),
        tests=tuple(_tests(spec, config, test_results)),
        standards=tuple(standard_from_registry(code) for code in spec.standards),
    )


# ---------------------------------------------------------------------------
# Citations for memo text, from the registry
# ---------------------------------------------------------------------------


def standard_label(code: str) -> str:
    """How memo text names a standard: its edition when the registry gives one, else its code."""
    s = standard_from_registry(code)
    return s.edition or s.code


def standard_citation(code: str) -> str:
    """``PCAOB AS 2401: Consideration of Fraud in a Financial Statement Audit``."""
    return f"{standard_label(code)}: {standard_from_registry(code).title}"


def applicability_note(*codes: str) -> str:
    """The registry's applicability notes of the standards a memo names, each under its standard."""
    named = [(standard_label(c), standard_from_registry(c).applicability) for c in codes]
    return " ".join(f"{label}: {note}" for label, note in named if note)


# ---------------------------------------------------------------------------
# One text form for every output
# ---------------------------------------------------------------------------


def value_text(value: Any) -> str:
    """A parameter value as the CSV prints it: exact, without a thousands separator."""
    if isinstance(value, bool):
        return "On" if value else "Off"
    if isinstance(value, float):
        return str(int(value)) if value.is_integer() else repr(value)
    if isinstance(value, (list, tuple)):
        return "; ".join(value_text(v) for v in value) or "None"
    return str(value)


UNGROUPED_UNITS = frozenset({"year"})
# A number inside a worded rule, unless it is part of a decimal, date or code, or looks like a year.
_NUMBER_IN_WORDS = re.compile(r"(?<![\w.,/§-])(?!(?:19|20)\d\d(?!\d))(\d{4,})(?![\d/-])")


def grouped_value_text(parameter: dict[str, Any], field_name: str = "value") -> str:
    """The same value as a PDF or a worksheet label prints it: thousands separated, like the rest of the memo."""

    def text(value: Any) -> str:
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            return value_text(value)
        plain = value_text(value)
        whole, dot, rest = plain.partition(".")
        return plain if "e" in plain else f"{int(whole):,}{dot}{rest}" if whole not in ("-0",) else plain

    value = parameter[field_name]
    if parameter["unit"] in UNGROUPED_UNITS:
        return value_text(value)
    if isinstance(value, (list, tuple)):
        return "; ".join(text(v) for v in value) or "None"
    if isinstance(value, str) and not parameter["adjustable"] and not parameter["unit"]:
        return _NUMBER_IN_WORDS.sub(lambda m: f"{int(m[1]):,}", value)
    return text(value)


def set_by_text(parameter: dict[str, Any]) -> str:
    if not parameter["adjustable"]:
        return "Fixed rule"
    return "User-set" if parameter["source"] == "user_set" else "Default"


STATUS_TEXT = {"ran": "Ran", "skipped": "Skipped", "unavailable": "Unavailable"}


def group_name(record: dict[str, Any], test_key: str) -> str:
    if test_key == SCORING_KEY:
        return SCORING_NAME
    return next((str(t["name"]) for t in record["tests"] if t["key"] == test_key), test_key)
