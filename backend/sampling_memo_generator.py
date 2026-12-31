"""
Sampling Memo PDF Generator
Statistical Sampling (Tool 12)

Custom PDF structure (NOT using testing_memo_template — different workflow):
  Design report ("STATISTICAL SAMPLING MEMO — DESIGN"):
    I. Scope, II. Design Parameters, III. Stratification,
    IV. Methodology, V. Status, VI. Sample Selection Preview,
    VII. Next Steps (design-phase), Signoff, Disclaimer

  Evaluation report ("STATISTICAL SAMPLING MEMO — EVALUATION"):
    I. Scope, II. Design Parameters, III. Stratification,
    IV. Evaluation Results (+ Error Details + Summary + UEL Derivation),
    V. Methodology, VI. Evaluation Result (UEL vs TM visual),
    VII. Next Steps (evaluation-phase), Signoff, Disclaimer
"""

import math
from collections.abc import Callable
from typing import Any, Optional

from reportlab.lib.units import inch
from reportlab.platypus import KeepTogether, Spacer, Table, TableStyle

from pdf import (
    ClassicalColors,
    LedgerRule,
    create_leader_dots,
)
from sampling_engine import _get_incremental_factors
from security_utils import log_secure_operation
from shared import audit_figure_registry as _registry
from shared.drill_down import cell_text
from shared.file_notes import build_file_notes
from shared.framework_resolution import ResolvedFramework
from shared.memo_base import (
    MemoContext,
    build_disclaimer,
    build_intelligence_stamp,
    build_memo_header,
    build_workpaper_signoff,
    render_memo,
    source_line,
)
from shared.memo_template import _roman
from shared.methodology_record import standard_from_registry, standard_label
from shared.methodology_render import build_methodology_appendix, build_methodology_identity
from shared.monetary import quantize_monetary
from shared.report_styles import ledger_table_style
from shared.safe_paragraph import Paragraph, user_text
from shared.scope_methodology import (
    build_authoritative_reference_block,
    build_methodology_statement,
    build_scope_statement,
)

# ═══════════════════════════════════════════════════════════════
# Constants
# ═══════════════════════════════════════════════════════════════

# Confidence factor derivation notes keyed by confidence level
CONFIDENCE_FACTOR_NOTES: dict[float, str] = {
    0.80: "1.6094 (-ln(0.20)) — 80% confidence level",
    0.85: "1.8971 (-ln(0.15)) — 85% confidence level",
    0.90: "2.3026 (-ln(0.10)) — 90% confidence level",
    0.95: "3.0000 (-ln(0.05), rounded) — 95% confidence level",
    0.97: "3.5066 (-ln(0.03)) — 97% confidence level",
    0.99: "4.6052 (-ln(0.01)) — 99% confidence level",
}

# The authority the incremental factors are printed under. Sourced from the
# figure registry so the memo cannot cite an edition the engine is not using.
_FIGURE_SOURCE: str = (
    f"the {_registry.POISSON_RELIABILITY_FACTORS[0.05].source.split(' — ')[0]}, "
    f"{_registry.POISSON_RELIABILITY_FACTORS[0.05].edition} edition"
)

# The values and the confidence level come from the engine's own accessor, so the memo cannot disagree with
# the computation it documents. The memo is the artifact that reaches the workpaper, citing a Poisson table
# to the practitioner, so a wrong factor here would be a wrong figure under a citation.


def _usd(value: Any) -> str:
    """An amount as the memo prints it: half-up to the cent, with separators.

    ``f"{x:,.2f}"`` rounds an exact binary tie half-to-even
    (2.125 -> "2.12"); the workpaper rule is half-up ("2.13"). A non-finite
    float (the export payload does not refuse one) prints unrounded.
    """
    if isinstance(value, float) and not math.isfinite(value):
        return f"{value:,.2f}"
    return f"{quantize_monetary(value):,.2f}"


def _dollars(value: Any) -> str:
    return f"${_usd(value)}"


def _given(source: dict[str, Any], key: str, fmt: Callable[[Any], str]) -> str:
    """The figure as printed, or "Not provided" when the request did not carry it; never a zero in its place."""
    value = source.get(key)
    return "Not provided" if value is None else fmt(value)


def _has_understatement_bound(evaluation_result: dict[str, Any]) -> bool:
    """Whether the result carries the separate understatement bound.

    An older client's export payload does not, and the memo then uses its single-bound layout rather than
    printing $0.
    """
    return evaluation_result.get("understatement_upper_error_limit") is not None


def _misstatement_direction(err: dict[str, Any]) -> str:
    """'over' when recorded > audited, 'under' when recorded < audited."""
    misstatement = err.get("misstatement")
    if misstatement is None:
        misstatement = (err.get("recorded_amount", 0) or 0) - (err.get("audited_amount", 0) or 0)
    if misstatement > 0:
        return "over"
    if misstatement < 0:
        return "under"
    return "none"


# Error nature options for practitioners
ERROR_NATURE_OPTIONS: list[str] = [
    "Pricing error",
    "Cut-off",
    "Existence",
    "Valuation",
    "Classification",
    "Other",
]

# Next steps templates keyed by population type (DESIGN phase)
_NEXT_STEPS_AR: list[dict[str, str]] = [
    {
        "title": "Step 1 — Prepare Client Request",
        "body": (
            "Export the full sample listing and provide to the client as a formal "
            "document request. For each selected invoice, request: (a) original "
            "invoice copy, (b) customer purchase order or contract, (c) shipping "
            "or delivery confirmation, and (d) any subsequent cash receipts or "
            "credits applied to the balance."
        ),
    },
    {
        "title": "Step 2 — Perform Confirmation Procedures (ISA 505)",
        "body": (
            "Consider whether positive confirmation of selected balances is required. "
            "For balances over the materiality threshold, direct positive confirmation "
            "with the customer is the preferred procedure. For smaller balances, "
            "alternative procedures (subsequent receipts, invoice examination) may "
            "be substituted with documented rationale."
        ),
    },
    {
        "title": "Step 3 — Test Each Selected Item",
        "body": (
            "For each selected item, confirm: (a) the recorded amount agrees to the "
            "supporting invoice; (b) the transaction date falls within the period tested; "
            # "the period under examination" (attest language) -> "the period tested".
            "(c) goods or services were delivered prior to period end "
            "(cut-off assertion); (d) the customer has been billed and the receivable "
            "is valid (existence assertion); (e) the balance is collectible at the "
            "recorded amount (valuation assertion)."
        ),
    },
    {
        "title": "Step 4 — Record Results",
        "body": (
            "Document the audited amount for each item. Record any difference between "
            "the recorded amount and the audited amount as a misstatement. For each "
            "misstatement, record: the direction (overstatement / understatement), "
            "the nature (pricing error / cut-off / non-existent receivable / other), "
            "and whether the client has agreed to correct the item."
        ),
    },
    {
        "title": "Step 5 — Upload Results for Evaluation",
        "body": (
            "When testing is complete, upload the error results to the Paciolus "
            "Sampling Evaluation module (SSM Evaluation tab) to compute the Upper "
            "Error Limit (UEL) using the Stringer bound method and obtain a "
            "evaluation result (UEL ≤ TM or UEL > TM). If UEL exceeds Tolerable Misstatement, "
            "expand the sample or perform alternative procedures per ISA 530.15."
        ),
    },
]

_NEXT_STEPS_AP: list[dict[str, str]] = [
    {
        "title": "Step 1 — Prepare Client Request",
        "body": (
            "Export the full sample listing and provide to the client. For each "
            "selected payment, request: (a) original vendor invoice, (b) purchase "
            "order or approval documentation, (c) receiving report or proof of "
            "delivery, and (d) payment remittance or check copy."
        ),
    },
    {
        "title": "Step 2 — Perform Vendor Statement Reconciliation",
        "body": (
            "For significant vendor balances, obtain vendor statements and reconcile "
            "to the AP sub-ledger. Investigate and document any reconciling items."
        ),
    },
    {
        "title": "Step 3 — Test Each Selected Item",
        "body": (
            "For each selected item, confirm: (a) the recorded amount agrees to the "
            "vendor invoice; (b) the payment was properly authorized; (c) goods or "
            "services were received (completeness assertion); (d) the liability is "
            "valid (existence assertion); (e) the payment is recorded in the correct "
            "period (cut-off assertion)."
        ),
    },
    {
        "title": "Step 4 — Record Results",
        "body": (
            "Document the audited amount for each item. Record any difference between "
            "the recorded amount and the audited amount as a misstatement, including "
            "direction, nature, and client agreement to correct."
        ),
    },
    {
        "title": "Step 5 — Upload Results for Evaluation",
        "body": (
            "When testing is complete, upload the error results to the Paciolus "
            "Sampling Evaluation module to compute the Upper Error Limit (UEL) "
            "and record the evaluation result (UEL vs TM) per ISA 530.15."
        ),
    },
]

_NEXT_STEPS_INVENTORY: list[dict[str, str]] = [
    {
        "title": "Step 1 — Prepare Count Sheet",
        "body": (
            "Export the full sample listing as the test count sheet. For each "
            "selected item, the count team should physically verify: (a) quantity "
            "on hand, (b) item condition (obsolescence / damage), (c) location "
            "matches records, and (d) unit of measure consistency."
        ),
    },
    {
        "title": "Step 2 — Perform Physical Count or Observation",
        "body": (
            "Physically count each selected item or observe client count procedures "
            "per ISA 501. Record the actual quantity and note any discrepancies "
            "between the physical count and the perpetual inventory records."
        ),
    },
    {
        "title": "Step 3 — Test Valuation",
        "body": (
            "For each selected item, confirm: (a) cost is properly supported by "
            "purchase invoices; (b) NRV does not fall below cost (ASC 330 / IAS 2); "
            "(c) overhead allocation is reasonable; (d) obsolescence reserves are "
            "adequate for slow-moving or damaged items."
        ),
    },
    {
        "title": "Step 4 — Record Results",
        "body": (
            "Document the audited quantity and value for each item. Record any "
            "difference as a misstatement, including the nature (quantity error / "
            "valuation error / obsolescence) and direction."
        ),
    },
    {
        "title": "Step 5 — Upload Results for Evaluation",
        "body": (
            "When testing is complete, upload the error results to the Paciolus "
            "Sampling Evaluation module to compute the Upper Error Limit (UEL) "
            "and record the evaluation result (UEL vs TM) per ISA 530.15."
        ),
    },
]

