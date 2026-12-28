"""
Inventory Testing Memo PDF Generator (Sprint 118, simplified Sprint 157)

Config-driven wrapper around shared memo template.
Domain: IAS 2 / ISA 500 / ISA 540 / PCAOB AS 2501.

CONTENT-08: Duration Breakdown (slow-moving age buckets) and
Inventory Turnover note via build_extra_sections callback.
"""

from typing import Any, Optional

from reportlab.lib.units import inch
from reportlab.platypus import Spacer, Table, TableStyle

from pdf import LedgerRule
from shared.framework_resolution import ResolvedFramework
from shared.memo_template import TestingMemoConfig, _roman, generate_testing_memo
from shared.methodology_record import standard_citation, standard_from_registry, standard_label
from shared.report_styles import ledger_table_style
from shared.safe_paragraph import Paragraph, user_text

INV_TEST_DESCRIPTIONS = {
    "missing_fields": "Flags inventory entries missing critical register fields (identifier, quantity, cost or value), a data completeness indicator.",
    "negative_values": "Flags items with negative quantity, unit cost, or extended value, indicating data entry errors, returns, or adjustments requiring review.",
    "value_mismatch": "Flags items where quantity times unit cost differs from extended value by more than {value_mismatch_tolerance_pct} or by more than {value_mismatch_tolerance_abs}, indicating calculation or data integrity anomalies.",
    "unit_cost_outliers": "Uses z-score analysis to identify unit costs {cost_zscore_threshold} or more standard deviations from the population mean, an anomaly indicator for pricing data integrity.",
    "quantity_outliers": "Uses z-score analysis to identify quantities {qty_zscore_threshold} or more standard deviations from the population mean, an anomaly indicator for potential count errors or obsolete stock.",
    "slow_moving": "Flags items with no movement activity for more than {slow_moving_days}, an obsolescence indicator that bears on the write-down estimate the auditor evaluates under ISA 540 (not an NRV determination).",
    "category_concentration": "Flags concentration of more than {category_concentration_threshold_pct} of total inventory value in a single category, indicating potential valuation or diversification anomalies.",
    "duplicate_items": "Flags items with identical description and unit cost, indicating potential double-counting or duplicate record anomalies.",
    "zero_value_items": "Flags items with quantity on hand but zero value, indicating potential write-down anomalies or pricing data gaps (not an NRV conclusion).",
}

_INV_CONFIG = TestingMemoConfig(
    title="Inventory Register Analysis Memo",
    ref_prefix="INV",
    entry_label="Total Inventory Items Tested",
    flagged_label="Inventory Items Flagged (distinct items)",
    flag_unit="item",
    log_prefix="inv_memo",
    domain="inventory register analysis",
    test_descriptions=INV_TEST_DESCRIPTIONS,
    methodology_intro=(
        "The following automated tests were applied to the inventory register "
        "with reference to professional auditing standards "
        f"({standard_citation('ASC 330-10')}, "
        f"{standard_citation('ISA 500')}, {standard_citation('ISA 540')} \u2014 "
        "NRV estimation and obsolescence indicators, "
        f"{standard_citation('AS 2501')}). "
        "Results represent inventory anomaly indicators, not NRV adequacy conclusions:"
    ),
    isa_reference=(
        f"{standard_label('ISA 500')} ({standard_from_registry('ISA 500').title}) and {standard_label('ISA 540')}"
    ),
    tool_domain="inventory_testing",
    tool="inventory_testing",  # Sprint 887 (OUT-17): procedure library key
)


# =============================================================================
# CONTENT-08: Duration Breakdown & Inventory Turnover Note
# =============================================================================

_AGE_BUCKETS = [
    ("180\u2013365 days", 180, 365),
    ("365\u2013730 days", 365, 730),
    ("730+ days", 730, None),
]


