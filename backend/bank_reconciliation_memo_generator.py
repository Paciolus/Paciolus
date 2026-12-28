"""
Bank Reconciliation Testing Memo PDF Generator (Sprint 128 / Sprint 503 rewrite)

Auto-generated reconciliation memo with reference to ISA 500 (Audit Evidence).
The tool reconciles the client's bank and ledger records; a bank confirmation
(ISA 505 / PCAOB AS 2310) is a separate procedure the auditor may perform.
Renaissance Ledger aesthetic consistent with existing PDF exports.

Sections:
1. Scope (bank transactions, ledger transactions, column detection, proof summary)
2. Methodology (8 tests documented)
3. Reconciliation Results (matched, outstanding, reconciling difference,
   ending balance reconciliation, reconciling difference characterization)
4. Outstanding Items (aging tables with per-item priority flags)
5. Results Summary (composite diagnostic score, tier, severity counts)
6. Key Findings (reconciling difference, outstanding volume, dynamic test findings)
7. Authoritative References
8. Conclusion
"""

from decimal import Decimal
from typing import Any, Optional
from xml.sax.saxutils import escape as xml_escape

from reportlab.lib.units import inch
from reportlab.platypus import Spacer, Table, TableStyle

from bank_reconciliation import (
    AGING_CATEGORY_LABELS,
    INTERBANK_THRESHOLD_COMPARISON,
    THRESHOLD_SOURCE_LABELS,
    describe_interbank_scope,
    interbank_thresholds_applied,
    threshold_source,
)
from pdf import (
    ClassicalColors,
    LedgerRule,
    create_leader_dots,
)
from security_utils import log_secure_operation
from shared.follow_up_procedures import get_follow_up_procedure
from shared.framework_resolution import ResolvedFramework
from shared.memo_base import (
    NOT_AVAILABLE,
    RISK_SCALE_LEGEND,
    RISK_TIER_DISPLAY,
    TESTING_MEMO_MARGINS,
    MemoContext,
    ProofFigures,
    build_disclaimer,
    build_intelligence_stamp,
    build_proof_summary_section,
    build_workpaper_signoff,
    mean_confidence,
    render_memo,
    source_line,
    wrap_table_strings,
)
from shared.methodology_record import applicability_note, standard_from_registry, standard_label
from shared.methodology_render import build_methodology_appendix, build_methodology_identity
from shared.parsing_helpers import safe_decimal
from shared.plurals import counted, pick
from shared.report_styles import ledger_table_style
from shared.safe_paragraph import Paragraph, user_text
from shared.scope_methodology import (
    build_authoritative_reference_block,
    build_methodology_statement,
    build_scope_statement,
)

# =============================================================================
# CONSTANTS
# =============================================================================


# Methodology descriptions for all 8 tests
_TEST_DESCRIPTIONS: dict[str, str] = {
    "exact_match": (
        "Reconciles bank statement transactions to general ledger entries using "
        "exact amount matching with configurable date tolerance. Greedy algorithm "
        "matches largest amounts first to minimize residual differences. Remaining "
        "bank items are then compared with combinations of 2-4 same-sign ledger items "
        "(split matching) within a bounded search; see the split-matching note."
    ),
    "bank_only_items": (
        "Identifies transactions present on the bank statement but absent from the "
        "general ledger — bank charges, interest, direct credits and returned items "
        "not yet recorded in the books."
    ),
    "ledger_only_items": (
        "Identifies transactions recorded in the general ledger but not yet cleared "
        "at the bank — outstanding checks and disbursements, and deposits in transit."
    ),
    "stale_deposits": (
        "Flags outstanding deposits older than 10 days before the statement date. "
        "Deposits in transit older than 10 days may indicate fictitious deposits "
        "recorded in the ledger but not yet cleared at the bank."
    ),
    "stale_checks": (
        "Flags outstanding checks older than 90 days. Stale checks may require "
        "escheatment review under applicable unclaimed property laws and may "
        "indicate fictitious disbursements recorded in the ledger."
    ),
    "nsf_items": (
        "Searches transaction description fields for a fixed list of terms that banks "
        "use for payments that did not clear. NSF items may indicate customer financial "
        "distress or payment fraud, a risk the auditor considers under ISA 240."
    ),
    # Sprint 999: "{interbank_scope}" is filled from the run's applied thresholds
    # (_interbank_values). "above $10,000" put a $10,000.00 pair out of scope in
    # the memo while the engine flagged it.
    "interbank_transfers": (
        "Flags same-day matching debit/credit pairs with each side {interbank_scope} "
        "(Paciolus defaults), as potential check-kiting indicators. Kiting involves exploiting float between "
        "accounts to artificially inflate balances, a fraud risk the auditor considers under ISA 240."
    ),
    "high_value_transactions": (
        "Flags individual transactions at or above overall materiality. High-value "
        "items may warrant individual review of supporting documents for proper "
        "authorization and recording."
    ),
}


# =============================================================================
# SECTION BUILDERS
# =============================================================================


def _interbank_values(rec_result: dict) -> dict[str, str]:
    """The transfer pair test's scope in words, from the run's applied thresholds."""
    threshold, tolerance = interbank_thresholds_applied(rec_result.get("active_thresholds"))
    return {"interbank_scope": describe_interbank_scope(threshold, tolerance)}