_NEXT_STEPS_REVENUE: list[dict[str, str]] = [
    {
        "title": "Step 1 — Prepare Client Request",
        "body": (
            "Export the full sample listing and provide to the client. For each "
            "selected revenue transaction, request: (a) customer contract or "
            "agreement, (b) evidence of performance obligation satisfaction "
            "(delivery / acceptance), (c) invoice copy, and (d) proof of payment "
            "or cash receipt."
        ),
    },
    {
        "title": "Step 2 — Perform Cut-Off Testing",
        "body": (
            "For transactions near period end, confirm revenue was recognized in "
            "the correct period per ASC 606 / IFRS 15. Verify that performance "
            "obligations were satisfied before the recognition date."
        ),
    },
    {
        "title": "Step 3 — Test Each Selected Item",
        "body": (
            "For each selected item, confirm: (a) the transaction is supported by "
            "a valid contract (existence assertion); (b) the transaction price is "
            "correctly determined (valuation assertion); (c) revenue is recognized "
            "when performance obligations are satisfied (occurrence assertion); "
            "(d) the amount is correctly classified and disclosed."
        ),
    },
    {
        "title": "Step 4 — Record Results",
        "body": (
            "Document the audited amount for each item. Record any difference as a "
            "misstatement, including the nature (recognition timing / pricing / "
            "fictitious revenue / classification) and direction."
        ),
    },
    {
        "title": "Step 5 — Upload Results for Evaluation",
        "body": (
            "When testing is complete, upload the error results to the Paciolus "
            "Sampling Evaluation module to compute the Upper Error Limit (UEL) "
            "and record the evaluation result (UEL vs TM) per ISA 530.15."
        ),
    },
]

_NEXT_STEPS_GENERIC: list[dict[str, str]] = [
    {
        "title": "Step 1 — Select Sample Items",
        "body": "Select the sample items identified above from the source population.",
    },
    {
        "title": "Step 2 — Perform Planned Procedures",
        "body": "Perform the planned audit procedure on each selected item.",
    },
    {
        "title": "Step 3 — Document Results",
        "body": "Document the results and any deviations/misstatements found.",
    },
    {
        "title": "Step 4 — Evaluate Results",
        "body": "Evaluate the results using the sampling methodology (e.g., project misstatements).",
    },
    {
        "title": "Step 5 — Decide on Further Work",
        "body": (
            "Use the evaluation result, with your other evidence, to decide whether the account balance or transaction class requires further investigation."
        ),
    },
]

NEXT_STEPS_BY_POPULATION_TYPE: dict[str, list[dict[str, str]]] = {
    "AR": _NEXT_STEPS_AR,
    "AP": _NEXT_STEPS_AP,
    "INVENTORY": _NEXT_STEPS_INVENTORY,
    "REVENUE": _NEXT_STEPS_REVENUE,
}


def _build_evaluation_next_steps(
    evaluation_result: dict[str, Any],
    design_result: Optional[dict[str, Any]],
) -> tuple[list[dict[str, str]], str]:
    """Build evaluation-phase next steps dynamically from results."""
    errors_found = evaluation_result.get("errors_found", 0)
    total_misstatement = evaluation_result.get("total_misstatement", 0)
    uel = evaluation_result.get("upper_error_limit", 0)
    tm = evaluation_result.get("tolerable_misstatement", 0)
    conclusion = evaluation_result.get("conclusion", "")
    conf_level = evaluation_result.get("confidence_level", 0.95)
    errors = evaluation_result.get("errors", [])

    error_ids = [e.get("item_id", "") for e in errors[:10]]
    error_id_text = ", ".join(error_ids) if error_ids else "the identified items"

    # Determine all-same direction
    directions = set()
    for e in errors:
        d = e.get("direction", "")
        if not d:
            if e.get("recorded_amount", 0) > e.get("audited_amount", 0):
                d = "Overstatement"
            elif e.get("recorded_amount", 0) < e.get("audited_amount", 0):
                d = "Understatement"
        directions.add(d)

    # Intro text (ISA 530-compliant — no "population accepted" language per §14)
    if _has_understatement_bound(evaluation_result):
        # Two bounds, each compared with TM; never netted.
        under_uel = evaluation_result.get("understatement_upper_error_limit") or 0
        sides = (
            f"The overstatement upper error limit of ${_usd(uel)} "
            f"{'does not exceed' if uel <= tm else 'exceeds'} the tolerable misstatement of "
            f"${_usd(tm)}, and the understatement upper error limit of ${_usd(under_uel)} "
            f"{'does not exceed' if under_uel <= tm else 'exceeds'} it, at the "
            f"{conf_level:.0%} confidence level (the two directions are evaluated separately "
            "and not netted, per the AICPA Audit Sampling Guide). "
        )
        if conclusion == "pass":
            intro = (
                "Sampling evaluation is complete. " + sides + "The auditor should evaluate this "
                "result in the context of other audit evidence obtained and the overall "
                "engagement risk assessment before concluding on the population (ISA 530.15). "
                "Suggested close-out steps for the sampling workpaper:"
            )
        else:
            intro = (
                "Sampling evaluation is complete. " + sides + "The auditor should consider "
                "expanding the sample, performing alternative procedures, or evaluating the "
                "implications for the overall audit approach (ISA 530.15). If expanding, the "
                "following actions apply to errors already identified:"
            )
    elif conclusion == "pass":
        intro = (
            f"Sampling evaluation is complete. The upper error limit of ${_usd(uel)} does not exceed "
            f"the tolerable misstatement of ${_usd(tm)} at the "
            f"{conf_level:.0%} confidence level. "
            "The auditor should evaluate this result in the context of other audit evidence "
            "obtained and the overall engagement risk assessment before concluding on the "
            "population (ISA 530.15). Suggested close-out steps for the "
            "sampling workpaper:"
        )
    else:
        intro = (
            f"Sampling evaluation is complete. The upper error limit of ${_usd(uel)} exceeds "
            f"the tolerable misstatement of ${_usd(tm)} at the "
            f"{conf_level:.0%} confidence level. "
            "The auditor should consider expanding the sample, performing alternative "
            "procedures, or evaluating the implications for the overall audit approach "
            "(ISA 530.15). If expanding, the following actions "
            "apply to errors already identified:"
        )

    # Build cross-reference step body based on population type
    cross_ref_body = (
        f"Cross-reference the {errors_found} identified errors to the related testing "
        f"memo. Confirm whether any of the sampled items ({error_id_text}) "
        "relate to items flagged in other workpapers."
    )

    steps = [
        {
            "title": "Step 1 — Communicate Identified Errors to Management",
            "body": (
                f"Present the {errors_found} identified errors "
                f"(${_usd(total_misstatement)} total) to management for their response. "
                "Request confirmation of whether management agrees the items are "
                "misstated and whether correcting entries will be posted. Document "
                "management's response in the engagement file."
            ),
        },
        {
            "title": "Step 2 — Obtain Evidence of Correction",
            "body": (
                "For any errors management agrees to correct, obtain the correcting "
                "journal entry or amended invoice before the engagement is finalized. "
                "If corrections relate to a subsequent period, confirm the adjustment "
                "was recorded in the correct period under applicable accounting standards."
            ),
        },
        {
            "title": "Step 3 — Assess Uncorrected Misstatements",
            "body": (
                "If management declines to correct any identified error, accumulate "
                "the uncorrected amount in the summary of uncorrected misstatements "
                "per ISA 450. Assess whether the aggregate of uncorrected misstatements "
                "is material to the financial statements as a whole."
            ),
        },
        {
            "title": "Step 4 — Update Management Representation Letter",
            "body": (
                "Ensure the management representation letter (ISA 580) addresses the "
                "completeness of the population, management's acknowledgment of the "
                f"{errors_found} errors identified in sampling, and any related "
                "valuation or collectibility assertions."
            ),
        },
        {
            "title": "Step 5 — Cross-Reference to Related Workpapers",
            "body": cross_ref_body,
        },
    ]

    return steps, intro


def generate_sampling_design_memo(
    design_result: dict[str, Any],
    filename: str = "population",
    client_name: Optional[str] = None,
    period_tested: Optional[str] = None,
    prepared_by: Optional[str] = None,
    reviewed_by: Optional[str] = None,
    workpaper_date: Optional[str] = None,
    source_document_title: Optional[str] = None,
    source_context_note: Optional[str] = None,
    fiscal_year_end: Optional[str] = None,
    resolved_framework: ResolvedFramework = ResolvedFramework.FASB,
    include_signoff: bool = False,
) -> bytes:
    """Generate a PDF memo for the sampling design phase only."""
    return _generate_sampling_memo(
        design_result=design_result,
        evaluation_result=None,
        filename=filename,
        client_name=client_name,
        period_tested=period_tested,
        prepared_by=prepared_by,
        reviewed_by=reviewed_by,
        workpaper_date=workpaper_date,
        source_document_title=source_document_title,
        source_context_note=source_context_note,
        fiscal_year_end=fiscal_year_end,
        resolved_framework=resolved_framework,
        include_signoff=include_signoff,
    )


def generate_sampling_evaluation_memo(
    evaluation_result: dict[str, Any],
    design_result: Optional[dict[str, Any]] = None,
    filename: str = "sample",
    client_name: Optional[str] = None,
    period_tested: Optional[str] = None,
    prepared_by: Optional[str] = None,
    reviewed_by: Optional[str] = None,
    workpaper_date: Optional[str] = None,
    source_document_title: Optional[str] = None,
    source_context_note: Optional[str] = None,
    fiscal_year_end: Optional[str] = None,
    resolved_framework: ResolvedFramework = ResolvedFramework.FASB,
    include_signoff: bool = False,
) -> bytes:
    """Generate a PDF memo for the evaluation phase (optionally with design context)."""
    return _generate_sampling_memo(
        design_result=design_result,
        evaluation_result=evaluation_result,
        filename=filename,
        client_name=client_name,
        period_tested=period_tested,
        prepared_by=prepared_by,
        reviewed_by=reviewed_by,
        workpaper_date=workpaper_date,
        source_document_title=source_document_title,
        source_context_note=source_context_note,
        fiscal_year_end=fiscal_year_end,
        resolved_framework=resolved_framework,
        include_signoff=include_signoff,
    )


