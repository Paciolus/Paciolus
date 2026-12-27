"""
Revenue Testing Memo PDF Generator (Sprint 105, simplified Sprint 157,
enriched Sprint 501)

Config-driven wrapper around shared memo template.
Domain: ISA 240 / ISA 500 / PCAOB AS 2401 — presumed fraud risk in revenue recognition.

Sprint 501: Added high-severity detail tables (IMPROVEMENT-01), Benford/SSP notes
(IMPROVEMENT-02), revenue quality indicators (IMPROVEMENT-03), contra-revenue
ratio (IMPROVEMENT-04), dollar amounts in findings (BUG-03).
"""

from collections import Counter
from decimal import Decimal
from typing import Any, Optional

from reportlab.lib.units import inch
from reportlab.platypus import Spacer, Table, TableStyle

from pdf import LedgerRule, create_leader_dots
from shared.drill_down import (
    build_drill_down_table,
    format_currency,
    safe_str_value,
)
from shared.flag_listing import preparer_population_label
from shared.framework_resolution import ResolvedFramework
from shared.high_severity_detail import high_detail_tests, high_heading_counts, truncation_note
from shared.memo_base import benford_indicator_note, build_scope_section
from shared.memo_template import TestingMemoConfig, _roman, generate_testing_memo
from shared.methodology_record import applicability_note, standard_citation, standard_from_registry, standard_label
from shared.parsing_helpers import safe_decimal
from shared.report_styles import ledger_table_style
from shared.safe_paragraph import Paragraph, user_text

REVENUE_TEST_DESCRIPTIONS = {
    "large_manual_entries": (
        "Flags manual revenue entries of $50,000 or more (a fixed Paciolus default threshold, not "
        "performance materiality). Revenue is a presumed fraud risk under ISA 240."
    ),
    "year_end_concentration": (
        "Flags revenue concentrated in the last days of the period, a common revenue recognition anomaly indicator."
    ),
    "round_revenue_amounts": (
        "Flags revenue entries with round dollar amounts that may indicate estimated "
        "or manually entered values rather than actual contracted amounts."
    ),
    "sign_anomalies": (
        "Flags debit balances in revenue accounts (normally credit), indicating "
        "potential mispostings or contra-revenue entries requiring investigation."
    ),
    "unclassified_entries": ("Flags revenue entries missing account classification (unmapped to chart of accounts)."),
    "zscore_outliers": (
        "Uses z-score analysis to identify revenue transaction amounts that are "
        "statistically unusual relative to the other revenue entries in the population tested."
    ),
    "trend_variance": (
        "Compares the period\u2019s net revenue total with the prior-period total supplied "
        "by the auditor and flags a change above the configured percentage (Paciolus default 30%). "
        "Skipped when no prior-period total is provided."
    ),
    "concentration_risk": ("Flags single accounts representing a disproportionate share of total revenue."),
    "cutoff_risk": (
        "Flags revenue entries recorded within a configurable window of the "
        "period-end date, where timing of recognition is most susceptible to "
        "error or manipulation (ISA 240 cut-off fraud risk indicator)."
    ),
    "benford_law": ("Applies Benford\u2019s Law first-digit analysis to revenue transaction amounts."),
    "duplicate_entries": (
        "Flags revenue entries with identical amount, date, and account \u2014 potential duplicate postings."
    ),
    "contra_revenue_anomalies": (
        "Flags elevated returns/allowances relative to gross revenue, a fraud risk indicator."
    ),
    # Sprint 838: RT-09b and RT-17 (Sprint 683) shipped without memo descriptions.
    "prior_period_timing": (
        "Flags revenue entries recorded within a configurable window (Paciolus default 3 days) "
        "of the period-start date, where revenue belonging to the prior period may have been "
        "booked late. Distinct from the period-end cut-off test; skipped when the period "
        "boundaries cannot be determined."
    ),
    "contract_validity": (
        "Contract data completeness check informed by ASC 606 Step 1. Flags an entry that "
        "carries a contract ID without a performance obligation ID, a recognition method "
        "without a contract ID, or point-in-time recognition without an obligation "
        "satisfaction date. It checks only that these fields are populated; it does not "
        "evaluate whether a contract exists or is valid. Skipped when no contract-aware "
        "columns are detected."
    ),
    # Contract-aware tests (ASC 606 / IFRS 15 — Sprint 352)
    "recognition_before_satisfaction": (
        "Flags entries where available contract data suggests a performance "
        "obligation under ASC 606 may not have been satisfied prior to the "
        "recognition date."
    ),
    "missing_obligation_linkage": (
        "Flags revenue entries that carry a contract ID but no performance obligation ID, "
        "or a performance obligation ID but no contract ID, in the source data."
    ),
    "modification_treatment_mismatch": (
        "Flags contracts whose entries record more than one modification treatment, or "
        "only some of which record a modification. ASC 606 / IFRS 15 can require different "
        "treatments for different modifications, so a flag may warrant review rather than "
        "indicating non-compliance."
    ),
    "allocation_inconsistency": (
        "Flags contracts whose entries record more than one allocation basis, or record a "
        "basis on only some entries. ASC 606 / IFRS 15 permit different standalone selling "
        "price methods for different obligations, so a flag may warrant review rather than "
        "indicating non-compliance."
    ),
}