def _build_methodology_table(
    story: list,
    styles: dict,
    doc_width: float,
    test_results: list[dict],
    rec_result: Optional[dict] = None,
) -> None:
    """Build Section II: Methodology table with all 8 tests."""
    story.append(Paragraph("II. Methodology", styles["MemoSection"]))
    story.append(LedgerRule(doc_width))
    story.append(
        Paragraph(
            "The following automated reconciliation tests were applied to the "
            "bank statement and general ledger transaction data. Each test is "
            "classified by tier (structural, statistical, or advanced) and "
            "described below:",
            styles["MemoBody"],
        )
    )
    story.append(Spacer(1, 4))

    method_data = [["Test", "Tier", "Description"]]
    for tr in test_results:
        test_key = tr.get("test_key", "")
        desc = _TEST_DESCRIPTIONS.get(test_key, tr.get("description", ""))
        if test_key in _TEST_DESCRIPTIONS and "{" in desc:
            desc = desc.format_map(_interbank_values(rec_result or {}))
        method_data.append(
            [
                Paragraph(user_text(tr.get("test_name", "")), styles["MemoTableCell"]),
                Paragraph(user_text(tr.get("test_tier", "structural").title()), styles["MemoTableCell"]),
                Paragraph(desc, styles["MemoTableCell"]),
            ]
        )

    method_table = Table(method_data, colWidths=[1.5 * inch, 0.8 * inch, 4.3 * inch], repeatRows=1)
    method_table.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (-1, 0), "Times-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("TEXTCOLOR", (0, 0), (-1, 0), ClassicalColors.OBSIDIAN_DEEP),
                ("LINEBELOW", (0, 0), (-1, 0), 1, ClassicalColors.OBSIDIAN_DEEP),
                ("LINEBELOW", (0, 1), (-1, -1), 0.25, ClassicalColors.LEDGER_RULE),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ("LEFTPADDING", (0, 0), (0, -1), 0),
            ]
        )
    )
    story.append(method_table)
    story.append(Spacer(1, 8))


# Sprint 969 (A-01): the four signed reconciling-item totals. Items in the books
# but not yet at the bank (deposits in transit, outstanding checks) adjust the
# bank side; items at the bank but not yet in the books (interest, direct
# credits, fees, returned items) adjust the book side. Same method as the
# app's ReconciliationBridge (Sprint 829).
_BRIDGE_KEYS = (
    "deposits_in_transit",
    "outstanding_checks",
    "bank_credits_not_in_books",
    "bank_charges_not_in_books",
)


def _bridge_items(summary: dict) -> Optional[dict[str, Decimal]]:
    """Signed reconciling-item totals, or None when they cannot be split by sign.

    Reads ``summary["matches"]`` (signed amounts, the engine's convention:
    receipts positive, payments negative on both sides). A caller without the
    matches may pass the four totals in the summary under ``_BRIDGE_KEYS``.
    The unsigned ``bank_only_amount`` / ``ledger_only_amount`` aggregates are
    never used: they cannot tell a deposit in transit from an outstanding check.
    """
    matches = summary.get("matches")
    if matches:
        items = dict.fromkeys(_BRIDGE_KEYS, Decimal("0"))
        for m in matches:
            match_type = str(m.get("match_type", "")).lower()
            if match_type == "ledger_only" and m.get("ledger_txn"):
                amount = safe_decimal(m["ledger_txn"].get("amount"))
                key = "deposits_in_transit" if amount > 0 else "outstanding_checks"
                items[key] += amount
            elif match_type == "bank_only" and m.get("bank_txn"):
                amount = safe_decimal(m["bank_txn"].get("amount"))
                key = "bank_credits_not_in_books" if amount > 0 else "bank_charges_not_in_books"
                items[key] += amount
        return items
    if all(summary.get(k) is not None for k in _BRIDGE_KEYS):
        return {k: safe_decimal(summary[k]) for k in _BRIDGE_KEYS}
    return None


def compute_ending_balance_bridge(summary: dict, ending_balance: dict) -> Optional[dict[str, Any]]:
    """Adjusted bank and adjusted book balances and the residual between them.

    adjusted bank = bank ending + deposits in transit + outstanding checks (negative)
    adjusted book = GL ending + bank credits not in books + bank charges not in books (negative)

    Returns None (and the memo gives no verdict) when either ending balance is
    missing or the reconciling items cannot be split by sign.
    """
    bank_raw = ending_balance.get("bank_ending_balance")
    gl_raw = ending_balance.get("gl_ending_balance")
    items = _bridge_items(summary)
    if bank_raw is None or gl_raw is None or items is None:
        return None
    bank_ending = safe_decimal(bank_raw)
    gl_ending = safe_decimal(gl_raw)
    adjusted_bank = bank_ending + items["deposits_in_transit"] + items["outstanding_checks"]
    adjusted_book = gl_ending + items["bank_credits_not_in_books"] + items["bank_charges_not_in_books"]
    residual = adjusted_bank - adjusted_book
    return {
        "bank_ending_balance": bank_ending,
        "gl_ending_balance": gl_ending,
        **items,
        "adjusted_bank_balance": adjusted_bank,
        "adjusted_book_balance": adjusted_book,
        "residual": residual,
        "reconciled": abs(residual) < Decimal("0.01"),
    }


def _money_text(value: Decimal) -> str:
    """$1,234.56 / ($1,234.56) — negatives in parentheses, as on a working paper."""
    return f"(${abs(value):,.2f})" if value < 0 else f"${value:,.2f}"