def _generate_sampling_memo(
    design_result: Optional[dict[str, Any]],
    evaluation_result: Optional[dict[str, Any]],
    filename: str,
    client_name: Optional[str],
    period_tested: Optional[str],
    prepared_by: Optional[str],
    reviewed_by: Optional[str],
    workpaper_date: Optional[str],
    source_document_title: Optional[str] = None,
    source_context_note: Optional[str] = None,
    fiscal_year_end: Optional[str] = None,
    resolved_framework: ResolvedFramework = ResolvedFramework.FASB,
    include_signoff: bool = False,
) -> bytes:
    """Internal: generate the combined sampling memo PDF."""
    log_secure_operation("sampling_memo_start", f"Generating sampling memo for {filename}")

    is_evaluation = evaluation_result is not None

    # ─── Phase-specific title ─────────────────────────
    if is_evaluation:
        report_title = "STATISTICAL SAMPLING MEMO \u2014 EVALUATION"
    else:
        report_title = "STATISTICAL SAMPLING MEMO \u2014 DESIGN"

    def _body(memo: MemoContext) -> None:
        story, styles, doc_width = memo.story, memo.styles, memo.doc_width
        ref_number = memo.reference
        # ─── 1. Header ───────────────────────────────────────────
        build_memo_header(
            story,
            styles,
            doc_width,
            title=report_title,
            reference=ref_number,
            client_name=client_name,
        )

        # ─── 2. Scope ────────────────────────────────────────────
        method = _sampling_method_label(design_result, evaluation_result)
        _build_scope_section(
            story,
            styles,
            doc_width,
            filename=filename,
            source_document_title=source_document_title,
            period_tested=period_tested,
            method=method,
            resolved_framework=resolved_framework,
        )
        build_file_notes(story, styles, design_result or {})
        build_file_notes(story, styles, evaluation_result or {})

        # ─── 3. Design Parameters ────────────────────────────────
        if design_result:
            story.append(Paragraph("II. Design Parameters", styles["MemoSection"]))
            story.append(LedgerRule(doc_width))

            scope_lines = [
                create_leader_dots("Population Size", _given(design_result, "population_size", "{:,}".format)),
                create_leader_dots("Population Value", _given(design_result, "population_value", _dollars)),
            ]

            for line in scope_lines:
                story.append(Paragraph(line, styles["MemoLeader"]))

            # ─── Population value clarifying note ──────────
            pop_note = design_result.get("population_value_note")
            if pop_note:
                story.append(
                    Paragraph(
                        f"<i>{user_text(pop_note)}</i>",
                        styles["MemoBodySmall"],
                    )
                )
                story.append(Spacer(1, 4))

            confidence_lines = [
                create_leader_dots("Confidence Level", _given(design_result, "confidence_level", "{:.0%}".format)),
                create_leader_dots("Confidence Factor", _given(design_result, "confidence_factor", "{:.4f}".format)),
            ]
            for line in confidence_lines:
                story.append(Paragraph(line, styles["MemoLeader"]))

            # ─── Confidence factor derivation note ──────────
            conf_note = CONFIDENCE_FACTOR_NOTES.get(design_result.get("confidence_level") or 0)
            conf_factor = design_result.get("confidence_factor")
            if conf_note and conf_factor is not None:
                story.append(
                    Paragraph(
                        f"<i>Confidence factor: {user_text(conf_note)}. Per the Poisson distribution table used in MUS, "
                        f"the factor is derived as -ln(1 - confidence level).</i>",
                        styles["MemoBodySmall"],
                    )
                )
                story.append(Spacer(1, 4))

            tm_em_lines = [
                create_leader_dots("Tolerable Misstatement", _given(design_result, "tolerable_misstatement", _dollars)),
                create_leader_dots("Expected Misstatement", _given(design_result, "expected_misstatement", _dollars)),
            ]
            for line in tm_em_lines:
                story.append(Paragraph(line, styles["MemoLeader"]))

            interval = design_result.get("sampling_interval")
            if interval is not None:
                story.append(
                    Paragraph(create_leader_dots("Sampling Interval", f"${_usd(interval)}"), styles["MemoLeader"])
                )

            story.append(
                Paragraph(
                    create_leader_dots("Calculated Sample Size", _given(design_result, "calculated_sample_size", str)),
                    styles["MemoLeader"],
                )
            )
            story.append(
                Paragraph(
                    create_leader_dots("Actual Sample Size", _given(design_result, "actual_sample_size", str)),
                    styles["MemoLeader"],
                )
            )

            # ─── Sample size gap explanation ───────────────
            calc_size = design_result.get("calculated_sample_size") or 0
            actual_size = design_result.get("actual_sample_size") or 0
            if actual_size != calc_size and actual_size > 0 and calc_size > 0:
                diff = actual_size - calc_size
                hv_count = design_result.get("high_value_count", 0)
                rem_sample = design_result.get("remainder_sample_size", 0)
                strata = design_result.get("strata_summary", [])
                hv_threshold = ""
                if strata:
                    hv_threshold = strata[0].get("threshold", "")

                sample_size_note = design_result.get("sample_size_note")
                if sample_size_note:
                    note_text = sample_size_note
                elif hv_count > 0:
                    # The direction follows the sign, so a decrease from 291 to 207 never prints as an
                    # increase.
                    direction = "increased" if diff > 0 else "decreased"
                    note_text = (
                        f"Actual sample size {direction} from calculated {calc_size} to {actual_size} "
                        f"({diff:+d} items, {diff / calc_size:+.1%}) due to stratification. "
                        f"All {hv_count} items in the High Value stratum ({hv_threshold}) are tested "
                        f"100%, plus {rem_sample} items selected from the Remainder stratum via "
                        f"systematic interval selection ({hv_count} + {rem_sample} = {actual_size})."
                    )
                else:
                    note_text = (
                        f"Actual sample size ({actual_size}) differs from calculated size "
                        f"({calc_size}) by {diff:+d} items due to interval rounding."
                    )
                story.append(Paragraph(f"<i>{user_text(note_text)}</i>", styles["MemoBodySmall"]))
                story.append(Spacer(1, 4))

            story.append(Spacer(1, 8))

            # ─── TM Derivation Note (CONTENT-10) ──────────────────
            tm_value = design_result.get("tolerable_misstatement") or 0
            tm_text = f"The tolerable misstatement of ${_usd(tm_value)}" if tm_value else "The tolerable misstatement"
            story.append(Paragraph("<b>Tolerable Misstatement Derivation</b>", styles["MemoBody"]))
            story.append(
                Paragraph(
                    f"{tm_text} was entered by the practitioner "
                    "based on the engagement's overall materiality assessment. ISA 530 defines "
                    "tolerable misstatement as a monetary amount set by the auditor in respect of which "
                    "the auditor seeks an appropriate level of assurance that it is not exceeded by the "
                    "actual misstatement in the population; it applies performance materiality "
                    "(ISA 320) to a particular sampling procedure. The practitioner should document the basis for this amount "
                    "in the engagement's materiality workpaper (e.g., WP-MAT-001).",
                    styles["MemoBody"],
                )
            )
            story.append(Spacer(1, 8))

            # ─── Expected Misstatement Derivation ──────────
            em_value = design_result.get("expected_misstatement") or 0
            if em_value > 0:
                story.append(Paragraph("<b>Expected Misstatement Derivation</b>", styles["MemoBody"]))
                em_note = design_result.get("expected_misstatement_note")
                if em_note:
                    em_text = em_note
                elif tm_value > 0:
                    em_pct = em_value / tm_value * 100
                    em_text = (
                        f"The expected misstatement of ${_usd(em_value)} was entered by the practitioner. "
                        f"This represents {em_pct:.1f}% of tolerable misstatement (${_usd(tm_value)}), "
                        "which is a common planning estimate when no prior year misstatement history is "
                        "available. ISA 530 application material indicates that the expected misstatement "
                        "be based on the auditor's knowledge of the client, including misstatements "
                        "identified in prior periods. If prior year misstatement data is "
                        "available, it should be used to refine this estimate."
                    )
                else:
                    em_text = f"The expected misstatement of ${_usd(em_value)} was entered by the practitioner."
                story.append(Paragraph(em_text, styles["MemoBody"]))
                story.append(
                    Paragraph(
                        "The expansion factor depends only on the risk of incorrect acceptance "
                        "(AICPA Audit Sampling Guide) and scales the expected misstatement in "
                        "the sample-size formula: n = BV x RF / (TM - EM x EF).",
                        styles["MemoBody"],
                    )
                )
                story.append(Spacer(1, 8))

            # ─── Credit balances outside the MUS selection ───
            neg_count = design_result.get("mus_negative_excluded_count", 0) or 0
            if neg_count:
                neg_value = float(design_result.get("mus_negative_excluded_value", 0) or 0)
                story.append(Paragraph("<b>Credit Balances Not Covered by the Selection</b>", styles["MemoBody"]))
                story.append(
                    Paragraph(
                        f"{neg_count:,} item{'s' if neg_count != 1 else ''} with credit balances totalling "
                        f"${_usd(neg_value)} could not be selected: monetary unit sampling selects in proportion "
                        "to debit value. They are included in the population value above, but no sample item "
                        "represents them. The practitioner determines how to test them, for example as a "
                        "separate stratum for understatement.",
                        styles["MemoBody"],
                    )
                )
                story.append(Spacer(1, 8))

            # ─── Stratification Table ─────────────────────────────
            strata = design_result.get("strata_summary", [])
            if strata:
                story.append(Paragraph("III. Stratification", styles["MemoSection"]))
                story.append(LedgerRule(doc_width))

                strata_data = [["Stratum", "Threshold", "Count", "Value", "Sample"]]
                for s in strata:
                    strata_data.append(
                        [
                            s.get("stratum", ""),
                            s.get("threshold", ""),
                            str(s.get("count", 0)),
                            f"${_usd(s.get('total_value', 0))}",
                            str(s.get("sample_size", 0)),
                        ]
                    )

                strata_table = Table(
                    strata_data, colWidths=[1.6 * inch, 1.4 * inch, 0.7 * inch, 1.4 * inch, 0.7 * inch]
                )
                strata_table.setStyle(
                    TableStyle(
                        [
                            ("FONTNAME", (0, 0), (-1, 0), "Times-Bold"),
                            ("FONTNAME", (0, 1), (-1, -1), "Times-Roman"),
                            ("FONTSIZE", (0, 0), (-1, -1), 9),
                            ("TEXTCOLOR", (0, 0), (-1, 0), ClassicalColors.OBSIDIAN_DEEP),
                            ("LINEBELOW", (0, 0), (-1, 0), 1, ClassicalColors.OBSIDIAN_DEEP),
                            ("LINEBELOW", (0, 1), (-1, -1), 0.25, ClassicalColors.LEDGER_RULE),
                            ("ALIGN", (2, 0), (-1, -1), "RIGHT"),
                            ("TOPPADDING", (0, 0), (-1, -1), 4),
                            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                            ("LEFTPADDING", (0, 0), (0, -1), 0),
                        ]
                    )
                )
                story.append(strata_table)
                story.append(Spacer(1, 8))

        # ─── 4. Evaluation Results ────────────────────────────────
        if evaluation_result:
            section_num = (
                "IV" if design_result and design_result.get("strata_summary") else ("III" if design_result else "II")
            )
            story.append(Paragraph(f"{user_text(section_num)}. Evaluation Results", styles["MemoSection"]))
            story.append(LedgerRule(doc_width))

            # When the understatement bound is present, label the un-suffixed fields as the overstatement
            # side and print both. Absent (an older client), keep the single-bound labels rather than
            # printing a $0 bound.
            has_under = _has_understatement_bound(evaluation_result)
            side = " — Overstatements" if has_under else ""

            eval_lines = [
                create_leader_dots("Sample Size", str(evaluation_result.get("sample_size", 0))),
                create_leader_dots("Errors Found", str(evaluation_result.get("errors_found", 0))),
                create_leader_dots("Total Misstatement", f"${_usd(evaluation_result.get('total_misstatement', 0))}"),
                create_leader_dots(
                    f"Projected Misstatement{side}", f"${_usd(evaluation_result.get('projected_misstatement', 0))}"
                ),
                create_leader_dots("Basic Precision", f"${_usd(evaluation_result.get('basic_precision', 0))}"),
            ]

            if evaluation_result.get("incremental_allowance", 0) > 0:
                eval_lines.append(
                    create_leader_dots(
                        f"Incremental Allowance{side}",
                        f"${_usd(evaluation_result.get('incremental_allowance', 0))}",
                    )
                )

            eval_lines.append(
                create_leader_dots(
                    f"Upper Error Limit (UEL){side}",
                    f"${_usd(evaluation_result.get('upper_error_limit', 0))}",
                )
            )
            if has_under:
                eval_lines.append(
                    create_leader_dots(
                        "Projected Misstatement — Understatements",
                        f"${_usd(evaluation_result.get('understatement_projected_misstatement') or 0)}",
                    )
                )
                if (evaluation_result.get("understatement_incremental_allowance") or 0) > 0:
                    eval_lines.append(
                        create_leader_dots(
                            "Incremental Allowance — Understatements",
                            f"${_usd(evaluation_result.get('understatement_incremental_allowance') or 0)}",
                        )
                    )
                eval_lines.append(
                    create_leader_dots(
                        "Upper Error Limit (UEL) — Understatements",
                        f"${_usd(evaluation_result.get('understatement_upper_error_limit') or 0)}",
                    )
                )
            eval_lines.append(
                create_leader_dots(
                    "Tolerable Misstatement",
                    f"${_usd(evaluation_result.get('tolerable_misstatement', 0))}",
                )
            )

            for line in eval_lines:
                story.append(Paragraph(line, styles["MemoLeader"]))
            if has_under:
                story.append(
                    Paragraph(
                        "<i>Overstatements and understatements are evaluated separately, each with its "
                        "own upper error limit, and are not netted against each other (AICPA Audit "
                        "Sampling Guide). Basic precision applies to both. The result is UEL > TM if "
                        "either limit exceeds tolerable misstatement.</i>",
                        styles["MemoBodySmall"],
                    )
                )
            story.append(Spacer(1, 8))
            if evaluation_result.get("missing_audited_warning"):
                story.append(
                    Paragraph(
                        f"<b>Unassessed items:</b> {user_text(evaluation_result['missing_audited_warning'])}",
                        styles["MemoBody"],
                    )
                )
                story.append(Spacer(1, 8))
            _build_evaluated_strata(story, styles, doc_width, evaluation_result)

            # ─── Error Details Table (with Nature + Direction) ──
            errors = evaluation_result.get("errors", [])
            if errors:
                story.append(Paragraph("Error Details", styles["MemoSection"]))
                story.append(LedgerRule(doc_width))

                # Check if any error has nature/direction fields
                has_nature = any(e.get("error_nature") for e in errors)
                has_direction = any(e.get("direction") for e in errors)

                if has_nature or has_direction:
                    # 8-column table with Nature + Direction
                    error_data = [
                        ["#", "Item ID", "Recorded", "Audited", "Misstatement", "Tainting", "Nature", "Direction"]
                    ]
                    total_misstatement_sum = 0.0
                    all_directions = set()
                    for i, err in enumerate(errors[:20], 1):
                        nature = err.get("error_nature", "Not specified")
                        direction = err.get("direction", "")
                        if not direction:
                            if err.get("recorded_amount", 0) > err.get("audited_amount", 0):
                                direction = "Overstatement"
                            elif err.get("recorded_amount", 0) < err.get("audited_amount", 0):
                                direction = "Understatement"
                            else:
                                direction = "N/A"
                        all_directions.add(direction)
                        total_misstatement_sum += err.get("misstatement", 0)
                        error_data.append(
                            [
                                str(i),
                                Paragraph(user_text(str(err.get("item_id", ""))), styles["MemoTableCell"]),
                                f"${_usd(err.get('recorded_amount', 0))}",
                                f"${_usd(err.get('audited_amount', 0))}",
                                f"${_usd(err.get('misstatement', 0))}",
                                f"{err.get('tainting', 0):.1%}",
                                Paragraph(user_text(str(nature)), styles["MemoTableCell"]),
                                Paragraph(user_text(str(direction)), styles["MemoTableCell"]),
                            ]
                        )

                    # Totals row
                    dir_summary = (
                        "All overstated"
                        if all_directions == {"Overstatement"}
                        else ("All understated" if all_directions == {"Understatement"} else "Mixed")
                    )
                    error_data.append(
                        [
                            "",
                            Paragraph("<b>Total</b>", styles["MemoTableCell"]),
                            "",
                            "",
                            f"${_usd(total_misstatement_sum)}",
                            "",
                            "",
                            Paragraph(f"<b>{user_text(dir_summary)}</b>", styles["MemoTableCell"]),
                        ]
                    )

                    col_widths = [
                        0.25 * inch,
                        0.75 * inch,
                        0.85 * inch,
                        0.85 * inch,
                        0.85 * inch,
                        0.6 * inch,
                        0.95 * inch,
                        0.9 * inch,
                    ]
                    error_table = Table(error_data, colWidths=col_widths, repeatRows=1)
                    total_row_idx = len(error_data) - 1
                    error_table.setStyle(
                        TableStyle(
                            [
                                ("FONTNAME", (0, 0), (-1, 0), "Times-Bold"),
                                ("FONTNAME", (0, 1), (-1, -1), "Times-Roman"),
                                ("FONTSIZE", (0, 0), (-1, -1), 8),
                                ("TEXTCOLOR", (0, 0), (-1, 0), ClassicalColors.OBSIDIAN_DEEP),
                                ("LINEBELOW", (0, 0), (-1, 0), 1, ClassicalColors.OBSIDIAN_DEEP),
                                ("LINEBELOW", (0, 1), (-1, -2), 0.25, ClassicalColors.LEDGER_RULE),
                                (
                                    "LINEABOVE",
                                    (0, total_row_idx),
                                    (-1, total_row_idx),
                                    1,
                                    ClassicalColors.OBSIDIAN_DEEP,
                                ),
                                ("FONTNAME", (0, total_row_idx), (-1, total_row_idx), "Times-Bold"),
                                ("ALIGN", (2, 0), (5, -1), "RIGHT"),
                                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                                ("TOPPADDING", (0, 0), (-1, -1), 3),
                                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
                                ("LEFTPADDING", (0, 0), (0, -1), 0),
                            ]
                        )
                    )
                else:
                    # 6-column table (no nature/direction)
                    error_data = [["#", "Item ID", "Recorded", "Audited", "Misstatement", "Tainting"]]
                    total_misstatement_sum = 0.0
                    for i, err in enumerate(errors[:20], 1):
                        total_misstatement_sum += err.get("misstatement", 0)
                        error_data.append(
                            [
                                str(i),
                                Paragraph(user_text(str(err.get("item_id", ""))), styles["MemoTableCell"]),
                                f"${_usd(err.get('recorded_amount', 0))}",
                                f"${_usd(err.get('audited_amount', 0))}",
                                f"${_usd(err.get('misstatement', 0))}",
                                f"{err.get('tainting', 0):.1%}",
                            ]
                        )

                    # Totals row
                    error_data.append(
                        [
                            "",
                            Paragraph("<b>Total</b>", styles["MemoTableCell"]),
                            "",
                            "",
                            f"${_usd(total_misstatement_sum)}",
                            "",
                        ]
                    )

                    col_widths = [0.3 * inch, 1.2 * inch, 1.1 * inch, 1.1 * inch, 1.1 * inch, 0.8 * inch]
                    error_table = Table(error_data, colWidths=col_widths, repeatRows=1)
                    total_row_idx = len(error_data) - 1
                    error_table.setStyle(
                        TableStyle(
                            [
                                ("FONTNAME", (0, 0), (-1, 0), "Times-Bold"),
                                ("FONTNAME", (0, 1), (-1, -1), "Times-Roman"),
                                ("FONTSIZE", (0, 0), (-1, -1), 9),
                                ("TEXTCOLOR", (0, 0), (-1, 0), ClassicalColors.OBSIDIAN_DEEP),
                                ("LINEBELOW", (0, 0), (-1, 0), 1, ClassicalColors.OBSIDIAN_DEEP),
                                ("LINEBELOW", (0, 1), (-1, -2), 0.25, ClassicalColors.LEDGER_RULE),
                                (
                                    "LINEABOVE",
                                    (0, total_row_idx),
                                    (-1, total_row_idx),
                                    1,
                                    ClassicalColors.OBSIDIAN_DEEP,
                                ),
                                ("FONTNAME", (0, total_row_idx), (-1, total_row_idx), "Times-Bold"),
                                ("ALIGN", (2, 0), (-1, -1), "RIGHT"),
                                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                                ("TOPPADDING", (0, 0), (-1, -1), 3),
                                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
                                ("LEFTPADDING", (0, 0), (0, -1), 0),
                            ]
                        )
                    )

                story.append(error_table)

                if len(errors) > 20:
                    story.append(
                        Paragraph(
                            f"... and {user_text(len(errors) - 20)} additional errors.",
                            styles["MemoBodySmall"],
                        )
                    )
                story.append(Spacer(1, 8))

                # ─── Error Summary Statistics ────────────────
                _build_error_summary(story, styles, doc_width, evaluation_result)

            # ─── UEL Derivation ─────────────────────────────
            _build_uel_derivation(story, styles, doc_width, evaluation_result, design_result)

        # ─── 5. Methodology ──────────────────────────────────────
        next_num = _next_section_number(design_result, evaluation_result)
        story.append(Paragraph(f"{user_text(next_num)}. Methodology", styles["MemoSection"]))
        story.append(LedgerRule(doc_width))

        build_methodology_statement(
            story,
            styles,
            doc_width,
            tool_domain="statistical_sampling",
            framework=resolved_framework,
            domain_label="statistical sampling",
        )

        if method.startswith("Monetary"):
            methodology_text = (
                "Monetary Unit Sampling (MUS) was applied; the procedure is designed with reference to "
                "ISA 530 and PCAOB AS 2315. The sample was selected using systematic dollar-interval "
                "selection with a cryptographically secure random start (Python secrets module). "
                "Sample evaluation uses the Stringer bound method, which calculates the "
                "upper error limit as: Basic Precision + Projected Misstatement + "
                "Incremental Allowance for sampling risk. Basic precision (the zero-misstatement "
                "confidence factor multiplied by the sampling interval) is included even when no "
                "misstatement is found (AICPA Audit Sampling Guide). Overstatements and "
                "understatements are evaluated separately, each with its own upper error limit, "
                "and are not netted (AICPA Audit Sampling Guide). Understatement taintings are not "
                "capped at 100%; that is a Paciolus convention, not prescribed by the standard."
            )
        else:
            methodology_text = (
                "Simple random sampling was applied using Fisher-Yates shuffle with "
                "cryptographically secure random number generation (Python secrets module). "
                "Sample evaluation uses ratio estimation to project the sample misstatement "
                "rate to the population, separately for overstatements and understatements, which "
                "are not netted. ISA 530 and PCAOB AS 2315 require sampling risk to be considered "
                "even when no misstatement is found, so each upper error limit includes basic "
                "precision of Population Value × zero-misstatement confidence factor ÷ "
                "sample size. That formula adapts the AICPA Audit Sampling Guide's monetary-unit "
                "basic precision (confidence factor × sampling interval) by using the average "
                "value per sampled item as the interval; the adaptation, and the additional "
                "allowance of Projected Misstatement × confidence factor ÷ √n for "
                "misstatements found, are Paciolus conventions, not prescribed by the standard."
            )

        if evaluation_result and _strata_by_key(evaluation_result):
            methodology_text += (
                " The sample was stratified: items at or above the threshold were all tested and their "
                "misstatements enter each limit as found; projection, basic precision and the additional "
                "allowance apply to the sampled remainder only."
            )

        # Which methodology each step ran; the full records are the appendices.
        records = [
            (step, result["methodology"])
            for step, result in (("Sample design", design_result), ("Sample evaluation", evaluation_result))
            if result and result.get("methodology")
        ]
        for step, record in records:
            build_methodology_identity(story, styles, record, step=step if len(records) > 1 else "")

        story.append(Paragraph(methodology_text, styles["MemoBody"]))
        story.append(Spacer(1, 8))

        build_authoritative_reference_block(
            story,
            styles,
            doc_width,
            tool_domain="statistical_sampling",
            framework=resolved_framework,
            domain_label="statistical sampling",
        )

        # ─── 6. Conclusion / Status ───────────────────────────────
        if evaluation_result:
            next_num2 = _roman_after(next_num)
            story.append(Paragraph(f"{user_text(next_num2)}. Evaluation Result", styles["MemoSection"]))
            story.append(LedgerRule(doc_width))

            conclusion = evaluation_result.get("conclusion", "")
            detail = evaluation_result.get("conclusion_detail", "")
            uel = evaluation_result.get("upper_error_limit", 0)
            tm = evaluation_result.get("tolerable_misstatement", 0)
            conf_level = evaluation_result.get("confidence_level", 0.95)
            errors_found = evaluation_result.get("errors_found", 0)

            # ─── PASS/FAIL Visual Conclusion Block ──────────
            is_pass = conclusion == "pass"
            under_uel = (
                evaluation_result.get("understatement_upper_error_limit")
                if _has_understatement_bound(evaluation_result)
                else None
            )
            _build_pass_fail_block(
                story, styles, doc_width, is_pass, uel, tm, conf_level, errors_found, under_uel=under_uel
            )
            story.append(Spacer(1, 8))

            if is_pass:
                conclusion_label = "UEL Within Tolerable Misstatement"
                color = ClassicalColors.SAGE
            else:
                conclusion_label = "UEL Exceeds Tolerable Misstatement \u2014 Further Evaluation Required"
                color = ClassicalColors.CLAY

            story.append(
                Paragraph(
                    f'<font color="{user_text(color.hexval())}">{user_text(conclusion_label)}</font>',
                    styles["MemoSection"],
                )
            )
            story.append(Paragraph(user_text(detail), styles["MemoBody"]))
            story.append(Spacer(1, 6))

            # ─── Conditional correction status ───────────────
            correction_status = evaluation_result.get("correction_status")
            if correction_status == "confirmed":
                correction_note = evaluation_result.get("correction_note", "")
                story.append(
                    Paragraph(
                        f"<i>Management has indicated the identified errors were corrected in "
                        f"the subsequent period. {user_text(correction_note)}"
                        "Obtain written confirmation and the correcting journal entry reference "
                        "before relying on this assertion. Document in the engagement file "
                        "per ISA 450.</i>",
                        styles["MemoBody"],
                    )
                )
            else:
                story.append(
                    Paragraph(
                        "<i>Correction status: Not confirmed. Obtain management's response to "
                        "the identified errors and document whether correcting entries were "
                        "posted. See Next Steps \u2014 Step 1.</i>",
                        styles["MemoBody"],
                    )
                )

            story.append(Spacer(1, 12))
        elif design_result:
            next_num2 = _roman_after(next_num)
            story.append(Paragraph(f"{user_text(next_num2)}. Status", styles["MemoSection"]))
            story.append(LedgerRule(doc_width))
            story.append(
                Paragraph(
                    f"Sample of {user_text(design_result.get('actual_sample_size', 0))} items has been selected. "
                    "Evaluation pending \u2014 auditor must complete testing of selected items and "
                    "upload results for evaluation.",
                    styles["MemoBody"],
                )
            )
            story.append(Spacer(1, 12))

        # ─── 7. Sample Selection Preview (DESIGN ONLY) ────────────
        if design_result and not is_evaluation:
            selected_items = design_result.get("selected_items", [])
            if selected_items:
                preview_num = _roman_after(next_num2)

                actual_size = design_result.get("actual_sample_size") or len(selected_items)
                story.append(Paragraph(f"{user_text(preview_num)}. Sample Selection Preview", styles["MemoSection"]))
                story.append(LedgerRule(doc_width))

                preview_count = min(len(selected_items), 10)
                story.append(
                    Paragraph(
                        f"The following table shows the first {user_text(preview_count)} items selected for testing, "
                        f"sorted by sampling order. The complete sample of {user_text(actual_size)} items is available "
                        "as a CSV export from this report.",
                        styles["MemoBody"],
                    )
                )
                story.append(Spacer(1, 6))

                preview_data = [["#", "Item Ref", "Description", "Amount", "Stratum"]]
                for i, item in enumerate(selected_items[:10], 1):
                    preview_data.append(
                        [
                            str(i),
                            Paragraph(user_text(str(item.get("item_id", ""))), styles["MemoTableCell"]),
                            Paragraph(user_text(cell_text(item.get("description"))), styles["MemoTableCell"]),
                            f"${_usd(item.get('recorded_amount', 0))}",
                            _format_stratum(item.get("stratum", "")),
                        ]
                    )

                preview_table = Table(
                    preview_data,
                    colWidths=[0.3 * inch, 1.1 * inch, 2.2 * inch, 1.1 * inch, 1.1 * inch],
                    repeatRows=1,
                )
                preview_table.setStyle(TableStyle(ledger_table_style(extra=[("ALIGN", (3, 0), (3, -1), "RIGHT")])))
                story.append(preview_table)
                story.append(Spacer(1, 6))

                story.append(
                    Paragraph(
                        f"<i>Full sample listing ({user_text(actual_size)} items) should be exported and "
                        "provided to the client as a document request. Items are listed in "
                        "systematic selection order \u2014 the random start was generated using a "
                        "cryptographically secure method (Python secrets module) to ensure "
                        "a random selection; ISA 530 requires each sampling unit to have a chance of selection.</i>",
                        styles["MemoBodySmall"],
                    )
                )
                story.append(Spacer(1, 12))

        # ─── 8. Next Steps ─────────────────────────────────────────
        # Determine section number for Next Steps
        if not is_evaluation and design_result and design_result.get("selected_items"):
            next_steps_num = _roman_after(preview_num)
        elif evaluation_result or design_result:
            next_steps_num = _roman_after(next_num2)
        else:
            next_steps_num = _roman_after(next_num)

        story.append(Paragraph(f"{user_text(next_steps_num)}. Next Steps", styles["MemoSection"]))
        story.append(LedgerRule(doc_width))

        # ─── Evaluation-phase next steps ─────────────────
        if is_evaluation and evaluation_result is not None:
            eval_steps, intro_text = _build_evaluation_next_steps(evaluation_result, design_result)
            story.append(Paragraph(intro_text, styles["MemoBody"]))
            story.append(Spacer(1, 6))
            for eval_step in eval_steps:
                story.append(Paragraph(f"<b>{user_text(eval_step['title'])}</b>", styles["MemoBody"]))
                story.append(Paragraph(user_text(eval_step["body"]), styles["MemoBody"]))
                story.append(Spacer(1, 4))
        else:
            # Design-phase: population-type-specific steps
            pop_type = ""
            if design_result:
                pop_type = design_result.get("population_type", "")
            steps = NEXT_STEPS_BY_POPULATION_TYPE.get(pop_type.upper(), _NEXT_STEPS_GENERIC)

            actual_size = 0
            tm_value = 0.0
            if design_result:
                actual_size = design_result.get("actual_sample_size") or 0
                tm_value = design_result.get("tolerable_misstatement") or 0

            if pop_type and actual_size > 0:
                story.append(
                    Paragraph(
                        f"The following {user_text(actual_size)} items have been selected for "
                        f"{user_text(pop_type.upper())} balance testing using "
                        f"{user_text(method)}. To complete the sampling procedure:",
                        styles["MemoBody"],
                    )
                )
                story.append(Spacer(1, 6))

            for design_step in steps:
                story.append(Paragraph(f"<b>{user_text(design_step['title'])}</b>", styles["MemoBody"]))
                body = design_step["body"]
                if tm_value > 0 and "Tolerable Misstatement" in body:
                    body = body.replace(
                        "exceeds Tolerable Misstatement",
                        f"exceeds ${_usd(tm_value)} (Tolerable Misstatement)",
                    )
                story.append(Paragraph(body, styles["MemoBody"]))
                story.append(Spacer(1, 4))

        story.append(Spacer(1, 8))

        # ─── 9. Workpaper Signoff ─────────────────────────────────
        build_workpaper_signoff(
            story,
            styles,
            doc_width,
            prepared_by=prepared_by,
            reviewed_by=reviewed_by,
            workpaper_date=workpaper_date,
            include_signoff=include_signoff,
        )

        # ─── Intelligence Stamp ────────────────────────────────────
        build_intelligence_stamp(story, styles, client_name=client_name, period_tested=period_tested)

        # ─── 10. Disclaimer ────────────────────────────────────────
        build_disclaimer(
            story,
            styles,
            sources_tool="statistical_sampling",
            domain="statistical sampling",
            isa_reference=(
                f"{standard_label('ISA 530')} ({standard_from_registry('ISA 530').title}) "
                f"and {standard_label('AS 2315')}"
            ),
        )

        # ─── Appendix ──────────────────────────────────────────────
        for step, record in records:
            build_methodology_appendix(story, styles, doc_width, record, step=step if len(records) > 1 else "")

    pdf_bytes = render_memo(
        report_title,
        "SSM",
        _body,
        cover={
            "client_name": client_name or "",
            "engagement_period": period_tested or "",
            "source_document": filename,
            "source_document_title": source_document_title or "",
            "source_context_note": source_context_note or "",
            "fiscal_year_end": fiscal_year_end or "",
        },
    )

    log_secure_operation("sampling_memo_complete", f"Sampling memo generated ({len(pdf_bytes)} bytes)")
    return pdf_bytes


