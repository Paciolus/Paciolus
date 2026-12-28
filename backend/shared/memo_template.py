"""
Shared Testing Memo Template — Sprint 157

Config-driven PDF memo generator for standard testing battery tools.
Consolidates the identical structure from 7 testing memo generators
(JE, AP, Payroll, Revenue, AR Aging, Fixed Asset, Inventory) into a
single template with parameterized config.

Custom memos (Bank Rec, Three-Way Match, Multi-Period, Anomaly Summary)
are NOT covered — they have fundamentally different section structures.

Each generator file becomes a thin wrapper: config definition + delegation.
"""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Optional

from reportlab.platypus import Spacer

from pdf import LedgerRule
from security_utils import log_secure_operation
from shared.follow_up_procedures import get_finding_benchmark, get_follow_up_procedure
from shared.framework_resolution import ResolvedFramework
from shared.memo_base import (
    TESTING_MEMO_MARGINS,
    MemoContext,
    ProofFigures,
    build_disclaimer,
    build_intelligence_stamp,
    build_methodology_section,
    build_proof_summary_section,
    build_results_summary_section,
    build_saved_settings_disclosure,
    build_scope_section,
    build_workpaper_signoff,
    render_memo,
)
from shared.memo_run_values import fill_run_values, run_values
from shared.methodology_render import build_methodology_appendix, build_methodology_identity
from shared.methodology_specs import SPECS
from shared.safe_paragraph import Paragraph, user_text
from shared.saved_testing_config import engine_defaults_for_domain
from shared.scope_methodology import (
    build_authoritative_reference_block,
    build_methodology_statement,
    build_scope_statement,
)


@dataclass
class TestingMemoConfig:
    __test__ = False  # Suppress PytestCollectionWarning (domain term, not a test class)
    """Configuration for a standard testing memo.

    Each testing tool defines one of these with its domain-specific text.
    The generate_testing_memo() function uses this config to build the PDF.
    """

    title: str  # "AP Payment Testing Memo"
    ref_prefix: str  # "APT" (replaces PAC- prefix)
    entry_label: str  # "Total Payments Tested"
    flagged_label: str  # "Payments Flagged (distinct payments)"
    log_prefix: str  # "ap_memo"
    domain: str  # "AP payment testing" (disclaimer)
    test_descriptions: dict[str, str]  # test_key -> description
    methodology_intro: str  # intro paragraph for methodology section
    isa_reference: str = "applicable professional standards"
    tool_domain: str = ""  # key into authoritative_language YAML (e.g., "journal_entry_testing")
    # Sprint 886: what one flagged row is ("payment"), for "Flags Raised (one per test per payment)".
    flag_unit: str = "entry"
    # Sprint 887 (OUT-17): the engagement ToolName value — the procedure library's first key.
    tool: str = ""
    # Sprint 975: a line under the methodology intro about which edition of a cited standard applies.
    standards_note: str = ""


# Type alias for optional callback hooks
ScopeBuilder = Callable[[list, dict, float, dict[str, Any], dict[str, Any], Optional[str]], None]
ExtraSectionBuilder = Callable[
    [list, dict, float, dict[str, Any], int], int  # returns updated section_counter
]
FindingFormatter = Callable[[Any], str]


def _default_format_finding(finding: Any) -> str:
    """Default finding formatter — just str()."""
    return str(finding)


def _flag_identity(item: Any, fmt: FindingFormatter, default_tool: str) -> tuple[str, str, str]:
    """(text, tool, test_key) for one listed flag, from the identifiers it carries.

    Sprint 887 (OUT-17): the test is never inferred from the flag's words (an
    employee named "Benford Law Gross Pay" once moved a PR-T12 flag to PR-T8).
    A flag without identifiers — a text-only payload — is listed with no
    suggested procedure.
    """
    if isinstance(item, dict):
        text = str(item["text"]) if "text" in item else fmt(item)
        return text, str(item.get("tool") or default_tool), str(item.get("test_key") or "")
    return fmt(item), "", ""