def _build_ending_balance_bridge(story: list, styles: dict, summary: dict, ending_balance: dict) -> None:
    story.append(Paragraph("Ending Balance Reconciliation", styles["MemoSection"]))
    story.append(Spacer(1, 4))

    def leader(label: str, value: Decimal) -> None:
        story.append(Paragraph(create_leader_dots(label, _money_text(value)), styles["MemoLeader"]))

    bridge = compute_ending_balance_bridge(summary, ending_balance)
    if bridge is None:
        bank_raw = ending_balance.get("bank_ending_balance")
        gl_raw = ending_balance.get("gl_ending_balance")
        if bank_raw is not None:
            leader("Balance per bank statement", safe_decimal(bank_raw))
        if gl_raw is not None:
            leader("Balance per general ledger", safe_decimal(gl_raw))
        story.append(
            Paragraph(
                "<i>No reconciliation verdict is given: both ending balances and the unmatched items "
                "split by sign (receipts and payments) are needed to adjust each side.</i>",
                styles["MemoBodySmall"],
            )
        )
        story.append(Spacer(1, 8))
        return

    leader("Balance per bank statement", bridge["bank_ending_balance"])
    leader("Add: deposits in transit (in books, not at bank)", bridge["deposits_in_transit"])
    leader("Less: outstanding checks (in books, not at bank)", bridge["outstanding_checks"])
    leader("Adjusted bank balance", bridge["adjusted_bank_balance"])
    story.append(Spacer(1, 4))
    leader("Balance per general ledger", bridge["gl_ending_balance"])
    leader("Add: bank credits not in books (e.g. interest)", bridge["bank_credits_not_in_books"])
    leader("Less: bank charges not in books (e.g. fees)", bridge["bank_charges_not_in_books"])
    leader("Adjusted book balance", bridge["adjusted_book_balance"])
    story.append(Spacer(1, 4))

    if bridge["reconciled"]:
        story.append(
            Paragraph(
                "&#x2713; Reconciled — adjusted bank balance agrees to adjusted book balance.",
                styles["MemoBody"],
            )
        )
    else:
        story.append(
            Paragraph(
                f"&#x26A0; Adjusted balances do not reconcile — investigate residual difference of "
                f"${abs(bridge['residual']):,.2f}",
                styles["MemoBody"],
            )
        )
    story.append(Spacer(1, 8))


def _build_reconciliation_results(
    story: list,
    styles: dict,
    doc_width: float,
    summary: dict,
    rec_result: dict,
) -> None:
    """Build Section III: Reconciliation Results with ending balance tie and characterization."""
    story.append(Paragraph("III. Reconciliation Results", styles["MemoSection"]))
    story.append(LedgerRule(doc_width))

    matched = summary.get("matched_count", 0)
    bank_only = summary.get("bank_only_count", 0)
    ledger_only = summary.get("ledger_only_count", 0)
    total_txns = matched + bank_only + ledger_only
    matched_amount = summary.get("matched_amount", 0)
    rec_diff = summary.get("reconciling_difference", 0)
    total_bank = summary.get("total_bank", 0)
    total_ledger = summary.get("total_ledger", 0)
    match_rate = matched / total_txns if total_txns > 0 else 0

    result_lines = [
        create_leader_dots("Matched Transactions", f"{matched:,} ({match_rate:.1%})"),
        create_leader_dots("Matched Amount", f"${abs(matched_amount):,.2f}"),
        create_leader_dots("Bank-Only (not yet in the books)", f"{bank_only:,}"),
        create_leader_dots("Ledger-Only (not yet at the bank)", f"{ledger_only:,}"),
        create_leader_dots("Reconciling Difference", f"${abs(rec_diff):,.2f}"),
    ]

    for line in result_lines:
        story.append(Paragraph(line, styles["MemoLeader"]))
    story.append(Spacer(1, 6))

    # Balance summary table
    balance_data = [
        ["Category", "Amount"],
        ["Bank Statement Total", f"${total_bank:,.2f}"],
        ["General Ledger Total", f"${total_ledger:,.2f}"],
        ["Reconciling Difference", f"${rec_diff:,.2f}"],
    ]
    balance_data = wrap_table_strings(balance_data, styles)
    balance_table = Table(balance_data, colWidths=[3.0 * inch, 2.5 * inch])
    balance_table.setStyle(TableStyle(ledger_table_style() + [("ALIGN", (1, 0), (-1, -1), "RIGHT")]))
    story.append(balance_table)
    story.append(Spacer(1, 2))
    story.append(
        Paragraph(
            "Note: Bank Statement and General Ledger totals above represent aggregate "
            "transaction activity (sum of matched and unmatched items), not ending account balances.",
            styles["MemoBodySmall"],
        )
    )
    story.append(Spacer(1, 8))

    # IMPROVEMENT-02 / Sprint 969 (A-01): Ending Balance Reconciliation
    ending_balance = rec_result.get("ending_balance_reconciliation")
    if ending_balance:
        _build_ending_balance_bridge(story, styles, summary, ending_balance)

    # IMPROVEMENT-03: Reconciling Difference Characterization
    if abs(rec_diff) > 0.01:
        story.append(Paragraph("Reconciling Difference Analysis", styles["MemoSection"]))
        story.append(Spacer(1, 4))

        direction = (
            "Bank > GL (bank shows more activity than ledger)"
            if rec_diff > 0
            else "GL > Bank (ledger shows more activity than bank)"
        )
        pct_of_activity = abs(rec_diff) / abs(total_bank) * 100 if abs(total_bank) > 0 else 0

        char_lines = [
            create_leader_dots("Amount", f"${abs(rec_diff):,.2f}"),
            create_leader_dots("Direction", direction),
            create_leader_dots("As % of Total Activity", f"{pct_of_activity:.2f}%"),
        ]
        for line in char_lines:
            story.append(Paragraph(line, styles["MemoLeader"]))
        story.append(Spacer(1, 4))

        story.append(Paragraph("Potential Explanations:", styles["MemoBody"]))
        explanations = [
            "GL recording omission — transaction present in bank, not in GL",
            "Bank error — transaction on bank statement not belonging to this account",
            "Timing difference — transaction outside the matching window",
            "Fraudulent transaction — unauthorized transaction cleared at bank",
        ]
        for exp in explanations:
            story.append(Paragraph(f"&#x25A2;  {user_text(exp)}", styles["MemoBody"]))

        # Cross-reference to AR difference (conditional)
        ar_cross_ref = rec_result.get("ar_cross_reference")
        if ar_cross_ref and ar_cross_ref.get("ar_reconciling_difference", 0) > 0:
            ar_diff = ar_cross_ref["ar_reconciling_difference"]
            ar_ref = ar_cross_ref.get("ar_reference", "")
            story.append(Spacer(1, 4))
            story.append(
                Paragraph(
                    f"<i>Note: An unreconciled AR subledger difference of "
                    f"${ar_diff:,.2f} was identified in the AR Aging Analysis memo "
                    f"(Ref: {user_text(ar_ref)}). The bank and AR differences should be "
                    f"investigated concurrently to determine whether they are related.</i>",
                    styles["MemoBodySmall"],
                )
            )

        story.append(Spacer(1, 8))