_REVENUE_CONFIG = TestingMemoConfig(
    title="Revenue Recognition Testing Memo",
    ref_prefix="RVT",
    entry_label="Total Revenue Entries Tested",
    flagged_label="Revenue Entries Flagged (distinct entries)",
    flag_unit="entry",
    log_prefix="revenue_memo",
    domain="revenue recognition testing",
    test_descriptions=REVENUE_TEST_DESCRIPTIONS,
    methodology_intro=(
        "The following automated tests were applied to the revenue GL extract "
        "with reference to professional auditing standards "
        f"({standard_citation('ISA 240')} \u2014 "
        "presumed fraud risk in revenue recognition, "
        f"{standard_citation('ISA 500')}, {standard_citation('AS 2401')}). "
        "Where contract data columns were detected, additional contract-aware tests "
        "were applied per ASC 606 / IFRS 15 revenue recognition standards. "
        "Results represent revenue anomaly indicators, not fraud detection conclusions:"
    ),
    isa_reference=(
        f"{standard_label('ISA 240')} (presumed fraud risk in revenue recognition) "
        f"and {standard_label('ISA 500')} ({standard_from_registry('ISA 500').title})"
    ),
    standards_note=applicability_note("ISA 240"),
    tool_domain="revenue_testing",
    tool="revenue_testing",  # Sprint 887 (OUT-17): procedure library key
)

_MAX_DETAIL_ROWS = 20

# ─────────────────────────────────────────────────────────────────────
# DETAIL PROCEDURES & TABLE TITLES (IMPROVEMENT-01)
# ─────────────────────────────────────────────────────────────────────

_DETAIL_PROCEDURES = {
    "cutoff_risk": (
        "For each flagged entry, inspect the underlying contract or delivery "
        "documentation. Confirm that the performance obligation under ASC 606-10-25-23 "
        "was satisfied prior to the period end. Entries lacking supporting evidence "
        "of satisfaction before period end should be assessed for potential deferral to "
        "the subsequent period."
    ),
    "recognition_before_satisfaction": (
        "Obtain contract documentation for each entry. Identify the specific "
        "performance obligation and confirm its satisfaction date. Where satisfied "
        "after recognition date, assess whether a correcting entry is required under "
        "ASC 606-10-25."
    ),
    "sign_anomalies": (
        "Confirm whether each debit represents a legitimate contra-revenue "
        "entry (return, allowance) or a misposting requiring correction."
    ),
    # Sprint 998: RT-08 groups by ledger account, not by customer, so the
    # procedure starts by finding out what the account holds.
    "concentration_risk": (
        "Obtain the customer-level detail behind each concentrated revenue account. "
        "Where one customer or contract carries most of it, assess whether that "
        "concentration calls for disclosure under ASC 275-10 and evaluate "
        "collectibility of the related receivables."
    ),
}

_DETAIL_TABLE_TITLES = {
    "cutoff_risk": "Cut-Off Risk \u2014 Entry Detail",
    "recognition_before_satisfaction": "Recognition Timing \u2014 Entry Detail",
    "sign_anomalies": "Sign Anomalies \u2014 Entry Detail",
    "concentration_risk": "Concentration Risk \u2014 Account Detail",
}


