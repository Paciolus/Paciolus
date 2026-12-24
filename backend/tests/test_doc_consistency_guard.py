"""Sprint 644 — tests for guards.doc_consistency_guard.

Covers each parser and checker plus the run_checks + formatting entry points.
Most tests use temporary backend/ and docs/ trees. The plan-fact tests (pre-launch
order 29, 29A) also run the guard against the real repository and against copies
of the real published files with a wrong price or share lifetime planted, so the
guard cannot pass merely because a source moved.
"""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path

import pytest

from guards.doc_consistency_guard import (
    CODE_SURFACE_CHECKS,
    CUSTOMER_COPY_GLOBS,
    GUIDE_TOOL_HEADINGS,
    PLANS_GENERATED_TS,
    PLANS_JSON,
    PRICING_TS,
    TERMS_PAGE,
    USER_GUIDE,
    Violation,
    _check_api_description,
    _check_code_surfaces,
    _check_customer_copy,
    _check_jwt_expiry_in_doc,
    _check_plan_facts,
    _check_tier_names_in_doc,
    _check_tool_count_in_doc,
    _check_tool_test_counts_in_guide,
    _claimed_count,
    _load_plan_facts,
    _parse_jwt_default,
    _parse_marketing_tool_count,
    _parse_tool_test_counts,
    _parse_user_tier_enum,
    format_github_annotations,
    format_summary,
    run_checks,
)

# ---------------------------------------------------------------------------
# Fixture: synthetic backend + docs tree
# ---------------------------------------------------------------------------


def _make_backend_tree(
    root: Path,
    *,
    tiers: list[str] = ("free", "solo", "professional", "enterprise"),
    jwt_minutes: int = 30,
) -> Path:
    backend = root / "backend"
    backend.mkdir()
    (backend / "guards").mkdir()
    (backend / "shared").mkdir()

    tier_lines = "\n".join(f'    {t.upper()} = "{t}"' for t in tiers)
    (backend / "models.py").write_text(
        f"class UserTier(Enum):\n{tier_lines}\n\n\nclass Unrelated:\n    pass\n",
        encoding="utf-8",
    )
    (backend / "config.py").write_text(
        f'JWT_EXPIRATION_MINUTES = _load_optional("JWT_EXPIRATION_MINUTES", "{jwt_minutes}")\n',
        encoding="utf-8",
    )
    return backend


# A small plan file in the plans.json shape, and published surfaces that agree with it.
_PLANS = {
    "tiers": {
        "free": {"price_cents": {"monthly": 0, "annual": 0}, "entitlements": {"share_ttl_hours": 0}},
        "solo": {"price_cents": {"monthly": 10000, "annual": 100000}, "entitlements": {"share_ttl_hours": 0}},
        "professional": {"price_cents": {"monthly": 50000, "annual": 500000}, "entitlements": {"share_ttl_hours": 24}},
    },
    "seat_price_cents": {"professional": {"monthly": 6500, "annual": 65000}},
}

_TERMS_PAGE_TEXT = """<li><span>Reports you choose to share by link, stored for up to 24 hours and then deleted</span></li>
<h3>8.1 Subscription Tiers</h3>
<table><tbody>
            <tr>
              <td className="ps-legal-k">Free</td>
              <td className="ps-legal-num">$0</td>
              <td>Basic</td>
            </tr>
            <tr>
              <td className="ps-legal-k">Solo</td>
              <td className="ps-legal-num">$100/mo or $1,000/yr</td>
              <td>All tools</td>
            </tr>
            <tr>
              <td className="ps-legal-k">Professional</td>
              <td className="ps-legal-num">$500/mo or $5,000/yr</td>
              <td>Seats</td>
            </tr>
</tbody></table>
"""

_GUIDE_TEXT = """## 21. Billing & Plans

| Feature | Free | Solo | Professional |
|---------|------|------|-------------|
| **Price (monthly)** | $0 | $100/mo | $500/mo |
| **Price (annual)** | $0 | $1,000/yr | $5,000/yr |

- **Professional:** 7 seats included; additional seats $65/month ($650/year) each

- **Shared report links are temporary.** The link stops working after 24 hours on Professional.
"""

_PRICING_TS_TEXT = "answer: 'A report you share by link is deleted after 24 hours.',\n"


def _write_plan_surfaces(
    root: Path,
    *,
    plans: dict | None = None,
    terms: str = _TERMS_PAGE_TEXT,
    guide: str = _GUIDE_TEXT,
    generated_plans: dict | None = None,
    pricing: str = _PRICING_TS_TEXT,
) -> None:
    plans = _PLANS if plans is None else plans
    files = {
        PLANS_JSON: json.dumps(plans),
        TERMS_PAGE: terms,
        USER_GUIDE: guide,
        PLANS_GENERATED_TS: "export const PLANS: PlanFile = " + json.dumps(generated_plans or plans, indent=2) + "\n",
        PRICING_TS: pricing,
    }
    for rel, text in files.items():
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")


def _make_docs(root: Path, *, security_text: str, terms_text: str) -> None:
    docs_dir = root / "docs" / "04-compliance"
    docs_dir.mkdir(parents=True)
    (docs_dir / "SECURITY_POLICY.md").write_text(security_text, encoding="utf-8")
    (docs_dir / "TERMS_OF_SERVICE.md").write_text(terms_text, encoding="utf-8")


# ---------------------------------------------------------------------------
# Parser tests
# ---------------------------------------------------------------------------


def test_parse_user_tier_enum_extracts_all_tiers(tmp_path):
    backend = _make_backend_tree(tmp_path)
    assert _parse_user_tier_enum(backend) == {"free", "solo", "professional", "enterprise"}


def test_parse_jwt_default_returns_int(tmp_path):
    backend = _make_backend_tree(tmp_path, jwt_minutes=45)
    assert _parse_jwt_default(backend) == 45


def test_parse_jwt_default_none_when_missing(tmp_path):
    backend = _make_backend_tree(tmp_path)
    (backend / "config.py").write_text("# no JWT setting here\n", encoding="utf-8")
    assert _parse_jwt_default(backend) is None


# ---------------------------------------------------------------------------
# Checker tests
# ---------------------------------------------------------------------------


def test_tier_name_check_flags_unknown_tier(tmp_path):
    code_tiers = {"free", "solo", "professional", "enterprise"}
    doc_path = tmp_path / "policy.md"
    doc_path.write_text(
        "| **Team** | $30/month |\n| **Solo** | $10/month |\n",
        encoding="utf-8",
    )
    violations = _check_tier_names_in_doc(code_tiers, doc_path, "policy.md")
    assert len(violations) == 1
    assert violations[0].rule == "tier_name_consistency"
    assert "Team" in violations[0].message