def _build_inventory_extra_sections(
    story: list,
    styles: dict,
    doc_width: float,
    result: dict[str, Any],
    section_counter: int,
) -> int:
    """Build inventory-specific extra sections: Duration Breakdown and Turnover note.

    Returns the updated section_counter.
    """
    test_results = result.get("test_results", [])

    # Find the slow_moving test result to extract flagged entries
    slow_moving_flagged: list[dict] = []
    for tr in test_results:
        if tr.get("test_key") == "slow_moving":
            slow_moving_flagged = tr.get("flagged_entries", [])
            break

    has_duration = len(slow_moving_flagged) > 0

    if has_duration:
        # Group slow-moving items by age bucket
        buckets: dict[str, list[dict]] = {label: [] for label, _, _ in _AGE_BUCKETS}
        for fe in slow_moving_flagged:
            details = fe.get("details") or {}
            days = details.get("days_since_movement", 0)
            value = details.get("value", 0)
            entry = fe.get("entry", {})
            item_id = entry.get("item_id", "") or entry.get("description", "") or ""

            for label, low, high in _AGE_BUCKETS:
                if high is not None:
                    if low < days <= high:
                        buckets[label].append({"item": item_id, "days": days, "value": value})
                        break
                else:
                    if days > low:
                        buckets[label].append({"item": item_id, "days": days, "value": value})
                        break

        # Only render if at least one bucket has items
        non_empty_buckets = {k: v for k, v in buckets.items() if v}
        if non_empty_buckets:
            section_label = _roman(section_counter)
            story.append(
                Paragraph(
                    f"{user_text(section_label)}. Slow-Moving Inventory Duration Breakdown", styles["MemoSection"]
                )
            )
            story.append(LedgerRule(doc_width))
            story.append(
                Paragraph(
                    "The following table groups slow-moving inventory items by the duration "
                    "since their last recorded movement, providing an age-based risk stratification "
                    "that bears on the obsolescence estimate the auditor evaluates under ISA 540.",
                    styles["MemoBody"],
                )
            )
            story.append(Spacer(1, 6))

            headers = ["Age Bucket", "Items", "Total Value"]
            col_widths = [2.5 * inch, 1.5 * inch, 2.7 * inch]
            data: list[list] = [headers]

            for label, _, _ in _AGE_BUCKETS:
                items = buckets.get(label, [])
                count = len(items)
                total_value = sum(i.get("value", 0) for i in items)
                value_str = f"${total_value:,.2f}" if total_value >= 0 else f"-${abs(total_value):,.2f}"
                data.append([label, str(count), value_str])

            table = Table(data, colWidths=col_widths, repeatRows=1)
            table.setStyle(TableStyle(ledger_table_style(extra=[("ALIGN", (1, 0), (-1, -1), "RIGHT")])))
            story.append(table)
            story.append(Spacer(1, 8))
            section_counter += 1

    # Inventory Turnover Note (always rendered)
    section_label = _roman(section_counter)
    story.append(Paragraph(f"{user_text(section_label)}. Inventory Turnover", styles["MemoSection"]))
    story.append(LedgerRule(doc_width))
    story.append(
        Paragraph(
            "<b>Inventory Turnover:</b> Requires COGS input \u2014 not available from inventory register. "
            "To compute inventory turnover (COGS / Average Inventory), cost of goods sold data "
            "from the income statement must be provided separately. This analysis is limited to "
            "the inventory register data and cannot derive turnover metrics without external COGS input.",
            styles["MemoBody"],
        )
    )
    story.append(Spacer(1, 8))
    section_counter += 1

    return section_counter


def _build_risk_score_note(
    story: list,
    styles: dict,
    doc_width: float,
    result: dict[str, Any],
    _counter: int,
) -> int:
    """Add interpretive note when all tests flagged items but risk score is low."""
    composite = result.get("composite_score", {})
    test_results = result.get("test_results", [])

    tests_clear = sum(1 for tr in test_results if tr.get("entries_flagged", 0) == 0 and not tr.get("skipped", False))
    score = composite.get("score", 0)

    if tests_clear == 0 and score < 30 and len(test_results) > 0:
        # Sprint 1020 (10F): the counts, not a description of them the data may not support.
        sev = composite.get("flags_by_severity") or {}
        high, medium, low = (int(sev.get(k) or 0) for k in ("high", "medium", "low"))
        story.append(
            Paragraph(
                "<i>Although every test flagged items, the composite diagnostic score reflects weighted "
                f"severity, not test pass rate: of the {high + medium + low:,} flags, {high:,} are high, "
                f"{medium:,} medium and {low:,} low severity.</i>",
                styles["MemoBodySmall"],
            )
        )
        story.append(Spacer(1, 4))

    return _counter


def generate_inventory_testing_memo(
    inv_result: dict[str, Any],
    filename: str = "inventory_testing",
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
    """Generate a PDF testing memo for inventory testing results."""
    return generate_testing_memo(
        inv_result,
        _INV_CONFIG,
        filename=filename,
        client_name=client_name,
        period_tested=period_tested,
        prepared_by=prepared_by,
        reviewed_by=reviewed_by,
        workpaper_date=workpaper_date,
        source_document_title=source_document_title,
        source_context_note=source_context_note,
        fiscal_year_end=fiscal_year_end,
        build_extra_sections=_build_inventory_extra_sections,
        build_post_results=_build_risk_score_note,
        resolved_framework=resolved_framework,  # Sprint 886 (OUT-18)
        include_signoff=include_signoff,
    )