def _sum_flagged_amounts(flagged_entries: list[dict]) -> Decimal:
    """Sum absolute amounts from flagged entries."""
    total = Decimal("0")
    for fe in flagged_entries:
        entry = fe.get("entry", {})
        amt = entry.get("amount", 0)
        try:
            total += abs(safe_decimal(amt))
        except (TypeError, ValueError):
            pass
    return total


def _sum_flagged_amounts_once(test_results: list[dict]) -> Decimal:
    """Sum absolute amounts of the entries flagged by these tests, each source row once.

    Sprint 884 (OUT-23): a transaction flagged by two HIGH tests was added
    twice. Entries are keyed by ``row_number``; an entry without one (0 is the
    aggregate-finding sentinel) cannot be matched to a row, so it counts as
    its own item.
    """
    total = Decimal("0")
    seen_rows: set[int] = set()
    for tr in test_results:
        for fe in tr.get("flagged_entries", []):
            entry = fe.get("entry", {}) or {}
            row = entry.get("row_number")
            if isinstance(row, int) and row > 0:
                if row in seen_rows:
                    continue
                seen_rows.add(row)
            total += abs(safe_decimal(entry.get("amount", 0)))
    return total


def _sum_high_severity_entries_once(test_results: list[dict]) -> Decimal:
    """HIGH-severity entries of the listed flags, every test, each source row once, no aggregates."""
    entries = [
        {"flagged_entries": [fe for fe in tr.get("flagged_entries", []) if _is_high_entry(fe)]} for tr in test_results
    ]
    return _sum_flagged_amounts_once(entries)


def _is_high_entry(fe: dict[str, Any]) -> bool:
    return fe.get("severity") == "high" and not (fe.get("details") or {}).get("is_aggregate")


def high_severity_amount_of(result: dict[str, Any]) -> Decimal:
    """The High-Risk Entries amount: entries whose own severity is HIGH (Sprint 1017, decision 6).

    The engine computes it (``high_severity_amount``), counting HIGH round
    amounts the list cap left out. An export without the field (from a page
    loaded before Sprint 1017) is summed the same way from the flags it lists,
    which differs only when more than the cap of round amounts are HIGH.
    """
    figure = result.get("high_severity_amount")
    if figure is not None:
        return abs(safe_decimal(figure))
    return _sum_high_severity_entries_once(result.get("test_results", []))


def period_end_concentration_label(basis: Optional[dict[str, Any]]) -> str:
    """RT-02 heading from the period end and window the analysis applied (Sprint 998).

    The heading said "December" whatever the period end; a June year end was
    told to look at December. Without the basis (an older export) it says
    period end, which is true of every run.
    """
    if not isinstance(basis, dict):
        return "Period-End Revenue Concentration"
    days = basis.get("window_days")
    end = basis.get("period_end")
    if isinstance(days, int) and isinstance(end, str) and end:
        unit = "day" if days == 1 else "days"
        return f"Period-End Revenue Concentration (last {days} {unit} to {end})"
    return "Period-End Revenue Concentration"


_GROUPING_LABELS = {"account": "Account Concentration (largest revenue account)"}


def concentration_grouping_label(basis: Optional[dict[str, Any]]) -> str:
    """RT-08 heading from the grouping the analysis used (Sprint 998).

    RT-08 groups by ledger account. "Single-Customer Concentration" told a
    business with many customers in one revenue account that it depended on
    one customer. Without a basis the engine's only grouping, account, applies.
    """
    grouping = basis.get("grouping") if isinstance(basis, dict) else None
    return _GROUPING_LABELS.get(grouping or "account", _GROUPING_LABELS["account"])


# ─────────────────────────────────────────────────────────────────────
# SCOPE ENRICHMENTS (IMPROVEMENT-03)
# ─────────────────────────────────────────────────────────────────────