def test_tier_name_check_ignores_known_non_tiers(tmp_path):
    code_tiers = {"free", "solo"}
    doc_path = tmp_path / "policy.md"
    doc_path.write_text(
        "| **Monthly** | rate |\n| **Annual** | rate |\n| **Note** | see below |\n",
        encoding="utf-8",
    )
    assert _check_tier_names_in_doc(code_tiers, doc_path, "policy.md") == []


def test_tier_name_check_ignores_non_table_lines(tmp_path):
    code_tiers = {"free"}
    doc_path = tmp_path / "policy.md"
    doc_path.write_text(
        "Our **Team** plan is the best\nbut only table rows are checked.\n",
        encoding="utf-8",
    )
    assert _check_tier_names_in_doc(code_tiers, doc_path, "policy.md") == []


def test_jwt_expiry_check_flags_mismatch(tmp_path):
    doc_path = tmp_path / "sec.md"
    doc_path.write_text(
        "Access tokens use a 45-minute expiration for safety.\n",
        encoding="utf-8",
    )
    violations = _check_jwt_expiry_in_doc(30, doc_path, "sec.md")
    assert len(violations) == 1
    assert violations[0].rule == "jwt_expiry_consistency"


def test_jwt_expiry_check_matches_default(tmp_path):
    doc_path = tmp_path / "sec.md"
    doc_path.write_text("JWT expiration: 30 minutes.\n", encoding="utf-8")
    assert _check_jwt_expiry_in_doc(30, doc_path, "sec.md") == []


def test_jwt_expiry_check_ignores_non_auth_minutes(tmp_path):
    doc_path = tmp_path / "sec.md"
    doc_path.write_text("Backups run every 15 minutes.\n", encoding="utf-8")
    assert _check_jwt_expiry_in_doc(30, doc_path, "sec.md") == []


# ---------------------------------------------------------------------------
# run_checks integration + formatter tests
# ---------------------------------------------------------------------------


def test_run_checks_clean_tree_returns_no_violations(tmp_path, monkeypatch):
    # The published retention/lockout/Free-plan check (16E) reads real pages and
    # sources; it has its own tests in test_sprint1069_published_fact_guard.py.
    import guards.doc_consistency_guard as guard

    monkeypatch.setattr(guard, "_check_published_facts", lambda project_root: [])
    backend = _make_backend_tree(tmp_path)
    _make_docs(
        tmp_path,
        security_text=("| **Solo** | rate |\n| **Professional** | rate |\nAccess tokens use a 30-minute expiration.\n"),
        terms_text="See the Terms page.\n",
    )
    _write_plan_surfaces(tmp_path)
    assert run_checks(backend) == []


def test_run_checks_dirty_tree_collects_all_rules(tmp_path):
    backend = _make_backend_tree(tmp_path, jwt_minutes=30)
    _make_docs(
        tmp_path,
        security_text=("| **Team** | unknown tier |\nAccess tokens use a 45-minute expiration.\n"),
        terms_text="See the Terms page.\n",
    )
    _write_plan_surfaces(
        tmp_path, terms=_TERMS_PAGE_TEXT.replace("$100/mo", "$200/mo").replace("up to 24 hours", "up to 72 hours")
    )
    violations = run_checks(backend)
    rules = {v.rule for v in violations}
    assert "tier_name_consistency" in rules
    assert "jwt_expiry_consistency" in rules
    assert "pricing_consistency" in rules
    assert "share_ttl_consistency" in rules


def test_run_checks_missing_sources_fail_instead_of_passing(tmp_path):
    """29A: a tree with no plan file must not pass. It did, because nothing was read."""
    backend = _make_backend_tree(tmp_path)
    violations = run_checks(backend)
    assert [(v.rule, v.file) for v in violations if v.rule != "published_fact_consistency"] == [
        ("plan_source", PLANS_JSON)
    ]
    # 16E: the published-facts check fails on the missing pages and sources too.
    assert {v.file for v in violations if v.rule == "published_fact_consistency"} >= {
        PLANS_JSON,
        "frontend/src/app/(marketing)/privacy/page.tsx",
        "backend/shared/preflight_cache.py",
    }


def test_format_summary_no_violations():
    assert "ALL CHECKS PASSED" in format_summary([])


def test_format_summary_lists_each_violation():
    violations = [
        Violation(rule="r1", file="a.md", line=1, message="msg"),
        Violation(rule="r2", file="b.md", line=2, message="other"),
    ]
    out = format_summary(violations)
    assert "2 violation" in out
    assert "r1" in out and "r2" in out


def test_format_github_annotations_emits_error_lines():
    violations = [Violation(rule="r", file="f.md", line=7, message="m")]
    out = format_github_annotations(violations)
    assert out == "::error file=f.md,line=7::[r] m"


# ---------------------------------------------------------------------------
# Tool count consistency (Sprint 784)
# ---------------------------------------------------------------------------

_REGISTRY_STUB = """
Tool(slug="a", is_marketing_audit_tool=True),
Tool(slug="b", is_marketing_audit_tool=True),
Tool(slug="c", is_marketing_audit_tool=False),
"""


def test_parse_marketing_tool_count_counts_only_flagged(tmp_path):
    (tmp_path / "tools_registry.py").write_text(_REGISTRY_STUB, encoding="utf-8")
    assert _parse_marketing_tool_count(tmp_path) == 2


def test_parse_marketing_tool_count_none_when_registry_missing(tmp_path):
    assert _parse_marketing_tool_count(tmp_path) is None


def test_parse_marketing_tool_count_matches_real_registry():
    """The parser must agree with the registry's own computed constant."""
    import tools_registry

    backend_root = Path(tools_registry.__file__).resolve().parent
    assert _parse_marketing_tool_count(backend_root) == tools_registry.MARKETING_AUDIT_TOOL_COUNT


def test_tool_count_check_flags_compound_adjective(tmp_path):
    doc = tmp_path / "README.md"
    doc.write_text("**12-Tool Audit Intelligence Suite**\n", encoding="utf-8")
    violations = _check_tool_count_in_doc(18, doc, "README.md")
    assert len(violations) == 1
    assert violations[0].rule == "tool_count_consistency"
    assert "18" in violations[0].message