# ═══════════════════════════════════════════════════════════════
# Section Builders
# ---------------------------------------------------------------------------
# Sections built outside _generate_sampling_memo, each a builder over the same story.


def _sampling_method_label(design_result: Optional[dict[str, Any]], evaluation_result: Optional[dict[str, Any]]) -> str:
    """The method name the memo prints: from the design result, else the evaluation, else N/A."""
    result = design_result or evaluation_result
    if not result:
        return "N/A"
    return "Monetary Unit Sampling (MUS)" if result.get("method") == "mus" else "Simple Random Sampling"


def _build_scope_section(
    story: list,
    styles: dict,
    doc_width: float,
    *,
    filename: str,
    source_document_title: Optional[str],
    period_tested: Optional[str],
    method: str,
    resolved_framework: ResolvedFramework,
) -> None:
    """Section I: scope, source document, period, method and the standard scope statement."""
    story.append(Paragraph("I. Scope", styles["MemoSection"]))
    story.append(LedgerRule(doc_width))

    # Source document transparency
    source = source_line(source_document_title, filename)
    if source:
        story.append(Paragraph(source, styles["MemoLeader"]))

    scope_text = (
        "This memo documents statistical sampling procedures designed with reference to "
        f"{standard_label('ISA 530')} ({standard_from_registry('ISA 530').title}) and "
        f"{standard_label('AS 2315')} ({standard_from_registry('AS 2315').title}). "
    )
    if period_tested:
        scope_text += f"Period (entered by user): {user_text(period_tested)}. "
    scope_text += f"Sampling method: {method}."
    story.append(Paragraph(scope_text, styles["MemoBody"]))
    story.append(Spacer(1, 8))

    build_scope_statement(
        story,
        styles,
        doc_width,
        tool_domain="statistical_sampling",
        framework=resolved_framework,
        domain_label="statistical sampling",
    )