def _build_revenue_quality_indicators(
    story: list,
    styles: dict,
    doc_width: float,
    result: dict[str, Any],
) -> None:
    """IMPROVEMENT-03: Revenue Quality Indicators in Scope section.

    Sprint 884 (CEO 2026-11-30): figures come from the engine's totals, never
    from a test's details. The old fallback took whichever test detail carried a
    revenue figure first, and High-Risk Entries could print as 144% of total.
    Flagged amounts are absolute, so their share is of ``amount_tested`` (the
    absolute amount of every entry) and cannot exceed 100%. Without the engine
    totals (an export from an older client) the section is omitted.
    """
    total_revenue = float(result.get("total_revenue") or 0)
    amount_tested = float(result.get("amount_tested") or 0)
    if not total_revenue or not amount_tested:
        return

    # Compute HIGH-risk aggregate
    test_results = result.get("test_results", [])
    cutoff_amount = Decimal("0")
    period_end_amount = Decimal("0")
    period_end_pct = 0.0
    period_end_label = period_end_concentration_label(None)
    concentration_pct = 0.0
    concentration_amount = 0.0
    concentration_label = concentration_grouping_label(None)

    # Sprint 1017 (decision 6): entries by their own severity, from the engine's
    # figure (it counts HIGH round amounts beyond the list cap).
    high_risk_amount = high_severity_amount_of(result)

    for tr in test_results:
        test_key = tr.get("test_key", "")

        if test_key == "cutoff_risk" and tr.get("entries_flagged", 0) > 0:
            cutoff_amount = _sum_flagged_amounts(tr.get("flagged_entries", []))

        if test_key == "year_end_concentration" and tr.get("entries_flagged", 0) > 0:
            flagged = tr.get("flagged_entries", [])
            period_end_amount = _sum_flagged_amounts(flagged)
            period_end_label = period_end_concentration_label(tr.get("analysis_basis"))
            if flagged:
                details = flagged[0].get("details", {})
                period_end_pct = details.get("concentration_pct", 0)

        if test_key == "concentration_risk" and tr.get("entries_flagged", 0) > 0:
            flagged = tr.get("flagged_entries", [])
            concentration_label = concentration_grouping_label(tr.get("analysis_basis"))
            if flagged:
                details = flagged[0].get("details", {})
                concentration_pct = details.get("concentration_pct", 0)
                concentration_amount = total_revenue * concentration_pct

    story.append(Paragraph("Revenue Quality Indicators", styles["MemoSection"]))
    story.append(LedgerRule(doc_width))

    lines = [
        create_leader_dots("Gross Revenue (Period)", format_currency(total_revenue)),
    ]
    if high_risk_amount > 0:
        pct = float(high_risk_amount) / amount_tested
        lines.append(
            create_leader_dots(
                "High-Risk Entries (HIGH severity)",
                f"{format_currency(high_risk_amount)} ({pct:.1%} of amount tested)",
            )
        )
    if period_end_amount > 0:
        lines.append(
            create_leader_dots(
                period_end_label,
                f"{format_currency(period_end_amount)} ({period_end_pct:.1%} of total)"
                if period_end_pct
                else format_currency(period_end_amount),
            )
        )
    if cutoff_amount > 0:
        pct = float(cutoff_amount) / amount_tested
        lines.append(
            create_leader_dots(
                "Cut-Off Window Revenue",
                f"{format_currency(cutoff_amount)} ({pct:.1%} of amount tested)",
            )
        )
    if concentration_pct > 0:
        lines.append(
            create_leader_dots(
                concentration_label,
                f"{concentration_pct:.0%} (~{format_currency(concentration_amount)})",
            )
        )

    for line in lines:
        story.append(Paragraph(line, styles["MemoLeader"]))
    story.append(Spacer(1, 8))


# ─────────────────────────────────────────────────────────────────────
# POST-RESULTS: BENFORD/SSP NOTES & CONTRA-REVENUE RATIO (IMP-02, 04)
# ─────────────────────────────────────────────────────────────────────