def _plural(unit: str) -> str:
    return unit[:-1] + "ies" if unit.endswith("y") else unit + "s"


def build_testing_results_summary(composite: dict[str, Any], test_results: list[dict], flag_unit: str) -> str:
    """The Summary of Results text: score, tier and what the executed tests flagged (Sprint 887 / OUT-13).

    "No exceptions flagged" is printed only when every executed test flagged
    nothing and the composite carries no flagged item and no flag. Otherwise the
    counts are given beside the tier, Low included. Nothing is said about whether
    further procedures are needed: the auditor evaluates the results.
    """
    units = _plural(flag_unit)
    parts: list[str] = []
    tier = str(composite.get("risk_tier") or "").replace("_", " ").upper()
    score = composite.get("score")
    if tier and score is not None:
        parts.append(
            f"Composite diagnostic score: {float(score):.1f} of 100 ({tier} flag-density indicator; Section III)."
        )
    else:
        parts.append("Composite diagnostic score: Not available.")

    executed = [t for t in test_results if not t.get("skipped")]
    skipped = len(test_results) - len(executed)
    if not executed:
        parts.append("Test results: Not available.")
    else:
        flagging = [t for t in executed if (t.get("entries_flagged") or 0) > 0]
        sev = composite.get("flags_by_severity") or {}
        flags = sum(int(v or 0) for v in sev.values())
        distinct = int(composite.get("total_flagged") or 0)
        if not flagging and distinct == 0 and flags == 0:
            parts.append(f"No exceptions flagged: the {len(executed)} tests executed flagged no {units}.")
        else:
            parts.append(
                f"{len(flagging)} of {len(executed)} tests executed flagged {distinct:,} distinct {units} "
                f"({flags:,} flags: {int(sev.get('high') or 0):,} high, {int(sev.get('medium') or 0):,} medium, "
                f"{int(sev.get('low') or 0):,} low severity)."
            )
    if skipped:
        # Sprint 1032: the score leaves them out (Section III names them).
        parts.append(
            f"{skipped} {'test was' if skipped == 1 else 'tests were'} not executed (Section II) "
            f"and {'is' if skipped == 1 else 'are'} not in the score."
        )
    parts.append("The auditor evaluates these results.")
    return " ".join(parts)