def test_tool_count_check_flags_qualified_plural(tmp_path):
    doc = tmp_path / "GUIDE.md"
    doc.write_text("Twelve specialized tools. Ten file formats.\n", encoding="utf-8")
    assert len(_check_tool_count_in_doc(18, doc, "GUIDE.md")) == 1


def test_tool_count_check_flags_all_n_tools(tmp_path):
    doc = tmp_path / "POLICY.md"
    doc.write_text("| Solo | All 12 tools |\n", encoding="utf-8")
    assert len(_check_tool_count_in_doc(18, doc, "POLICY.md")) == 1


def test_tool_count_check_passes_when_correct(tmp_path):
    doc = tmp_path / "README.md"
    doc.write_text(
        "An 18-tool suite. All 18 tools included. Eighteen specialized tools.\n",
        encoding="utf-8",
    )
    assert _check_tool_count_in_doc(18, doc, "README.md") == []


def test_tool_count_check_ignores_markdown_anchors(tmp_path):
    """Heading anchors repeat the heading text, so a TOC looks like '5-tool'.

    This was 9 of the 13 false positives in the check's first draft.
    """
    doc = tmp_path / "GUIDE.md"
    doc.write_text(
        "5. [Tool 3: Journal Entry Testing](#5-tool-3-journal-entry-testing)\n"
        "12. [Tool 10: Fixed Asset Testing](#12-tool-10-fixed-asset-testing)\n",
        encoding="utf-8",
    )
    assert _check_tool_count_in_doc(18, doc, "GUIDE.md") == []


def test_tool_count_check_ignores_bare_subset_counts(tmp_path):
    """'six tools are shown inline' is a true statement about the nav bar."""
    doc = tmp_path / "GUIDE.md"
    doc.write_text("Six tools are shown inline; the rest sit under More.\n", encoding="utf-8")
    assert _check_tool_count_in_doc(18, doc, "GUIDE.md") == []


def test_tool_count_check_ignores_version_history_rows(tmp_path):
    doc = tmp_path / "ARCH.md"
    doc.write_text(
        "| 3.0 | 2026-02-16 | CTO | Updated for Phase XXXIV (11-tool suite, 30 routers) |\n",
        encoding="utf-8",
    )
    assert _check_tool_count_in_doc(18, doc, "ARCH.md") == []


def test_tool_count_check_honours_historical_marker(tmp_path):
    doc = tmp_path / "VISION.md"
    doc.write_text(
        "Launched the 12-tool suite in v1.5.0 <!-- doc-consistency: historical -->\n",
        encoding="utf-8",
    )
    assert _check_tool_count_in_doc(18, doc, "VISION.md") == []


def test_tool_count_check_ignores_small_tier_allowances(tmp_path):
    """'2 tools (TB + Flux)' is a free-tier allowance, not a catalog claim."""
    doc = tmp_path / "POLICY.md"
    doc.write_text("| **Free** | 10/month | 3 | 2 tools (TB + Flux) |\n", encoding="utf-8")
    assert _check_tool_count_in_doc(18, doc, "POLICY.md") == []


def test_api_description_check_flags_mismatch(tmp_path):
    (tmp_path / "main.py").write_text(
        '    description="12-Tool Audit Intelligence Suite for Financial Professionals",\n',
        encoding="utf-8",
    )
    violations = _check_api_description(18, tmp_path)
    assert len(violations) == 1
    assert violations[0].file == "backend/main.py"
    assert "openapi-snapshot" in violations[0].message


def test_api_description_check_passes_when_correct(tmp_path):
    (tmp_path / "main.py").write_text(
        '    description="18-Tool Audit Intelligence Suite for Financial Professionals",\n',
        encoding="utf-8",
    )
    assert _check_api_description(18, tmp_path) == []


def test_api_description_check_safe_when_main_missing(tmp_path):
    assert _check_api_description(18, tmp_path) == []


# ---------------------------------------------------------------------------
# Table cells whose header supplies the word "Tools" (PR #172 review)
# ---------------------------------------------------------------------------


def test_bare_all_n_is_flagged_when_the_row_mentions_tools(tmp_path):
    """`| **Tools** | 2 (TB + Flux) | All 12 | ... |` — the count and the word
    "Tools" sit in different cells, which is how this row survived the first sweep."""
    doc = tmp_path / "GUIDE.md"
    doc.write_text("| **Tools** | 2 (TB + Flux) | All 12 | All 12 | All 12 |\n", encoding="utf-8")
    violations = _check_tool_count_in_doc(18, doc, "GUIDE.md")
    assert violations
    assert all(v.rule == "tool_count_consistency" for v in violations)


def test_bare_all_n_is_ignored_when_the_row_is_about_something_else(tmp_path):
    """`All 10 formats` must not be read as a tool count."""
    doc = tmp_path / "GUIDE.md"
    doc.write_text("| **Formats** | 5 basic | All 10 | All 10 | All 10 |\n", encoding="utf-8")
    assert _check_tool_count_in_doc(18, doc, "GUIDE.md") == []


def test_bare_all_n_passes_when_correct(tmp_path):
    doc = tmp_path / "GUIDE.md"
    doc.write_text("| **Tools** | 2 (TB + Flux) | All 18 | All 18 | All 18 |\n", encoding="utf-8")
    assert _check_tool_count_in_doc(18, doc, "GUIDE.md") == []


def test_all_n_formats_in_a_tools_row_is_not_flagged(tmp_path):
    """A row that mentions tools can still mention formats; only the tool count counts."""
    doc = tmp_path / "GUIDE.md"
    doc.write_text("| Paid tiers | All 18 tools | All 10 formats |\n", encoding="utf-8")
    assert _check_tool_count_in_doc(18, doc, "GUIDE.md") == []


# ---------------------------------------------------------------------------
# Customer-visible code surfaces (PR #172 review)
# ---------------------------------------------------------------------------


def test_code_surface_checks_name_real_files():
    """Each configured surface must exist, or the check silently covers nothing."""
    repo_root = Path(__file__).resolve().parents[2]
    missing = [rel for rel, _, _ in CODE_SURFACE_CHECKS if not (repo_root / rel).exists()]
    assert not missing, f"CODE_SURFACE_CHECKS references missing files: {missing}"


def test_pricing_comparison_mismatch_is_flagged(tmp_path):
    target = tmp_path / "frontend" / "src" / "domain"
    target.mkdir(parents=True)
    (target / "pricing.ts").write_text(
        "  { feature: 'Diagnostic Tools', free: '2 (TB + Flux)', solo: 'All 12' },\n",
        encoding="utf-8",
    )
    violations = _check_code_surfaces(18, tmp_path)
    assert len(violations) == 1
    assert violations[0].file == "frontend/src/domain/pricing.ts"
    assert "what a prospect reads before paying" in violations[0].message