def _build_post_results_notes(
    story: list,
    styles: dict,
    doc_width: float,
    result: dict[str, Any],
    _counter: int,
) -> int:
    """IMPROVEMENT-02: Benford/SSP pass notes. IMPROVEMENT-04: Contra ratio."""
    test_results = result.get("test_results", [])

    for tr in test_results:
        test_key = tr.get("test_key", "")

        # IMPROVEMENT-02: Benford pass note
        # Sprint 904 (A4): a factual indicator line, only for a test that ran.
        if test_key == "benford_law" and tr.get("entries_flagged", 0) == 0:
            note = benford_indicator_note(tr)
            if note:
                story.append(Paragraph(f"<i>{user_text(note)}</i>", styles["MemoBodySmall"]))
                story.append(Spacer(1, 4))

        # IMPROVEMENT-02: SSP Allocation pass note
        if test_key == "allocation_inconsistency" and tr.get("entries_flagged", 0) == 0:
            story.append(
                Paragraph(
                    "<i>SSP Allocation testing flagged no exceptions in transaction price "
                    "allocation across performance obligations.</i>",
                    styles["MemoBodySmall"],
                )
            )
            story.append(Spacer(1, 4))

    # IMPROVEMENT-04: Contra-revenue ratio
    for tr in test_results:
        if tr.get("test_key") == "contra_revenue_anomalies":
            flagged = tr.get("flagged_entries", [])
            # Extract ratio from details or flagged entries
            contra_total = 0.0
            gross_revenue = 0.0
            for fe in flagged:
                details = fe.get("details", {})
                if "contra_total" in details:
                    contra_total = details["contra_total"]
                if "gross_revenue" in details:
                    gross_revenue = details["gross_revenue"]
                break  # All entries share the same ratio

            # Also check result-level enrichment
            if not contra_total:
                contra_total = result.get("contra_revenue_total", 0)
            if not gross_revenue:
                gross_revenue = result.get("total_revenue", 0)

            if contra_total and gross_revenue:
                ratio = contra_total / gross_revenue
                if ratio < 0.02:
                    interp = "Within normal range \u2014 document as baseline for trend analysis."
                elif ratio <= 0.05:
                    interp = "Warrants inquiry into the nature of returns and allowances."
                else:
                    interp = (
                        "Elevated \u2014 assess for channel stuffing reversal or aggressive prior-period recognition."
                    )
                story.append(
                    Paragraph(
                        f"<i>Contra-Revenue Ratio: {user_text(format_currency(contra_total))} / "
                        f"{user_text(format_currency(gross_revenue))} gross revenue = {ratio:.1%}. "
                        f"{user_text(interp)}</i>",
                        styles["MemoBodySmall"],
                    )
                )
                story.append(Spacer(1, 4))
            break

    return _counter


# ─────────────────────────────────────────────────────────────────────
# HIGH SEVERITY DETAIL TABLES (IMPROVEMENT-01)
# ─────────────────────────────────────────────────────────────────────


def _build_cutoff_table(
    story: list,
    styles: dict,
    flagged_entries: list[dict],
) -> None:
    """Render Cut-Off Risk entry detail table, sorted by date descending."""
    table_data = [["Entry Ref", "Date", "Account", "Amount", "Customer", "Days to Year-End"]]

    # Sort by date descending
    sorted_entries = sorted(
        flagged_entries,
        key=lambda fe: fe.get("entry", {}).get("date", "") or "",
        reverse=True,
    )

    for fe in sorted_entries[:_MAX_DETAIL_ROWS]:
        entry = fe.get("entry", {})
        details = fe.get("details") or {}
        # Compute days from boundary
        days_from = details.get("days_from_boundary")
        if days_from is None:
            entry_date_str = details.get("entry_date") or entry.get("date")
            period_end_str = details.get("period_end")
            if entry_date_str and period_end_str:
                try:
                    from datetime import datetime

                    ed = datetime.strptime(str(entry_date_str)[:10], "%Y-%m-%d")
                    pe = datetime.strptime(str(period_end_str)[:10], "%Y-%m-%d")
                    days_from = abs((ed - pe).days)
                except (ValueError, TypeError):
                    days_from = None

        customer = safe_str_value(entry.get("description"), "")[:20]
        # Display absolute amount — sign convention not meaningful in cut-off detail context
        display_amount = abs(entry.get("amount", 0)) if isinstance(entry.get("amount"), (int, float)) else 0
        table_data.append(
            [
                Paragraph(user_text(safe_str_value(entry.get("reference"))), styles["MemoTableCell"]),
                Paragraph(user_text(safe_str_value(entry.get("date"))), styles["MemoTableCell"]),
                Paragraph(user_text(safe_str_value(entry.get("account_name"), "")[:20]), styles["MemoTableCell"]),
                Paragraph(format_currency(display_amount), styles["MemoTableCell"]),
                Paragraph(user_text(customer), styles["MemoTableCell"]),
                Paragraph(str(days_from) if days_from is not None else "\u2014", styles["MemoTableCell"]),
            ]
        )

    style_cmds = ledger_table_style() + [
        ("ALIGN", (3, 0), (3, -1), "RIGHT"),
        ("ALIGN", (5, 0), (5, -1), "RIGHT"),
    ]
    table = Table(
        table_data,
        colWidths=[0.9 * inch, 0.8 * inch, 1.2 * inch, 1.0 * inch, 1.3 * inch, 1.0 * inch],
        repeatRows=1,
    )
    table.setStyle(TableStyle(style_cmds))
    story.append(table)


