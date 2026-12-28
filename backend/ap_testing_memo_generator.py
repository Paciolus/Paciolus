"""
AP Testing Memo PDF Generator (Sprint 76, refactored Sprint 90, simplified Sprint 157)

Config-driven wrapper around shared memo template.
Domain: ISA 240 / ISA 500 / PCAOB AS 2401.
"""

from typing import Any, Optional

from reportlab.lib.units import inch
from reportlab.platypus import Spacer

from pdf import LedgerRule, create_leader_dots
from shared.drill_down import (
    build_drill_down_table,
    format_currency,
    safe_str_value,
)
from shared.follow_up_procedures import get_follow_up_procedure
from shared.framework_resolution import ResolvedFramework
from shared.high_severity_detail import csv_note, high_detail_tests, high_heading_counts, high_total
from shared.memo_template import TestingMemoConfig, _roman, generate_testing_memo
from shared.methodology_record import applicability_note, standard_from_registry, standard_label
from shared.parsing_helpers import safe_decimal
from shared.plurals import counted
from shared.safe_paragraph import Paragraph, user_text

AP_TEST_DESCRIPTIONS = {
    "exact_duplicate_payments": "Identifies payments with identical vendor, invoice number, amount, and payment date.",
    "missing_critical_fields": "Flags payments missing vendor name, amount, or payment date.",
    "check_number_gaps": "Flags gaps in sequential check numbering that may indicate voided or missing payments.",
    "round_dollar_amounts": "Flags payments at round dollar amounts that may indicate estimates or manipulation.",
    "payment_before_invoice": "Flags payments made before the invoice date, indicating prepayment errors or fraud.",
    "fuzzy_duplicate_payments": "Flags payments to the same vendor with matching amounts on different dates within {duplicate_days_window} of each other.",
    "invoice_number_reuse": "Flags invoice numbers that appear across multiple vendors, indicating possible fraud.",
    "unusual_payment_amounts": "Uses z-score analysis to identify statistically unusual amounts per vendor.",
    "weekend_payments": "Flags payments processed on weekends, indicating unauthorized or unusual activity.",
    "high_frequency_vendors": "Flags vendors receiving an unusually high number of payments in a single day.",
    "vendor_name_variations": "Flags similar vendor names that may indicate ghost vendors or deliberate misspellings.",
    "just_below_threshold": (
        "Flags payments within {threshold_proximity_pct} below an approval limit and same-vendor "
        "same-day splits. Approval limits applied: {approval_thresholds}. Confirm them against the "
        "client AP authorization matrix "
        "before drawing conclusions."
    ),
    "suspicious_descriptions": "Flags payments with descriptions containing fraud indicator keywords.",
    # Sprint 838: AP-T14 (Sprint 682) shipped without a memo description.
    "invoice_without_po": (
        "Flags payments of {round_amount_threshold} or more (the AP-T04 round-amount setting) "
        "that carry no PO Number. Payments without PO linkage are a screen "
        f"for billing-scheme risk, which the ACFE ({standard_from_registry('ACFE 2026').title}) discusses as a "
        "common occupational fraud scheme; a flag is not evidence of fraud. Skipped when no "
        "PO Number column is detected."
    ),
}

_AP_CONFIG = TestingMemoConfig(
    title="AP Payment Testing Memo",
    ref_prefix="APT",
    entry_label="Total Payments Tested",
    flagged_label="Payments Flagged (distinct payments)",
    flag_unit="payment",
    log_prefix="ap_memo",
    domain="AP payment testing",
    test_descriptions=AP_TEST_DESCRIPTIONS,
    methodology_intro=(
        "The following automated tests were applied to the AP payment register "
        f"with reference to professional auditing standards ({standard_label('ISA 240')}, {standard_label('ISA 500')}, "
        f"{standard_label('AS 2401')}):"
    ),
    isa_reference=(
        f"{standard_label('ISA 240')}, {standard_label('ISA 500')} ({standard_from_registry('ISA 500').title}), "
        f"and {standard_label('AS 2401')}"
    ),
    standards_note=applicability_note("ISA 240"),
    tool_domain="ap_payment_testing",
    tool="ap_testing",  # Sprint 887 (OUT-17): procedure library key
)