def _build_outstanding_aging_tables(
    story: list,
    styles: dict,
    doc_width: float,
    rec_result: dict,
    summary: dict,
) -> None:
    """Build Section IV: Outstanding Items, aged as the engine aged them.

    Sprint 886 (OUT-10): reads ``outstanding_aging`` — one entry per category
    (bank only, ledger only) with counts over 10 and 30 days and the oldest
    item, aged to the statement's closing date. The previous code read an
    ``aging_summary`` / ``outstanding_deposits`` structure the engine never
    emits, so the aging never printed.
    """
    bank_only = summary.get("bank_only_count", 0)
    ledger_only = summary.get("ledger_only_count", 0)
    bank_only_amount = summary.get("bank_only_amount", 0)
    ledger_only_amount = summary.get("ledger_only_amount", 0)

    if bank_only == 0 and ledger_only == 0:
        return

    story.append(Paragraph("IV. Outstanding Items", styles["MemoSection"]))
    story.append(LedgerRule(doc_width))
    for label, count, amount in (
        ("Bank-only items (in the bank statement, not the ledger)", bank_only, bank_only_amount),
        ("Ledger-only items (in the ledger, not the bank statement)", ledger_only, ledger_only_amount),
    ):
        story.append(Paragraph(create_leader_dots(label, f"{count:,}   ${abs(amount):,.2f}"), styles["MemoLeader"]))
    story.append(Spacer(1, 6))

    aging = rec_result.get("outstanding_aging")
    if aging is None:
        story.append(Paragraph(create_leader_dots("Aging", NOT_AVAILABLE), styles["MemoLeader"]))
    else:
        cell = styles["MemoTableCell"]
        rows = [["Category", "Items", "Over 10 Days", "Over 30 Days", "Oldest Item"]]
        for a in aging:
            oldest = NOT_AVAILABLE
            if a.get("oldest_item_days") is not None:
                oldest = f"{a['oldest_item_days']} days ({a.get('oldest_item_date') or 'date not available'})"
                if a.get("oldest_item_amount") is not None:
                    oldest += f", ${abs(a['oldest_item_amount']):,.2f}"
            rows.append(
                [
                    Paragraph(user_text(AGING_CATEGORY_LABELS.get(a["category"], a["category"])), cell),
                    Paragraph(str(a["total_count"]), cell),
                    Paragraph(str(a["over_10_days"]), cell),
                    Paragraph(str(a["over_30_days"]), cell),
                    Paragraph(user_text(oldest), cell),
                ]
            )
        table = Table(rows, colWidths=[1.2 * inch, 0.7 * inch, 1.0 * inch, 1.0 * inch, 2.3 * inch], repeatRows=1)
        table.setStyle(TableStyle(ledger_table_style() + [("ALIGN", (1, 0), (3, -1), "RIGHT")]))
        story.append(table)
        story.append(Spacer(1, 2))
        story.append(
            Paragraph(
                "Ages are measured to the latest date in the bank statement. Every unmatched item is listed in "
                "the CSV export.",
                styles["MemoBodySmall"],
            )
        )
    story.append(Spacer(1, 6))

    story.append(
        Paragraph(
            "Outstanding items represent transactions present in one source but not the other. "
            "These may represent timing differences, recording errors, or items requiring investigation.",
            styles["MemoBodySmall"],
        )
    )
    story.append(Spacer(1, 8))


def _build_thresholds_applied(story: list, styles: dict, rec_result: dict) -> None:
    """The thresholds the run applied and where each came from (Sprint 886, OUT-10/16)."""
    thresholds = rec_result.get("active_thresholds")
    story.append(Paragraph("<b>Thresholds applied</b>", styles["MemoBodySmall"]))
    if thresholds is None:
        story.append(Paragraph(create_leader_dots("Thresholds", NOT_AVAILABLE), styles["MemoLeader"]))
        story.append(Spacer(1, 6))
        return
    lines = []
    for label, key in (
        ("Materiality (overall)", "materiality"),
        ("Performance materiality", "performance_materiality"),
    ):
        origin = THRESHOLD_SOURCE_LABELS.get(threshold_source(thresholds, key), NOT_AVAILABLE)
        if origin != "Paciolus default":
            origin = origin.lower()
        lines.append((label, f"${thresholds[key]:,.2f} \u2014 {origin}"))
    if thresholds.get("amount_tolerance") is not None:
        lines.append(("Amount tolerance", f"${thresholds['amount_tolerance']:,.2f} \u2014 Paciolus default"))
    if thresholds.get("date_tolerance_days") is not None:
        lines.append(("Date tolerance", f"{thresholds['date_tolerance_days']} days \u2014 Paciolus default"))
    # Sprint 999: the transfer pair test's threshold (inclusive) and pairing tolerance.
    interbank_threshold, interbank_tolerance = interbank_thresholds_applied(thresholds)
    lines.append(
        (
            "Same-day transfer pairs",
            f"each side {INTERBANK_THRESHOLD_COMPARISON} ${interbank_threshold:,.2f} \u2014 Paciolus default",
        )
    )
    lines.append(("Transfer pairing tolerance", f"${interbank_tolerance:,.2f} \u2014 Paciolus default"))
    for label, value in lines:
        story.append(Paragraph(create_leader_dots(label, value), styles["MemoLeader"]))
    story.append(Spacer(1, 6))