def _build_recognition_table(
    story: list,
    styles: dict,
    flagged_entries: list[dict],
) -> None:
    """Render Recognition Timing entry detail table."""
    table_data = [["Entry Ref", "Date", "Account", "Amount", "Obligation Concern"]]

    for fe in flagged_entries[:_MAX_DETAIL_ROWS]:
        entry = fe.get("entry", {})
        concern = fe.get("issue", "")
        table_data.append(
            [
                Paragraph(user_text(safe_str_value(entry.get("reference"))), styles["MemoTableCell"]),
                Paragraph(user_text(safe_str_value(entry.get("date"))), styles["MemoTableCell"]),
                Paragraph(user_text(safe_str_value(entry.get("account_name"), "")[:20]), styles["MemoTableCell"]),
                Paragraph(format_currency(entry.get("amount", 0)), styles["MemoTableCell"]),
                Paragraph(user_text(concern[:60] if concern else "\u2014"), styles["MemoTableCell"]),
            ]
        )

    style_cmds = ledger_table_style() + [("ALIGN", (3, 0), (3, -1), "RIGHT")]
    table = Table(
        table_data,
        colWidths=[0.9 * inch, 0.8 * inch, 1.0 * inch, 1.0 * inch, 2.5 * inch],
        repeatRows=1,
    )
    table.setStyle(TableStyle(style_cmds))
    story.append(table)


def _build_sign_anomalies_table(
    story: list,
    styles: dict,
    flagged_entries: list[dict],
) -> None:
    """Render Sign Anomalies entry detail table."""
    table_data = [["Entry Ref", "Date", "Account", "Debit Amount", "Expected Normal", "Description"]]

    for fe in flagged_entries[:_MAX_DETAIL_ROWS]:
        entry = fe.get("entry", {})
        table_data.append(
            [
                Paragraph(user_text(safe_str_value(entry.get("reference"))), styles["MemoTableCell"]),
                Paragraph(user_text(safe_str_value(entry.get("date"))), styles["MemoTableCell"]),
                Paragraph(user_text(safe_str_value(entry.get("account_name"), "")[:18]), styles["MemoTableCell"]),
                Paragraph(format_currency(entry.get("amount", 0)), styles["MemoTableCell"]),
                Paragraph("Credit", styles["MemoTableCell"]),
                Paragraph(user_text(safe_str_value(entry.get("description"), "")[:25]), styles["MemoTableCell"]),
            ]
        )

    style_cmds = ledger_table_style() + [("ALIGN", (3, 0), (3, -1), "RIGHT")]
    table = Table(
        table_data,
        colWidths=[0.8 * inch, 0.7 * inch, 1.1 * inch, 1.0 * inch, 0.9 * inch, 1.7 * inch],
        repeatRows=1,
    )
    table.setStyle(TableStyle(style_cmds))
    story.append(table)