# ═══════════════════════════════════════════════════════════════


def _is_high_value(error: dict[str, Any]) -> bool:
    """An error of the high-value stratum: tested in full, so it is not projected."""
    return error.get("stratum") == "high_value"


def _strata_by_key(evaluation_result: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """The evaluated strata by key; empty for a sample that was not stratified."""
    return {row.get("stratum", ""): row for row in evaluation_result.get("strata") or []}


def _build_evaluated_strata(story: list, styles: dict, doc_width: float, evaluation_result: dict[str, Any]) -> None:
    """The two strata of a stratified sample: what each held, what was found, what it adds to each limit."""
    strata = _strata_by_key(evaluation_result)
    if not strata:
        return
    threshold = _usd(evaluation_result.get("stratification_threshold") or 0)
    labels = {
        "high_value": f"High value, ${threshold} or more (all tested)",
        "remainder": f"Remainder, below ${threshold} (sampled)",
    }
    header = [
        "Stratum",
        "Population",
        "Items",
        "Tested",
        "Over found",
        "Under found",
        "Over projected",
        "Under projected",
    ]
    data: list[list[Any]] = [[Paragraph(f"<b>{h}</b>", styles["MemoTableCell"]) for h in header]]
    for key, label in labels.items():
        row = strata.get(key, {})
        data.append(
            [
                Paragraph(user_text(label), styles["MemoTableCell"]),
                f"${_usd(row.get('population_value', 0))}",
                str(row.get("items_evaluated", 0)),
                f"${_usd(row.get('sample_value', 0))}",
                f"${_usd(row.get('overstatement_found', 0))}",
                f"${_usd(row.get('understatement_found', 0))}",
                f"${_usd(row.get('overstatement_projected', 0))}",
                f"${_usd(row.get('understatement_projected', 0))}",
            ]
        )
    table = Table(
        data, colWidths=[doc_width * w for w in (0.18, 0.13, 0.08, 0.13, 0.12, 0.12, 0.12, 0.12)], repeatRows=1
    )
    table.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 1), (-1, -1), "Times-Roman"),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("LINEBELOW", (0, 0), (-1, 0), 1, ClassicalColors.OBSIDIAN_DEEP),
                ("LINEBELOW", (0, 1), (-1, -1), 0.25, ClassicalColors.LEDGER_RULE),
                ("ALIGN", (1, 1), (-1, -1), "RIGHT"),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
                ("LEFTPADDING", (0, 0), (0, -1), 0),
            ]
        )
    )
    story.append(KeepTogether([Paragraph("Results by Stratum", styles["MemoSection"]), LedgerRule(doc_width), table]))
    story.append(
        Paragraph(
            "<i>Every item of the high-value stratum was tested, so its misstatements enter each limit as "
            "found, with no projection. Only the misstatements of the sampled items are projected, to the "
            "value of the remainder.</i>",
            styles["MemoBodySmall"],
        )
    )
    story.append(Spacer(1, 8))