def _bank_rec_proof_figures(rec_result: dict, summary: dict) -> ProofFigures:
    """The Proof Summary figures, with the meaning the screen's ``extractBankRecProof`` gives them.

    Completeness is the match rate; column confidence the mean of the bank and
    ledger detections (``mean_confidence``); tests are the
    run's reconciliation tests; items for review are the unmatched items.
    """
    matched = summary.get("matched_count", 0)
    bank_only = summary.get("bank_only_count", 0)
    ledger_only = summary.get("ledger_only_count", 0)
    total = matched + bank_only + ledger_only

    confidence = mean_confidence(
        (rec_result.get("bank_column_detection") or {}).get("overall_confidence"),
        (rec_result.get("ledger_column_detection") or {}).get("overall_confidence"),
    )

    rec_tests = rec_result.get("rec_tests")
    return ProofFigures(
        completeness=matched / total * 100 if total else None,
        column_confidence=confidence,
        tests_executed=len(rec_tests) if rec_tests is not None else None,
        tests_clear=sum(1 for t in rec_tests if t["flagged_count"] == 0) if rec_tests is not None else None,
        items_for_review=bank_only + ledger_only,
    )


def _build_key_findings(
    story: list,
    styles: dict,
    doc_width: float,
    rec_result: dict,
    summary: dict,
    composite: Optional[dict],
) -> None:
    """Build Section VI: Key Findings."""
    story.append(Paragraph("VI. Key Items Flagged", styles["MemoSection"]))
    story.append(LedgerRule(doc_width))

    finding_num = 0
    rec_diff = summary.get("reconciling_difference", 0)
    total_bank = summary.get("total_bank", 0)
    total_ledger = summary.get("total_ledger", 0)
    bank_only = summary.get("bank_only_count", 0)
    ledger_only = summary.get("ledger_only_count", 0)
    bank_only_amount = summary.get("bank_only_amount", 0)
    ledger_only_amount = summary.get("ledger_only_amount", 0)

    # Finding 1: Reconciling Difference (always present if nonzero)
    if abs(rec_diff) > 0.01:
        finding_num += 1
        story.append(
            Paragraph(
                f"<b>{user_text(finding_num)}. Reconciling Difference of ${abs(rec_diff):,.2f} (HIGH)</b>",
                styles["MemoBody"],
            )
        )
        story.append(
            Paragraph(
                f"A reconciling difference of ${abs(rec_diff):,.2f} exists between bank statement "
                f"activity (${abs(total_bank):,.2f}) and general ledger activity "
                f"(${abs(total_ledger):,.2f}). This difference has not been explained by the "
                f"automated matching process.",
                styles["MemoBody"],
            )
        )
        procedure = get_follow_up_procedure("bank_reconciliation", "reconciling_difference")
        if procedure:
            story.append(Paragraph(f"<i>Suggested follow-up: {user_text(procedure)}</i>", styles["MemoBodySmall"]))

        # Cross-reference to AR difference
        ar_cross_ref = rec_result.get("ar_cross_reference")
        if ar_cross_ref and ar_cross_ref.get("ar_reconciling_difference", 0) > 0:
            ar_diff = ar_cross_ref["ar_reconciling_difference"]
            ar_ref = ar_cross_ref.get("ar_reference", "")
            story.append(
                Paragraph(
                    f"<i>Note: An unreconciled AR subledger difference of ${ar_diff:,.2f} "
                    f"was identified in the AR Aging Analysis (Ref: {user_text(ar_ref)}). "
                    f"These two differences may be related — investigate concurrently.</i>",
                    styles["MemoBodySmall"],
                )
            )
        story.append(Spacer(1, 4))

    # Finding 2: Outstanding Items Volume (always present if outstanding > 0)
    total_outstanding = bank_only + ledger_only
    if total_outstanding > 0:
        finding_num += 1
        story.append(
            Paragraph(
                f"<b>{user_text(finding_num)}. Outstanding Items Volume (MEDIUM)</b>",
                styles["MemoBody"],
            )
        )
        story.append(
            Paragraph(
                f"{user_text(total_outstanding)} outstanding items remain unmatched "
                f"({user_text(bank_only)} bank-only items totaling ${abs(bank_only_amount):,.2f}; "
                f"{user_text(ledger_only)} ledger-only items totaling ${abs(ledger_only_amount):,.2f}). "
                f"Aging analysis in Section IV identifies items requiring priority investigation.",
                styles["MemoBody"],
            )
        )
        procedure = get_follow_up_procedure("bank_reconciliation", "outstanding_volume")
        if procedure:
            story.append(Paragraph(f"<i>Suggested follow-up: {user_text(procedure)}</i>", styles["MemoBodySmall"]))
        story.append(Spacer(1, 4))

    # Dynamic findings from rec_tests
    rec_tests = rec_result.get("rec_tests") or []

    for rt in rec_tests:
        flagged = rt.get("flagged_count", 0)
        if flagged == 0:
            continue

        finding_num += 1
        test_name = rt.get("test_name", "")
        severity = rt.get("severity", "medium").upper()
        story.append(
            Paragraph(
                f"<b>{user_text(finding_num)}. {user_text(test_name)} ({user_text(severity)})</b>",
                styles["MemoBody"],
            )
        )
        story.append(
            Paragraph(
                f"{user_text(counted(flagged, 'item'))} flagged by the {user_text(test_name)} test.",
                styles["MemoBody"],
            )
        )
        if rt.get("pair_groups"):
            _build_transfer_groups(story, styles, doc_width, rt)
        # Sprint 887 (OUT-17): the test's own identifier; a test without one gets no suggestion.
        procedure = get_follow_up_procedure(
            "bank_reconciliation", str(rt.get("test_key") or ""), values=_interbank_values(rec_result)
        )
        if procedure:
            story.append(Paragraph(f"<i>Suggested follow-up: {user_text(procedure)}</i>", styles["MemoBodySmall"]))
        story.append(Spacer(1, 4))

    if finding_num == 0:
        # Sprint 893: say what the tests flagged, not whether investigation is needed (the auditor decides).
        story.append(
            Paragraph(
                "No exceptions flagged: the reconciliation tests flagged no items."
                if rec_tests
                else "The reconciliation tests were not run on this reconciliation.",
                styles["MemoBody"],
            )
        )

    story.append(Spacer(1, 8))