def _build_concentration_table(
    story: list,
    styles: dict,
    flagged_entries: list[dict],
) -> None:
    """Render Concentration Risk account detail table (RT-08 groups by account)."""
    # Group by account to show one row per concentrated account
    seen_accounts: dict[str, dict] = {}
    for fe in flagged_entries:
        entry = fe.get("entry", {})
        details = fe.get("details", {})
        acct = details.get("account", entry.get("account_name", "Unknown"))
        if acct not in seen_accounts:
            seen_accounts[acct] = {
                "total": details.get("account_total", abs(entry.get("amount", 0))),
                "pct": details.get("concentration_pct", 0),
                "accounts": entry.get("account_name", ""),
            }

    table_data = [["Revenue Account", "Total Revenue", "% of Total Revenue", "Revenue Accounts"]]

    for acct, info in list(seen_accounts.items())[:_MAX_DETAIL_ROWS]:
        table_data.append(
            [
                Paragraph(user_text(acct), styles["MemoTableCell"]),
                Paragraph(format_currency(info["total"]), styles["MemoTableCell"]),
                Paragraph(f"{info['pct']:.0%}" if info["pct"] else "\u2014", styles["MemoTableCell"]),
                Paragraph(user_text(info["accounts"][:20] if info["accounts"] else "\u2014"), styles["MemoTableCell"]),
            ]
        )

    style_cmds = ledger_table_style() + [
        ("ALIGN", (1, 0), (2, -1), "RIGHT"),
    ]
    table = Table(
        table_data,
        colWidths=[2.0 * inch, 1.5 * inch, 1.5 * inch, 1.2 * inch],
        repeatRows=1,
    )
    table.setStyle(TableStyle(style_cmds))
    story.append(table)


_DETAIL_TABLE_BUILDERS = {
    "cutoff_risk": _build_cutoff_table,
    "recognition_before_satisfaction": _build_recognition_table,
    "sign_anomalies": _build_sign_anomalies_table,
    "concentration_risk": _build_concentration_table,
}