def _build_threshold_tables(
    story: list, styles: dict, doc_width: float, tr: dict[str, Any], flagged: list[dict[str, Any]]
) -> None:
    """The two findings of AP-T12: one payment just below a limit, and same-day payments that pass it together."""
    below: list[list[str]] = []
    split: list[list[str]] = []
    for fe in flagged:
        entry = fe.get("entry", {})
        details = fe.get("details") or {}
        limit = details.get("threshold")
        amount = entry.get("amount", 0)
        row = [
            safe_str_value(entry.get("vendor_name"), "")[:25],
            safe_str_value(entry.get("payment_date")),
            format_currency(amount),
        ]
        limit_text = "" if limit is None else format_currency(limit)
        if details.get("split_count"):
            split.append(
                [*row, str(details["split_count"]), format_currency(details.get("split_total", 0)), limit_text]
            )
        else:
            gap = "" if limit is None else format_currency(safe_decimal(limit) - abs(safe_decimal(amount)))
            below.append([*row, limit_text, gap])

    counts = high_heading_counts(tr, flagged)
    note = csv_note(tr)
    unlisted = high_total(tr, flagged) - len(flagged)
    if below:
        build_drill_down_table(
            story,
            styles,
            doc_width,
            title=f"Just-Below-Threshold: single payments below a limit ({len(below)} of the {counts})",
            headers=["Vendor", "Payment Date", "Amount Paid", "Threshold", "Below By"],
            rows=below,
            total_flagged=len(below) + (0 if split else unlisted),
            total_label="HIGH entries",
            csv_note=note,
            col_widths=[1.8 * inch, 0.9 * inch, 1.1 * inch, 1.1 * inch, 1.1 * inch],
            right_align_cols=[2, 3, 4],
        )
    if split:
        build_drill_down_table(
            story,
            styles,
            doc_width,
            title=f"Just-Below-Threshold: same-day payments that together pass a limit ({len(split)} of the {counts})",
            headers=["Vendor", "Payment Date", "Amount Paid", "Payments That Day", "Day Total", "Limit Passed"],
            rows=split,
            total_flagged=len(split) + unlisted,
            total_label="HIGH entries",
            csv_note=note,
            col_widths=[1.7 * inch, 0.9 * inch, 1.0 * inch, 1.1 * inch, 1.0 * inch, 1.0 * inch],
            right_align_cols=[2, 3, 4, 5],
        )


