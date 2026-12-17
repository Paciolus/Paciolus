"""Sprint 975 — the source currency register (backend/source_currency.py).

The structural tests always fail on a bad entry. ``test_no_source_is_overdue``
reads the real date: it warns on due entries until ``FAIL_FROM`` and fails
from it (runbook: docs/runbooks/figure-currency.md).
"""

from __future__ import annotations

import warnings
from datetime import date
from pathlib import Path

import pytest

import source_currency as sc
from tools_registry import TOOLS

REPO = Path(__file__).resolve().parents[2]
TOOL_SLUGS = {t.slug for t in TOOLS}


def test_keys_are_unique():
    keys = [e.key for e in sc.SOURCES]
    assert len(keys) == len(set(keys))


@pytest.mark.parametrize("entry", sc.SOURCES, ids=lambda e: e.key)
def test_entry_is_complete(entry):
    for field in ("title", "publisher", "edition", "applies", "how_checked"):
        assert getattr(entry, field).strip(), f"{entry.key}: {field} is empty"
    assert entry.used_by, f"{entry.key}: used_by is empty"
    assert entry.review_every_days > 0


@pytest.mark.parametrize("entry", sc.SOURCES, ids=lambda e: e.key)
def test_used_by_names_real_pages(entry):
    unknown = set(entry.used_by) - TOOL_SLUGS - sc.EXTRA_PAGES
    assert not unknown, f"{entry.key}: unknown tool or page {sorted(unknown)}"


@pytest.mark.parametrize("entry", sc.SOURCES, ids=lambda e: e.key)
def test_where_paths_exist(entry):
    missing = [p for p in entry.where if not (REPO / p).exists()]
    assert not missing, f"{entry.key}: {missing} not found — update `where` when figures move"


@pytest.mark.parametrize("entry", sc.SOURCES, ids=lambda e: e.key)
def test_checked_on_is_not_in_the_future(entry):
    assert entry.checked_on is None or entry.checked_on <= date.today()


class TestStatus:
    def _entry(self, **kw):
        base = dict(
            key="k",
            title="t",
            publisher="p",
            edition="e",
            applies="a",
            used_by=("trial_balance",),
            where=(),
            checked_on=date(2026, 1, 1),
            review_every_days=100,
            how_checked="h",
        )
        base.update(kw)
        return sc.SourceEntry(**base)

    def test_never_checked(self):
        assert sc.status(self._entry(checked_on=None), date(2026, 1, 2)) == "never_checked"

    def test_current_inside_the_cadence(self):
        assert sc.status(self._entry(), date(2026, 4, 1)) == "current"

    def test_due_after_the_cadence(self):
        assert sc.status(self._entry(), date(2026, 4, 12)) == "due"

    def test_new_edition_expected_overrides_cadence(self):
        e = self._entry(next_edition_expected=date(2026, 2, 1))
        assert sc.status(e, date(2026, 2, 1)) == "new_edition_expected"
        assert sc.status(e, date(2026, 1, 31)) == "current"

    def test_checked_after_the_expected_edition_is_current(self):
        e = self._entry(checked_on=date(2026, 3, 1), next_edition_expected=date(2026, 2, 1))
        assert sc.status(e, date(2026, 3, 2)) == "current"


def test_tax_tables_entry_follows_the_tables():
    from tax_tables import TABLES

    read = [t.sources_read_on for t in TABLES.values() if t.sources_read_on]
    assert sc.by_key()["irs_ssa_tax_figures"].checked_on == min(read)


def test_benchmark_compiled_date_matches_the_engine():
    """The register's edition names the compiled date the engine reports (checked_on is the review date)."""
    import benchmark_engine

    entry = sc.by_key()["paciolus_benchmarks"]
    assert benchmark_engine.BENCHMARKS_COMPILED_ON.isoformat() in entry.edition


def test_no_source_is_overdue():
    """Reads the real date. Warns until FAIL_FROM, fails from it."""
    today = date.today()
    due = sc.due_entries(today)
    if not due:
        return
    lines = "; ".join(f"{e.key} ({s})" for e, s in due)
    message = (
        f"{len(due)} outside source(s) need a check: {lines}. "
        "Check each against its publisher and update backend/source_currency.py (docs/runbooks/figure-currency.md)."
    )
    if today >= sc.FAIL_FROM:
        pytest.fail(message)
    warnings.warn(message, stacklevel=1)