def _build_high_severity_detail(
    story: list,
    styles: dict,
    doc_width: float,
    result: dict[str, Any],
    section_counter: int,
) -> int:
    """IMPROVEMENT-01: Build High Severity Entry Detail section.

    Renders one table per HIGH severity test with flagged records.
    Also includes preparer concentration analysis (DRILL-06).
    """
    test_results = result.get("test_results", [])

    # Sprint 1018 (10D): tests with HIGH entries, each entry by its own severity.
    high_tests = high_detail_tests(test_results)

    has_detail = False

    if high_tests:
        label = _roman(section_counter)
        story.append(Paragraph(f"{user_text(label)}. High Severity Entry Detail", styles["MemoSection"]))
        story.append(LedgerRule(doc_width))
        has_detail = True

        for tr, flagged in high_tests:
            test_key = tr.get("test_key", "")
            count = high_heading_counts(tr, flagged)

            title = _DETAIL_TABLE_TITLES.get(
                test_key,
                f"{tr.get('test_name', '')} \u2014 Entry Detail",
            )
            story.append(Paragraph(f"<b>{user_text(title)} ({user_text(count)})</b>", styles["MemoBody"]))
            story.append(Spacer(1, 4))

            if not flagged:
                # BUG-007: entries_flagged > 0 but flagged_entries not populated
                story.append(
                    Paragraph(
                        f"<i>No entry-level detail available for: {user_text(title)}</i>",
                        styles["MemoBodySmall"],
                    )
                )
                continue

            builder = _DETAIL_TABLE_BUILDERS.get(test_key)
            if builder:
                builder(story, styles, flagged)
            else:
                # BUG-007 fix: generic detail table for tests without a dedicated builder
                gen_data = [
                    [
                        Paragraph("Reference", styles["MemoTableHeader"]),
                        Paragraph("Date", styles["MemoTableHeader"]),
                        Paragraph("Issue", styles["MemoTableHeader"]),
                        Paragraph("Amount", styles["MemoTableHeader"]),
                    ]
                ]
                for fe in flagged[:_MAX_DETAIL_ROWS]:
                    entry = fe.get("entry", {})
                    gen_data.append(
                        [
                            Paragraph(user_text(safe_str_value(entry.get("reference"))), styles["MemoTableCell"]),
                            Paragraph(user_text(safe_str_value(entry.get("date"))), styles["MemoTableCell"]),
                            Paragraph(user_text(str(fe.get("issue", ""))), styles["MemoTableCell"]),
                            Paragraph(format_currency(entry.get("amount", 0)), styles["MemoTableCell"]),
                        ]
                    )
                gen_table = Table(
                    gen_data,
                    colWidths=[1.3 * inch, 1.0 * inch, 2.5 * inch, 1.2 * inch],
                    repeatRows=1,
                )
                gen_table.setStyle(TableStyle(ledger_table_style() + [("ALIGN", (3, 0), (3, -1), "RIGHT")]))
                story.append(gen_table)

            # Sprint 1020 (10F): a cut table says how many of the test's HIGH entries it shows.
            note = truncation_note(tr, flagged, _MAX_DETAIL_ROWS) if test_key not in ("concentration_risk",) else None
            if note:
                story.append(Paragraph(f"<i>{user_text(note)}</i>", styles["MemoBodySmall"]))
            procedure = _DETAIL_PROCEDURES.get(test_key, "")
            if procedure:
                story.append(Paragraph(f"<i>{user_text(procedure)}</i>", styles["MemoBodySmall"]))

            story.append(Spacer(1, 8))

    # DRILL-06: Preparer concentration
    preparer_flagged: Counter[str] = Counter()
    total_flagged_with_preparer = 0
    total_flagged_count = 0

    for tr in test_results:
        for fe in tr.get("flagged_entries", []):
            total_flagged_count += 1
            posted_by = (fe.get("entry") or {}).get("posted_by")
            if posted_by:
                total_flagged_with_preparer += 1
                preparer_flagged[posted_by] += 1

    if total_flagged_count > 0 and total_flagged_with_preparer / total_flagged_count >= 0.6:
        if not has_detail:
            label = _roman(section_counter)
            story.append(Paragraph(f"{user_text(label)}. High Severity Entry Detail", styles["MemoSection"]))
            story.append(LedgerRule(doc_width))
            has_detail = True

        story.append(
            Paragraph(
                f"{user_text(total_flagged_with_preparer)} of {user_text(total_flagged_count)} "
                f"{preparer_population_label(test_results)} "
                f"({total_flagged_with_preparer / total_flagged_count:.0%}) include preparer identification:",
                styles["MemoBody"],
            )
        )
        story.append(Spacer(1, 4))

        rows = []
        for name, flagged_count in preparer_flagged.most_common(5):
            flag_rate = flagged_count / total_flagged_with_preparer if total_flagged_with_preparer > 0 else 0
            rows.append([name, str(flagged_count), f"{flag_rate:.1%}"])

        build_drill_down_table(
            story,
            styles,
            doc_width,
            title="",
            headers=["Preparer", "Flagged Entries", "% of Flagged"],
            rows=rows,
            col_widths=[3.0 * inch, 1.5 * inch, 2.1 * inch],
            right_align_cols=[1, 2],
        )

    if has_detail:
        section_counter += 1

    return section_counter


# ─────────────────────────────────────────────────────────────────────
# MAIN ENTRY POINT
# ─────────────────────────────────────────────────────────────────────


def generate_revenue_testing_memo(
    revenue_result: dict[str, Any],
    filename: str = "revenue_testing",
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
    """Generate a PDF testing memo for revenue testing results."""

    def _revenue_scope(
        story: list, styles: dict, doc_width: float, composite: dict, data_quality: dict, period_tested_arg: str | None
    ) -> None:
        build_scope_section(
            story,
            styles,
            doc_width,
            composite,
            data_quality,
            entry_label="Total Revenue Entries Tested",
            period_tested=period_tested_arg,
            source_document=filename,
            source_document_title=source_document_title,
        )
        _build_revenue_quality_indicators(story, styles, doc_width, revenue_result)

    return generate_testing_memo(
        revenue_result,
        _REVENUE_CONFIG,
        filename=filename,
        client_name=client_name,
        period_tested=period_tested,
        prepared_by=prepared_by,
        reviewed_by=reviewed_by,
        workpaper_date=workpaper_date,
        source_document_title=source_document_title,
        source_context_note=source_context_note,
        fiscal_year_end=fiscal_year_end,
        build_scope=_revenue_scope,
        build_post_results=_build_post_results_notes,
        build_extra_sections=_build_high_severity_detail,
        resolved_framework=resolved_framework,  # Sprint 886 (OUT-18)
        include_signoff=include_signoff,
    )