def _build_ap_extra_sections(
    story: list,
    styles: dict,
    doc_width: float,
    result: dict[str, Any],
    section_counter: int,
) -> int:
    """Build AP-specific drill-down sections (DRILL-02, DRILL-03).

    DRILL-02: High-severity payment detail tables for duplicate_payments,
    payment_before_invoice, just_below_threshold, invoice_reuse.
    DRILL-03: Vendor name variation pairs table.
    """
    test_results = result.get("test_results", [])

    has_detail = False

    # DRILL-02: High-severity payment detail
    detail_test_keys = {
        "exact_duplicate_payments",
        "fuzzy_duplicate_payments",
        "payment_before_invoice",
        "just_below_threshold",
        "invoice_number_reuse",
    }
    # Sprint 1018 (10D): the detail tests' HIGH entries, each by its own severity.
    detail_tests = high_detail_tests(test_results, keys=detail_test_keys)

    if detail_tests:
        section_label = _roman(section_counter)
        story.append(Paragraph(f"{user_text(section_label)}. High Severity Payment Detail", styles["MemoSection"]))
        story.append(LedgerRule(doc_width))
        has_detail = True

        for detail_idx, (tr, flagged) in enumerate(detail_tests):
            test_key = tr.get("test_key", "")
            counts = high_heading_counts(tr, flagged)
            high_n = high_total(tr, flagged)
            note = csv_note(tr)

            if test_key == "exact_duplicate_payments":
                rows = []
                for fe in flagged:
                    entry = fe.get("entry", {})
                    details = fe.get("details") or {}
                    # The test matches on the payment date too, so the copies share one date.
                    rows.append(
                        [
                            safe_str_value(entry.get("vendor_name"), "")[:25],
                            safe_str_value(entry.get("invoice_number")),
                            safe_str_value(entry.get("payment_date")),
                            safe_str_value(details.get("duplicate_count")),
                            format_currency(entry.get("amount", 0)),
                            safe_str_value(entry.get("check_number")),
                        ]
                    )
                build_drill_down_table(
                    story,
                    styles,
                    doc_width,
                    title=f"Exact Duplicate Payments ({counts})",
                    headers=["Vendor", "Invoice #", "Payment Date", "Times Paid", "Amount", "Check #"],
                    rows=rows,
                    total_flagged=high_n,
                    total_label="HIGH entries",
                    csv_note=note,
                    col_widths=[1.5 * inch, 0.9 * inch, 0.8 * inch, 0.8 * inch, 0.9 * inch, 0.7 * inch],
                    right_align_cols=[4],
                )
            elif test_key == "payment_before_invoice":
                rows = []
                for fe in flagged:
                    entry = fe.get("entry", {})
                    details = fe.get("details") or {}
                    rows.append(
                        [
                            safe_str_value(entry.get("vendor_name"), "")[:25],
                            safe_str_value(entry.get("invoice_number")),
                            safe_str_value(entry.get("invoice_date")),
                            safe_str_value(entry.get("payment_date")),
                            str(details.get("days_early", "")),
                            format_currency(entry.get("amount", 0)),
                        ]
                    )
                build_drill_down_table(
                    story,
                    styles,
                    doc_width,
                    title=f"Payment Before Invoice ({counts})",
                    headers=["Vendor", "Invoice #", "Invoice Date", "Payment Date", "Days Early", "Amount"],
                    rows=rows,
                    total_flagged=high_n,
                    total_label="HIGH entries",
                    csv_note=note,
                    col_widths=[1.5 * inch, 0.8 * inch, 0.8 * inch, 0.8 * inch, 0.7 * inch, 1.0 * inch],
                    right_align_cols=[4, 5],
                )
            elif test_key == "invoice_number_reuse":
                rows = []
                for fe in flagged:
                    entry = fe.get("entry", {})
                    details = fe.get("details") or {}
                    rows.append(
                        [
                            safe_str_value(entry.get("invoice_number")),
                            safe_str_value(details.get("vendor_1_name"), "")[:20],
                            format_currency(details.get("vendor_1_amount", 0)),
                            safe_str_value(details.get("vendor_1_date", "")),
                            safe_str_value(details.get("vendor_2_name"), "")[:20],
                            format_currency(details.get("vendor_2_amount", 0)),
                            safe_str_value(details.get("vendor_2_date", "")),
                        ]
                    )
                build_drill_down_table(
                    story,
                    styles,
                    doc_width,
                    title=f"Invoice Number Reuse ({counts})",
                    headers=["Invoice #", "Vendor A", "Amount A", "Date A", "Vendor B", "Amount B", "Date B"],
                    rows=rows,
                    total_flagged=high_n,
                    total_label="HIGH entries",
                    csv_note=note,
                    col_widths=[0.7 * inch, 1.2 * inch, 0.8 * inch, 0.7 * inch, 1.2 * inch, 0.8 * inch, 0.7 * inch],
                    right_align_cols=[2, 5],
                )
            elif test_key == "just_below_threshold":
                _build_threshold_tables(story, styles, doc_width, tr, flagged)
            else:
                # Generic high-severity detail table
                rows = []
                for fe in flagged:
                    entry = fe.get("entry", {})
                    rows.append(
                        [
                            safe_str_value(entry.get("vendor_name"), "")[:25],
                            safe_str_value(entry.get("invoice_number")),
                            safe_str_value(entry.get("invoice_date")),
                            safe_str_value(entry.get("payment_date")),
                            format_currency(entry.get("amount", 0)),
                            safe_str_value(entry.get("check_number")),
                        ]
                    )
                build_drill_down_table(
                    story,
                    styles,
                    doc_width,
                    title=f"{tr.get('test_name', test_key)} ({counts})",
                    headers=["Vendor", "Invoice #", "Invoice Date", "Payment Date", "Amount", "Check #"],
                    rows=rows,
                    total_flagged=high_n,
                    total_label="HIGH entries",
                    csv_note=note,
                    col_widths=[1.5 * inch, 0.9 * inch, 0.8 * inch, 0.8 * inch, 0.9 * inch, 0.7 * inch],
                    right_align_cols=[4],
                )

            # Suggested procedure below each table (Sprint 887: by tool and test, not position)
            procedure = get_follow_up_procedure("ap_testing", test_key)
            if procedure:
                story.append(Paragraph(f"<i>{user_text(procedure)}</i>", styles["MemoBodySmall"]))
                story.append(Spacer(1, 6))

    # DRILL-03: Vendor name variation pairs
    vendor_var_tests = [
        tr
        for tr in test_results
        if tr.get("test_key") == "vendor_name_variations"
        and tr.get("entries_flagged", 0) > 0
        and tr.get("flagged_entries")
    ]
    if vendor_var_tests:
        flagged = vendor_var_tests[0].get("flagged_entries", [])
        # Deduplicate pairs (each pair generates 2 flagged entries)
        seen_pairs: set[tuple[str, str]] = set()
        rows = []
        for fe in flagged:
            details = fe.get("details") or {}
            name_a = details.get("name_a", "")
            name_b = details.get("name_b", "")
            pair_key = tuple(sorted([name_a, name_b]))
            if pair_key in seen_pairs:
                continue
            seen_pairs.add(pair_key)
            similarity = details.get("similarity", 0)
            total_a = details.get("total_paid_a")
            total_b = details.get("total_paid_b")
            rows.append(
                [
                    # In full: the difference between the two names is the finding.
                    safe_str_value(name_a),
                    safe_str_value(name_b),
                    f"{similarity:.0%}" if isinstance(similarity, (int, float)) else safe_str_value(similarity),
                    "Not provided" if total_a is None else format_currency(total_a),
                    "Not provided" if total_b is None else format_currency(total_b),
                ]
            )

        # Sort by combined payment total descending, show top 5
        rows.sort(
            key=lambda r: -(safe_decimal(r[3]) + safe_decimal(r[4])),
        )
        total_pairs = len(rows)
        display_rows = rows[:5]

        if display_rows:
            if not has_detail:
                section_label = _roman(section_counter)
                story.append(Paragraph(f"{user_text(section_label)}. Payment Detail Analysis", styles["MemoSection"]))
                story.append(LedgerRule(doc_width))
                has_detail = True

            title_suffix = ", showing top 5 by total payment value" if total_pairs > 5 else ""
            build_drill_down_table(
                story,
                styles,
                doc_width,
                title=f"Vendor Name Variations ({counted(total_pairs, 'pair')}{title_suffix})",
                headers=["Vendor A", "Vendor B", "Similarity", "Total Paid A", "Total Paid B"],
                rows=display_rows,
                total_flagged=total_pairs,
                col_widths=[1.6 * inch, 1.6 * inch, 0.8 * inch, 1.3 * inch, 1.3 * inch],
                right_align_cols=[2, 3, 4],
            )
            procedure = get_follow_up_procedure("ap_testing", "vendor_name_variations")
            if procedure:
                story.append(Paragraph(f"<i>{user_text(procedure)}</i>", styles["MemoBodySmall"]))
                story.append(Spacer(1, 6))

    if has_detail:
        section_counter += 1

    # DRILL-04: Duplicate Payment Summary (Sprint 643)
    dup_summary = result.get("duplicate_payment_summary") or {}
    has_any_dup_signal = bool(dup_summary) and (
        dup_summary.get("exact_duplicate_count", 0) > 0 or dup_summary.get("fuzzy_duplicate_count", 0) > 0
    )
    if has_any_dup_signal:
        section_label = _roman(section_counter)
        story.append(
            Paragraph(f"{user_text(section_label)}. Duplicate Payment Recovery Summary", styles["MemoSection"])
        )
        story.append(LedgerRule(doc_width))

        recovery = dup_summary.get("recovery_value_total", 0.0) or 0.0
        distinct = dup_summary.get("distinct_flagged_payments", 0) or 0
        exact_n = dup_summary.get("exact_duplicate_count", 0) or 0
        fuzzy_n = dup_summary.get("fuzzy_duplicate_count", 0) or 0

        story.append(
            Paragraph(
                create_leader_dots(
                    "Estimated Recovery Value (excess payments)",
                    format_currency(recovery),
                ),
                styles["MemoLeader"],
            )
        )
        story.append(
            Paragraph(
                create_leader_dots("Distinct Flagged Payments", str(distinct)),
                styles["MemoLeader"],
            )
        )
        story.append(
            Paragraph(
                create_leader_dots(
                    "Exact / Fuzzy Duplicate Rows Flagged",
                    f"{user_text(exact_n)} / {user_text(fuzzy_n)}",
                ),
                styles["MemoLeader"],
            )
        )

        vendor_rates = dup_summary.get("vendor_rates") or []
        if vendor_rates:
            story.append(Spacer(1, 6))
            rows = [
                [
                    safe_str_value(v.get("vendor"), "")[:30],
                    str(v.get("duplicate_payments", 0)),
                    str(v.get("total_payments", 0)),
                    f"{(v.get('duplicate_rate') or 0) * 100:.1f}%",
                ]
                for v in vendor_rates
            ]
            build_drill_down_table(
                story,
                styles,
                doc_width,
                title=f"Top {len(vendor_rates)} Vendors by Duplicate Payment Rate",
                headers=["Vendor", "Duplicate", "Total", "Rate"],
                rows=rows,
                col_widths=[2.4 * inch, 1.0 * inch, 1.0 * inch, 1.0 * inch],
                right_align_cols=[1, 2, 3],
            )

        monthly = dup_summary.get("monthly_trend") or []
        if monthly:
            story.append(Spacer(1, 6))
            rows = [[m.get("month", ""), str(m.get("duplicate_payments", 0))] for m in monthly]
            build_drill_down_table(
                story,
                styles,
                doc_width,
                title="Duplicate Payments by Month",
                headers=["Month", "Flagged"],
                rows=rows,
                col_widths=[1.5 * inch, 1.0 * inch],
                right_align_cols=[1],
            )

        section_counter += 1

    return section_counter


