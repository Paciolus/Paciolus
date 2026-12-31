"""AuditEngineBase adoption lint script tests.

Covers the AST detection (subclass + alias forms), the testing-engine filter
(includes the right files, excludes the right ones), and the CLI flow
(warning-only by default, --strict flips exit code).
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "scripts"))

from lint_engine_base_adoption import (  # noqa: E402  (path manipulation above)
    BORDERLINE_ENGINES,
    NON_TESTING_ENGINES,
    _is_testing_engine,
    _subclasses_audit_engine_base,
    find_off_pattern_engines,
    main,
)

# ---------------------------------------------------------------------------
# AST subclass detection
# ---------------------------------------------------------------------------


class TestSubclassDetection:
    def test_direct_subclass_detected(self):
        source = "from engine_framework import AuditEngineBase\nclass MyEngine(AuditEngineBase):\n    pass\n"
        assert _subclasses_audit_engine_base(source) is True

    def test_aliased_subclass_detected(self):
        source = "import engine_framework\nclass MyEngine(engine_framework.AuditEngineBase):\n    pass\n"
        assert _subclasses_audit_engine_base(source) is True

    def test_no_subclass_returns_false(self):
        source = "def run_my_tool(rows):\n    return []\n"
        assert _subclasses_audit_engine_base(source) is False

    def test_subclass_of_unrelated_base_returns_false(self):
        source = "class MyEngine(SomethingElse):\n    pass\n"
        assert _subclasses_audit_engine_base(source) is False

    def test_syntax_error_returns_false(self):
        # Malformed Python — should not raise; return False so the file
        # surfaces as off-pattern (which it is).
        source = "this is not valid python {{{ "
        assert _subclasses_audit_engine_base(source) is False


# ---------------------------------------------------------------------------
# Testing-engine filter
# ---------------------------------------------------------------------------


class TestTestingEngineFilter:
    def test_testing_engine_suffix_always_included(self):
        # Any *_testing_engine.py file is in scope, regardless of NON_TESTING_ENGINES.
        for name in ("revenue_testing_engine.py", "ap_testing_engine.py", "fake_testing_engine.py"):
            assert _is_testing_engine(Path(name)) is True

    def test_engine_suffix_excluded_when_in_blocklist(self):
        for name in NON_TESTING_ENGINES:
            assert _is_testing_engine(Path(name)) is False

    def test_engine_suffix_included_when_not_blocklisted(self):
        # ``revenue_engine.py`` (hypothetical, not the testing variant) — not in
        # NON_TESTING_ENGINES, so should be included.
        assert _is_testing_engine(Path("revenue_engine.py")) is True

    def test_non_engine_files_excluded(self):
        for name in ("models.py", "main.py", "engine_framework.py"):
            assert _is_testing_engine(Path(name)) is False


# ---------------------------------------------------------------------------
# Repo state — known migrated engines should NOT appear in findings
# ---------------------------------------------------------------------------


class TestKnownMigrated:
    """Engines that already subclass AuditEngineBase MUST NOT appear in findings.

    JE / AP / Payroll, Inventory, Fixed Assets, Revenue.

    A regression here means either the AST detection broke or the subclass
    declaration was inadvertently removed from one of the migrated engines.
    """

    def test_known_migrated_engines_not_in_findings(self):
        findings = find_off_pattern_engines()
        finding_names = {p.name for p in findings}
        for migrated in (
            "je_testing_engine.py",
            "ap_testing_engine.py",
            "payroll_testing_engine.py",
            "inventory_testing_engine.py",
            "fixed_asset_testing_engine.py",
            "revenue_testing_engine.py",
        ):
            assert migrated not in finding_names, (
                f"{migrated} appeared in off-pattern findings but should be on-pattern"
            )


# ---------------------------------------------------------------------------
# Blocklist & borderline classification
# ---------------------------------------------------------------------------


class TestNonTestingEngineTriage:
    """The lint-flagged engines fall into migration targets, blocklist entries (calculators / aggregators /
    indicators that don't fit the testing-tool pipeline), and borderline cases that need design decisions
    before migration. These tests pin the classification so a future "rip out the blocklist to clean up the
    lint output" PR has to explain why it's removing a per-engine triage decision."""

    def test_non_testing_engines_are_blocklisted(self):
        # Each of these has a rationale (descriptive stats /
        # calculator / indicator-only). Removing one without re-classifying
        # the engine should fail this test as a forcing function.
        for name in (
            "accrual_completeness_engine.py",
            "cash_flow_projector_engine.py",
            "expense_category_engine.py",
            "lease_accounting_engine.py",
            "lease_diagnostic_engine.py",
            "loan_amortization_engine.py",
            "population_profile_engine.py",
        ):
            assert name in NON_TESTING_ENGINES, f"{name} should be in NON_TESTING_ENGINES (Sprint 727 triage)"

    def test_migration_targets_still_in_findings(self):
        # The A-classified engines are the migration backlog. Each remaining one MUST appear in findings —
        # disappearing without a corresponding migration commit means the lint regressed or someone added it
        # to the blocklist without rationale.
        #
        # inventory_testing_engine, fixed_asset_testing_engine and revenue_testing_engine are on-pattern and
        # asserted in TestKnownMigrated above. AR aging stays a target: it takes two files (TB + optional
        # sub-ledger), which the single-input run_pipeline does not model.
        findings = find_off_pattern_engines()
        finding_names = {p.name for p in findings}
        for migration_target in (
            "ar_aging_engine.py",
            "sod_engine.py",
        ):
            assert migration_target in finding_names, (
                f"{migration_target} (Sprint 727 migration target) should be in findings"
            )

    def test_borderline_engines_in_findings_not_blocklist(self):
        # Borderline engines (ratio, sampling, three_way_match, w2_recon) are
        # surfaced as findings (so they can't be silently forgotten) but NOT
        # in the blocklist (the per-engine decision hasn't been made yet).
        findings = find_off_pattern_engines()
        finding_names = {p.name for p in findings}
        for borderline in BORDERLINE_ENGINES:
            assert borderline in finding_names, (
                f"{borderline} (borderline) should be in findings until per-engine decision lands"
            )
            assert borderline not in NON_TESTING_ENGINES, (
                f"{borderline} (borderline) should NOT be in blocklist; classify per engine first"
            )

    def test_post_triage_finding_count(self):
        # A migration that lands one engine should lower the count; if a future PR adds another off-pattern
        # engine without thinking, this test makes the count visible.
        findings = find_off_pattern_engines()
        # Allow some flex for new engines — the assertion is a reasonable upper bound, not an exact count.
        assert 5 <= len(findings) <= 12, (
            f"Off-pattern engine count {len(findings)} outside expected post-Sprint-727 range. "
            "Either a migration landed (count down), a new engine was added (count up), "
            "or the lint script regressed."
        )


# ---------------------------------------------------------------------------
# CLI exit codes
# ---------------------------------------------------------------------------


class TestCli:
    def test_default_exits_zero_with_findings(self, capsys: pytest.CaptureFixture):
        # Phase 1 contract: warning-only. Exit 0 even when findings exist.
        rc = main([])
        assert rc == 0
        # If findings exist, the output should mention Phase 1 + ADR pointer.
        captured = capsys.readouterr()
        # At least one of: "all testing engines on-pattern" (no findings)
        # or "Phase 1" (findings present with advisory note).
        assert ("on-pattern" in captured.out) or ("Phase 1" in captured.out)

    def test_strict_exits_nonzero_on_findings(self):
        # --strict flips the exit code so the gate can be validated before it is promoted. While there are
        # findings, --strict exits 1.
        rc = main(["--strict"])
        # If the findings list is empty, this is 0 — that's the success state. Either way, the rc matches
        # strict expectation.
        findings = find_off_pattern_engines()
        if findings:
            assert rc == 1
        else:
            assert rc == 0


# ---------------------------------------------------------------------------
# The enumeration premise both engine linters rest on
# ---------------------------------------------------------------------------
#
# `lint_engine_base_adoption.py` and `lint_domain_relocation.py` both enumerate their targets as
# `BACKEND_ROOT.glob("*_engine.py")`. Under ADR-018 the real implementations live at
# `services/audit/<tool>/analysis.py`, and the linters find them only because every relocated engine leaves
# a root-level shim behind, which the adoption lint follows.
#
# An engine created directly at `services/audit/<tool>/analysis.py` with no root shim would be scanned by
# neither linter, and both would report success: a gate whose *file list* silently stops covering the thing
# it is named after.


def _relocated_engine_modules(backend_root):
    """Every per-tool engine module under services/audit, with its expected shim.

    Yields `(module_path, expected_shim_name)`.

    The shim name comes from the **module stem**, except for the conventional
    `analysis.py`, which takes its directory's name:

        services/audit/ap_testing/analysis.py  ->  ap_testing_engine.py
        services/audit/flux/recon.py           ->  recon_engine.py

    Top-level modules directly under `services/audit/` (`contracts.py`,
    `file_tool_scaffold.py`, `flux_service.py`) are shared infrastructure rather
    than per-tool engines and are deliberately excluded.
    """
    audit_dir = backend_root / "services" / "audit"
    for tool_dir in sorted(audit_dir.iterdir()):
        if not tool_dir.is_dir() or tool_dir.name == "__pycache__":
            continue
        for module in sorted(tool_dir.glob("*.py")):
            if module.name == "__init__.py":
                continue
            stem = tool_dir.name if module.stem == "analysis" else module.stem
            yield module, f"{stem}_engine.py"


def test_every_relocated_engine_has_a_root_shim():
    """Each relocated engine module must have its root-level shim.

    The shim is what makes the relocated implementation visible to
    `BACKEND_ROOT.glob("*_engine.py")`. Without it the engine is unlinted and
    the linters say nothing, because there is nothing for them to enumerate.

    Filtering for `analysis.py` only would exclude `services/audit/flux/recon.py`, the one relocated module
    that does not follow the naming convention. Deleting `recon_engine.py` would then leave this test green
    while `lint_domain_relocation.py` lost the ability to enumerate that engine.

    So enumeration is by directory, not by filename.
    """
    backend_root = Path(__file__).resolve().parent.parent
    assert (backend_root / "services" / "audit").is_dir(), "services/audit is missing — the relocation target moved"

    modules = list(_relocated_engine_modules(backend_root))

    # A glob that matches nothing covers nothing — assert the scan found work.
    assert modules, "no per-tool engine modules found; this check now covers nothing"

    unshimmed = [
        f"{module.relative_to(backend_root).as_posix()} (expected {shim})"
        for module, shim in modules
        if not (backend_root / shim).is_file()
    ]

    assert unshimmed == [], (
        "These relocated engines have no root-level shim, so "
        "lint_engine_base_adoption.py and lint_domain_relocation.py — which both "
        "enumerate BACKEND_ROOT.glob('*_engine.py') — cannot see them and will "
        f"report success while scanning nothing: {unshimmed}. Add the shim "
        "re-exporting from the relocated module, or teach both linters to "
        "enumerate services/audit directly."
    )


def test_shim_check_covers_the_adr_018_pilot():
    """Pins the specific case the first draft missed.

    `flux/recon.py` is the only relocated module not named `analysis.py`. If the
    enumeration ever narrows back to a filename filter, the pilot drops out
    silently and the test above keeps passing — so assert it is in scope by name
    rather than trusting the glob to keep including it.
    """
    backend_root = Path(__file__).resolve().parent.parent
    covered = {
        module.relative_to(backend_root).as_posix(): shim for module, shim in _relocated_engine_modules(backend_root)
    }
    assert covered.get("services/audit/flux/recon.py") == "recon_engine.py", (
        "the ADR-018 pilot relocation (services/audit/flux/recon.py -> "
        f"recon_engine.py) is not covered by the shim check. Covered: {sorted(covered)}"
    )
    # And the conventional case still resolves to the directory name.
    assert covered.get("services/audit/flux/analysis.py") == "flux_engine.py"