def test_demo_metadata_mismatch_is_flagged(tmp_path):
    target = tmp_path / "frontend" / "src" / "app" / "(marketing)" / "demo"
    target.mkdir(parents=True)
    (target / "layout.tsx").write_text(
        "  description: 'Interactive demo of all 12 audit diagnostic tools.',\n",
        encoding="utf-8",
    )
    violations = _check_code_surfaces(18, tmp_path)
    assert len(violations) == 1
    assert "social share cards" in violations[0].message


def test_code_surfaces_pass_when_correct(tmp_path):
    target = tmp_path / "frontend" / "src" / "domain"
    target.mkdir(parents=True)
    (target / "pricing.ts").write_text("  { solo: 'All 18', professional: 'All 18' },\n", encoding="utf-8")
    assert _check_code_surfaces(18, tmp_path) == []


def test_code_surfaces_skip_missing_files(tmp_path):
    assert _check_code_surfaces(18, tmp_path) == []


def test_code_surfaces_honour_historical_marker(tmp_path):
    target = tmp_path / "frontend" / "src" / "domain"
    target.mkdir(parents=True)
    (target / "pricing.ts").write_text("  { solo: 'All 12' }, // doc-consistency: historical\n", encoding="utf-8")
    assert _check_code_surfaces(18, tmp_path) == []


def test_real_code_surfaces_agree_with_the_registry():
    """End-to-end: the shipped pricing table and demo metadata must be current."""
    import tools_registry

    repo_root = Path(__file__).resolve().parents[2]
    assert _check_code_surfaces(tools_registry.MARKETING_AUDIT_TOOL_COUNT, repo_root) == []


# ---------------------------------------------------------------------------
# Sprint 789b — the gate now reads customer-facing frontend copy
# ---------------------------------------------------------------------------
#
# Why this exists: CODE_SURFACE_CHECKS is a hand-maintained per-file list, and a
# per-file allowlist only guards the files someone remembered to add. Sprint 784
# added `(marketing)/demo/layout.tsx` and stopped there, so the /demo route's
# page *metadata* was corrected to 18 while the visible page body in the sibling
# `demo/page.tsx` still read "Explore all twelve audit diagnostic tools" — and
# this guard reported ALL CHECKS PASSED. Two more lived on the homepage hero
# ("12 testing tools") and in the tool slideshow ("Twelve purpose-built tools").


def _copy_file(root: Path, rel: str, text: str) -> None:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def test_customer_copy_flags_spelled_out_count_with_stacked_adjectives(tmp_path):
    """The exact string that sat live on /demo. Two adjectives between the count
    and the noun, which the single-adjective pattern could not reach."""
    _copy_file(
        tmp_path,
        "frontend/src/app/(marketing)/demo/page.tsx",
        "            Explore all twelve audit diagnostic tools using synthetic data.\n",
    )
    violations = _check_customer_copy(18, tmp_path)
    assert len(violations) == 1
    assert violations[0].file == "frontend/src/app/(marketing)/demo/page.tsx"
    assert violations[0].line == 1
    assert "twelve audit diagnostic tools" in violations[0].message


def test_customer_copy_flags_hyphenated_adjective(tmp_path):
    """The exact string from ToolSlideshow — 'purpose-built' was not in the
    closed adjective list."""
    _copy_file(
        tmp_path,
        "frontend/src/components/marketing/ToolSlideshow.tsx",
        "            Twelve purpose-built tools. Explore each one.\n",
    )
    assert len(_check_customer_copy(18, tmp_path)) == 1


def test_customer_copy_flags_numeric_count_on_the_homepage_hero(tmp_path):
    """The exact string from the old homepage hero (HeroProductFilm, retired Sprint 951)."""
    _copy_file(
        tmp_path,
        "frontend/src/app/(marketing)/page.tsx",
        "        Professional-grade analysis across 12 testing tools. Zero data retained.\n",
    )
    assert len(_check_customer_copy(18, tmp_path)) == 1


def test_customer_copy_flags_the_upgrade_modal_shown_at_checkout(tmp_path):
    _copy_file(
        tmp_path,
        "frontend/src/components/billing/UpgradeModal.tsx",
        "    features: ['100 uploads/mo', 'All 12 tools', 'PDF, Excel & CSV exports'],\n",
    )
    assert len(_check_customer_copy(18, tmp_path)) == 1


def test_customer_copy_reports_one_violation_per_line(tmp_path):
    """Several patterns can match the same claim; the reader should see it once."""
    _copy_file(
        tmp_path,
        "frontend/src/components/marketing/Both.tsx",
        "      A 12-tool suite with all twelve diagnostic tools.\n",
    )
    assert len(_check_customer_copy(18, tmp_path)) == 1


def test_customer_copy_passes_when_counts_are_current(tmp_path):
    _copy_file(
        tmp_path,
        "frontend/src/app/(marketing)/pricing/page.tsx",
        "      { text: 'All 18 diagnostic tools' },\n"
        "      An 18-tool suite. Eighteen purpose-built tools. All eighteen tools.\n",
    )
    assert _check_customer_copy(18, tmp_path) == []


def test_customer_copy_honours_the_historical_marker(tmp_path):
    _copy_file(
        tmp_path,
        "frontend/src/components/marketing/History.tsx",
        "      {/* Launched with all twelve tools */} // doc-consistency: historical\n",
    )
    assert _check_customer_copy(18, tmp_path) == []


def test_customer_copy_is_silent_on_an_empty_tree(tmp_path):
    assert _check_customer_copy(18, tmp_path) == []


# --- the false-positive set --------------------------------------------------
#
# The Sprint 789b pattern widening (stacked adjectives, hyphenated adjectives)
# is only safe because the adjective list stays closed. The first draft of the
# original tool-count check used an open class and produced 13 false positives
# out of 14.
#
# The first draft of *this* fixture did not actually test that. It contained only
# cases with no adjective at all ("18 tools", "six tools"), which the pattern
# rejects whether the adjective class is open or closed — so loosening the class
# to `[a-z-]+` left all 58 tests green while the comment here claimed they would
# go red. ARBITRARY_ADJECTIVES is the part that discriminates: each line puts a
# non-catalog word between a wrong count and "tools", so an open class flags it
# and the closed list does not.