def _build_ap_scope(
    story: list,
    styles: dict,
    doc_width: float,
    composite: dict[str, Any],
    data_quality: dict[str, Any],
    period_tested: Optional[str],
    *,
    source_document: Optional[str] = None,
    source_document_title: Optional[str] = None,
    dpo_data: Optional[dict[str, Any]] = None,
) -> None:
    """Build AP scope section with optional DPO metric."""
    from shared.memo_base import build_scope_section

    build_scope_section(
        story,
        styles,
        doc_width,
        composite,
        data_quality,
        entry_label="Total Payments Tested",
        period_tested=period_tested,
        source_document=source_document,
        source_document_title=source_document_title,
    )

    # DPO metric (IMPROVEMENT-03)
    if dpo_data and dpo_data.get("dpo") is not None:
        dpo_val = dpo_data["dpo"]
        story.append(
            Paragraph(
                create_leader_dots("Days Payable Outstanding (DPO)", f"{dpo_val:.1f} days"),
                styles["MemoLeader"],
            )
        )
        story.append(
            Paragraph(
                f"<i>A DPO of {dpo_val:.0f} days should be evaluated in the context of "
                f"the entity's industry and vendor payment terms. DPO norms vary significantly "
                f"by sector; confirm the appropriate benchmark for this client.</i>",
                styles["MemoBodySmall"],
            )
        )
        story.append(Spacer(1, 6))
    elif dpo_data and dpo_data.get("unavailable"):
        story.append(
            Paragraph(
                "<i>DPO calculation requires Trial Balance \u2014 upload TB to enable this metric.</i>",
                styles["MemoBodySmall"],
            )
        )
        story.append(Spacer(1, 6))


def generate_ap_testing_memo(
    ap_result: dict[str, Any],
    filename: str = "ap_testing",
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
    """Generate a PDF testing memo for AP testing results."""
    dpo_data = ap_result.get("dpo_data")

    def _scope_builder(story: Any, styles: Any, doc_width: Any, composite: Any, data_quality: Any, pt: Any) -> None:
        _build_ap_scope(
            story,
            styles,
            doc_width,
            composite,
            data_quality,
            pt,
            source_document=filename,
            source_document_title=source_document_title,
            dpo_data=dpo_data,
        )

    return generate_testing_memo(
        ap_result,
        _AP_CONFIG,
        filename=filename,
        client_name=client_name,
        period_tested=period_tested,
        prepared_by=prepared_by,
        reviewed_by=reviewed_by,
        workpaper_date=workpaper_date,
        source_document_title=source_document_title,
        source_context_note=source_context_note,
        fiscal_year_end=fiscal_year_end,
        build_scope=_scope_builder if dpo_data else None,
        build_extra_sections=_build_ap_extra_sections,
        resolved_framework=resolved_framework,  # Sprint 886 (OUT-18)
        include_signoff=include_signoff,
    )