def _build_pass_fail_block(
    story: list,
    styles: dict,
    doc_width: float,
    is_pass: bool,
    uel: float,
    tm: float,
    confidence_level: float,
    errors_found: int,
    under_uel: Optional[float] = None,
) -> None:
    """Render a prominent PASS/FAIL visual conclusion block.

    With ``under_uel`` supplied, both directions' limits are
    shown, each against TM. The comparison operator is computed per side
    (``<=`` passes, matching the engine) rather than inferred from the overall
    conclusion, which may be driven by the other side.
    """

    def _cmp(value: float) -> str:
        return "\u2264" if value <= tm else "&gt;"

    if is_pass:
        symbol = "\u2713"  # checkmark
        label = "UEL ≤ TM"
        border_color = ClassicalColors.SAGE
        text_color = ClassicalColors.SAGE
    else:
        symbol = "\u2717"  # X mark
        label = "UEL > TM"
        border_color = ClassicalColors.CLAY
        text_color = ClassicalColors.CLAY
    if under_uel is None:
        comparison = f"UEL ${_usd(uel)}  {_cmp(uel)}  TM ${_usd(tm)}"
    else:
        comparison = (
            f"Overstatement UEL ${_usd(uel)}  {_cmp(uel)}  TM ${_usd(tm)}<br/>"
            f"Understatement UEL ${_usd(under_uel)}  {_cmp(under_uel)}  TM ${_usd(tm)}"
        )

    conclusion_line = f"EVALUATION RESULT:  {symbol} {label}"
    detail_line = f"Confidence: {confidence_level:.0%}   |   Errors: {errors_found}"

    block_data = [
        [
            Paragraph(
                f'<font color="{user_text(text_color.hexval())}" size="12"><b>{user_text(conclusion_line)}</b></font>',
                styles["MemoBody"],
            )
        ],
        # Built above from figures and two operators, with its own line break: no user text.
        [Paragraph(f'<font size="10">{comparison}</font>', styles["MemoBody"])],
        [
            Paragraph(
                f'<font size="9" color="{user_text(ClassicalColors.OBSIDIAN_500.hexval())}">{user_text(detail_line)}</font>',
                styles["MemoBody"],
            )
        ],
    ]

    if not is_pass:
        block_data.append(
            [
                Paragraph(
                    '<font size="8" color="#616161">Expand sample or perform alternative procedures per ISA 530.15</font>',
                    styles["MemoBody"],
                )
            ]
        )

    block_table = Table(block_data, colWidths=[doc_width - 0.4 * inch])
    block_table.setStyle(
        TableStyle(
            [
                ("BOX", (0, 0), (-1, -1), 1.5, border_color),
                ("BACKGROUND", (0, 0), (-1, -1), ClassicalColors.OATMEAL_PAPER),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ("LEFTPADDING", (0, 0), (-1, -1), 12),
                ("RIGHTPADDING", (0, 0), (-1, -1), 12),
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
            ]
        )
    )
    story.append(block_table)


