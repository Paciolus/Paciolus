"""Sprint 1069 (pre-launch order 26, 16E): published retention, lockout and Free-plan numbers.

``guards/doc_consistency_guard._check_published_facts`` compares each published number
with the constant it comes from, read from its source file:

- analysis-summary retention ("365 days, then archived") ↔ config.DEFAULT_RETENTION_DAYS
- security events ("365 days") ↔ security_event_model.SECURITY_EVENT_RETENTION_DAYS
- the preview cache ("up to 10 minutes") ↔ shared/preflight_cache.TTL_SECONDS
- the currency rate table ("for 2 hours … deleted within 30 minutes") ↔
  TOOL_SESSION_TTLS["currency_rates"] and CLEANUP_TOOL_SESSION_INTERVAL_MINUTES
- backups ("30 daily and 3 monthly") ↔ scripts/pg_backup.py and the workflow defaults
- the lockout ("5 failed attempts … 15 minutes") ↔ security_middleware's defaults
- the Free plan ("10 uploads", "3 clients") ↔ plans.json
- deletion after termination and of an unverified account (30 days each) ↔ cleanup_scheduler
  (pre-launch order 42; the "within 90 days" backup figure is in
  ``test_sprint1087_approved_legal_figures.py``)

These tests run the check on the repository (it must pass), then on copies of the real
files with a wrong number planted, a fact removed, or a source changed (it must fail).
No Terms or Privacy assertion needed an xfail: both state their numbers correctly today.
"""

from __future__ import annotations

import json
import re
import shutil
import sys
from pathlib import Path

import pytest

from guards import doc_consistency_guard as g

REPO = Path(__file__).resolve().parents[2]

SOURCE_FILES = sorted({loc.rel for locs in g._FACT_SOURCES.values() for loc in locs} | {g.PLANS_JSON})


def _copy_project(tmp_path: Path) -> Path:
    for rel in [*SOURCE_FILES, *g.FACT_PAGES]:
        dest = tmp_path / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(REPO / rel, dest)
    return tmp_path


def _edit(root: Path, rel: str, transform) -> None:
    path = root / rel
    text = path.read_text(encoding="utf-8")
    new = transform(text)
    assert new != text, f"edit to {rel} changed nothing"
    path.write_text(new, encoding="utf-8")


def _first_match(fact: g._PublishedFact, text: str) -> re.Match[str]:
    for p in fact.patterns:
        m = re.search(p, text, re.IGNORECASE)
        if m:
            return m
    raise AssertionError(f"{fact.name}: no phrasing found")


def _fact_messages(violations: list[g.Violation], rel: str) -> list[str]:
    return [v.message for v in violations if v.rule == g.FACT_RULE and v.file == rel]


REQUIRED = [(fact, rel) for fact in g.PUBLISHED_FACTS for rel in fact.required]
REQUIRED_IDS = [f"{fact.name}@{rel.rsplit('/', 1)[-1]}" for fact, rel in REQUIRED]


def test_the_repository_passes():
    assert g._check_published_facts(REPO) == []


def test_every_source_is_read_from_the_code():
    import cleanup_scheduler
    import config
    import security_middleware
    from models import UserTier
    from security_event_model import SECURITY_EVENT_RETENTION_DAYS
    from shared import preflight_cache
    from shared.entitlements import get_entitlements
    from tool_session_model import TOOL_SESSION_TTLS

    values, violations = g._load_fact_values(REPO)
    assert violations == []
    free = get_entitlements(UserTier.FREE)
    assert values == {
        "retention_days": config.DEFAULT_RETENTION_DAYS,
        "security_event_days": SECURITY_EVENT_RETENTION_DAYS,
        "preview_minutes": preflight_cache.TTL_SECONDS // 60,
        "currency_hours": TOOL_SESSION_TTLS["currency_rates"] // 3600,
        "currency_sweep_minutes": config.CLEANUP_TOOL_SESSION_INTERVAL_MINUTES,
        "backup_daily": 30,
        "backup_monthly": 3,
        "lockout_attempts": security_middleware.MAX_FAILED_ATTEMPTS,
        "lockout_minutes": security_middleware.LOCKOUT_DURATION_MINUTES,
        "termination_days": cleanup_scheduler.ACCOUNT_DELETION_DEADLINE.days,
        "unverified_days": cleanup_scheduler.UNVERIFIED_DELETION_AFTER.days,
        "free_uploads": free.uploads_per_month,
        "free_clients": free.max_clients,
    }