def generate_testing_memo(
    result: dict[str, Any],
    config: TestingMemoConfig,
    *,
    filename: str = "",
    client_name: Optional[str] = None,
    period_tested: Optional[str] = None,
    prepared_by: Optional[str] = None,
    reviewed_by: Optional[str] = None,
    workpaper_date: Optional[str] = None,
    source_document_title: Optional[str] = None,
    source_context_note: Optional[str] = None,
    fiscal_year_end: Optional[str] = None,
    build_scope: Optional[ScopeBuilder] = None,
    build_extra_sections: Optional[ExtraSectionBuilder] = None,
    build_post_results: Optional[ExtraSectionBuilder] = None,
    format_finding: Optional[FindingFormatter] = None,
    proof_figures: Optional[ProofFigures] = None,
    resolved_framework: ResolvedFramework = ResolvedFramework.FASB,
    include_signoff: bool = False,
    branding_context: Any = None,  # Sprint 679: Optional PDFBrandingContext
) -> bytes:
    """Generate a standard testing memo PDF using the provided config.

    Args:
        result: Tool result dict (e.g., APTestingResult.to_dict())
        config: TestingMemoConfig with all domain-specific text
        filename: Base filename for logging
        client_name: Client/entity name
        period_tested: Period description (e.g., "FY 2025")
        prepared_by: Preparer name
        reviewed_by: Reviewer name
        workpaper_date: Date string (ISO format)
        source_document_title: Parsed document title from metadata (optional)
        source_context_note: Additional context note (optional)
        build_scope: Optional custom scope builder (replaces standard scope)
        build_extra_sections: Optional callback for extra sections (e.g., Benford)
            receives (story, styles, doc_width, result, section_counter)
            returns updated section_counter
        build_post_results: Optional callback for content after results summary
            (e.g., Benford interpretation note). Same signature as build_extra_sections.
        format_finding: Optional finding formatter (e.g., for Payroll dict findings)
        proof_figures: Proof Summary figures for a tool whose result has another
            shape than the standard one (Sprint 886: AR's two column detections)

    Returns:
        PDF bytes
    """
    log_secure_operation(
        f"{config.log_prefix}_generate",
        f"Generating {config.title}: {filename}",
    )

    composite = result.get("composite_score", {})
    test_results = result.get("test_results", [])
    data_quality = result.get("data_quality", {})

    def _body(memo: MemoContext) -> None:
        story, styles, doc_width = memo.story, memo.styles, memo.doc_width

        # 2. SCOPE (standard or custom)
        if build_scope is not None:
            build_scope(story, styles, doc_width, composite, data_quality, period_tested)
        else:
            build_scope_section(
                story,
                styles,
                doc_width,
                composite,
                data_quality,
                entry_label=config.entry_label,
                period_tested=period_tested,
                source_document=filename,
                source_document_title=source_document_title,
            )

        # 2a. SCOPE STATEMENT (framework-aware)
        if config.tool_domain:
            build_scope_statement(
                story,
                styles,
                doc_width,
                tool_domain=config.tool_domain,
                framework=resolved_framework,
                domain_label=config.domain,
            )

        # 2b. PROOF SUMMARY (between Scope and Methodology)
        build_proof_summary_section(story, styles, doc_width, result, figures=proof_figures)

        # The run's own settings, for the text that names one (Sprint 1113).
        values = run_values(config.tool, result) if config.tool in SPECS else {}

        # 3. METHODOLOGY
        build_methodology_section(
            story,
            styles,
            doc_width,
            test_results,
            {key: fill_run_values(text, values) for key, text in config.test_descriptions.items()},
            config.methodology_intro,
        )
        if config.standards_note:
            story.append(Paragraph(config.standards_note, styles["MemoBody"]))
            story.append(Spacer(1, 4))

        # Sprint 1088: which methodology ran; the full record is the appendix.
        build_methodology_identity(story, styles, result.get("methodology"))

        # 3b-pre. Sprint 836: thresholds that differed from the Paciolus defaults.
        # Sprint 1088: the defaults of the run come from its record; only a result without one
        # falls back to the current defaults.
        record = result.get("methodology")
        defaults = (
            {p["key"]: p["default"] for p in record["parameters"]}
            if record
            else engine_defaults_for_domain(config.tool_domain)
        )
        build_saved_settings_disclosure(story, styles, doc_width, result, defaults=defaults)

        # 3a. METHODOLOGY STATEMENT (interpretive context)
        if config.tool_domain:
            build_methodology_statement(
                story,
                styles,
                doc_width,
                tool_domain=config.tool_domain,
                framework=resolved_framework,
                domain_label=config.domain,
            )

        # 4. RESULTS SUMMARY
        build_results_summary_section(
            story,
            styles,
            doc_width,
            composite,
            test_results,
            flagged_label=config.flagged_label,
            flag_unit=config.flag_unit,
        )

        # 4a. POST-RESULTS content (e.g., Benford interpretation note)
        if build_post_results is not None:
            build_post_results(story, styles, doc_width, result, 0)

        # Track section numbering (I=Scope, II=Methodology, III=Results)
        section_counter = 4  # next section is IV

        # 5. KEY FINDINGS (conditional) with follow-up procedure suggestions
        # Sprint 887 (OUT-17): flags with explicit identifiers (``top_flags``; payroll's dict
        # flags carry them too). The suggestion depends only on (client, tool, test).
        listed = composite.get("top_flags") or composite.get("top_findings") or []
        fmt = format_finding or _default_format_finding
        if listed:
            section_label = _roman(section_counter)
            story.append(Paragraph(f"{user_text(section_label)}. Key Items Flagged", styles["MemoSection"]))
            story.append(LedgerRule(doc_width))

            seed = client_name or filename or ""
            for i, item in enumerate(listed[:5], 1):
                text, tool, test_key = _flag_identity(item, fmt, config.tool)
                story.append(Paragraph(f"{user_text(i)}. {user_text(text)}", styles["MemoBody"]))
                if not (tool and test_key):
                    continue
                benchmark = get_finding_benchmark(tool, test_key)
                if benchmark:
                    story.append(Paragraph(f"<i>{user_text(benchmark)}</i>", styles["MemoBodySmall"]))
                procedure = get_follow_up_procedure(tool, test_key, seed=seed, values=values)
                if procedure:
                    story.append(
                        Paragraph(
                            f"<i>Suggested follow-up: {user_text(procedure)}</i>",
                            styles["MemoBodySmall"],
                        )
                    )

            story.append(Spacer(1, 8))
            section_counter += 1

        # 6. EXTRA SECTIONS (e.g., Benford's Law for JE)
        if build_extra_sections is not None:
            section_counter = build_extra_sections(
                story,
                styles,
                doc_width,
                result,
                section_counter,
            )

        # 6a. AUTHORITATIVE REFERENCES (framework-aware citations)
        if config.tool_domain:
            ref_label = _roman(section_counter)
            build_authoritative_reference_block(
                story,
                styles,
                doc_width,
                tool_domain=config.tool_domain,
                framework=resolved_framework,
                domain_label=config.domain,
                section_label=f"{ref_label}.",
            )
            section_counter += 1

        # 7. SUMMARY OF RESULTS (Sprint 843 — was "Conclusion"; a flag-density summary is not a conclusion)
        section_label = _roman(section_counter)
        story.append(Paragraph(f"{user_text(section_label)}. Summary of Results", styles["MemoSection"]))
        story.append(LedgerRule(doc_width))

        # Sprint 887 (OUT-13): one summary built from the results, for every tier. The
        # per-tier texts chose "no anomalies were detected" for Low even when items were
        # flagged, and told the auditor what to review or investigate for the others.
        assessment = user_text(build_testing_results_summary(composite, test_results, config.flag_unit))
        story.append(Paragraph(assessment, styles["MemoBody"]))
        story.append(Spacer(1, 12))

        # WORKPAPER SIGN-OFF
        build_workpaper_signoff(
            story, styles, doc_width, prepared_by, reviewed_by, workpaper_date, include_signoff=include_signoff
        )

        # INTELLIGENCE STAMP
        build_intelligence_stamp(story, styles, client_name=client_name, period_tested=period_tested)

        # Fix 10: Formal Limitations section
        from shared.memo_base import build_limitations_section

        build_limitations_section(story, styles, doc_width)

        # DISCLAIMER
        build_disclaimer(
            story,
            styles,
            domain=config.domain,
            isa_reference=config.isa_reference,
            sources_tool=config.tool or None,
        )

        # APPENDIX (Sprint 1088)
        build_methodology_appendix(story, styles, doc_width, result.get("methodology"))

    # Sprint 679 / 813: ``render_memo`` resolves the branding (explicit
    # kwarg wins — test injection — else the route-scoped ContextVar) and
    # puts the branded or default page callback on every page.
    pdf_bytes = render_memo(
        config.title,
        config.ref_prefix,
        _body,
        cover={
            "client_name": client_name or "",
            "engagement_period": period_tested or "",
            "source_document": filename,
            "source_document_title": source_document_title or "",
            "source_context_note": source_context_note or "",
            # Fix 6: Engagement context fields
            "fiscal_year_end": fiscal_year_end or "",
            "prepared_by": prepared_by or "",
            "reviewed_by": reviewed_by or "",
        },
        margins=TESTING_MEMO_MARGINS,
        branding=branding_context,
    )

    log_secure_operation(
        f"{config.log_prefix}_complete",
        f"{config.title} generated: {len(pdf_bytes)} bytes",
    )
    return pdf_bytes


def _roman(n: int) -> str:
    """Convert small integer to Roman numeral (I-X range)."""
    numerals = {1: "I", 2: "II", 3: "III", 4: "IV", 5: "V", 6: "VI", 7: "VII", 8: "VIII", 9: "IX", 10: "X"}
    return numerals.get(n, str(n))