def _compress_rows(rows: list[int], limit_chars: int = 160) -> str:
    """Row numbers as ranges ("2-6, 9"); cut at ``limit_chars`` with a count."""
    ordered = sorted(rows)
    parts: list[str] = []
    i = 0
    while i < len(ordered):
        j = i
        while j + 1 < len(ordered) and ordered[j + 1] == ordered[j] + 1:
            j += 1
        parts.append(str(ordered[i]) if i == j else f"{ordered[i]}-{ordered[j]}")
        i = j + 1
    text = ", ".join(parts)
    if len(text) > limit_chars:
        text = text[:limit_chars].rsplit(", ", 1)[0] + f", ... ({len(ordered):,} rows; the CSV export lists every row)"
    return text


_MAX_GROUP_ROWS = 20


def _build_transfer_groups(story: list, styles: dict, doc_width: float, rt: dict[str, Any]) -> None:
    """Sprint 1004: the same-day transfer pairs as groups listed once.

    Each group's debits and credits pair whenever their amounts agree within the
    tolerance; the count above is the number of pairs, the table lists each
    transaction once (by source and row) through its group.
    """
    groups = rt.get("pair_groups") or []
    items = rt.get("flagged_items") or []
    story.append(
        Paragraph(
            f"The {user_text(counted(rt.get('flagged_count', 0), 'pair'))} "
            f"{pick(rt.get('flagged_count', 0), 'is', 'are')} among {user_text(counted(len(items), 'transaction'))} in "
            f"{user_text(len(groups))} group{'' if len(groups) == 1 else 's'}. "
            f"{user_text(groups[0].get('rule', ''))}",
            styles["MemoBodySmall"],
        )
    )
    cell = styles["MemoTableCell"]
    data = [["Group", "Date", "Amounts", "Debits (source rows)", "Credits (source rows)", "Pairs"]]
    for g in groups[:_MAX_GROUP_ROWS]:
        members = g.get("members") or []

        def rows_text(side: str, members: list = members) -> str:
            by_source: dict[str, list[int]] = {}
            for m in members:
                if m.get("side") == side:
                    by_source.setdefault(str(m.get("source", "")), []).append(int(m.get("row_number", 0)))
            return "; ".join(f"{src} {_compress_rows(rows)}" for src, rows in sorted(by_source.items()))

        lo, hi = g.get("amount_min", 0), g.get("amount_max", 0)
        amounts = f"${float(lo):,.2f}" if lo == hi else f"${float(lo):,.2f} to ${float(hi):,.2f}"
        data.append(
            [
                Paragraph(user_text(str(g.get("group_id", ""))), cell),
                Paragraph(user_text(str(g.get("date", ""))), cell),
                Paragraph(user_text(amounts), cell),
                Paragraph(user_text(rows_text("debit")), cell),
                Paragraph(user_text(rows_text("credit")), cell),
                Paragraph(user_text(f"{int(g.get('pair_count', 0)):,}"), cell),
            ]
        )
    table = Table(
        data,
        colWidths=[0.5 * inch, 0.8 * inch, 1.2 * inch, 1.75 * inch, 1.75 * inch, 0.6 * inch],
        repeatRows=1,
    )
    table.setStyle(TableStyle(ledger_table_style() + [("ALIGN", (5, 0), (5, -1), "RIGHT")]))
    story.append(table)
    if len(groups) > _MAX_GROUP_ROWS:
        story.append(
            Paragraph(
                f"Showing {_MAX_GROUP_ROWS} of {len(groups):,} groups. See CSV export for complete listing.",
                styles["MemoBodySmall"],
            )
        )
    story.append(Spacer(1, 4))


# =============================================================================
# MAIN ENTRY POINT
# =============================================================================