def _build_error_summary(
    story: list,
    styles: dict,
    doc_width: float,
    evaluation_result: dict[str, Any],
) -> None:
    """Error summary statistics block below error detail table."""
    errors = evaluation_result.get("errors", [])
    if not errors:
        return

    errors_found = evaluation_result.get("errors_found", len(errors))
    sample_size = evaluation_result.get("sample_size", 0)
    total_misstatement = evaluation_result.get("total_misstatement", 0)
    projected = evaluation_result.get("projected_misstatement", 0)
    expected = evaluation_result.get("expected_misstatement", 0)
    uel = evaluation_result.get("upper_error_limit", 0)
    tm = evaluation_result.get("tolerable_misstatement", 0)

    # Determine direction summary
    directions = set()
    natures = []
    largest_error = None
    largest_amount = 0
    for e in errors:
        d = e.get("direction", "")
        if not d:
            if e.get("recorded_amount", 0) > e.get("audited_amount", 0):
                d = "Overstatement"
            elif e.get("recorded_amount", 0) < e.get("audited_amount", 0):
                d = "Understatement"
        directions.add(d)
        if e.get("error_nature"):
            natures.append(e["error_nature"])
        m = abs(e.get("misstatement", 0))
        if m > largest_amount:
            largest_amount = m
            largest_error = e

    error_rate = errors_found / sample_size * 100 if sample_size > 0 else 0

    dir_text = (
        "Overstatements"
        if directions == {"Overstatement"}
        else ("Understatements" if directions == {"Understatement"} else "Mixed (over + under)")
    )

    story.append(Paragraph("<b>Error Summary</b>", styles["MemoBody"]))

    summary_lines = [
        create_leader_dots(
            "Errors Found", f"{errors_found} of {sample_size} items tested   ({error_rate:.1f}% error rate)"
        ),
        create_leader_dots("Total Actual Misstatement", f"${_usd(total_misstatement)}"),
        create_leader_dots("All errors", dir_text),
    ]

    # Nature summary
    if natures:
        from collections import Counter

        nature_counts = Counter(natures)
        nature_parts = [f"{n} ({c} of {len(natures)})" for n, c in nature_counts.most_common()]
        summary_lines.append(create_leader_dots("Error nature", "; ".join(nature_parts)))

    # Largest single error
    if largest_error:
        # Share of the gross (absolute) misstatement, so an
        # understatement does not shrink the denominator by netting.
        gross_misstatement = sum(abs(e.get("misstatement", 0) or 0) for e in errors)
        largest_pct = largest_amount / gross_misstatement * 100 if gross_misstatement > 0 else 0
        summary_lines.append(
            create_leader_dots(
                "Largest single error",
                f"{largest_error.get('item_id', '')}  ${_usd(largest_amount)}  "
                f"({largest_pct:.1f}% of gross misstatement)",
            )
        )

    # Projected vs expected
    has_under = _has_understatement_bound(evaluation_result)
    summary_lines.append(
        create_leader_dots(
            "Projected misstatement (overstatements)" if has_under else "Projected misstatement",
            f"${_usd(projected)}",
        )
    )
    if has_under:
        summary_lines.append(
            create_leader_dots(
                "Projected misstatement (understatements)",
                f"${_usd(evaluation_result.get('understatement_projected_misstatement') or 0)}",
            )
        )
    if expected > 0:
        diff = projected - expected
        direction_word = "above" if diff > 0 else "below"
        favorability = "unfavorable" if diff > 0 else "favorable"
        summary_lines.append(
            create_leader_dots(
                "Projection vs. expected",
                f"${_usd(abs(diff))} {direction_word} expected \u2014 {favorability}",
            )
        )

    # UEL headroom. Measured against the larger of the two
    # directions' limits — the one that governs the conclusion.
    if _has_understatement_bound(evaluation_result):
        uel = max(uel, evaluation_result.get("understatement_upper_error_limit") or 0)
    if tm > 0:
        headroom = tm - uel
        headroom_pct = uel / tm * 100
        remaining_pct = 100 - headroom_pct
        summary_lines.append(
            create_leader_dots(
                "UEL headroom",
                f"${_usd(tm)} - ${_usd(uel)} = ${_usd(headroom)}",
            )
        )
        summary_lines.append(
            create_leader_dots(
                "As % of TM",
                f"{headroom_pct:.1f}% of TM utilized   ({remaining_pct:.1f}% headroom)",
            )
        )

    for line in summary_lines:
        story.append(Paragraph(line, styles["MemoLeader"]))
    story.append(Spacer(1, 12))