# Flagged if the adjective class is ever opened to `[a-z-]+`. Counts are kept
# away from the registry value so a match would be a real violation rather than
# one that silently passes the equality check.
ARBITRARY_ADJECTIVES = (
    "      // the 6 remaining tools are queued for a later sprint\n"
    "      We shipped 7 new tools last quarter.\n"
    "      Compared against 9 competing tools.\n"
)


def test_customer_copy_ignores_non_catalog_claims(tmp_path):
    rendered_count = "              {toolRuns.length}/18 tools\n"
    bare_plural = "      // six tools are shown inline in the nav bar\n"
    formats = "      { text: 'All 10 file formats' },\n"
    tailwind = '      className="z-50 duration-500 leading-500"\n'
    ledger_index = "    number: 13,\n"
    other_noun = "      Eighteen specialized reports and 12 export endpoints.\n"
    _copy_file(
        tmp_path,
        "frontend/src/components/marketing/Noise.tsx",
        rendered_count + bare_plural + formats + tailwind + ledger_index + other_noun + ARBITRARY_ADJECTIVES,
    )
    violations = _check_customer_copy(18, tmp_path)
    assert violations == [], [f"{v.file}:{v.line} {v.message}" for v in violations]


def test_arbitrary_adjectives_would_be_flagged_by_an_open_adjective_class():
    """Pins that the closed adjective list is load-bearing, not decoration.

    Without this, loosening the list to `[a-z-]+` passes the whole suite — which
    is exactly what the first draft of the fixture above did. Builds the open
    variant of the pattern directly and asserts it matches all three lines, so
    the discriminating power of ARBITRARY_ADJECTIVES is verified rather than
    assumed.
    """
    import re

    from guards.doc_consistency_guard import _NUMBER_WORDS

    open_class = re.compile(
        r"\b(?P<n>\d{1,2}|" + "|".join(_NUMBER_WORDS) + r")\s+(?:[a-z][a-z-]*\s+){1,2}tools?\b",
        re.IGNORECASE,
    )
    lines = [ln for ln in ARBITRARY_ADJECTIVES.splitlines() if ln.strip()]
    matched = [ln for ln in lines if open_class.search(ln)]
    assert len(matched) == len(lines) == 3, (
        "ARBITRARY_ADJECTIVES no longer discriminates between an open and a closed "
        f"adjective class, so the false-positive test above proves nothing. "
        f"Matched {len(matched)} of {len(lines)}: {matched}"
    )


def test_customer_copy_globs_match_real_directories():
    """A glob that matches nothing covers nothing, silently — the same failure
    mode as the per-file allowlist this check replaced."""
    repo_root = Path(__file__).resolve().parents[2]
    empty = [g for g in CUSTOMER_COPY_GLOBS if not list(repo_root.glob(g))]
    assert not empty, f"CUSTOMER_COPY_GLOBS match no files: {empty}"


def test_real_customer_copy_agrees_with_the_registry():
    """End-to-end against the live tree: every tool count a customer can read
    must match the registry."""
    import tools_registry

    repo_root = Path(__file__).resolve().parents[2]
    violations = _check_customer_copy(tools_registry.MARKETING_AUDIT_TOOL_COUNT, repo_root)
    assert violations == [], [f"{v.file}:{v.line} {v.message}" for v in violations]


def test_number_word_resolution_covers_both_spellings_and_digits():
    assert _claimed_count("twelve") == 12
    assert _claimed_count("Eighteen") == 18
    assert _claimed_count("18") == 18
    assert _claimed_count("notanumber") is None


def test_customer_copy_examines_every_match_on_a_line(tmp_path):
    """PR #183 review: `search` stopped at the first match per pattern.

    A line holding a correct count *followed by* a stale one of the same form
    passed cleanly — the first match equalled the registry count, the loop moved
    on to the next pattern, and the stale claim beside it was never examined.
    `_check_tool_count_in_doc` had always iterated; this checker did not.
    """
    _copy_file(
        tmp_path,
        "frontend/src/components/marketing/Mixed.tsx",
        "      An 18-tool suite — formerly a 12-tool suite.\n",
    )
    violations = _check_customer_copy(18, tmp_path)
    assert len(violations) == 1, "the stale 12-tool claim after a correct 18 was not flagged"
    assert "12-tool" in violations[0].message


def test_customer_copy_still_reports_one_violation_per_line_with_several_stale_matches(tmp_path):
    """The iteration fix must not turn one bad line into three findings."""
    _copy_file(
        tmp_path,
        "frontend/src/components/marketing/Noisy.tsx",
        "      A 12-tool suite with all twelve diagnostic tools and 11 audit tools.\n",
    )
    assert len(_check_customer_copy(18, tmp_path)) == 1


# ---------------------------------------------------------------------------
# Sprint 784c — per-tool test counts in the user guide
# ---------------------------------------------------------------------------
#
# USER_GUIDE.md was already in TOOL_COUNT_DOCS, but that check only reads
# *aggregate* catalog claims ("18 diagnostic tools"). The per-tool numbers in
# each chapter heading drifted underneath a gate reading the same file: six of
# the seven were stale, two of them by four tests. Registry values at the time:
# JE 19, AP 14, Revenue 18, AR 12, Payroll 13, Fixed Assets 11, Inventory 10;
# the guide said 19 / 13 / 16 / 11 / 11 / 9 / 9.


def _guide(tmp_path, body: str):
    path = tmp_path / "USER_GUIDE.md"
    path.write_text(body, encoding="utf-8")
    return path


def test_parse_tool_test_counts_matches_the_registry():
    """The parser must agree with the registry it claims to read."""
    import tools_registry

    backend_root = Path(tools_registry.__file__).resolve().parent
    parsed = _parse_tool_test_counts(backend_root)
    expected = {t.slug: t.test_count for t in tools_registry.TOOLS if t.test_count}
    assert parsed == expected


def test_parse_tool_test_counts_safe_when_registry_missing(tmp_path):
    assert _parse_tool_test_counts(tmp_path) == {}


def test_guide_heading_mismatch_is_flagged(tmp_path):
    guide = _guide(
        tmp_path,
        "## 6. Tool 4: AP Payment Testing\n\n"
        "### 6.2 Test Battery (13 Tests)\n\n"
        "**Tier 1 — Structural (13 tests):**\n- stuff\n",
    )
    violations = _check_tool_test_counts_in_guide({"ap_testing": 14}, guide, "USER_GUIDE.md")
    assert len(violations) == 1
    assert violations[0].rule == "tool_test_count_consistency"
    assert "claims 13 tests, the engine has 14" in violations[0].message
    assert violations[0].line == 3