def generate_bank_rec_memo(
    rec_result: dict[str, Any],
    filename: str = "bank_reconciliation",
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
    """Generate a PDF testing memo for bank reconciliation results.

    Args:
        rec_result: BankRecResult.to_dict() output, enriched with
            test_results, composite_score, outstanding_deposits/checks,
            ending_balance_reconciliation, aging_summary, ar_cross_reference
        filename: Base filename for the report
        client_name: Client/entity name
        period_tested: Period description (e.g., "December 2025")

    Returns:
        PDF bytes
    """
    log_secure_operation("bank_rec_memo_generate", f"Generating bank reconciliation memo: {filename}")

    def _body(memo: MemoContext) -> None:
        story, styles, doc_width = memo.story, memo.styles, memo.doc_width
        summary = rec_result.get("summary", {})
        bank_detection = rec_result.get("bank_column_detection", {})
        ledger_detection = rec_result.get("ledger_column_detection", {})
        test_results = rec_result.get("test_results", [])
        # Sprint 886 (OUT-10): None when the export did not carry it — printed
        # as "Not available", never as a LOW tier or a zero score.
        composite = rec_result.get("composite_score")

        matched = summary.get("matched_count", 0)
        bank_only = summary.get("bank_only_count", 0)
        ledger_only = summary.get("ledger_only_count", 0)
        total_txns = matched + bank_only + ledger_only

        # ──────────────────────────────────────────────────────────────
        # I. SCOPE
        # ──────────────────────────────────────────────────────────────
        story.append(Paragraph("I. Scope", styles["MemoSection"]))
        story.append(LedgerRule(doc_width))

        scope_lines = []
        source = source_line(source_document_title, filename)
        if source:
            scope_lines.append(source)
        if period_tested:
            scope_lines.append(create_leader_dots("Period Tested", period_tested))

        scope_lines.extend(
            [
                create_leader_dots("Total Transactions Analyzed", f"{total_txns:,}"),
                create_leader_dots("Bank Statement Transactions", f"{matched + bank_only:,}"),
                create_leader_dots("General Ledger Transactions", f"{matched + ledger_only:,}"),
            ]
        )

        bank_conf = bank_detection.get("overall_confidence", 0)
        ledger_conf = ledger_detection.get("overall_confidence", 0)
        if bank_conf or ledger_conf:
            scope_lines.extend(
                [
                    create_leader_dots("Bank Column Detection Confidence", f"{bank_conf:.0%}"),
                    create_leader_dots("Ledger Column Detection Confidence", f"{ledger_conf:.0%}"),
                ]
            )

        for line in scope_lines:
            story.append(Paragraph(line, styles["MemoLeader"]))
        story.append(Spacer(1, 4))

        # Scope statement (framework-aware)
        build_scope_statement(
            story,
            styles,
            doc_width,
            tool_domain="bank_reconciliation",
            framework=resolved_framework,
            domain_label="bank reconciliation analysis",
        )

        # Proof Summary (uses test_results for accurate counts)
        build_proof_summary_section(
            story, styles, doc_width, rec_result, figures=_bank_rec_proof_figures(rec_result, summary)
        )

        # ──────────────────────────────────────────────────────────────
        # II. METHODOLOGY
        # ──────────────────────────────────────────────────────────────
        if test_results:
            _build_methodology_table(story, styles, doc_width, test_results, rec_result)
        else:
            # Fallback: build from rec_tests
            story.append(Paragraph("II. Methodology", styles["MemoSection"]))
            story.append(LedgerRule(doc_width))
            story.append(
                Paragraph(
                    "Automated reconciliation tests were applied to the bank statement "
                    "and general ledger transaction data.",
                    styles["MemoBody"],
                )
            )
            story.append(Spacer(1, 8))

        # Sprint 833: the split-match search is bounded (a Paciolus convention);
        # disclose the bounds and how many open bank items were not searched
        # exhaustively. Those items remain reconciling items in Section IV.
        _build_thresholds_applied(story, styles, rec_result)

        split_search = rec_result.get("split_search") or {}
        split_note = split_search.get("note")
        if split_note:
            story.append(Paragraph(f"<b>Split matching:</b> {xml_escape(str(split_note))}", styles["MemoBodySmall"]))
            story.append(Spacer(1, 6))

        # Sprint 1098: which methodology ran; the full record is the appendix.
        build_methodology_identity(story, styles, rec_result.get("methodology"))

        # Methodology statement
        build_methodology_statement(
            story,
            styles,
            doc_width,
            tool_domain="bank_reconciliation",
            framework=resolved_framework,
            domain_label="bank reconciliation analysis",
        )

        # ──────────────────────────────────────────────────────────────
        # III. RECONCILIATION RESULTS
        # ──────────────────────────────────────────────────────────────
        _build_reconciliation_results(story, styles, doc_width, summary, rec_result)

        # ──────────────────────────────────────────────────────────────
        # IV. OUTSTANDING ITEMS
        # ──────────────────────────────────────────────────────────────
        _build_outstanding_aging_tables(story, styles, doc_width, rec_result, summary)

        # ──────────────────────────────────────────────────────────────
        # V. RESULTS SUMMARY
        # ──────────────────────────────────────────────────────────────
        story.append(Paragraph("V. Results Summary", styles["MemoSection"]))
        story.append(LedgerRule(doc_width))
        if composite is None:
            story.append(
                Paragraph(create_leader_dots("Composite Diagnostic Score", NOT_AVAILABLE), styles["MemoLeader"])
            )
            story.append(Paragraph(create_leader_dots("Diagnostic Tier", "Not evaluated"), styles["MemoLeader"]))
            story.append(Spacer(1, 6))
        else:
            risk_tier = str(composite["risk_tier"]).lower()
            base_tier_label, _ = RISK_TIER_DISPLAY.get(risk_tier, ("UNKNOWN", ClassicalColors.OBSIDIAN_500))
            score = f"{composite['score']:.1f}"
            for label, value in (
                ("Composite Diagnostic Score", f"{score} / 100"),
                ("Diagnostic Tier", f"{base_tier_label} ({score}/100)"),
            ):
                story.append(Paragraph(create_leader_dots(label, value), styles["MemoLeader"]))
            story.append(Paragraph(RISK_SCALE_LEGEND, styles["MemoBodySmall"]))
            story.append(Spacer(1, 2))
            sev = composite.get("flags_by_severity", {})
            for label, value in (
                ("Total Flags Raised (one per flag)", f"{composite['total_flagged']:,}"),
                ("High Severity Flags", str(sev.get("high", 0))),
                ("Medium Severity Flags", str(sev.get("medium", 0))),
                ("Low Severity Flags", str(sev.get("low", 0))),
            ):
                story.append(Paragraph(create_leader_dots(label, value), styles["MemoLeader"]))
            story.append(Spacer(1, 6))

        # Results by test (from rec_tests)
        rec_tests = rec_result.get("rec_tests")
        if rec_tests is None:
            story.append(Paragraph(create_leader_dots("Reconciliation tests", NOT_AVAILABLE), styles["MemoLeader"]))
        else:
            cell_style_rt = styles["MemoTableCell"]
            results_data = [["Test", "Items Flagged", "Severity"]]
            for rt in rec_tests:
                results_data.append(
                    [
                        Paragraph(user_text(str(rt["test_name"])), cell_style_rt),
                        Paragraph(str(rt["flagged_count"]), cell_style_rt),
                        Paragraph(user_text(str(rt.get("severity", "low")).upper()), cell_style_rt),
                    ]
                )
            results_table = Table(results_data, colWidths=[3.5 * inch, 1.0 * inch, 1.5 * inch])
            results_table.setStyle(TableStyle(ledger_table_style() + [("ALIGN", (1, 0), (-1, -1), "RIGHT")]))
            story.append(results_table)

        story.append(Spacer(1, 8))

        # ──────────────────────────────────────────────────────────────
        # VI. KEY FINDINGS
        # ──────────────────────────────────────────────────────────────
        _build_key_findings(story, styles, doc_width, rec_result, summary, composite)

        # ──────────────────────────────────────────────────────────────
        # VII. AUTHORITATIVE REFERENCES
        # ──────────────────────────────────────────────────────────────
        build_authoritative_reference_block(
            story,
            styles,
            doc_width,
            tool_domain="bank_reconciliation",
            framework=resolved_framework,
            domain_label="bank reconciliation analysis",
            section_label="VII.",
        )

        # ──────────────────────────────────────────────────────────────
        # VIII. CONCLUSION
        # ──────────────────────────────────────────────────────────────
        story.append(Paragraph("VIII. Summary of Results", styles["MemoSection"]))
        story.append(LedgerRule(doc_width))

        risk_tier = str(composite["risk_tier"]).lower() if composite else ""
        base_tier_label, _ = RISK_TIER_DISPLAY.get(risk_tier, ("UNKNOWN", ClassicalColors.OBSIDIAN_500))
        score_text = f"{composite['score']:.1f}" if composite else ""
        tier_label = f"{base_tier_label} ({score_text}/100)"

        # BUG-002: dict-based conclusion lookup (replaces if/elif chain)
        _bank_rec_suffixes = {
            # PR #235 review: a low composite does not mean no test flagged anything
            # (high-value and stale items add only a few points), so this tier makes
            # no claim about individual items.
            "low": (
                "The automated tests returned a low flag-density indicator. Review any items "
                "flagged in the sections above; a low indicator does not mean no item exceeded a threshold."
            ),
            "moderate": (
                "The reconciling difference and outstanding items should be reviewed "
                "to confirm they represent normal timing differences rather than errors or omissions."
            ),
            "elevated": (
                "The reconciling difference and/or outstanding item volume may indicate "
                "recording errors, omissions, or unusual transactions requiring detailed "
                "investigation (ISA 500). The engagement team may also consider confirming "
                "balances directly with the bank (ISA 505)."
            ),
            "high": (
                "Significant reconciliation exceptions were identified. The reconciling "
                "difference and outstanding items require immediate investigation (ISA 500), "
                "including consideration of fraud risk (ISA 240) and of confirming balances "
                "directly with the bank (ISA 505)."
            ),
        }

        if composite is None:
            assessment = (
                "No composite diagnostic score was available for this memo, so no flag-density "
                "indicator is stated. Review the reconciliation results and outstanding items above."
            )
        else:
            suffix = _bank_rec_suffixes.get(risk_tier, _bank_rec_suffixes["low"])
            assessment = (
                f"Based on the automated reconciliation procedures applied, "
                f"the bank reconciliation returned {tier_label} flag density "
                f"(Composite Diagnostic Score: {score_text}/100) across the automated tests. "
                f"{suffix}"
            )

        story.append(Paragraph(assessment, styles["MemoBody"]))
        story.append(Spacer(1, 12))

        # WORKPAPER SIGN-OFF
        build_workpaper_signoff(
            story, styles, doc_width, prepared_by, reviewed_by, workpaper_date, include_signoff=include_signoff
        )

        # INTELLIGENCE STAMP
        build_intelligence_stamp(story, styles, client_name=client_name, period_tested=period_tested)

        # DISCLAIMER
        build_disclaimer(
            story,
            styles,
            sources_tool="bank_reconciliation",
            domain="bank reconciliation analysis testing procedures",
            isa_reference=(
                f"{standard_label('ISA 500')} ({standard_from_registry('ISA 500').title}). "
                "It reconciles the client's own records and is not a bank confirmation under "
                f"{standard_label('ISA 505')} ({standard_from_registry('ISA 505').title}) or "
                f"{standard_label('AS 2310')} ({standard_from_registry('AS 2310').title}). "
                f"{applicability_note('AS 2310').rstrip('.')}"
            ),
        )

        # APPENDIX (Sprint 1098)
        build_methodology_appendix(story, styles, doc_width, rec_result.get("methodology"))

    pdf_bytes = render_memo(
        "Bank Reconciliation Memo",
        "REC",
        _body,
        cover={
            "client_name": client_name or "",
            "engagement_period": period_tested or "",
            "fiscal_year_end": fiscal_year_end or "",
            "source_document": filename,
            "source_document_title": source_document_title or "",
            "source_context_note": source_context_note or "",
        },
        margins=TESTING_MEMO_MARGINS,
    )

    log_secure_operation("bank_rec_memo_complete", f"Bank rec memo generated: {len(pdf_bytes)} bytes")
    return pdf_bytes