def _build_uel_derivation(
    story: list,
    styles: dict,
    doc_width: float,
    evaluation_result: dict[str, Any],
    design_result: Optional[dict[str, Any]],
) -> None:
    """UEL derivation block showing the upper-error-limit computation.

    Derives each direction's limit separately when the result
    carries the understatement bound, and shows the random method's basic
    precision formula, which is non-zero for a sample with no misstatement found.
    """
    errors = evaluation_result.get("errors", [])
    # The engagement's own confidence level, never a fixed 95%.
    confidence_level = evaluation_result.get("confidence_level", 0.95) or 0.95
    bp = evaluation_result.get("basic_precision", 0)
    tm = evaluation_result.get("tolerable_misstatement", 0)
    is_random = evaluation_result.get("method", "mus") == "random"
    has_under = _has_understatement_bound(evaluation_result)
    strata = _strata_by_key(evaluation_result)
    remainder = strata.get("remainder", {})

    # Get sampling interval (MUS only — a simple random sample has none)
    si = 0.0
    if not is_random:
        if design_result:
            si = design_result.get("sampling_interval", 0) or 0
        if si == 0:
            si = evaluation_result.get("sampling_interval", 0) or 0

    conf_factor = 3.0
    if design_result:
        conf_factor = design_result.get("confidence_factor", 3.0) or 3.0

    method_label = "Ratio Estimation" if is_random else "Stringer Bound Method"
    story.append(Paragraph(f"<b>UEL Derivation ({user_text(method_label)})</b>", styles["MemoBody"]))
    story.append(Spacer(1, 4))

    # 1. Basic Precision — shared by both directions
    story.append(Paragraph("<b>1. Basic Precision</b>", styles["MemoBody"]))
    if is_random:
        population_value = evaluation_result.get("population_value", 0) or 0
        n = evaluation_result.get("sample_size", 0) or 0
        evaluated = evaluation_result.get("evaluated_count", 0) or 0
        if remainder:
            population_value = remainder.get("population_value", 0) or 0
            evaluated = remainder.get("items_evaluated", 0) or 0
            n = max(n - (strata.get("high_value", {}).get("items_evaluated", 0) or 0), 0)
        if evaluated and n:
            n = min(n, evaluated)
        story.append(
            Paragraph(
                "Formula: Remainder Value × Confidence Factor at 0 errors ÷ Items Sampled from the Remainder"
                if remainder
                else "Formula: Population Value × Confidence Factor at 0 errors ÷ Sample Size",
                styles["MemoBody"],
            )
        )
        # Print the arithmetic only when it reproduces the engine's figure: the
        # engine uses min(sample size, items actually evaluated), and an export
        # payload may not carry the evaluated count.
        if population_value > 0 and n > 0 and abs(population_value * conf_factor / n - bp) < 0.01:
            story.append(
                Paragraph(
                    f"Computation: ${_usd(population_value)} × {conf_factor:.4f} ÷ {user_text(n)} = ${_usd(bp)}",
                    styles["MemoBody"],
                )
            )
        else:
            story.append(Paragraph(f"Basic Precision = ${_usd(bp)}", styles["MemoBody"]))
        story.append(
            Paragraph(
                "<i>Sampling risk remains when no misstatement is found (ISA 530; PCAOB AS 2315), "
                "so a sample with no misstatement found still carries an upper error limit, and a smaller "
                "such sample carries a larger one. The AICPA Audit Sampling Guide's basic precision for a "
                "monetary-unit sample is the zero-misstatement confidence factor multiplied by the "
                "sampling interval; a simple random sample has no interval, so the average value "
                "per sampled item stands in for it. That adaptation is a Paciolus convention, not "
                "prescribed by the standard.</i>",
                styles["MemoBodySmall"],
            )
        )
    elif si > 0:
        bp_computed = si * conf_factor
        story.append(
            Paragraph(
                "Formula: Sampling Interval × Confidence Factor at 0 errors",
                styles["MemoBody"],
            )
        )
        story.append(
            Paragraph(
                f"Computation: ${_usd(si)} × {conf_factor:.4f} = ${_usd(bp_computed)}",
                styles["MemoBody"],
            )
        )
        story.append(
            Paragraph(
                "<i>Basic Precision represents the minimum precision achievable with "
                "this sample even if no errors are found. It equals the confidence "
                "factor multiplied by one sampling interval (AICPA Audit Sampling Guide).</i>",
                styles["MemoBodySmall"],
            )
        )
    else:
        story.append(Paragraph(f"Basic Precision = ${_usd(bp)}", styles["MemoBody"]))
    if has_under:
        story.append(
            Paragraph(
                "<i>Basic precision enters both the overstatement and the understatement limit.</i>",
                styles["MemoBodySmall"],
            )
        )
    story.append(Spacer(1, 6))

    # One block per direction. A result without the understatement bound (from an older client) is derived
    # as a single block over all errors.
    if has_under:
        sides = [
            (
                "Overstatements",
                [e for e in errors if _misstatement_direction(e) == "over"],
                evaluation_result.get("projected_misstatement", 0) or 0,
                evaluation_result.get("incremental_allowance", 0) or 0,
                evaluation_result.get("upper_error_limit", 0) or 0,
            ),
            (
                "Understatements",
                [e for e in errors if _misstatement_direction(e) == "under"],
                evaluation_result.get("understatement_projected_misstatement") or 0,
                evaluation_result.get("understatement_incremental_allowance") or 0,
                evaluation_result.get("understatement_upper_error_limit") or 0,
            ),
        ]
    else:
        sides = [
            (
                "",
                list(errors),
                evaluation_result.get("projected_misstatement", 0) or 0,
                evaluation_result.get("incremental_allowance", 0) or 0,
                evaluation_result.get("upper_error_limit", 0) or 0,
            )
        ]

    step = 2
    for label, side_errors, projected, incremental, uel in sides:
        suffix = f" — {label}" if label else ""

        # Projected Misstatement
        story.append(
            Paragraph(f"<b>{user_text(step)}. Projected Misstatement{user_text(suffix)}</b>", styles["MemoBody"])
        )
        step += 1
        if is_random and side_errors:
            found_in_full = sum(abs(e.get("misstatement", 0) or 0) for e in side_errors if _is_high_value(e))
            total = sum(abs(e.get("misstatement", 0) or 0) for e in side_errors if not _is_high_value(e))
            sample_value = (remainder or evaluation_result).get("sample_value", 0) or 0
            population_value = (remainder or evaluation_result).get("population_value", 0) or 0
            story.append(
                Paragraph(
                    "Formula: misstatement found in the high-value stratum + Σ |sampled misstatement| ÷ Sampled "
                    "Value × Remainder Value"
                    if remainder
                    else "Formula: Σ |misstatement| ÷ Sample Value × Population Value",
                    styles["MemoBody"],
                )
            )
            if remainder:
                sampled_part = (
                    f"${_usd(total)} ÷ ${_usd(sample_value)} × ${_usd(population_value)}"
                    if sample_value > 0
                    else "$0.00"
                )
                story.append(
                    Paragraph(
                        f"Computation: ${_usd(found_in_full)} + {sampled_part} = ${_usd(projected)}",
                        styles["MemoBody"],
                    )
                )
            elif sample_value > 0:
                story.append(
                    Paragraph(
                        f"Computation: ${_usd(total)} ÷ ${_usd(sample_value)} × "
                        f"${_usd(population_value)} = ${_usd(projected)}",
                        styles["MemoBody"],
                    )
                )
        elif side_errors and si > 0:
            # Sort by tainting desc (Stringer method)
            sorted_errors = sorted(side_errors, key=lambda e: e.get("tainting", 0), reverse=True)
            projected_sum = 0.0
            for i, err in enumerate(sorted_errors, 1):
                tainting = err.get("tainting", 0)
                item_id = err.get("item_id", f"Error {i}")
                if _is_high_value(err) or abs(err.get("recorded_amount", 0) or 0) >= si:
                    # Examined with certainty, not sampled — its actual misstatement enters as-is.
                    proj_amount = abs(err.get("misstatement", 0) or 0)
                    why = "high-value stratum" if _is_high_value(err) else "recorded amount at or above the interval"
                    story.append(
                        Paragraph(
                            f"Error {user_text(i)} ({user_text(item_id)}, {user_text(why)}, "
                            f"examined rather than sampled): actual misstatement ${_usd(proj_amount)}",
                            styles["MemoBody"],
                        )
                    )
                else:
                    proj_amount = tainting * si
                    story.append(
                        Paragraph(
                            f"Error {user_text(i)} ({user_text(item_id)}, tainting {tainting:.1%}): "
                            f"{tainting:.4f} × ${_usd(si)} = ${_usd(proj_amount)}",
                            styles["MemoBody"],
                        )
                    )
                projected_sum += proj_amount
            story.append(
                Paragraph(
                    f"Total Projected Misstatement{user_text(suffix)}: ${_usd(projected_sum)}",
                    styles["MemoBody"],
                )
            )
        else:
            story.append(Paragraph(f"Projected Misstatement = ${_usd(projected)}", styles["MemoBody"]))
        story.append(Spacer(1, 6))

        # Incremental Allowance
        if incremental > 0:
            story.append(
                Paragraph(f"<b>{user_text(step)}. Incremental Allowance{user_text(suffix)}</b>", styles["MemoBody"])
            )
            step += 1
            if is_random:
                story.append(
                    Paragraph(
                        "Formula: Misstatement Projected to the Remainder × Confidence Factor ÷ √(Items Sampled)"
                        if remainder
                        else "Formula: Projected Misstatement × Confidence Factor ÷ √(Sample Size)",
                        styles["MemoBody"],
                    )
                )
                story.append(
                    Paragraph(
                        f"Incremental Allowance = ${_usd(incremental)}. <i>This allowance for "
                        "misstatements found is a Paciolus convention, not prescribed by the "
                        "standard.</i>",
                        styles["MemoBody"],
                    )
                )
            elif side_errors and si > 0:
                story.append(
                    Paragraph(
                        "Formula: Σ (tainting × sampling interval × (incremental factor − 1.0))",
                        styles["MemoBody"],
                    )
                )
                story.append(
                    Paragraph(
                        f"<i>Per the Poisson reliability-factor series at "
                        f"{confidence_level:.0%} confidence, each successive error contributes a "
                        f"smaller incremental allowance, reflecting the diminishing marginal "
                        f"impact on the upper error limit. The factors are the first differences "
                        f"of that series, per {user_text(_FIGURE_SOURCE)}).</i>",
                        styles["MemoBodySmall"],
                    )
                )
                sampled = [
                    e for e in side_errors if not _is_high_value(e) and abs(e.get("recorded_amount", 0) or 0) < si
                ]
                sorted_errors = sorted(sampled, key=lambda e: e.get("tainting", 0), reverse=True)
                inc_sum = 0.0
                # The engagement's own confidence level, and the engine's
                # own increments — not a hardcoded 95% table.
                factors = _get_incremental_factors(confidence_level)
                for i, err in enumerate(sorted_errors):
                    tainting = err.get("tainting", 0)
                    item_id = err.get("item_id", f"Error {i + 1}")
                    factor = factors[i] if i < len(factors) else factors[-1]
                    inc_amount = tainting * si * max(factor - 1.0, 0.0)
                    inc_sum += inc_amount
                    story.append(
                        Paragraph(
                            f"Error {user_text(i + 1)} ({user_text(item_id)}): factor {factor:.2f} − 1.0 = {factor - 1.0:.2f}; "
                            f"{tainting:.4f} × ${_usd(si)} × {factor - 1.0:.2f} = ${_usd(inc_amount)}",
                            styles["MemoBody"],
                        )
                    )
                story.append(
                    Paragraph(f"Total Incremental Allowance{user_text(suffix)}: ${_usd(inc_sum)}", styles["MemoBody"])
                )
            else:
                story.append(Paragraph(f"Incremental Allowance = ${_usd(incremental)}", styles["MemoBody"]))
            story.append(Spacer(1, 6))

        # Upper Error Limit
        story.append(Paragraph(f"<b>{user_text(step)}. Upper Error Limit{user_text(suffix)}</b>", styles["MemoBody"]))
        step += 1
        if incremental > 0:
            formula = "UEL = Basic Precision + Projected Misstatement + Incremental Allowance"
            computation = f"UEL = ${_usd(bp)} + ${_usd(projected)} + ${_usd(incremental)} = ${_usd(uel)}"
        else:
            formula = "UEL = Basic Precision + Projected Misstatement"
            computation = f"UEL = ${_usd(bp)} + ${_usd(projected)} = ${_usd(uel)}"
        story.append(Paragraph(formula, styles["MemoBody"]))
        story.append(Paragraph(computation, styles["MemoBody"]))

        within = uel <= tm
        if label:
            verdict = "within tolerable misstatement" if within else "exceeds tolerable misstatement"
        else:
            verdict = "UEL ≤ TM" if within else "UEL > TM"
        color = ClassicalColors.SAGE if within else ClassicalColors.CLAY
        operator = "≤" if within else "&gt;"
        story.append(
            Paragraph(
                f'<font color="{user_text(color.hexval())}">UEL (${_usd(uel)}) {user_text(operator)} TM (${_usd(tm)}) → {user_text(verdict)}</font>',
                styles["MemoBody"],
            )
        )
        story.append(Spacer(1, 8))

    if has_under:
        story.append(
            Paragraph(
                "<i>The result is UEL > TM if either direction's upper error limit exceeds "
                "tolerable misstatement. The two directions are not netted (AICPA Audit "
                "Sampling Guide).</i>",
                styles["MemoBodySmall"],
            )
        )
    story.append(Spacer(1, 4))


# ═══════════════════════════════════════════════════════════════
# Helpers
# ═══════════════════════════════════════════════════════════════


def _format_stratum(stratum: str) -> str:
    """Format stratum value for display."""
    if stratum == "high_value":
        return "High Value"
    elif stratum == "remainder":
        return "Remainder"
    return stratum.replace("_", " ").title() if stratum else ""


def _next_section_number(
    design_result: Optional[dict],
    evaluation_result: Optional[dict],
) -> str:
    """Calculate the next Roman numeral section number."""
    n = 2  # After Scope (I)
    if design_result:
        n += 1  # Design Parameters (II)
        if design_result.get("strata_summary"):
            n += 1  # Stratification (III)
    if evaluation_result:
        n += 1  # Evaluation Results
        if evaluation_result.get("errors"):
            pass  # Error Details is a sub-section
    return _roman(n)


def _roman_after(current: str) -> str:
    """Return the next Roman numeral after the given one."""
    order = ["I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X"]
    try:
        idx = order.index(current)
        return order[idx + 1] if idx + 1 < len(order) else str(idx + 2)
    except ValueError:
        return current