def test_the_backup_defaults_match_the_script_module():
    import importlib.util

    spec = importlib.util.spec_from_file_location("pg_backup_for_test", REPO / "scripts/pg_backup.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module  # its dataclasses look the module up
    try:
        spec.loader.exec_module(module)
    finally:
        sys.modules.pop(spec.name, None)
    values, _ = g._load_fact_values(REPO)
    assert (values["backup_daily"], values["backup_monthly"]) == (
        module.DEFAULT_KEEP_DAILY,
        module.DEFAULT_KEEP_MONTHLY,
    )


@pytest.mark.parametrize(("fact", "rel"), REQUIRED, ids=REQUIRED_IDS)
def test_a_planted_wrong_number_fails(tmp_path, fact, rel):
    root = _copy_project(tmp_path)

    def plant(text: str) -> str:
        m = _first_match(fact, text)
        key = next(k for k, v in m.groupdict().items() if v is not None)
        start, end = m.span(key)
        return text[:start] + "997" + text[end:]

    _edit(root, rel, plant)
    messages = _fact_messages(g._check_published_facts(root), rel)
    assert any(fact.name in msg and "'997'" in msg for msg in messages), messages


@pytest.mark.parametrize(("fact", "rel"), REQUIRED, ids=REQUIRED_IDS)
def test_a_page_that_stops_stating_the_fact_fails(tmp_path, fact, rel):
    root = _copy_project(tmp_path)

    def remove_all(text: str) -> str:
        for p in fact.patterns:
            text = re.sub(p, "(removed)", text, flags=re.IGNORECASE)
        return text

    _edit(root, rel, remove_all)
    messages = _fact_messages(g._check_published_facts(root), rel)
    assert any(fact.name in msg and "no longer does" in msg for msg in messages), messages


def test_a_wrong_number_on_a_page_not_required_to_state_it_still_fails(tmp_path):
    root = _copy_project(tmp_path)
    _edit(root, g.SUBPROCESSOR_DOC, lambda t: t.replace("30 daily and 3 monthly", "30 daily and 12 monthly", 1))
    messages = _fact_messages(g._check_published_facts(root), g.SUBPROCESSOR_DOC)
    assert any("backup retention" in m and "'12'" in m for m in messages), messages


def test_the_retired_currency_phrasing_is_still_checked(tmp_path):
    root = _copy_project(tmp_path)
    _edit(
        root,
        g.CURRENCY_PANEL,
        lambda t: t.replace(
            "Rates can be used for 2 hours, then are deleted within 30 minutes.", "Rates are kept for up to 3 hours."
        ),
    )
    messages = _fact_messages(g._check_published_facts(root), g.CURRENCY_PANEL)
    assert any("'3'" in m for m in messages), messages


@pytest.mark.parametrize(
    ("rel", "old", "new", "fact"),
    [
        (
            "backend/config.py",
            "DEFAULT_RETENTION_DAYS = 365",
            "DEFAULT_RETENTION_DAYS = 180",
            "analysis-summary retention",
        ),
        (
            "backend/security_event_model.py",
            "SECURITY_EVENT_RETENTION_DAYS = 365",
            "SECURITY_EVENT_RETENTION_DAYS = 90",
            "security-event retention",
        ),
        ("backend/shared/preflight_cache.py", "TTL_SECONDS = 600", "TTL_SECONDS = 900", "preview lifetime"),
        (
            "backend/tool_session_model.py",
            '"currency_rates": 7200',
            '"currency_rates": 3600',
            "currency rate table lifetime",
        ),
        (
            "backend/config.py",
            '"CLEANUP_TOOL_SESSION_INTERVAL_MINUTES", 30)',
            '"CLEANUP_TOOL_SESSION_INTERVAL_MINUTES", 60)',
            "currency rate table lifetime",
        ),
        (
            "backend/security_middleware.py",
            '"LOCKOUT_DURATION_MINUTES", 15)',
            '"LOCKOUT_DURATION_MINUTES", 30)',
            "login lockout",
        ),
        (
            "backend/cleanup_scheduler.py",
            "ACCOUNT_DELETION_DEADLINE = timedelta(days=30)",
            "ACCOUNT_DELETION_DEADLINE = timedelta(days=60)",
            "deletion after termination",
        ),
        (
            "backend/cleanup_scheduler.py",
            "UNVERIFIED_DELETION_AFTER = timedelta(days=30)",
            "UNVERIFIED_DELETION_AFTER = timedelta(days=60)",
            "deletion of an unverified account",
        ),
    ],
)
def test_a_changed_source_fails_every_page_that_states_it(tmp_path, rel, old, new, fact):
    root = _copy_project(tmp_path)
    _edit(root, rel, lambda t: t.replace(old, new, 1))
    violations = g._check_published_facts(root)
    stating = next(f for f in g.PUBLISHED_FACTS if f.name == fact).required
    for page in stating:
        assert any(fact in m for m in _fact_messages(violations, page)), (page, violations)


def test_free_plan_numbers_follow_plans_json(tmp_path):
    root = _copy_project(tmp_path)
    plans = json.loads((root / g.PLANS_JSON).read_text(encoding="utf-8"))
    plans["tiers"]["free"]["entitlements"]["max_clients"] = 5
    (root / g.PLANS_JSON).write_text(json.dumps(plans), encoding="utf-8")
    violations = g._check_published_facts(root)
    for page in (g.TERMS_PAGE, g.PRICING_TS, g.USER_GUIDE, g.ACCESS_CONTROL_DOC):
        assert any("free_clients" in m for m in _fact_messages(violations, page)), page


def test_backup_sources_that_disagree_fail(tmp_path):
    root = _copy_project(tmp_path)
    _edit(
        root,
        ".github/workflows/backup-pg-dump.yml",
        lambda t: t.replace("inputs.keep_monthly || '3'", "inputs.keep_monthly || '2'"),
    )
    messages = [v.message for v in g._check_published_facts(root)]
    assert any("backup_monthly: the sources disagree" in m for m in messages), messages


def test_a_missing_source_or_page_fails(tmp_path):
    root = _copy_project(tmp_path)
    (root / "backend/shared/preflight_cache.py").unlink()
    (root / g.PRIVACY_PAGE).unlink()
    violations = g._check_published_facts(root)
    files = {v.file for v in violations if v.rule == g.FACT_RULE}
    assert "backend/shared/preflight_cache.py" in files
    assert g.PRIVACY_PAGE in files


def test_the_guard_entry_point_runs_the_check():
    import inspect

    assert "_check_published_facts(project_root)" in inspect.getsource(g.run_checks)