def test_guide_heading_matching_the_registry_passes(tmp_path):
    guide = _guide(
        tmp_path,
        "## 6. Tool 4: AP Payment Testing\n\n"
        "### 6.2 Test Battery (14 Tests)\n\n"
        "**Tier 1 — Structural (6 tests):**\n- a\n\n"
        "**Tier 2 — Statistical (5 tests):**\n- b\n\n"
        "**Tier 3 — Fraud Indicators (3 tests):**\n- c\n",
    )
    assert _check_tool_test_counts_in_guide({"ap_testing": 14}, guide, "USER_GUIDE.md") == []


def test_tier_subcounts_that_disagree_with_the_heading_are_flagged(tmp_path):
    """The failure the heading check alone cannot see.

    A corrected number above an unchanged list is exactly what the heading
    check's own message warns about, and summing the tier sub-counts is the
    only part of this guard that catches it.
    """
    guide = _guide(
        tmp_path,
        "## 6. Tool 4: AP Payment Testing\n\n"
        "### 6.2 Test Battery (14 Tests)\n\n"
        "**Tier 1 — Structural (5 tests):**\n- a\n\n"
        "**Tier 2 — Statistical (5 tests):**\n- b\n\n"
        "**Tier 3 — Fraud Indicators (3 tests):**\n- c\n",
    )
    violations = _check_tool_test_counts_in_guide({"ap_testing": 14}, guide, "USER_GUIDE.md")
    assert len(violations) == 1
    assert "tier sub-counts total 13 (5 + 5 + 3)" in violations[0].message


def test_tier_subcounts_read_the_unnumbered_style_too(tmp_path):
    """The guide uses both `**Tier 1 — Structural (4 tests):**` and the bare
    `**Structural (4 tests):**`. Missing the second style would make the sum
    check silently inapplicable to whichever chapters use it."""
    guide = _guide(
        tmp_path,
        "## 12. Tool 10: Fixed Asset Testing\n\n"
        "### 12.2 Test Battery (11 Tests)\n\n"
        "**Structural (4 tests):**\n- a\n\n"
        "**Statistical (4 tests):**\n- b\n\n"
        "**Advanced (2 tests):**\n- c\n",
    )
    violations = _check_tool_test_counts_in_guide({"fixed_asset_testing": 11}, guide, "USER_GUIDE.md")
    assert len(violations) == 1
    assert "total 10 (4 + 4 + 2)" in violations[0].message


def test_tier_subcounts_tolerate_a_qualifier_in_the_parenthetical(tmp_path):
    """Revenue's contract-aware tier is written `(4 tests, optional)`."""
    guide = _guide(
        tmp_path,
        "## 10. Tool 8: Revenue Testing\n\n"
        "### 10.2 Test Battery (18 Tests)\n\n"
        "**Tier 1 — Structural (5 tests):**\n- a\n\n"
        "**Tier 2 — Statistical (5 tests):**\n- b\n\n"
        "**Tier 3 — Advanced (4 tests):**\n- c\n\n"
        "**Tier 4 — Contract-Aware (4 tests, optional):**\n- d\n",
    )
    assert _check_tool_test_counts_in_guide({"revenue_testing": 18}, guide, "USER_GUIDE.md") == []


def test_section_with_no_tier_subheadings_makes_no_claim_to_check(tmp_path):
    """A battery section written as prose has no arithmetic to verify. It must
    not be treated as summing to zero."""
    guide = _guide(
        tmp_path,
        "## 6. Tool 4: AP Payment Testing\n\n"
        "### 6.2 Test Battery (14 Tests)\n\n"
        "Fourteen tests across structural, statistical and fraud tiers.\n",
    )
    assert _check_tool_test_counts_in_guide({"ap_testing": 14}, guide, "USER_GUIDE.md") == []


def test_tier_subcounts_stop_at_the_next_section(tmp_path):
    """A tier heading belonging to a later section must not be summed into this
    one — the Results section that follows carries its own bolded lines."""
    guide = _guide(
        tmp_path,
        "## 6. Tool 4: AP Payment Testing\n\n"
        "### 6.2 Test Battery (14 Tests)\n\n"
        "**Tier 1 — Structural (6 tests):**\n- a\n\n"
        "**Tier 2 — Statistical (5 tests):**\n- b\n\n"
        "**Tier 3 — Fraud Indicators (3 tests):**\n- c\n\n"
        "### 6.3 Results\n\n"
        "**Something Else (99 tests):**\n- noise\n",
    )
    assert _check_tool_test_counts_in_guide({"ap_testing": 14}, guide, "USER_GUIDE.md") == []


def test_guide_check_honours_the_historical_marker(tmp_path):
    guide = _guide(
        tmp_path,
        "## 6. Tool 4: AP Payment Testing\n\n### 6.2 Test Battery (13 Tests) <!-- doc-consistency: historical -->\n",
    )
    assert _check_tool_test_counts_in_guide({"ap_testing": 14}, guide, "USER_GUIDE.md") == []


def test_guide_check_ignores_chapters_it_has_no_mapping_for(tmp_path):
    guide = _guide(
        tmp_path,
        "## 7. Tool 5: Bank Reconciliation\n\n### 7.2 Test Battery (99 Tests)\n",
    )
    assert _check_tool_test_counts_in_guide({"ap_testing": 14}, guide, "USER_GUIDE.md") == []


def test_guide_check_safe_when_guide_missing(tmp_path):
    assert _check_tool_test_counts_in_guide({"ap_testing": 14}, tmp_path / "nope.md", "nope.md") == []


def test_guide_tool_headings_all_resolve():
    """Every entry must match a real chapter title, exactly.

    The first draft of GUIDE_TOOL_HEADINGS mapped `ar_aging` to "AR Aging"
    against a chapter titled "AR Aging Analysis". That tool silently dropped out
    and the guard reported five of the six genuine stale counts — a
    hand-maintained mapping needs a test that it still maps, which is the whole
    lesson of the per-file allowlist the Sprint 789b change replaced.
    """
    repo_root = Path(__file__).resolve().parents[2]
    guide = repo_root / "docs" / "07-user-facing" / "USER_GUIDE.md"
    text = guide.read_text(encoding="utf-8")
    titles = set(re.findall(r"^##\s+\d+\.\s+Tool\s+\d+:\s+(.+?)\s*$", text, re.M))
    missing = [name for _, name in GUIDE_TOOL_HEADINGS if name not in titles]
    assert not missing, f"GUIDE_TOOL_HEADINGS entries match no chapter title: {missing}"


