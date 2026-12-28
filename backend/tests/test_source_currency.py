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


# ---------------------------------------------------------------------------
# Step 3: the "Sources and dates" line and the change log (CEO-approved 2026-12-17)
# ---------------------------------------------------------------------------


def test_line_matches_the_approved_pattern():
    entries = sc.line_sources("book_to_tax")
    assert [e.key for e in entries] == ["us_corporate_tax_rate", "schedule_m3_threshold"]
    checked = entries[0].checked_on.isoformat()
    assert sc.sources_line("book_to_tax") == (
        "Sources and dates: 21% federal rate (IRC §11(b)) and the $10 million Schedule M-3 threshold "
        f"(instructions Rev. 06/2025), checked {checked}. Figures and standards can change; each one is listed on Sources."
    )


def test_benchmark_line_carries_its_compiled_date_and_no_checked_date():
    import benchmark_engine

    line = sc.sources_line("trial_balance")
    assert f"compiled {benchmark_engine.BENCHMARKS_COMPILED_ON.isoformat()}" in line
    assert "Paciolus values, not a published study" in line
    # The Nigrini bands (population profile) come first, with their own checked date.
    assert "checked" not in line.split("industry reference values")[1]


def test_conventions_line_for_tools_without_outside_figures():
    assert sc.sources_line("loan_amortization") == sc.CONVENTIONS_LINE
    assert sc.sources_line(None) == sc.CONVENTIONS_LINE
    assert sc.sources_line(None, memo=True) == sc.MEMO_CONVENTIONS_LINE
    assert "paciolus.com/sources" in sc.sources_line("ap_testing", memo=True)


def test_standards_and_tax_figures_stay_out_of_the_line():
    for key in ("pcaob_auditing_standards", "iaasb_isas", "aicpa_au_c", "fasb_iasb_frameworks", "coso_soc"):
        assert sc.by_key()[key].line_label is None, key
    # W-2 and 1099 keep their own tax-figure banner and Sources panel.
    assert sc.by_key()["irs_ssa_tax_figures"].line_label is None


def test_unchecked_source_says_so():
    from dataclasses import replace

    entry = replace(sc.by_key()["iso_4217"], checked_on=None, used_by=("zz_tool",))
    original = sc.SOURCES
    try:
        sc.SOURCES = (*original, entry)  # type: ignore[misc]
        assert sc.sources_body("zz_tool") == "ISO 4217 currency codes, not yet checked"
    finally:
        sc.SOURCES = original  # type: ignore[misc]


def test_change_log_is_newest_first_and_dated():
    days = [e.on for e in sc.CHANGE_LOG]
    assert days == sorted(days, reverse=True)
    assert all(e.text.strip().endswith(".") for e in sc.CHANGE_LOG)


def test_generated_frontend_module_is_current():
    """frontend/src/content/source-dates.generated.ts must match the register."""
    import importlib.util

    spec = importlib.util.spec_from_file_location("gen_source_dates", REPO / "scripts" / "generate_source_dates.py")
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    assert mod.main(["--check"]) == 0, "run: python scripts/generate_source_dates.py"


def test_every_tool_page_shows_the_line():
    """Each tool page's DisclaimerBox names its tool, except W-2 and 1099 (own banner and Sources panel)."""
    app = REPO / "frontend" / "src" / "app"
    exempt = {"w2-reconciliation", "form-1099"}
    missing = []
    for page in app.rglob("page.tsx"):
        text = page.read_text(encoding="utf-8")
        if "<DisclaimerBox" not in text or page.parent.name in exempt:
            continue
        if "<DisclaimerBox sourcesFor=" not in text:
            missing.append(str(page.relative_to(app)))
    assert not missing, f"DisclaimerBox without sourcesFor: {missing}"


def test_every_memo_names_its_sources_tool():
    """build_disclaimer's sources_tool is keyword-only and required, so every caller states it."""
    import inspect

    from shared.memo_base import build_disclaimer

    param = inspect.signature(build_disclaimer).parameters["sources_tool"]
    assert param.kind is inspect.Parameter.KEYWORD_ONLY
    assert param.default is inspect.Parameter.empty