def test_guide_tool_headings_cover_every_tool_with_a_test_count():
    """A tool whose engine reports a test count but which has no mapping here is
    undocumented *and* unguarded."""
    import tools_registry

    counted = {t.slug for t in tools_registry.TOOLS if t.test_count}
    mapped = {slug for slug, _ in GUIDE_TOOL_HEADINGS}
    assert counted == mapped, (
        f"registry has test counts for {sorted(counted - mapped)} with no guide mapping, "
        f"and mappings for {sorted(mapped - counted)} with no registry count"
    )


def test_real_user_guide_test_counts_agree_with_the_registry():
    """End-to-end against the shipped guide."""
    import tools_registry

    repo_root = Path(__file__).resolve().parents[2]
    backend_root = Path(tools_registry.__file__).resolve().parent
    violations = _check_tool_test_counts_in_guide(
        _parse_tool_test_counts(backend_root),
        repo_root / "docs" / "07-user-facing" / "USER_GUIDE.md",
        "docs/07-user-facing/USER_GUIDE.md",
    )
    assert violations == [], [f"{v.file}:{v.line} {v.message}" for v in violations]


def test_user_guide_tier_table_lists_every_catalog_tool():
    """Sprint 784c: the tier table said "all 18 tools" above twelve rows.

    The aggregate-count check passed, because "all 18 tools" agrees with the
    registry — and the table underneath it listed only the pre-Sprint-689
    catalog. A reader comparing the sentence to the table would have found the
    six promoted tools missing and concluded the sentence was the error.

    Matched on display names rather than slugs, since the guide writes prose
    names; the mapping below is checked against the registry so a renamed tool
    fails here instead of dropping out of the table silently.
    """
    import tools_registry

    repo_root = Path(__file__).resolve().parents[2]
    guide = (repo_root / "docs" / "07-user-facing" / "USER_GUIDE.md").read_text(encoding="utf-8")

    # Matched on the title, not the number. Sprint 784b inserted six chapters
    # and renumbered everything after section 14, which broke the first draft of
    # this test — a hardcoded "### 15.2" is a dependency on the table of
    # contents rather than on the thing being tested.
    heading = re.search(r"^### [\d.]+ Tool Access by Plan\s*$", guide, re.M)
    assert heading, "the Tool Access by Plan section has moved or been renamed"
    rest = guide[heading.end() :]
    table = re.split(r"^### ", rest, maxsplit=1, flags=re.M)[0]
    rows = {
        line.split("|")[1].strip()
        for line in table.splitlines()
        if line.startswith("|") and "---" not in line and not line.startswith("| Tool ")
    }

    # Guide prose name -> registry display name, where they differ.
    ALIASES = {
        "TB Diagnostics": "Trial Balance Diagnostics",
        "AR Aging Analysis": "AR Aging",
        "Fixed Asset Testing": "Fixed Assets",
    }
    normalised = {ALIASES.get(r, r) for r in rows}

    catalog = {t.display_name for t in tools_registry.TOOLS if t.is_marketing_audit_tool}
    missing = catalog - normalised
    assert not missing, f"the tier table is missing {len(missing)} of {len(catalog)} catalog tools: {sorted(missing)}"


# ---------------------------------------------------------------------------
# Plan facts: prices and share lifetimes (pre-launch order 29, 29A)
# ---------------------------------------------------------------------------

REPO = Path(__file__).resolve().parents[2]


def _rules(violations: list[Violation]) -> list[tuple[str, str]]:
    return [(v.rule, v.file) for v in violations]


def test_plan_facts_read_plans_json(tmp_path):
    _write_plan_surfaces(tmp_path)
    facts, errors = _load_plan_facts(tmp_path)
    assert errors == []
    assert facts.prices["solo"] == {"monthly": 10000, "annual": 100000}
    assert facts.seat_prices == {"professional": {"monthly": 6500, "annual": 65000}}
    assert facts.share_ttl_hours == {"free": 0, "solo": 0, "professional": 24}


def test_plan_facts_from_the_real_plans_json_are_the_backend_s():
    """The guard's reading of plans.json equals what the billing code loads from it."""
    facts, errors = _load_plan_facts(REPO)
    assert errors == []
    from billing.price_config import PRICE_TABLE
    from shared.entitlements import TIER_ENTITLEMENTS

    assert facts.prices == PRICE_TABLE
    assert facts.share_ttl_hours == {t.value: e.share_ttl_hours for t, e in TIER_ENTITLEMENTS.items()}
    assert facts.live_share_hours, "no plan can share, so the share-lifetime check would compare nothing"


@pytest.mark.parametrize(
    "content",
    [None, "{not json", json.dumps({"tiers": {}}), json.dumps({"tiers": {"solo": {"price_cents": {}}}})],
    ids=["missing", "invalid-json", "no-tiers", "no-prices"],
)
def test_unreadable_or_empty_plan_file_is_a_violation(tmp_path, content):
    _write_plan_surfaces(tmp_path)
    if content is None:
        (tmp_path / PLANS_JSON).unlink()
    else:
        (tmp_path / PLANS_JSON).write_text(content, encoding="utf-8")
    assert _rules(_check_plan_facts(tmp_path)) == [("plan_source", PLANS_JSON)]


@pytest.mark.parametrize("rel", [TERMS_PAGE, USER_GUIDE, PLANS_GENERATED_TS, PRICING_TS])
def test_missing_published_source_is_a_violation(tmp_path, rel):
    _write_plan_surfaces(tmp_path)
    (tmp_path / rel).unlink()
    assert ("plan_source", rel) in _rules(_check_plan_facts(tmp_path))


def test_agreeing_surfaces_pass(tmp_path):
    _write_plan_surfaces(tmp_path)
    assert _check_plan_facts(tmp_path) == []


def test_terms_page_with_no_price_table_is_a_violation(tmp_path):
    _write_plan_surfaces(tmp_path, terms="<p>Reports you share by link are kept for up to 24 hours.</p>\n")
    violations = _check_plan_facts(tmp_path)
    assert _rules(violations) == [("pricing_consistency", TERMS_PAGE)]
    assert "no price row" in violations[0].message


@pytest.mark.parametrize(
    "old,new,expected",
    [
        ("$100/mo or", "$150/mo or", "solo monthly: published $150"),
        ("or $5,000/yr", "or $4,000/yr", "professional annual: published $4,000"),
        (">$0<", ">$9<", "free monthly: published $9"),
    ],
)
def test_wrong_price_on_terms_page_fails(tmp_path, old, new, expected):
    _write_plan_surfaces(tmp_path, terms=_TERMS_PAGE_TEXT.replace(old, new))
    messages = [v.message for v in _check_plan_facts(tmp_path)]
    assert any(expected in m for m in messages), messages


def test_wrong_share_lifetime_on_terms_page_fails(tmp_path):
    _write_plan_surfaces(tmp_path, terms=_TERMS_PAGE_TEXT.replace("up to 24 hours", "up to 48 hours"))
    violations = _check_plan_facts(tmp_path)
    assert _rules(violations) == [("share_ttl_consistency", TERMS_PAGE)]


def test_terms_page_with_no_share_lifetime_is_a_violation(tmp_path):
    _write_plan_surfaces(tmp_path, terms=_TERMS_PAGE_TEXT.replace("up to 24 hours", "for a while"))
    violations = _check_plan_facts(tmp_path)
    assert _rules(violations) == [("share_ttl_consistency", TERMS_PAGE)]
    assert "no share-link lifetime" in violations[0].message


@pytest.mark.parametrize(
    "old,new,rule",
    [
        ("| $100/mo |", "| $120/mo |", "pricing_consistency"),
        ("| $5,000/yr |", "| $5,500/yr |", "pricing_consistency"),
        ("$65/month", "$60/month", "pricing_consistency"),
        ("24 hours on Professional", "72 hours on Professional", "share_ttl_consistency"),
    ],
)
def test_wrong_fact_in_user_guide_fails(tmp_path, old, new, rule):
    _write_plan_surfaces(tmp_path, guide=_GUIDE_TEXT.replace(old, new))
    assert _rules(_check_plan_facts(tmp_path)) == [(rule, USER_GUIDE)]


def test_user_guide_with_no_plan_table_is_a_violation(tmp_path):
    guide = "\n".join(line for line in _GUIDE_TEXT.splitlines() if "Price (" not in line)
    _write_plan_surfaces(tmp_path, guide=guide)
    violations = _check_plan_facts(tmp_path)
    assert {v.rule for v in violations} == {"pricing_consistency"}
    assert all("no monthly price" in v.message or "no annual price" in v.message for v in violations)


def test_wrong_share_lifetime_in_pricing_faq_fails(tmp_path):
    _write_plan_surfaces(tmp_path, pricing=_PRICING_TS_TEXT.replace("24 hours", "24 or 72 hours"))
    violations = _check_plan_facts(tmp_path)
    assert _rules(violations) == [("share_ttl_consistency", PRICING_TS)]
    assert "72 hours" in violations[0].message


def test_share_lifetime_attributed_in_parentheses_is_checked(tmp_path):
    _write_plan_surfaces(tmp_path, pricing="A report you share by link is stored for up to 48 hours (Professional).\n")
    violations = _check_plan_facts(tmp_path)
    assert _rules(violations) == [("share_ttl_consistency", PRICING_TS)]
    assert "on professional" in violations[0].message


def test_generated_plan_data_that_drifts_fails(tmp_path):
    drifted = json.loads(json.dumps(_PLANS))
    drifted["tiers"]["professional"]["entitlements"]["share_ttl_hours"] = 12
    drifted["tiers"]["solo"]["price_cents"]["monthly"] = 9900
    _write_plan_surfaces(tmp_path, generated_plans=drifted)
    assert sorted(_rules(_check_plan_facts(tmp_path))) == [
        ("pricing_consistency", PLANS_GENERATED_TS),
        ("share_ttl_consistency", PLANS_GENERATED_TS),
    ]


def test_guard_passes_on_the_real_repository():
    """The whole guard, as CI runs it, against the repository as it is."""
    assert run_checks(REPO / "backend") == []


def _copy_real_plan_surfaces(dest: Path) -> None:
    for rel in (PLANS_JSON, TERMS_PAGE, USER_GUIDE, PLANS_GENERATED_TS, PRICING_TS):
        target = dest / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(REPO / rel, target)


def _plant(path: Path, old: str, new: str) -> None:
    text = path.read_text(encoding="utf-8")
    assert old in text, f"{old!r} is no longer in {path.name}; update this test's plant"
    path.write_text(text.replace(old, new, 1), encoding="utf-8")


def test_real_published_files_agree_with_plans_json(tmp_path):
    _copy_real_plan_surfaces(tmp_path)
    assert _check_plan_facts(tmp_path) == []


def _real_price_text(cents: int) -> str:
    return f"${cents // 100:,}"


@pytest.mark.parametrize("rel", [TERMS_PAGE, USER_GUIDE])
def test_a_wrong_price_planted_in_real_published_text_fails(tmp_path, rel):
    _copy_real_plan_surfaces(tmp_path)
    facts, _ = _load_plan_facts(REPO)
    solo = _real_price_text(facts.prices["solo"]["monthly"])
    _plant(tmp_path / rel, f"{solo}/mo", f"{_real_price_text(facts.prices['solo']['monthly'] + 5000)}/mo")
    violations = _check_plan_facts(tmp_path)
    assert _rules(violations) == [("pricing_consistency", rel)]
    assert "solo monthly" in violations[0].message


@pytest.mark.parametrize("rel", [TERMS_PAGE, USER_GUIDE, PRICING_TS])
def test_a_wrong_share_lifetime_planted_in_real_published_text_fails(tmp_path, rel):
    _copy_real_plan_surfaces(tmp_path)
    facts, _ = _load_plan_facts(REPO)
    longest = max(facts.live_share_hours)
    _plant(tmp_path / rel, f"{longest} hours", f"{longest * 3} hours")
    violations = _check_plan_facts(tmp_path)
    assert violations and {v.rule for v in violations} == {"share_ttl_consistency"}
    assert {v.file for v in violations} == {rel}


def test_a_wrong_price_planted_in_the_real_plan_file_fails_against_every_surface(tmp_path):
    """Changing plans.json without the published text is caught on each surface."""
    _copy_real_plan_surfaces(tmp_path)
    plans_path = tmp_path / PLANS_JSON
    plans = json.loads(plans_path.read_text(encoding="utf-8"))
    plans["tiers"]["solo"]["price_cents"]["monthly"] += 5000
    plans_path.write_text(json.dumps(plans), encoding="utf-8")
    files = {v.file for v in _check_plan_facts(tmp_path) if v.rule == "pricing_consistency"}
    assert files == {TERMS_PAGE, USER_GUIDE, PLANS_GENERATED_TS}
